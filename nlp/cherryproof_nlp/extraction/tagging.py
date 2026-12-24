"""What a trained model and the rules share: pieces of text, and the details marked in them.

The rules find where a job or an education section is. A tagger then marks which words in that
piece are the title, the employer, the degree or the school. It can only point at words that are
there, so it cannot invent a detail.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

FIELDS = ("title", "company", "degree", "school")
# "B-" is the first word of a detail and "I-" a later one, so two details can follow each other.
LABELS = ("O", *(f"{part}-{field}" for field in FIELDS for part in "BI"))
_FIRST = np.array([label.startswith("B-") for label in LABELS])
_INSIDE = np.array([label.startswith("I-") for label in LABELS])
# What it costs to go from one label to the next. "I-" can only follow the same detail.
_STEPS = np.tile(np.where(_INSIDE, np.inf, 0.0), (len(LABELS), 1))
for _label in np.flatnonzero(_INSIDE):
    _STEPS[[_label - 1, _label], _label] = 0.0
START_COST = 2.0
# Below this certainty, the recruiter is asked to check the detail.
SURE = 0.9
_WORD = re.compile(r"[^\W_]+|\n|\t|[^\w\s]|_")
# Models skip white space, but the end of a line says a lot in a resume.
_VISIBLE = {"\n": "¶", "\t": "|"}


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    field: str
    certainty: float = 1.0


@dataclass(frozen=True)
class Piece:
    """Text for a tagger. The part from `start` to `end` is where the details are expected."""

    text: str
    start: int
    end: int


class Tagger(Protocol):
    def tag(self, texts: Sequence[str]) -> list[list[Span]]: ...


def words(text: str) -> list[tuple[int, int]]:
    """Where every word, mark and line end is."""
    return [match.span() for match in _WORD.finditer(text)]


def visible(text: str, places: Sequence[tuple[int, int]]) -> list[str]:
    return [_VISIBLE.get(text[start:end], text[start:end]) for start, end in places]


def to_labels(places: Sequence[tuple[int, int]], spans: Sequence[Span]) -> list[str]:
    labels = ["O"] * len(places)
    for span in spans:
        inside = [
            index
            for index, (start, end) in enumerate(places)
            if start >= span.start and end <= span.end
        ]
        for index in inside:
            labels[index] = f"{'B' if index == inside[0] else 'I'}-{span.field}"
    return labels


def to_spans(
    places: Sequence[tuple[int, int]], chances: NDArray[np.float64], start_cost: float = START_COST
) -> list[Span]:
    """The most likely details, given how likely every label is for every word.

    Judging each word on its own would cut "Head of Green Schools" in two when one word is
    unusual. So the best sequence as a whole is chosen, and every new detail has a cost. A detail
    is only marked when its words are likely enough together to be worth that.
    """
    if not len(places):
        return []
    costs = -np.log(np.clip(chances, 1e-9, 1))
    best = costs[0] + _FIRST * start_cost
    best[_INSIDE] = np.inf
    came_from = np.zeros(chances.shape, dtype=int)
    for index in range(1, len(places)):
        steps = best[:, None] + _STEPS + _FIRST * start_cost
        came_from[index] = steps.argmin(0)
        best = steps.min(0) + costs[index]
    path = [int(best.argmin())]
    for index in range(len(places) - 1, 0, -1):
        path.append(int(came_from[index][path[-1]]))
    path.reverse()

    spans = []
    for index, label in enumerate(path):
        if not _FIRST[label]:
            continue
        last = index
        while last + 1 < len(path) and path[last + 1] == label + 1:
            last += 1
        certainty = float(chances[index : last + 1, label : label + 2].sum(1).mean())
        field = LABELS[label].removeprefix("B-")
        spans.append(Span(places[index][0], places[last][1], field, certainty))
    return spans


def value(text: str, span: Span) -> str:
    """The marked words on one line, without the comma or dash that separated them from the rest."""
    return " ".join(text[span.start : span.end].split()).strip(" ,;:|•·-–—")
