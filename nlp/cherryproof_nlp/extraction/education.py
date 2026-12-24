"""Finds degrees and where they were studied."""

import re
from itertools import groupby, pairwise

from cherryproof_nlp.extraction.dates import RANGE, SINGLE, DateRange, parse_point, parse_range
from cherryproof_nlp.extraction.lines import is_bullet, looks_like_place, split_parts, split_place
from cherryproof_nlp.extraction.records import Confidence, Education
from cherryproof_nlp.extraction.tagging import SURE, Piece, Span, Tagger, value

_SUBJECT = (
    r"(?:Science|Arts?|(?:[A-Z][a-z]+ )?Engineering|Technology|Business(?: Administration"
    r"| Management)?|Laws?|Education|Commerce|Nursing|Medicine|Philosophy|Fine Arts"
    r"|Computer (?:Applications|Science)|Accountancy|Accounting|Economics|Finance|Management"
    r"|Communications?|Journalism|Social Work|Social Sciences?|Applied (?:Science|Arts)"
    r"|Health (?:Science|Administration)|Information Technology|Information Systems|Architecture"
    r"|Design|Music|Pharmacy|Public (?:Health|Administration|Policy|Relations)|Theology|Divinity"
    r"|Professional Studies|Liberal (?:Arts|Studies)|General Studies|Human Resources"
    r"|Physical Therapy|Dental Surgery|Veterinary Medicine|Psychology|Criminal Justice"
    r"|International (?:Affairs|Relations)|Library Science|Occupational (?:Science|Studies"
    r"|Therapy)|Surgery|Real Estate|Statistics)"
)
_OF = rf"(?: of (?:Applied )?{_SUBJECT}s?(?: Degree)?)"
_ABBREVIATION = (
    r"(?:Ph\.?\s?D|Ed\.?D|D\.?B\.?A|D\.?N\.?P|Pharm\.?\s?D|Psy\.?D|D\.?D\.?S|D\.?V\.?M|J\.?D"
    r"|BSEE|BSME|BSCS|B\.?S\.?B\.?A|B\.\s?B\.\s?A|BBA|(?:Executive )?M\.?B\.?A|MPhil|M\.?P\.?H"
    r"|M\.?P\.?A|M\.?S\.?W|M\.?S\.?N|B\.?S\.?N|B\.?S\.?W|M\.?F\.?A|B\.?F\.?A|M\.?\s?Ed|B\.?\s?Ed"
    r"|M\.?\s?Eng|B\.?\s?Eng|M\.?\s?Tech|B\.?\s?Tech|M\.?\s?Sc|B\.?\s?Sc|B\.?\s?Com|M\.?\s?Com"
    r"|LL\.?[BM]|A\.?A\.?S|M\.?S|B\.?S|M\.?A|B\.?A|BCA|MCA|A\.S|A\.A|GED|G\.E\.D)"
)
# Abbreviations must be capitalised and must not be a US state, as in "Boston, MA".
DEGREE = re.compile(
    rf"(?i:\bDoctor(?:ate)?{_OF}?|\bMaster(?:['’]?s)?(?: Degree)?{_OF}?"
    rf"|\bBachelor(?:['’]?s)?(?: Degree)?{_OF}?|\bAssociate(?:['’]?s)?(?:{_OF}| Degree)"
    r"|\bHigher National (?:Diploma|Certificate)|\bLevel \d (?:Diploma|Certificate)"
    r"|\bFoundation Degree|\bBaccalaureate|\b(?:High School|H\.?S\.?|RN|Nursing) Diploma"
    r"|\b(?:Post)?graduate (?:Diploma|Certificate)|\bDiploma)(?![a-z])"
    rf"|(?<!, )\b{_ABBREVIATION}\b\.?(?: [Dd]egree\b)?(?: \(?Hons\.?\)?)?"
    # These are also ordinary words or states, so they only count at the start of a line.
    r"|^(?:A\.?S|A\.?A|B\.?E|M\.?E|M\.?D|Associates?|(?:[A-Z]\w+ ){0,3}Certificat(?:e|ion))\b\.?"
    r"(?: [Dd]egree\b)?(?! of (?:the|completion))",
    re.MULTILINE,
)
_INSTITUTION = re.compile(
    r"(?i)\b(?:university|universit\w+|universidad|college|institute?|instituto"
    r"|istituto|school|academy|polytechnic|polit[eé]cnic\w|hochschule|[eé]cole)\b"
)
_DEPARTMENT = re.compile(r"(?i)^(?:school|college|faculty|department) of\b")
_CAMPUS = re.compile(
    r"\b(?:The )?University of [A-Z][a-z]+(?: [A-Z][a-z]+)?(?: [-–—] | at )"
    r"[A-Z][a-z]+(?: [A-Z][a-z]+)?(?=\s*(?:$|\t|\||[(\d]| [-–—] ))"
)
# Words that stay small inside a name, as in "University of the Arts".
_SMALL = frozenset(
    [
        "a",
        "an",
        "and",
        "at",
        "da",
        "das",
        "de",
        "del",
        "della",
        "des",
        "di",
        "do",
        "dos",
        "du",
        "e",
        "et",
        "for",
        "in",
        "la",
        "le",
        "of",
        "the",
        "to",
        "und",
        "y",
    ]
)
_FIELD = re.compile(r"^\W*(?:in|of)?\s*(?P<field>[^\W\d_][^\n,|(;\t\d]*)")
_NOT_A_FIELD = re.compile(r"(?i)\b(?:gpa|grade|class|honou?rs|from|at|with|expected|graduated)\b")


