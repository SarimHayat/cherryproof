"""The classic baseline: which words do both texts share, and how rare are those words?

A rare word such as "Kubernetes" says more than a common one such as "work". How common each word
is comes from a fixed list built from O*NET occupation descriptions (see data/README.md). If it came
from the uploaded resumes instead, adding one resume would change everyone's score.
"""

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).parents[1] / "data" / "term_counts.json"
_WORD = re.compile(r"[^\W\d_]\w*(?:\.\w+)*[+#]*")
SHOWN_TERMS = 10


@dataclass(frozen=True)
class SharedTerm:
    term: str
    share: float  # how much of the similarity comes from this term


@dataclass(frozen=True)
class TfidfDetail:
    terms: tuple[SharedTerm, ...]


def words(text: str) -> list[str]:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    return [word for word in _WORD.findall(text.lower()) if word not in ENGLISH_STOP_WORDS]


@lru_cache
def _term_counts() -> tuple[int, dict[str, int]]:
    data = json.loads(_FILE.read_text("utf-8"))
    return data["documents"], data["counts"]


def rarity(term: str) -> float:
    """Inverse document frequency. A word that is not in the list is treated as the rarest."""
    documents, counts = _term_counts()
    return math.log((1 + documents) / (1 + counts.get(term, 0))) + 1


def _vector(text: str) -> dict[str, float]:
    weights = {term: count * rarity(term) for term, count in Counter(words(text)).items()}
    length = math.sqrt(sum(weight**2 for weight in weights.values()))
    return {term: weight / length for term, weight in weights.items()}


def compare_words(wanted: list[str], offered: list[str]) -> tuple[float | None, TfidfDetail]:
    job, resume = _vector("\n".join(wanted)), _vector("\n".join(offered))
    if not job:
        return None, TfidfDetail(())
    parts = {term: job[term] * resume[term] for term in job.keys() & resume.keys()}
    total = sum(parts.values())
    top = sorted(parts.items(), key=lambda part: (-part[1], part[0]))[:SHOWN_TERMS]
    shared = tuple(SharedTerm(term, value / total) for term, value in top)
    return min(1.0, total), TfidfDetail(shared)
