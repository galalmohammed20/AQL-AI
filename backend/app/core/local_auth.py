"""Secure local inference API key management."""

import re
from pathlib import Path


def read_api_key(path: str | Path) -> str:

    key_file = Path(path).expanduser()

    if key_file.is_symlink() or not key_file.is_file():
        raise ValueError("Local API key file is missing or invalid")

    if key_file.stat().st_mode & 0o077:
        raise ValueError("Insecure API key file permissions")

    key = key_file.read_text().strip()

    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("Invalid local API key format")

    return key
