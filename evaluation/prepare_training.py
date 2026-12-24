"""Make the examples for training a model that marks job titles, employers, degrees and schools.

    uv run python evaluation/prepare_training.py

Every resume becomes a document, is read back, and the pieces that the app would show the model are
kept together with the correct answers. The final groups are never used. The examples hold lines
from public resumes, so they stay in private/, which Git ignores.
"""

import json
import os
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from cherryproof_nlp.evaluation.marking import mark_education, mark_jobs
from cherryproof_nlp.evaluation.public_resumes import (
    COMPANIES,
    SEED,
    choose,
    document,
    read_page,
)
from cherryproof_nlp.evaluation.restyle import restyle
from cherryproof_nlp.extraction.education import education_pieces
from cherryproof_nlp.extraction.experience import job_pieces
from cherryproof_nlp.extraction.lines import bounded_lines
from cherryproof_nlp.extraction.sections import split_sections
from cherryproof_nlp.parsing import parse_document
from public import FOLDER, TESSDATA, pages

FINAL = ("final-1", "final-2", "final-3")
CHECK_SIZE = 200
EXAMPLES = FOLDER / "training"

# The collection has no employers. The measured resumes use 24 invented ones, so training needs
# others: a model that had learned those 24 by heart would look better than it is.
_FIRST = (
    "Abbott Adler Ashford Barlow Beacon Bennett Birch Blackwell Bradley Bright Bristol Burke Cable "
    "Cardinal Carver Cascade Cedar Chandler Clear Cobalt Coleman Copper Crescent Crown Dalton "
    "Dawson Delta Eagle Edison Elm Emerson Everett Falcon Fisher Forest Foster Franklin Garrison "
    "Gibson Golden Granger Grant Hale Hamilton Harris Hartman Hawthorne Henderson Heritage Hudson "
    "Hunter Imperial Jackson Jensen Keller Kendall Kingsley Lambert Lancaster Lawson Liberty "
    "Lincoln Logan Madison Marshall Mercer Meridian Metro Midland Mitchell Monroe Morgan National "
    "Nelson Newton Noble Oakwood Olympic Pacific Palmer Parker Patriot Pearson Phoenix Pioneer "
    "Porter Premier Prime Quality Ramsey Regal Reynolds Riverside Robinson Royal Sanders Shaw "
    "Sierra Spencer Sterling Stone Summit Sun Superior Sutton Taylor Terra Thompson Titan Turner "
    "United Universal Vance Vista Walker Warner Webster Wells Wheeler Whitman Wilson Winslow York"
)
_TRADE = (
    "Accounting Advisors Apparel Associates Auto Banking Brands Builders Capital Care Catering "
    "Chemicals Cleaning Communications Construction Consulting Credit Union Dental Design "
    "Electronics Engineering Entertainment Equipment Fashion Financial Fitness Foods Furniture "
    "Holdings Home Care Hospitality Industries Insurance Interiors Investments Labs Law Offices "
    "Manufacturing Marketing Media Medical Center Mortgage Motors Networks Pharmacy Plumbing "
    "Printing Products Properties Publishing Realty Resources Restaurant Security Services "
    "Software Solutions Staffing Steel Stores Studios Supply Systems Technologies Telecom Travel "
    "Trucking Ventures"
)
_ENDING = ("Inc.", "Inc", "LLC", "Ltd", "Corp.", "Corporation", "Co", "Company", "Group", "LLP")
_PUBLIC = (
    "City of {}", "{} County", "{} University", "{} High School", "{} School District",
    "{} Memorial Hospital", "{} Community College", "University of {}", "Bank of {}",
    "{} Public Library", "{} Elementary School", "Church of {}", "State of {}", "The {} Hotel",
    "{} Police Department", "{} Children's Hospital", "US Army", "United States Navy",
    "U.S. Air Force", "Department of Veterans Affairs", "Self-Employed", "Freelance",
    "Confidential",
)  # fmt: skip
# Cities in every state, because "CO" can end an employer as well as an address.
_CITIES = (
    "Mobile AL Alabama|Anchorage AK Alaska|Phoenix AZ Arizona|Little Rock AR Arkansas"
    "|Los Angeles CA California|Boulder CO Colorado|Hartford CT Connecticut|Dover DE Delaware"
    "|Miami FL Florida|Savannah GA Georgia|Honolulu HI Hawaii|Nampa ID Idaho|Chicago IL Illinois"
    "|Indianapolis IN Indiana|Des Moines IA Iowa|Wichita KS Kansas|Louisville KY Kentucky"
    "|New Orleans LA Louisiana|Bangor ME Maine|Baltimore MD Maryland|Boston MA Massachusetts"
    "|Detroit MI Michigan|Minneapolis MN Minnesota|Jackson MS Mississippi|St. Louis MO Missouri"
    "|Billings MT Montana|Omaha NE Nebraska|Las Vegas NV Nevada|Concord NH New-Hampshire"
    "|Trenton NJ New-Jersey|Albuquerque NM New-Mexico|New York NY New-York"
    "|Charlotte NC North-Carolina|Fargo ND North-Dakota|Cleveland OH Ohio|Tulsa OK Oklahoma"
    "|Salem OR Oregon|Philadelphia PA Pennsylvania|Providence RI Rhode-Island"
    "|Charleston SC South-Carolina|Sioux Falls SD South-Dakota|Nashville TN Tennessee"
    "|Houston TX Texas|Provo UT Utah|Burlington VT Vermont|Richmond VA Virginia"
    "|Seattle WA Washington|Wheeling WV West-Virginia|Milwaukee WI Wisconsin|Casper WY Wyoming"
    "|Jersey City NJ New-Jersey|Iowa City IA Iowa|Carson City NV Nevada|Bay City MI Michigan"
    "|Long Beach CA California|Fort Worth TX Texas|San Antonio TX Texas|Baton Rouge LA Louisiana"
    "|West Palm Beach FL Florida|Colorado Springs CO Colorado|Grand Rapids MI Michigan"
    "|Santa Fe NM New-Mexico|Virginia Beach VA Virginia|Ann Arbor MI Michigan"
    "|White River Junction VT Vermont|Cedar Rapids IA Iowa|El Paso TX Texas|Green Bay WI Wisconsin"
)
TRAINING_PLACES = [
    (city, region.replace("-", " "))
    for city, *regions in (place.rsplit(" ", 2) for place in _CITIES.split("|"))
    for region in (regions[0], regions[0], regions[1])  # the short form is the usual one
]


