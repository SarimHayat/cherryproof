"""A small language model that was trained to mark job titles, employers, degrees and schools."""

from collections.abc import Sequence
from pathlib import Path
from threading import Lock

import numpy as np

from cherryproof_nlp.extraction.tagging import LABELS, Span, to_spans, visible, words

MAX_TOKENS = 256
BATCH = 16


class NeuralTagger:
    """Loads on first use, because that takes several seconds."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._lock = Lock()
        self._loaded = None

    def _load(self):
        with self._lock:
            if self._loaded is None:
                from transformers import AutoModelForTokenClassification, AutoTokenizer

                folder = str(self._folder)
                model = AutoModelForTokenClassification.from_pretrained(
                    folder, local_files_only=True
                ).eval()
                self._loaded = AutoTokenizer.from_pretrained(folder, local_files_only=True), model
            return self._loaded

    def tag(self, texts: Sequence[str]) -> list[list[Span]]:
        import torch

        tokenizer, model = self._load()
        places = [words(text) for text in texts]
        results: list[list[Span]] = [[] for _ in texts]
        # Texts of a similar length together, so little time is lost on filling up short ones.
        order = sorted((i for i in range(len(texts)) if places[i]), key=lambda i: len(places[i]))
        for first in range(0, len(order), BATCH):
            batch = order[first : first + BATCH]
            encoded = tokenizer(
                [visible(texts[i], places[i]) for i in batch],
                is_split_into_words=True,
                truncation=True,
                max_length=MAX_TOKENS,
                padding=True,
                return_tensors="pt",
            )
            with torch.inference_mode():
                chances = model(**encoded).logits.softmax(-1).double().numpy()
            for row, index in enumerate(batch):
                # Words that did not fit in are certainly nothing.
                seen = np.tile(np.eye(len(LABELS))[0], (len(places[index]), 1))
                previous = None
                for token, word in enumerate(encoded.word_ids(row)):
                    if word is not None and word != previous:
                        seen[word] = chances[row, token]
                    previous = word
                results[index] = to_spans(places[index], seen)
        return results
