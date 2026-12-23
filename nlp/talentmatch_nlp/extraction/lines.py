"""Small helpers for reading text one line at a time."""

import re
from textwrap import TextWrapper

MAX_LINES = 5_000
MAX_LINE = 1_000

TITLE_WORD = re.compile(
    r"\b(?:engineer|developer|programmer|analyst|scientist|manager|director|lead|head|architect"
    r"|consultant|designer|administrator|coordinator|specialist|officer|assistant|associate"
    r"|intern|trainee|apprentice|nurse|doctor|physician|surgeon|therapist|pharmacist|teacher"
    r"|lecturer|professor|tutor|researcher|technician|accountant|auditor|bookkeeper|clerk"
    r"|cashier|representative|executive|supervisor|president|vp|ceo|cto|cfo|coo|founder"
    r"|owner|recruiter|editor|writer|journalist|translator|strategist|planner|buyer|driver"
    r"|chef|barista|waiter|waitress|receptionist|secretary|attorney|lawyer|solicitor|paralegal"
    r"|advisor|adviser|agent|operator|mechanic|electrician|plumber|tester|fellow|partner"
    r"|instructor|trainer|librarian|volunteer|carer|caregiver|freelancer|worker|midwife|paramedic"
    r"|dentist|cleaner|welder|inspector|surveyor|investigator|statistician|economist|chemist"
    r"|biologist|physicist|psychologist|counsell?or|broker|photographer|illustrator|animator"
    r"|copywriter|marketer)s?\b",
    re.IGNORECASE,
)
_PLACE_WORD = r"[^\W\d_][\w.'’-]*"
PLACE = re.compile(rf"(?:{_PLACE_WORD} ?){{1,3}}, ?(?:{_PLACE_WORD} ?){{1,3}}(?:, ?[A-Z][\w ]+)?")
_REGION = (
    r"(?:[A-Z]{2}|Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida"
    r"|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland"
    r"|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada"
    r"|New (?:Hampshire|Jersey|Mexico|York)|(?:North|South) (?:Carolina|Dakota)|Ohio|Oklahoma"
    r"|Oregon|Pennsylvania|Rhode Island|Tennessee|Texas|Utah|Vermont|(?:West )?Virginia"
    r"|Washington|Wisconsin|Wyoming|Ontario|Quebec|British Columbia|Alberta)"
)
_COUNTRY = (
    r"(?:United States(?: of America)?|U\.?S\.?A\.?|US|United Kingdom|UK|England|Scotland|Wales"
    r"|Ireland|Canada|Australia|New Zealand|India|Pakistan|Bangladesh|Sri Lanka|Nepal|China|Japan"
    r"|South Korea|Singapore|Malaysia|Indonesia|Philippines|Thailand|Vietnam|Germany|France|Spain"
    r"|Portugal|Italy|Netherlands|Belgium|Switzerland|Austria|Poland|Sweden|Norway|Denmark"
    r"|Finland|Greece|Turkey|Egypt|Nigeria|Kenya|Ghana|South Africa|Saudi Arabia|Qatar|Kuwait"
    r"|United Arab Emirates|UAE|Israel|Jordan|Lebanon|Brazil|Argentina|Mexico|Colombia|Chile|Peru"
    r"|Russia|Ukraine|Iran|Iraq|Syria|Morocco|Ethiopia|Uganda|Tanzania|Zimbabwe|Jamaica|Haiti"
    r"|Cuba|Puerto Rico|Dominican Republic|Venezuela|Ecuador|Taiwan|Hong Kong|Romania|Hungary"
    r"|Czech Republic|Bulgaria|Serbia|Croatia)"
)
_PLACE_END = re.compile(
    rf"(?:, ?{_REGION}(?: \d{{5}}(?:-\d{{4}})?)?(?:, ?{_COUNTRY})?|, ?{_COUNTRY})$"
)
# The first or last words of cities whose names have more than one word.
_CITY_START = re.compile(
    r"(?:San|Santa|Los|Las|New|Fort|Ft\.?|St\.?|Saint|El|La|Port|Mount|North|South|East|West"
    r"|Palm|Long|Baton|Little|Des|Grand|Ann|Cape|Green|Cedar|Round|Overland|Chapel|Hong|Kuala|Tel)"
)
_LONG_CITY = re.compile(r"(?:San|Santa|Los|Las|St\.?|Fort|El|La|Mount)")
_CITY_END = re.compile(
    r"(?:City|Beach|Springs?|Falls|Heights|Park|Hills?|Rapids|Lakes?|Island|Valley|Grove|Creek"
    r"|Haven|Bay|Harbor|Point|Station|Village|Oaks)"
)
_SEPARATOR = re.compile(r"\t|\s*[|•·]\s*|\s+[–—-]\s+|\s+(?:at|@)\s+")


def bounded_lines(text: str) -> list[str]:
    """Split into lines of limited number and length.

    Real documents are far below these limits. They stop a crafted one from taking hours.
    """
    # Long lines are broken at a space where possible, so words stay whole.
    wrapper = TextWrapper(width=MAX_LINE, expand_tabs=False, replace_whitespace=False)
    pieces = (
        piece
        for line in text.split("\n")
        for piece in (wrapper.wrap(line) if len(line) > MAX_LINE else [line])
    )
    return list(pieces)[:MAX_LINES]


def is_bullet(line: str) -> bool:
    return line.startswith("•")


def split_parts(line: str) -> list[str]:
    parts = [part.strip(" ,;:()-–—") for part in _SEPARATOR.split(line)]
    return [part for part in parts if part]


def split_place(text: str) -> tuple[str, bool]:
    """Take a city and region off the end: "Acme Tools San Diego, CA" becomes "Acme Tools"."""
    match = _PLACE_END.search(text)
    if not match:
        return text, False
    before = text[: match.start()].rstrip()
    name, comma, city = before.rpartition(",")
    words = city.split()
    if not comma or len(words) > 3 or not all(word[0].isupper() for word in words):
        words = before.split()
        size = 1
        if len(words) > 1 and _CITY_END.fullmatch(words[-1]):
            size = 3 if words[-3:-1] == ["Salt", "Lake"] else 2
        elif len(words) > 1 and _CITY_START.fullmatch(words[-2]):
            size = 2
        if not words or not words[-1][0].isupper():
            return text, False
        rest = words[:-size]
        # "San Luis Obispo": what is left still looks like the start of a city.
        if len(rest) <= 2 and rest and _LONG_CITY.fullmatch(rest[0]):
            rest = []
        name = " ".join(rest)
    return name.strip(" ,;:-–—"), True


def looks_like_place(text: str) -> bool:
    """True for "Austin, TX" or "Remote", but not for "Acme, Inc"."""
    if text.lower() in {"remote", "hybrid", "on-site", "onsite"}:
        return True
    if re.search(r"(?i)\b(?:inc|ltd|llc|plc|corp|gmbh|co)\b", text) or TITLE_WORD.search(text):
        return False
    return bool(re.fullmatch(r"[A-Z][\w.'’ -]+, [A-Z]{2}(?: \d{5})?", text))
