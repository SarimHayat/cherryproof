"""The simple model that a neural one has to beat: logistic regression on hand-made clues."""

import pickle
from collections.abc import Sequence
from pathlib import Path

from cherryproof_nlp.extraction.dates import SINGLE
from cherryproof_nlp.extraction.tagging import LABELS, Span, to_spans, visible, words


def clues(text: str) -> list[dict[str, object]]:
    """What there is to see about every word: itself, its neighbours and its place on the line."""
    places = words(text)
    tokens = visible(text, places)
    dates = [match.span() for match in SINGLE.finditer(text)]
    own = []
    line = on_line = 0
    for (start, _), word in zip(places, tokens, strict=True):
        own.append(
            {
                "word": word.casefold(),
                "end": word[-3:].casefold(),
                "shape": "date"
                if any(first <= start < last for first, last in dates)
                else "UP"
                if word.isupper()
                else "Up"
                if word[0].isupper()
                else "low",
                "line": min(line, 6),
                "place": min(on_line, 6),
            }
        )
        line, on_line = (line + 1, 0) if word == "¶" else (line, on_line + 1)
    result = []
    for index in range(len(own)):
        seen: dict[str, object] = {}
        for away in range(-3, 4):
            beside = own[index + away] if 0 <= index + away < len(own) else {"word": "none"}
            seen |= {f"{away}{name}": str(clue) for name, clue in beside.items()}
        seen["pair"] = f"{seen['-1word']} {seen['0word']}"
        result.append(seen)
    return result


class ClassicTagger:
    def __init__(self, file: Path) -> None:
        self._model = pickle.loads(file.read_bytes())  # noqa: S301 (made on this computer)

    def tag(self, texts: Sequence[str]) -> list[list[Span]]:
        results = []
        for text in texts:
            seen = clues(text)
            if not seen:
                results.append([])
                continue
            order = [list(self._model.classes_).index(label) for label in LABELS]
            results.append(to_spans(words(text), self._model.predict_proba(seen)[:, order]))
        return results
