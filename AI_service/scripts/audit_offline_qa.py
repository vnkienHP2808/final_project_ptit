"""Audit saved QA, corpus and local retrieval without paid model calls.

All database sessions are read-only. External socket connections are blocked.
Outputs must use a fresh path; source runs, corpus and golden answers are never edited.
"""

import argparse
import asyncio
import hashlib
import ipaddress
import json
import os
import re
import socket
import sys
import unicodedata
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def valid_on(start, end, on_date):
    return (not start or date.fromisoformat(str(start)) <= on_date) and (
        not end or date.fromisoformat(str(end)) > on_date
    )


def block_external_sockets():
    """Allow only loopback DB connections; even an accidental remote client cannot send a request."""
    original_connect, original_connect_ex = socket.socket.connect, socket.socket.connect_ex
    original_lookup = socket.getaddrinfo

    def require_host(host):
        try:
            allowed = host == "localhost" or ipaddress.ip_address(host).is_loopback
        except ValueError:
            allowed = False
        if not allowed:
            raise RuntimeError("External network connection blocked by offline audit")

    def require_loopback(address):
        if not isinstance(address, tuple):
            raise RuntimeError("Offline audit permits only loopback network addresses")
        require_host(address[0])

    def connect(sock, address):
        require_loopback(address)
        return original_connect(sock, address)

    def connect_ex(sock, address):
        require_loopback(address)
        return original_connect_ex(sock, address)

    def lookup(host, *args, **kwargs):
        require_host(host)
        return original_lookup(host, *args, **kwargs)

    socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
    socket.getaddrinfo = lookup
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")


def audit_saved(source_path, review_path, golden_path):
    source, review = read_json(source_path), read_json(review_path)
    if digest(source_path) != review["source_sha256"]:
        raise ValueError("Review does not belong to this saved source")
    if digest(golden_path) != source["manifest"]["dataset_sha256"]:
        raise ValueError("Golden dataset no longer matches saved source")
    outcomes = source["outcomes"]
    ids = [row["question_id"] for row in outcomes]
    reviews = {r["id"]: r for r in review["reviews"]}
    if len(ids) != len(set(ids)) or len(reviews) != len(review["reviews"]) or set(reviews) != set(ids):
        raise ValueError("Duplicate IDs or incomplete review coverage")
    checks, anomalies = [], []
    for outcome in outcomes:
        passages = outcome["retrieval"].get("expanded", [])
        for citation in outcome["citations"]:
            # Labels are assigned after expansion: both index and identity must agree.
            match = re.fullmatch(r"C([1-9]\d*)", citation.get("label", ""))
            i = int(match[1]) - 1 if match else -1
            passage = passages[i] if 0 <= i < len(passages) else {}
            text = normalize(citation.get("quote", ""))
            checks.append(
                {
                    "id": outcome["question_id"],
                    "label": citation.get("label"),
                    "identity_matches": bool(passage)
                    and all(
                        passage.get(k) == citation.get(k) for k in ("chunk_id", "document_number", "structure_path")
                    ),
                    "quote_matches": bool(text) and text in normalize(passage.get("content", "")),
                }
            )
        if outcome.get("clarification_text") and outcome["status"] != "needs_clarification":
            anomalies.append({"id": outcome["question_id"], "issue": "follow_up_on_non_clarification_status"})
    concerning = {"unsupported_assumption", "partial_basis", "conditional_conclusion_conflict"}
    return {
        "kind": "offline_saved_baseline_review_not_independent_legal_or_ragas_score",
        "paid_model_calls": 0,
        "source_sha256": digest(source_path),
        "review_sha256": digest(review_path),
        "golden_sha256": digest(golden_path),
        "reviewer": review["reviewer"],
        "human_tax_expert_validated": False,
        "questions": len(ids),
        "statuses": dict(Counter(r["status"] for r in outcomes)),
        "verdicts": dict(Counter(r["verdict"] for r in reviews.values())),
        "quotes": {
            "total": len(checks),
            "matched": sum(c["quote_matches"] for c in checks),
            "identities_matched": sum(c["identity_matches"] for c in checks),
        },
        "high_confidence_concerning_ids": [
            r["question_id"]
            for r in outcomes
            if reviews[r["question_id"]]["verdict"] in concerning and r["confidence"] >= 0.9
        ],
        "concerning_without_hitl_ids": [
            r["question_id"]
            for r in outcomes
            if reviews[r["question_id"]]["verdict"] in concerning and not r["needs_expert"]
        ],
        "status_anomalies": anomalies,
        "quote_checks": checks,
        "reviews": [
            {
                **reviews[r["question_id"]],
                "status": r["status"],
                "confidence": r["confidence"],
                "needs_expert": r["needs_expert"],
                "citation_check": r.get("citation_check"),
            }
            for r in outcomes
        ],
        "limitations": [review["scope"], "No prompts, gold labels, answers or runtime thresholds were tuned."],
    }