def invented_companies(chance: random.Random, count: int = 4000) -> list[str]:
    def name() -> str:
        first, second = chance.sample(_FIRST.split(), 2)
        trade, ending = chance.choice(_TRADE.split()), chance.choice(_ENDING)
        letters = "".join(chance.choices("ABCDEFGHIJKLMNOPRSTVW", k=chance.choice((2, 3, 3, 4))))
        return chance.choice(
            (
                f"{first} {trade}", f"{first} {trade}", f"{first} {trade} {ending}",
                f"{first} {ending}", f"{first} & {second}", f"{first}, {second} & {trade}",
                f"{first} {second}", f"{first}", f"{letters}", f"{letters} {trade}",
                f"{letters}, {ending}", f"The {first} {ending}", f"{first}{second.lower()}",
                f"{first}'s {trade}", chance.choice(_PUBLIC).format(first),
            )
        )  # fmt: skip

    measured = {company.casefold() for company in COMPANIES}
    names = sorted({name() for _ in range(count)})
    return [name for name in names if name.casefold() not in measured]


def examples(item: tuple[str, str, list[str]]) -> tuple[list[dict], Counter]:
    """Every resume twice: as it was, and with the same jobs and degrees in another layout."""
    name, html, companies = item
    resume = read_page(name, html, companies, TRAINING_PLACES)
    parsed = parse_document(document(name, resume.text)[1], TESSDATA)
    chance = random.Random(f"{SEED} layout {name}")  # noqa: S311
    counts: Counter[str] = Counter(resumes=1)
    found = _marked(parsed.text, resume.key, counts)
    found += _marked(*restyle(resume.entries, chance), counts)
    return found, counts


def _marked(text: str, key: dict, counts: Counter[str]) -> list[dict]:
    sections = split_sections("\n".join(bounded_lines(text)))
    jobs = [[("title", title), ("company", company)] for title, company, *_ in key["jobs"]]
    pieces = job_pieces(sections.get("experience"))
    marked = mark_jobs(pieces, jobs)
    counts["jobs"] += len(jobs)
    counts["jobs used"] += sum(spans is not None for spans in marked)
    found = list(zip(pieces, marked, strict=True))

    schools = [[("degree", degree), ("school", school)] for degree, school in key["education"]]
    pieces = education_pieces(sections.get("education"))
    counts["education"] += len(schools)
    if (marked := mark_education(pieces, schools)) is not None:
        counts["education used"] += len(schools)
        found += zip(pieces, marked, strict=True)
    return [
        {
            "text": piece.text,
            "spans": [[span.start, span.end, span.field] for span in spans],
        }
        for piece, spans in found
        if spans is not None
    ]


def split(everything: dict[str, str]) -> tuple[list[str], list[str]]:
    """The resumes to learn from, and those for comparing models while they are being made."""
    closed = {name for group in FINAL for name in choose(everything, group)}
    practice = set(choose(everything, "practice"))
    rest = sorted(set(everything) - closed - practice)
    random.Random(SEED + 1).shuffle(rest)  # noqa: S311 (the same choice every time, not a secret)
    return sorted([*rest[CHECK_SIZE:], *practice]), sorted(rest[:CHECK_SIZE])


def main() -> None:
    everything = pages()
    learn, _ = split(everything)
    companies = invented_companies(random.Random(SEED))  # noqa: S311
    counts: Counter[str] = Counter()
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    with (
        ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 3)) as pool,
        (EXAMPLES / "learn.jsonl").open("w", encoding="utf-8", newline="\n") as file,
    ):
        items = [(name, everything[name], companies) for name in learn]
        for found, some in pool.map(examples, items, chunksize=8):
            counts += some
            file.writelines(json.dumps(example, ensure_ascii=False) + "\n" for example in found)
            if counts["resumes"] % 200 == 0:
                print(f"{counts['resumes']} of {len(items)} resumes", flush=True)
    print(dict(counts))


if __name__ == "__main__":
    main()
