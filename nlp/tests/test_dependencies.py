"""Catches a broken install early, with a real calculation rather than just an import."""

import numpy as np
import pytest


def test_scikit_learn_computes_a_known_cosine():
    from sklearn.metrics.pairwise import cosine_similarity

    assert cosine_similarity([[1, 0]], [[1, 1]])[0, 0] == pytest.approx(1 / np.sqrt(2))


def test_spacy_splits_a_sentence_into_tokens():
    import spacy

    assert [token.text for token in spacy.blank("en")("Python and SQL.")] == [
        "Python", "and", "SQL", ".",
    ]  # fmt: skip


def test_pymupdf_reads_back_text_it_wrote():
    import pymupdf

    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), "Data Analyst")
        content = document.tobytes()
    with pymupdf.open(stream=content, filetype="pdf") as document:
        assert "Data Analyst" in document[0].get_text()


def test_pytorch_is_the_small_cpu_build():
    import torch

    assert torch.version.cuda is None
    assert torch.tensor([3.0, 4.0]).norm().item() == pytest.approx(5.0)