# A tagger reads this many characters at once, so long sections are divided at an empty line.
_PIECE = 700


def find_education(lines: list[str], tagger: Tagger | None = None) -> list[Education]:
    if tagger:
        pieces = education_pieces(lines)
        tagged = tagger.tag([piece.text for piece in pieces])
        entries = [
            entry
            for piece, spans in zip(pieces, tagged, strict=True)
            for entry in _tagged_entries(piece.text, spans)
        ]
        if entries:
            return entries
    return _find_with_rules(lines)


def education_pieces(lines: list[str]) -> list[Piece]:
    texts: list[str] = []
    for block in _blocks(lines):
        text = "\n".join(line[:300] for line in block)
        if texts and len(texts[-1]) + len(text) <= _PIECE:
            texts[-1] += f"\n\n{text}"
        else:
            texts.append(text)
    return [Piece(text, 0, len(text)) for text in texts]


def _tagged_entries(text: str, spans: list[Span]) -> list[Education]:
    groups: list[dict[str, Span]] = []
    spans = [span for span in spans if span.field in ("degree", "school")]
    for before, span in pairwise([None, *spans]):
        # A second degree, a second school or an empty line starts a new entry.
        apart = before is None or "\n\n" in text[before.end : span.start]
        if apart or span.field in groups[-1]:
            groups.append({})
        groups[-1][span.field] = span
    groups = _joined(groups)
    starts = [
        text.rfind("\n", 0, min(span.start for span in group.values())) + 1 for group in groups
    ]
    entries = []
    for position, group in enumerate(groups):
        following = starts[position + 1] if position + 1 < len(groups) else len(text)
        rest_of_line = text.find("\n", max(span.end for span in group.values()))
        end = max(following, rest_of_line if rest_of_line >= 0 else len(text))
        degree, school = group.get("degree"), group.get("school")
        around = text[starts[position] : end].strip()
        entries.append(
            Education(
                institution=(value(text, school)[:255] or None) if school else None,
                degree=(value(text, degree) or None) if degree else None,
                field_of_study=_field(text[degree.end : end]) if degree else None,
                dates=_dates(around),
                evidence=around.replace("\t", "  ")[:500],
                confidence=_confidence(group),
            )
        )
    return entries


def _confidence(group: dict[str, Span]) -> Confidence:
    if any(span.certainty < SURE for span in group.values()):
        return "low"
    return "high" if len(group) == 2 else "medium"


def _joined(groups: list[dict[str, Span]]) -> list[dict[str, Span]]:
    """A degree alone and a school alone, one after the other, belong together."""
    result: list[dict[str, Span]] = []
    for group in groups:
        if result and len(result[-1]) == len(group) == 1 and result[-1].keys() != group.keys():
            result[-1] = result[-1] | group
        else:
            result.append(group)
    return result


def _find_with_rules(lines: list[str]) -> list[Education]:
    entries: list[list[str]] = []
    for block in _blocks(lines):
        found = _split(block)
        if entries and len(found) == 1 and _complete_each_other(entries[-1], found[0]):
            entries[-1] += found[0]
        else:
            entries += found
    return [entry for lines in entries if (entry := _entry(lines))]


def _blocks(lines: list[str]) -> list[list[str]]:
    """Groups of lines with an empty line between them."""
    return [list(group) for filled, group in groupby(lines, key=bool) if filled]


def _split(block: list[str]) -> list[list[str]]:
    """Several entries may follow each other without an empty line."""
    entries: list[list[str]] = [[]]
    degree = institution = None
    for line in block:
        here = _degree(line)
        place = _institution([line])
        if degree and institution:
            if _says_the_same(line, degree, institution):
                here = place = None
            elif here and not place and here.start() > 0:
                here = None  # "GPA 3.5, minor towards a BA": a remark about this degree
        if (here and degree) or (place and not here and institution):
            entries.append([])
            degree = institution = None
        entries[-1].append(line)
        degree = degree or (here and here[0])
        institution = institution or place
    return entries


