"""Bind replay results to exact prompts, source, input data and non-secret settings."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from app.modules.tax_qa.workflows.nodes import current_prompt_versions

SERVICE = Path(__file__).resolve().parents[2]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def replay_manifest(models: list[str], versions: list[str], split: str, frozen: Path | None, settings) -> dict:
    active = asdict(current_prompt_versions(settings))
    names = [
        *(f"answer_with_citation.{v}.md" for v in versions),
        # Historical v11 falls back outside CIT rate; v12 uses v7 for user guides.
        *(["answer_with_citation.v7.md"] if {"v11", "v12"}.intersection(versions) else []),
        *(["citation_support.v7.md"] if active["support"] == "v10" else []),
        f"citation_support.{active['support']}.md",
        f"clarify_question.{active['clarify']}.md",
        f"intent_classify.{active['intent']}.md",
        f"query_rewrite.{active['rewrite']}.md",
        f"missing_info.{active['missing_info']}.md",
        f"conversation.{active['conversation']}.md",
    ]
    prompts = {name: (SERVICE / "app" / "prompts" / name).read_text(encoding="utf-8") for name in sorted(names)}
    paths = [
        *sorted((SERVICE / "app").rglob("*.py")),
        *sorted((SERVICE / "app" / "data").glob("*.json")),
        *sorted((SERVICE / "tests" / "eval").glob("*.py")),
    ]
    body = {
        "manifest_version": 2,
        "evaluation_kind": "frozen_replay" if frozen else "end_to_end",
        "models": sorted(models),
        "versions": sorted(versions),
        "split": split,
        "prompts": prompts,
        "runtime_prompt_versions": {**active, "answer": sorted(versions)},
        "source_sha256": {str(p.relative_to(SERVICE)).replace("\\", "/"): digest(p.read_bytes()) for p in paths},
        "dataset_sha256": digest((SERVICE / "tests/eval/golden_qa.jsonl").read_bytes()),
        "frozen_sha256": digest(frozen.read_bytes()) if frozen else None,
        "frozen_metadata": {k: v for k, v in json.loads(frozen.read_text(encoding="utf-8")).items() if k != "questions"}
        if frozen
        else None,
        "settings": settings.model_dump(
            include={
                "model_verify",
                "model_intent",
                "model_rewrite",
                "model_embedding",
                "embedding_provider",
                "reranker_enabled",
                "model_fallback_lite",
                "verify_citation_support",
                "tax_qa_explanation_enabled",
                "history_max_turns",
                "relevance_threshold",
                "escalation_confidence",
                "chat_deadline_seconds",
                "llm_max_retries",
                "llm_data_collection",
                "local_embedding_model",
                "embedding_dim",
                "embedding_device",
                "local_embedding_max_length",
                "reranker_model",
                "reranker_device",
                "rerank_candidates",
                "rerank_top_k",
                "rerank_timeout_s",
                "retrieve_top_k",
                "retrieve_with_original_question",
                "rrf_k",
                "max_context_tokens",
                "enable_jev",
                "jev_model",
                "jev_base_url",
                "jev_input_usd_per_million",
                "jev_output_usd_per_million",
                "jev_timeout_s",
                "jev_rerank_candidates",
                "jev_rerank_min_score",
                "jev_noul_threshold",
                "jev_claim_noul_threshold",
            }
        ),
    }
    return {**body, "sha256": digest(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8"))}


def require_same_manifest(stored: dict, current: dict) -> None:
    if stored.get("outcomes") and stored.get("manifest", {}).get("sha256") != current["sha256"]:
        raise ValueError("Kết quả thuộc snapshot khác hoặc thiếu manifest; dùng --tag mới, không ghép các lượt chạy.")
