"""How close in meaning is the resume to what the job asks for, even in different words?"""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from cherryproof_nlp.matching.model import Vector


@dataclass(frozen=True)
class ClosestText:
    requirement: str
    resume: str | None
    similarity: float


@dataclass(frozen=True)
class SemanticDetail:
    pairs: tuple[ClosestText, ...]


def compare_meaning(
    wanted: list[str], offered: list[str], vectors: Mapping[str, Vector]
) -> tuple[float | None, SemanticDetail]:
    """For each requirement take the closest resume text, then average those similarities."""
    if not wanted:
        return None, SemanticDetail(())
    if not offered:
        return 0.0, SemanticDetail(tuple(ClosestText(text, None, 0.0) for text in wanted))
    similarities = (
        np.stack([vectors[t] for t in wanted]) @ np.stack([vectors[t] for t in offered]).T
    )
    best = similarities.argmax(axis=1)
    pairs = tuple(
        # A cosine can be slightly negative. That means "unrelated", the same as zero.
        ClosestText(text, offered[index], float(np.clip(similarities[row, index], 0, 1)))
        for row, (text, index) in enumerate(zip(wanted, best, strict=True))
    )
    return sum(pair.similarity for pair in pairs) / len(pairs), SemanticDetail(pairs)
