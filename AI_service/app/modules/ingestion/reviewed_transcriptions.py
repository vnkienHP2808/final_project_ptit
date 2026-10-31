"""Exact-file extraction corrections reviewed against original page geometry."""
import hashlib
import json
from pathlib import Path


def reviewed_transcription(path: Path, text: str) -> str:
    manifest = Path(__file__).resolve().parents[2] / "data/extraction_repairs.v1.json"
    repairs = json.loads(manifest.read_text(encoding="utf-8"))["repairs"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    for repair in repairs:
        if repair["source_sha256"] != digest:
            continue
        old, new = repair["old"], repair["new"]
        if new in text and old not in text:
            continue  # Extractor already preserved the reviewed grouping.
        if text.count(old) != 1:
            raise ValueError("Reviewed source extraction changed; re-review before ingestion")
        text = text.replace(old, new)
    return text
