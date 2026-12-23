"""Turns text into vectors with a small language model that runs on this computer.

Texts with similar meanings get vectors that point in similar directions. Nothing is sent anywhere.
"""

from collections.abc import Sequence
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# An exact version, so the same text always gets the same vector.
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"

Vector = NDArray[np.float32]


class ModelMissingError(Exception):
    """The model's files have not been downloaded yet."""


class SentenceModel:
    """Loads on first use, because that takes several seconds."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._lock = Lock()
        self._model: SentenceTransformer | None = None

    def load(self) -> "SentenceTransformer":
        with self._lock:
            if self._model is None:
                if not (self._folder / "model.safetensors").is_file():
                    raise ModelMissingError(self._folder)
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    str(self._folder), device="cpu", local_files_only=True
                )
            return self._model

    def encode(self, texts: Sequence[str]) -> list[Vector]:
        """One vector of length 1 per text, so a dot product gives the cosine similarity."""
        if not texts:
            return []
        vectors = self.load().encode(
            list(texts), normalize_embeddings=True, show_progress_bar=False
        )
        return list(np.asarray(vectors, dtype=np.float32))
