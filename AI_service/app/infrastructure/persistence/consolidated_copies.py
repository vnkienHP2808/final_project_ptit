"""Originals read through their consolidated copy (scripts/build_consolidated_copies.py, from the corpus catalog)."""

import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data/consolidated_copies.v1.json"


@lru_cache
def consolidated_copies() -> dict:
    """{original number: {"title", "copies": [numbers]}}; empty when the file is missing or unreadable."""
    try:
        return json.loads(DATA.read_text(encoding="utf-8"))["copies"]
    except (OSError, KeyError, ValueError, TypeError):
        return {}
