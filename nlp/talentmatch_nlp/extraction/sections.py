"""Splits a resume into its sections by recognising the headings."""

import re
from dataclasses import dataclass, field

HEADINGS = {
    "contact": ("contact", "contact details", "contact information", "personal details",
                "personal information"),
    "summary": ("summary", "professional summary", "career summary", "executive summary",
                "profile", "professional profile", "about", "about me", "objective",
                "career objective", "personal statement"),
    "experience": ("experience", "work experience", "professional experience",
                   "relevant experience", "employment", "employment history", "work history",
                   "career history", "internships", "internship experience", "work", "career",
                   "positions", "positions held", "professional background",
                   "professional history", "roles", "jobs"),
    "education": ("education", "education and training", "academic background",
                  "academic qualifications", "educational background", "qualifications"),
    "skills": ("skills", "technical skills", "key skills", "core skills", "professional skills",
               "core competencies", "competencies", "skills and tools", "technologies",
               "technical proficiencies", "areas of expertise", "expertise", "soft skills",
               "tools", "tools and technologies", "skills summary"),
    "projects": ("projects", "personal projects", "academic projects", "key projects",
                 "selected projects"),
    "certifications": ("certifications", "certificates", "licenses", "courses", "training",
                       "licenses and certifications", "professional development", "registration",
                       "registrations", "professional registration", "accreditations"),
    "references": ("references", "referees"),
    "other": ("awards", "honors", "honours", "achievements", "publications", "languages",
              "interests", "hobbies", "hobbies and interests", "volunteering",
              "volunteer experience", "activities", "extracurricular activities",
              "memberships", "additional information"),
}  # fmt: skip
_BY_HEADING = {heading: name for name, headings in HEADINGS.items() for heading in headings}
# "Skills: Python, SQL" puts the heading and its content on one line.
_INLINE = {"summary", "skills", "education"}


@dataclass
class Sections:
    """Lines per section. `preamble` is everything above the first heading."""

    lines: dict[str, list[str]] = field(default_factory=lambda: {"preamble": []})

    def get(self, *names: str) -> list[str]:
        return [line for name in names for line in self.lines.get(name, [])]


def heading_of(line: str) -> str | None:
    text = line.lower().strip(" :-–—_•\t|")
    if re.fullmatch(r"(?:\w ){3,}\w", text):  # "S K I L L S"
        text = text.replace(" ", "")
    text = re.sub(r"\s*&\s*|\s*/\s*", " and ", text)
    return _BY_HEADING.get(text)


def split_sections(text: str) -> Sections:
    sections = Sections()
    current = "preamble"
    for line in text.split("\n"):
        if name := heading_of(line):
            # Inside a skills section, "Languages" usually introduces programming languages.
            if not (current == "skills" and line.lower().strip(" :•") == "languages"):
                current = name
                if sections.lines.setdefault(name, []):
                    sections.lines[name].append("")
            continue
        before, colon, after = line.partition(":")
        name = heading_of(before) if colon and after.strip() else None
        if name in _INLINE and not line.startswith("•"):
            current = name
            line = after.strip()
        sections.lines.setdefault(current, []).append(line)
    return sections
