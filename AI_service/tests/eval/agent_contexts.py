"""Rebuild the passages the agent had in context for one saved chat turn, from its persisted traces (0 USD).

Order is the label order C1, C2, ...: the retrieved context first (one `retrieval_context_chunk` event per passage),
then what the agent added round by round (the `agent_research` summary). `complete` is False whenever the rebuild is not
certain; callers then leave the turn out of the context metrics instead of guessing.
"""

import json
import re
from dataclasses import dataclass, replace
from datetime import date

from sqlalchemy import select

from app.infrastructure.persistence.database import get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument

ADDED = re.compile(r"^(C\d+) (.+?) \| (.+)$")


@dataclass(frozen=True)
class ContextRef:
    label: str
    document_number: str
    structure_path: str
    chunk_id: str | None
    role: str


def _number(label: str) -> int:
    return int(label[1:])


def _json(excerpt: str | None) -> dict | None:
    try:
        value = json.loads(excerpt or "")
    except ValueError:  # a 500-character model-output excerpt, cut mid-JSON
        return None
    return value if isinstance(value, dict) else None


def context_refs(turn: dict) -> tuple[list[ContextRef], bool]:
    refs: dict[str, ContextRef] = {}
    conflict = False
    expected: int | None = None
    for event in turn.get("traces", []):
        data = _json(event.get("output_excerpt"))
        if data is None:
            continue
        if event["node"] == "retrieval_context_chunk":
            ref = ContextRef(data["label"], data["document_number"], data["structure_path"], data["chunk_id"],
                             data["role"])
            if ref.label in refs and refs[ref.label].chunk_id != ref.chunk_id:
                conflict = True
            refs.setdefault(ref.label, ref)
        elif event["node"] == "agent_research" and isinstance(data.get("turns"), int) and "context" in data:
            expected = data["context"]
            if data.get("context_ids"):  # runs since 17/12 name every passage, the tax-scope step's included
                refs = {label: ContextRef(label, number, path, chunk_id, "agent" if label not in refs else
                                          refs[label].role) for label, number, path, chunk_id in data["context_ids"]}
                conflict = False
                continue
            for round_ in data.get("searches", []):
                for item in round_.get("added", []):
                    match = ADDED.match(item)
                    if match and match.group(1) not in refs:
                        refs[match.group(1)] = ContextRef(match.group(1), match.group(2), match.group(3), None, "agent")
    cited = {c["label"]: c.get("chunk_id") for c in turn["response"].get("citations") or []}
    ordered = []
    for label in sorted(refs, key=_number):
        ref = refs[label]
        if ref.chunk_id is None and cited.get(label):
            ref = replace(ref, chunk_id=cited[label])
        ordered.append(ref)
    complete = (
        not conflict
        and [_number(r.label) for r in ordered] == list(range(1, len(ordered) + 1))
        and (expected is None or expected == len(ordered))
        and all(label in refs for label in cited)
    )
    return ordered, complete


def pick_version(rows: list, as_of: date):
    """The one chunk in force on `as_of`; a lone row is taken as is; several candidates left is ambiguous (None)."""
    if len(rows) == 1:
        return rows[0]
    live = [
        r for r in rows
        if r.status == "active"
        and (r.effective_from is None or r.effective_from <= as_of)
        and (r.effective_to is None or as_of < r.effective_to)  # exclusive end, as chunk_repository
    ]
    return live[0] if len(live) == 1 else None


async def resolve_texts(refs: list[ContextRef], as_of: date) -> list[str | None]:
    out: list[str | None] = []
    async with get_session_factory()() as session:
        for ref in refs:
            if ref.chunk_id:
                chunk = await session.get(LegalChunk, ref.chunk_id)
                out.append(chunk.content if chunk else None)
                continue
            rows = (
                await session.scalars(
                    select(LegalChunk)
                    .join(LegalDocument, LegalDocument.id == LegalChunk.document_id)
                    .where(LegalDocument.document_number == ref.document_number,
                           LegalChunk.structure_path == ref.structure_path)
                )
            ).all()
            chosen = pick_version(list(rows), as_of)
            out.append(chosen.content if chosen else None)
    return out
