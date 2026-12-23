"""Keeps uploaded files in a private folder, under random names."""

import os
import re
import uuid
from pathlib import Path

from app.core.config import get_settings


def _path(key: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError("Invalid storage key")
    return get_settings().storage_dir / key[:2] / key


def save(data: bytes) -> str:
    key = uuid.uuid4().hex
    path = _path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write under another name first, so a crash cannot leave half a file behind.
    partial = path.with_suffix(".part")
    partial.write_bytes(data)
    os.replace(partial, path)
    return key


def locate(key: str) -> Path:
    path = _path(key)
    if not path.is_file():
        raise FileNotFoundError(key)
    return path


def delete(key: str) -> None:
    _path(key).unlink(missing_ok=True)
