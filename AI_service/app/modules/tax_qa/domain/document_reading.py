"""Resolve explicit references using reviewed, article-scoped reading copies."""

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from datetime import date

NUMBER = re.compile(r"\b\d+/(?:\d{4}/)?(?:[A-ZĐ][\wĐđ-]*)", re.I)
ARTICLE = re.compile(r"\bđiều\s+(\d+[a-zđ]?)\b", re.I)


def content_digest(text: str) -> str:
    return hashlib.sha256(" ".join(unicodedata.normalize("NFC", text).split()).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReadingTarget:
    requested_document: str
    document: str
    path: str
    verified_sha256: str | None = None


def reading_targets(question: str, day: date, links: list[dict]) -> list[ReadingTarget]:
    numbers = list(dict.fromkeys(m.group().upper() for m in NUMBER.finditer(question)))
    if len(numbers) != 1:
        return []  # Do not guess which article belongs to which of several laws.
    requested = numbers[0]
    paths = list(dict.fromkeys(f"Điều {m[1]}" for m in ARTICLE.finditer(question)))
    if len(paths) > 4:
        return []  # A broad document review is not an unbounded context expansion.
    targets = [ReadingTarget(requested, requested, path) for path in paths]
    for link in links:
        if link["original"] != requested or not date.fromisoformat(link["available_from"]) <= day < date.fromisoformat(
            link["reviewed_until"]
        ):
            continue
        for path, digest in link["unchanged_articles"].items():
            if not paths or path in paths:
                targets.append(ReadingTarget(requested, link["reading_copy"], path, digest))
    return targets[:8]


def verified_reading_passages(passages, targets: list[ReadingTarget]):
    """A reviewed alias ceases to match if its actual full article changes."""
    by_key = {(t.document, t.path): t for t in targets}
    return [p for p in passages if (t := by_key.get((p.document_number, p.structure_path)))
            and (t.verified_sha256 is None or content_digest(p.content) == t.verified_sha256)]
