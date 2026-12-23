"""Download the language model used for matching (about 90 MB) into the project folder."""

import tempfile
from pathlib import Path

from app.core.config import get_settings
from huggingface_hub import snapshot_download
from talentmatch_nlp.matching import MODEL_NAME, MODEL_REVISION, SentenceModel

folder = get_settings().model_dir
folder.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=folder.parent) as cache:
    snapshot_download(
        MODEL_NAME,
        revision=MODEL_REVISION,
        local_dir=folder,
        cache_dir=Path(cache),
        # Leaves out copies for other tools, and older formats that can contain program code.
        allow_patterns=["*.json", "vocab.txt", "model.safetensors", "1_Pooling/*"],
    )
SentenceModel(folder).encode(["Check that the model works."])
print(f"The model is ready in {folder}")
