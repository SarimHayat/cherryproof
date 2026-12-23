"""Clean-up applied to every document before anything is read from it."""

import re
import unicodedata

MAX_CHARACTERS = 200_000

_BULLETS = re.compile(r"^[ \t]*(?:[•●▪■◦‣⁃∙·➢►✓*\uf0b7\uf0a7]|[-–—](?=\s))[ \t]*", re.MULTILINE)
# Zero-width marks and soft hyphens are invisible but would split words like "Py|thon".
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u2028-\u202e\u2060\ufeff]")


def normalize_text(text: str) -> str:
    """Tidy text without changing what it says.

    A tab marks a wide gap on one line, such as between a job title and its dates. A blank line
    marks a larger vertical gap. Later steps rely on both.
    """
    text = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = _INVISIBLE.sub("", text)
    text = _BULLETS.sub("• ", text)
    text = "".join(c for c in text if c in "\n\t" or unicodedata.category(c)[0] != "C")
    text = re.sub(r"[^\S\n\t]+", " ", text)
    text = re.sub(r" ?\t[ \t]*", "\t", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_CHARACTERS]
