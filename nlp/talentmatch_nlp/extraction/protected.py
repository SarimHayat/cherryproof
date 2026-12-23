"""Recognises lines that ask for personal characteristics instead of ability.

TalentMatch never uses age, gender, ethnicity, religion, nationality or photographs in matching.
These rules catch common wordings. They cannot catch every one, so recruiters still need to read
the requirements themselves.
"""

import re

_PERSON = r"(?:candidates?|applicants?|only|preferred|required)"
_PATTERNS = re.compile(
    r"\b\d{2}\s?(?:\+|-|–|to)?\s?(?:\d{2})?\s?(?:years?|yrs?)[ -](?:old|of age)\b"
    r"|\b(?:age|aged|age limit|age range)\b[^.\d]{0,20}\d{2}\b"
    r"|\b(?:under|over|below|above) the age\b"
    r"|\byoung (?:and \w{1,20} )?(?:candidates?|professionals?|people|person|graduates?)\b"
    rf"|\b(?:male|female|man|woman|men|women|ladies|gentlemen)\b[^.]{{0,30}}\b{_PERSON}\b"
    r"|\b(?:gender|sex) ?:|\b(?:unmarried|marital status)\b"
    rf"|\b(?:christian|muslim|hindu|jewish|catholic|sikh|buddhist)s?\b[^.]{{0,30}}\b{_PERSON}\b"
    r"|\b(?:citizens?|citizenship|nationality)\b(?! (?:science|services?|developers?))"
    r"|\bnative (?:\w{1,20} )?speakers?\b"
    r"|\b(?:attach|include|send|provide|with)\b[^.]{0,30}\b(?:photo|photograph|headshot)s?\b"
    rf"|\b(?:photo|photograph|headshot)s?\b[^.]{{0,20}}\b{_PERSON}\b",
    re.IGNORECASE,
)
# "We welcome applicants regardless of gender" protects people. It is not a requirement.
_FAIRNESS = re.compile(
    r"\b(?:regardless|irrespective|without regard|equal opportunit\w+|discriminat\w+|diversity"
    r"|inclusi\w+|all backgrounds|encourage\w*|protected)\b",
    re.IGNORECASE,
)


def mentions_protected_characteristic(text: str) -> bool:
    return bool(_PATTERNS.search(text)) and not _FAIRNESS.search(text)
