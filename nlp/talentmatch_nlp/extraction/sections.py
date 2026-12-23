"""Splits a resume into its sections by recognising the headings."""

import re
from dataclasses import dataclass, field

HEADINGS = {
    "contact": ("contact", "contact details", "contact information", "personal details",
                "personal information"),
    "summary": ("summary", "professional summary", "career summary", "executive summary",
                "profile", "professional profile", "about", "about me", "objective",
                "career objective", "personal statement", "professional overview",
                "career overview", "executive profile", "career profile", "career focus",
                "profile summary", "summary of qualifications", "qualifications summary",
                "professional highlights", "career highlights"),
    "experience": ("experience", "work experience", "professional experience",
                   "relevant experience", "employment", "employment history", "work history",
                   "career history", "internships", "internship experience", "work", "career",
                   "positions", "positions held", "professional background",
                   "professional history", "roles", "jobs", "military experience",
                   "military service", "teaching experience", "clinical experience",
                   "relevant professional experience", "relevant work experience",
                   "related experience", "professional work experience", "additional experience",
                   "other experience", "industry experience", "job history",
                   "experience and employment"),
    "education": ("education", "education and training", "academic background",
                  "academic qualifications", "educational background", "qualifications",
                  "education and coursework", "education and certifications",
                  "education and qualifications", "education and professional training",
                  "educational qualifications", "academic history", "academics",
                  "education history", "academic credentials"),
    "skills": ("skills", "technical skills", "key skills", "core skills", "professional skills",
               "core competencies", "competencies", "skills and tools", "technologies",
               "technical proficiencies", "areas of expertise", "expertise", "soft skills",
               "tools", "tools and technologies", "skills summary", "core qualifications",
               "key qualifications", "skill highlights", "skills and abilities", "core strengths",
               "strengths", "key strengths", "summary of skills", "computer skills",
               "additional skills", "skill areas", "technical expertise", "software skills",
               "technical skills and qualifications", "relevant skills", "skill set",
               "professional strengths", "areas of strength"),
    "projects": ("projects", "personal projects", "academic projects", "key projects",
                 "selected projects"),
    "certifications": ("certifications", "certificates", "licenses", "courses", "training",
                       "licenses and certifications", "professional development", "registration",
                       "registrations", "professional registration", "accreditations",
                       "certification", "licenses and certificates", "licensure",
                       "certifications and credentials", "certifications and licenses",
                       "certifications and training", "credentials"),
    "references": ("references", "referees"),
    "other": ("awards", "honors", "honours", "achievements", "publications", "languages",
              "interests", "hobbies", "hobbies and interests", "volunteering",
              "volunteer experience", "activities", "extracurricular activities", "memberships",
              "additional information", "awards and honors", "honors and awards",
              "awards and recognition", "affiliations", "professional affiliations",
              "professional memberships", "organizations", "community service",
              "community involvement", "volunteer work", "volunteer", "volunteer activities",
              "activities and honors", "presentations", "personal interests", "language skills",
              "portfolio", "additional activities", "extra-curricular activities",
              "publications and presentations"),
}  # fmt: skip
_BY_HEADING = {heading: name for name, headings in HEADINGS.items() for heading in headings}
# These also appear inside a job, above its achievements. There they do not start a section.
_OUTSIDE_JOBS = {
    "highlights": "skills",
    "accomplishments": "other",
    "core accomplishments": "other",
    "key accomplishments": "other",
    "career accomplishments": "other",
}
# "Skills: Python, SQL" puts the heading and its content on one line.
_INLINE = {"summary", "skills", "education"}


@dataclass
class Sections:
    """Lines per section. `preamble` is everything above the first heading."""

    lines: dict[str, list[str]] = field(default_factory=lambda: {"preamble": []})

    def get(self, *names: str) -> list[str]:
        return [line for name in names for line in self.lines.get(name, [])]


def _plain_heading(line: str) -> str:
    text = line.lower().strip(" :-–—_•\t|")
    if re.fullmatch(r"(?:\w ){3,}\w", text):  # "S K I L L S"
        text = text.replace(" ", "")
    return re.sub(r"\s*&\s*|\s*/\s*", " and ", text)


def heading_of(line: str) -> str | None:
    return _BY_HEADING.get(_plain_heading(line))


def split_sections(text: str) -> Sections:
    sections = Sections()
    current = "preamble"
    lines = text.split("\n")
    # In some countries "Qualifications" means degrees, in others it means skills.
    has_education = any(
        heading_of(line) == "education" and _plain_heading(line) != "qualifications"
        for line in lines
    )
    for line in lines:
        name = heading_of(line)
        if name and has_education and _plain_heading(line) == "qualifications":
            name = "skills"
        if not name and current != "experience":
            name = _OUTSIDE_JOBS.get(_plain_heading(line))
        if name:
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