@asynccontextmanager
async def readonly_session():
    from sqlalchemy import text

    from app.infrastructure.persistence.database import get_session_factory

    async with get_session_factory()() as session:
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        yield session


async def audit_corpus(on_date, corpus_path):
    from sqlalchemy import func, select

    from app.infrastructure.persistence.chunk_repository import validity_filters
    from app.infrastructure.persistence.database import get_session_factory
    from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation
    from scripts.audit_legal_context import audit as audit_relations
    from tests.eval.corpus_snapshot import corpus_snapshot

    before = await corpus_snapshot(get_session_factory())
    async with readonly_session() as session:
        documents = {d.id: d for d in await session.scalars(select(LegalDocument))}
        chunks = list(
            (
                await session.execute(
                    select(
                        LegalChunk.id,
                        LegalChunk.document_id,
                        LegalChunk.document_version_id,
                        LegalChunk.parent_chunk_id,
                        LegalChunk.structure_path,
                        LegalChunk.level,
                        LegalChunk.status,
                        LegalChunk.effective_from,
                        LegalChunk.effective_to,
                        LegalChunk.token_count,
                        LegalChunk.embedding_model,
                        LegalChunk.embedding.is_not(None).label("has_vector"),
                        func.vector_dims(LegalChunk.embedding).label("dimensions"),
                        func.vector_norm(LegalChunk.embedding).label("vector_norm"),
                        func.md5(LegalChunk.content).label("content_hash"),
                        func.length(func.trim(LegalChunk.content)).label("content_length"),
                    )
                )
            ).mappings()
        )
        relations = list(await session.scalars(select(LegalDocumentRelation)))
        eligible = set(
            await session.scalars(
                select(LegalChunk.id)
                .join(LegalDocument)
                .where(*validity_filters(on_date), LegalChunk.level == "khoan", LegalDocument.source_type == "legal")
            )
        )
    issues, warnings = [], []
    by_id = {c["id"]: c for c in chunks}
    duplicates, splits = defaultdict(list), defaultdict(list)
    for chunk in chunks:
        cid, doc = chunk["id"], documents.get(chunk["document_id"])
        reasons = []
        if not doc:
            reasons.append("orphan_document")
        if not chunk["content_length"]:
            reasons.append("empty_content")
        if chunk["token_count"] <= 0:
            reasons.append("nonpositive_token_count")
        if chunk["has_vector"] and (chunk["dimensions"] != 1024 or not chunk["vector_norm"]):
            reasons.append("invalid_vector")
        if doc:
            starts = [v for v in (doc.effective_from, chunk["effective_from"]) if v]
            ends = [v for v in (doc.effective_to, chunk["effective_to"]) if v]
            if starts and ends and max(starts) >= min(ends):
                reasons.append("empty_effective_window")
        parent = by_id.get(chunk["parent_chunk_id"])
        if chunk["parent_chunk_id"] and (not parent or parent["document_id"] != chunk["document_id"]):
            reasons.append("invalid_parent")
        if cid in eligible and not chunk["has_vector"]:
            reasons.append("eligible_clause_without_vector")
        if reasons:
            issues.append(
                {
                    "chunk_id": cid,
                    "document": doc.document_number if doc else None,
                    "path": chunk["structure_path"],
                    "issues": reasons,
                }
            )
        if chunk["status"] == "active":
            duplicates[
                (
                    chunk["document_id"],
                    chunk["document_version_id"],
                    chunk["level"],
                    chunk["parent_chunk_id"],
                    chunk["structure_path"],
                    chunk["content_hash"],
                )
            ].append(cid)
            part = re.search(r" \(phần (\d+)/(\d+)\)$", chunk["structure_path"])
            if part:
                key = (
                    chunk["document_id"],
                    chunk["document_version_id"],
                    chunk["level"],
                    chunk["parent_chunk_id"],
                    chunk["structure_path"][: part.start()],
                )
                splits[key].append((int(part[1]), int(part[2]), cid))
    for key, group in splits.items():
        totals = {p[1] for p in group}
        if len(totals) != 1 or sorted(p[0] for p in group) != list(range(1, next(iter(totals)) + 1)):
            warnings.append(
                {
                    "issue": "split_parts_need_review",
                    "document": documents[key[0]].document_number,
                    "level": key[2],
                    "path": key[4],
                    "parts": group,
                }
            )
    for doc in documents.values():
        if doc.effective_from and doc.effective_to and doc.effective_from >= doc.effective_to:
            issues.append({"document": doc.document_number, "issues": ["invalid_document_window"]})
    catalog_path = corpus_path / "catalog.json"
    catalog = read_json(catalog_path)
    inventory = []
    for entry in catalog["entries"]:
        if not entry["ingest"]:
            continue
        path = (corpus_path / entry["file"]).resolve()
        if not path.is_relative_to(corpus_path.resolve()):
            raise ValueError("Catalog file escapes corpus root")
        inventory.append(
            {
                "document": entry["document_number"],
                "file": entry["file"],
                "exists": path.is_file(),
                "sha256": digest(path) if path.is_file() else None,
            }
        )
    relation_audit = await audit_relations(on_date, None, None, 6000)
    selected = {e["key"]: e["document_number"] for e in catalog["entries"] if e["ingest"]}
    catalog_edges = {
        (selected[r["source_key"]], r["relation_type"], selected[r["target_key"]])
        for r in catalog["relations"]
        if r["source_key"] in selected and r["target_key"] in selected
    }
    database_edges = {
        (documents[r.document_id].document_number, r.relation_type, documents[r.related_document_id].document_number)
        for r in relations
    }
    after = await corpus_snapshot(get_session_factory())
    return {
        "kind": "read_only_local_corpus_integrity_not_external_legal_validation",
        "on_date": str(on_date),
        "paid_model_calls": 0,
        "read_only": True,
        "corpus_before": before,
        "corpus_after": after,
        "corpus_changed": before != after,
        "documents": len(documents),
        "chunks": len(chunks),
        "relations": len(relations),
        "eligible_legal_clauses": len(eligible),
        "embedding_models": dict(Counter(c["embedding_model"] for c in chunks if c["has_vector"])),
        "integrity_issues": issues,
        "split_warnings": warnings,
        "duplicate_active_chunks": [ids for ids in duplicates.values() if len(ids) > 1],
        "relation_audit": relation_audit,
        "selected_catalog_relations": len(catalog_edges),
        "catalog_relations_missing_in_db": sorted(catalog_edges - database_edges),
        "db_relations_absent_in_selected_catalog": sorted(database_edges - catalog_edges),
        "catalog_sha256": digest(catalog_path),
        "file_inventory": inventory,
        "catalog_numbers_absent_in_db": sorted(
            {e["document"] for e in inventory} - {d.document_number for d in documents.values()}
        ),
        "db_numbers_absent_in_catalog": sorted(
            {d.document_number for d in documents.values()} - {e["document"] for e in inventory}
        ),
        "limitations": [
            "Checks stored metadata at the requested date, not the legal correctness of those dates.",
            "File hashes identify current local sources; no assertion that their bytes match initial ingestion.",
            "Missing legal relationships cannot be proved absent from the metadata graph alone.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["saved", "corpus"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--golden", type=Path, default=ROOT / "tests/eval/golden_qa.jsonl")
    parser.add_argument("--corpus", type=Path)
    parser.add_argument("--on-date", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; use a fresh path")
    block_external_sockets()
    if args.phase == "saved":
        if not args.source or not args.review:
            parser.error("saved requires --source and --review")
        result = audit_saved(args.source, args.review, args.golden)
        summary = {
            k: result[k] for k in ("questions", "statuses", "verdicts", "quotes", "high_confidence_concerning_ids")
        }
    else:
        if not args.corpus:
            parser.error("corpus requires --corpus")
        result = asyncio.run(audit_corpus(args.on_date, args.corpus))
        summary = {
            k: result[k] for k in ("documents", "chunks", "relations", "eligible_legal_clauses", "corpus_changed")
        }
        summary.update(
            integrity_issues=len(result["integrity_issues"]),
            split_warnings=len(result["split_warnings"]),
            relation_issues=len(result["relation_audit"]["metadata_issues"]),
        )
    result["audit_script_sha256"] = digest(__file__)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, default=str)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
