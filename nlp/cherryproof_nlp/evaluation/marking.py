"""Finds the correct answers back in the text of a resume, as examples for training a tagger.

An example is only used when every answer that belongs to it is found. Half an example would teach
the model that a real job title is not one.
"""

from collections.abc import Sequence

from cherryproof_nlp.extraction.tagging import Piece, Span

Answers = Sequence[tuple[str, str | None]]  # (field, what it says)
_AHEAD = 3  # how many answers may be missing from the document in a row


def mark_jobs(pieces: Sequence[Piece], jobs: Sequence[Answers]) -> list[list[Span] | None]:
    """The marks for every piece, or None when no job fits it. Both are in the same order."""
    marked: list[list[Span] | None] = []
    following = 0
    for piece in pieces:
        spans = None
        for position in range(following, min(following + _AHEAD, len(jobs))):
            if spans := _mark(piece, jobs[position]):
                following = position + 1
                break
        marked.append(spans or None)
    return marked


def mark_education(pieces: Sequence[Piece], entries: Sequence[Answers]) -> list[list[Span]] | None:
    """The marks for every piece, or None when an answer is not in the text."""
    marked: list[list[Span]] = [[] for _ in pieces]
    number = 0
    for entry in entries:
        for position in range(number, len(pieces)):
            text, taken = pieces[position].text, marked[position]
            after = max((span.end for span in taken), default=0)
            if spans := _mark(Piece(text, after, after), entry, after):
                marked[position] += spans
                number = position
                break
        else:
            return None
    return [sorted(spans, key=lambda span: span.start) for spans in marked]


def _mark(piece: Piece, answers: Answers, earliest: int = 0) -> list[Span]:
    spans: list[Span] = []
    for field, answer in answers:
        if not answer:
            continue
        places = [
            (start, end)
            for start, end in find(piece.text, answer)
            if start >= earliest and all(end <= s.start or start >= s.end for s in spans)
        ]
        if not places:
            return []
        start, end = min(places, key=lambda place: _distance(piece, *place))
        spans.append(Span(start, end, field))
    return spans


def _distance(piece: Piece, start: int, end: int) -> int:
    return max(piece.start - start, end - piece.end, 0)


def find(text: str, answer: str) -> list[tuple[int, int]]:
    """Every place where the answer stands as whole words. Only letters and digits count."""
    letters = [
        (char, index)
        for index, original in enumerate(text)
        for char in original.casefold()
        if char.isalnum()
    ]
    plain = "".join(char for char, _ in letters)
    wanted = "".join(char for char in answer.casefold() if char.isalnum())
    places = []
    at = plain.find(wanted) if wanted else -1
    while at >= 0:
        start, end = letters[at][1], letters[at + len(wanted) - 1][1] + 1
        if not text[start - 1 : start].isalnum() and not text[end : end + 1].isalnum():
            places.append((start, end))
        at = plain.find(wanted, at + 1)
    return places
