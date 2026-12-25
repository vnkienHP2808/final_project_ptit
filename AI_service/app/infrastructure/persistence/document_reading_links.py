"""Versioned, reviewed reading-copy inventory. Never rewrite citation identities."""

import json
from functools import lru_cache
from pathlib import Path

from app.shared.errors import IncompleteLegalContext


@lru_cache
def reviewed_document_reading_links() -> list[dict]:
    try:
        data = json.loads((Path(__file__).resolve().parents[2] / "data/document_reading_links.v1.json").read_text(
            encoding="utf-8"
        ))
        links = data["links"]
        for item in links:
            if not item["unchanged_articles"] or not item["source_urls"]:
                raise ValueError("Reading link lacks reviewed scope or provenance")
        return links
    except (OSError, KeyError, ValueError, TypeError) as exc:
        raise IncompleteLegalContext("Reviewed document reading links are unavailable") from exc