def _complete_each_other(first: list[str], second: list[str]) -> bool:
    """True when one names only the degree and the other only the school."""
    has = [(any(map(_degree, lines)), bool(_institution(lines))) for lines in (first, second)]
    return sorted(has) == [(False, True), (True, False)]


def _degree(text: str) -> re.Match[str] | None:
    return DEGREE.search(text) if not is_bullet(text) else None


def _says_the_same(line: str, degree: str, institution: str) -> bool:
    """Some people repeat the whole entry on one more line."""
    return degree.casefold() in line.casefold() and institution.casefold() in line.casefold()


def _entry(lines: list[str]) -> Education | None:
    text = "\n".join(lines)
    degree_match, below = None, ""
    for index, line in enumerate(lines):
        if degree_match := _degree(line):
            below = "\n".join([line[degree_match.end() :], *lines[index + 1 :]])
            break
    institution = _institution(lines) or (_named_beside_a_place(lines) if degree_match else None)
    if not degree_match and not institution:
        return None
    confidence: Confidence = "high" if degree_match and institution else "medium"
    return Education(
        institution=institution and institution[:255],
        degree=degree_match and degree_match[0].strip(),
        field_of_study=_field(below) if degree_match else None,
        dates=_dates(text),
        evidence=text.replace("\t", "  ")[:500],
        confidence=confidence,
    )


def _parts(line: str) -> list[str]:
    """The parts of a line, without dates and places."""
    parts = split_parts(SINGLE.sub("\t", RANGE.sub("\t", line)))
    return [part for part in (split_place(part)[0] for part in parts) if part]


def _is_name(text: str) -> bool:
    """True for "University of the Arts", but not for "helped at the school book fair"."""
    words = re.findall(r"[^\W\d_][\w'’.-]*", text)
    return len(words) <= 12 and all(word[0].isupper() or word in _SMALL for word in words)


def _institution(lines: list[str]) -> str | None:
    for line in lines:
        if is_bullet(line):
            continue
        for part in _parts(line):
            if match := _CAMPUS.search(line):  # "University of Nebraska - Lincoln"
                return match[0]
            pieces = [piece.strip() for piece in part.split("(")[0].split(",")]
            for index, piece in enumerate(pieces):
                if not _INSTITUTION.search(piece) or _DEPARTMENT.match(piece):
                    continue
                if not DEGREE.search(piece):
                    if not _is_name(piece):
                        continue
                    following = pieces[index + 1] if index + 1 < len(pieces) else ""
                    # "University of California, Berkeley" needs both halves.
                    if (
                        re.search(r"(?i)university of [\w ]+$", piece)
                        and re.fullmatch(r"[A-Z][a-z]+(?: [A-Z][a-z]+)*", following)
                        and not DEGREE.search(following)
                    ):
                        return f"{piece}, {following}"
                    return piece
                # "High School Diploma" alone does not name a school.
                rest = DEGREE.sub("", re.split(r"(?i)\b(?:from|at)\b", piece)[-1])
                rest = rest.strip(" :-–—")
                return rest if _INSTITUTION.search(rest) and _is_name(rest) else None
    return None


def _named_beside_a_place(lines: list[str]) -> str | None:
    """ "Penn Foster - Austin, TX" below a degree is a school, although no word says so."""
    for line in lines:
        text = SINGLE.sub("", RANGE.sub("", line)).strip(" ,|\t")
        if is_bullet(line) or DEGREE.search(line):
            continue
        parts = split_parts(text)
        placed = parts and (split_place(parts[-1])[1] or looks_like_place(parts[-1]))
        name = split_place(parts[0])[0] if placed else ""
        if name and _is_name(name):
            return name
    return None


def _field(rest: str) -> str | None:
    # A line that breaks after "in" continues on the next line.
    rest = re.sub(r"^(\W*(?:in|of))\s*\n", r"\1 ", rest).split("\n")[0]
    rest = re.split(r"\s[-–—]\s", rest.lstrip(" -–—"))[0]
    match = _FIELD.match(rest)
    if not match:
        return None
    value = _NOT_A_FIELD.split(match["field"])[0].strip(" -–—.:")
    if len(value) < 2 or _INSTITUTION.search(value):
        return None
    return value[:255]


def _dates(text: str) -> DateRange | None:
    if match := RANGE.search(text):
        return parse_range(match)
    if match := SINGLE.search(text):  # one date on its own is when the course finished
        end, precision = parse_point(match[0])
        return DateRange(None, end, False, precision)
    return None
