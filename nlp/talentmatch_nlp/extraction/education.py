"""Finds degrees and where they were studied."""

import re

from talentmatch_nlp.extraction.dates import RANGE, SINGLE, DateRange, parse_point, parse_range
from talentmatch_nlp.extraction.lines import split_parts
from talentmatch_nlp.extraction.records import Confidence, Education

_OF = (
    r"(?: of (?:Science|Arts|Engineering|Technology|Business Administration|Laws?|Education"
    r"|Commerce|Nursing|Medicine|Philosophy|Fine Arts|Computer Applications|Accountancy|Accounting"
    r"|Economics|Finance|Management|Communications?|Journalism|Social Work|Social Sciences?"
    r"|Applied Science|Health Science|Information Technology|Architecture|Design|Music|Pharmacy"
    r"|Public Health|Public Administration|Theology))"
)
# Abbreviations must be capitalised and must not be a US state, as in "Boston, MA".
DEGREE = re.compile(
    rf"(?i:\bDoctor(?:ate)?{_OF}?|\bMaster(?:['’]?s)?(?: Degree)?{_OF}?"
    rf"|\bBachelor(?:['’]?s)?(?: Degree)?{_OF}?|\bAssociate(?:['’]?s)?(?: Degree|{_OF})"
    r"|\bHigher National (?:Diploma|Certificate)|\bLevel \d (?:Diploma|Certificate)"
    r"|\bFoundation Degree"
    r"|\bHigh School Diploma|\bPostgraduate Diploma|\bDiploma)(?![a-z])"
    r"|(?<!, )\b(?:Ph\.?\s?D|B\.\s?B\.\s?A|MBA|M\.?B\.?A|MPhil"
    r"|M\.?\s?Eng|B\.?\s?Eng|M\.?\s?Tech|B\.?\s?Tech"
    r"|M\.?\s?Sc|B\.?\s?Sc|B\.?\s?Com|M\.?\s?Com|LL\.?[BM]|M\.?S|B\.?S|M\.?A|B\.?A|BBA|BCA|MCA"
    r"|GED)\b\.?(?: \(?Hons\.?\)?)?"
)
_INSTITUTION = re.compile(
    r"(?i)\b(?:university|universit\w+|universidad|college|institute?|instituto"
    r"|istituto|school|academy|polytechnic|polit[eé]cnic\w|hochschule|[eé]cole)\b"
)
_DEPARTMENT = re.compile(r"(?i)^(?:school|college|faculty|department) of\b")
_FIELD = re.compile(r"^\W*(?:in|of)?\s*(?P<field>[^\W\d_][^\n,|(;\t\d]*)")
_NOT_A_FIELD = re.compile(r"(?i)\b(?:gpa|grade|class|honou?rs|from|at|with|expected|graduated)\b")


def find_education(lines: list[str]) -> list[Education]:
    entries: list[list[str]] = []
    has_degree = has_institution = False
    for line in lines:
        if not line:
            continue
        degree = bool(DEGREE.search(line))
        institution = bool(_INSTITUTION.search(line)) and not _DEPARTMENT.match(line)
        if (
            not entries
            or (degree and has_degree)
            or (institution and not degree and has_institution)
        ):
            entries.append([])
            has_degree = has_institution = False
        entries[-1].append(line)
        has_degree |= degree
        has_institution |= institution
    return [entry for lines in entries if (entry := _entry(lines))]


def _entry(lines: list[str]) -> Education | None:
    text = "\n".join(lines)
    degree_match = DEGREE.search(text)
    institution = _institution(lines)
    if not degree_match and not institution:
        return None
    confidence: Confidence = "high" if degree_match and institution else "medium"
    return Education(
        institution=institution and institution[:255],
        degree=degree_match and degree_match[0].strip(),
        field_of_study=_field(text, degree_match) if degree_match else None,
        dates=_dates(text),
        evidence=text.replace("\t", "  ")[:500],
        confidence=confidence,
    )


def _institution(lines: list[str]) -> str | None:
    for line in lines:
        for part in split_parts(SINGLE.sub("\t", RANGE.sub("\t", line))):
            pieces = [piece.strip() for piece in part.split("(")[0].split(",")]
            for index, piece in enumerate(pieces):
                if not _INSTITUTION.search(piece) or _DEPARTMENT.match(piece):
                    continue
                if piece == DEGREE.sub("", piece) or not DEGREE.search(piece):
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
                return rest.strip(" -–—") if _INSTITUTION.search(rest) else None
    return None


def _field(text: str, degree: re.Match[str]) -> str | None:
    rest = text[degree.end() :]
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
