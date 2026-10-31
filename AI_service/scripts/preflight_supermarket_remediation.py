"""Read-only replay of source closure/forms and deterministic checks; no answer generation.

Uses saved answers as diagnostic inputs, never as current-version evaluation results.
No LLM, JEV, embedding or reranker is instantiated or called.
"""

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from sqlalchemy import select, text

from app.config import Settings
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository, as_passage, validity_filters
from app.infrastructure.persistence.database import get_engine, get_session_factory
from app.infrastructure.persistence.models import LegalChunk, LegalDocument
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import text_labels
from app.modules.tax_qa.domain.evidence_scope import evidence_scope_risks
from app.modules.tax_qa.domain.forms import form_lookup
from app.modules.tax_qa.retrieval import RetrievalService
from app.shared.errors import IncompleteLegalContext
from tests.eval.corpus_snapshot import corpus_snapshot

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def run(args):
    saved = json.loads(args.source.read_text(encoding="utf-8"))
    dataset = json.loads((ROOT / "tests/eval/supermarket_qa.v1.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in dataset["questions"]}
    if saved["dataset_sha256"] != sha(ROOT / "tests/eval/supermarket_qa.v1.json"):
        raise ValueError("Saved dataset hash differs")
    if len(saved["results"]) != 50 or {r["id"] for r in saved["results"]} != set(questions):
        raise ValueError("Expected the50 saved cases")
    factory = get_session_factory()
    before = await corpus_snapshot(factory)

    @asynccontextmanager
    async def readonly():
        async with factory() as db:
            await db.execute(text("SET TRANSACTION READ ONLY"))
            yield db

    repo = PgVectorChunkRepository(readonly)
    service = RetrievalService(repo, None, settings=Settings(_env_file=None))
    day = date.fromisoformat(saved["as_of_date"])
    ids = {c["chunk_id"] for row in saved["results"] for c in row["response"].get("citations", [])}
    async with readonly() as db:
        raw = (
            await db.execute(select(LegalChunk, LegalDocument).join(LegalDocument).where(LegalChunk.id.in_(ids)))
        ).all()
    by_id = {c.id: (c, d) for c, d in raw}
    if set(by_id) != ids:
        raise ValueError("Some saved citations are missing from DB")
    output = {
        "kind": "offline_source_closure_and_saved_draft_replay_not_current_answer_evaluation",
        "paid_model_calls": 0,
        "source_sha256": sha(args.source),
        "script_sha256": sha(Path(__file__)),
        "prompts": vars(PromptVersions()),
        "on_date": day.isoformat(),
        "before": before,
        "cases": [],
    }
    for row in saved["results"]:
        question = questions[row["id"]]["query"]
        citations = row["response"].get("citations", [])
        seeds = list({c["chunk_id"]: as_passage(*by_id[c["chunk_id"]]) for c in citations}.values())
        result = {"id": row["id"], "seed_count": len(seeds)}
        try:
            expanded = await service.expand_context(seeds, on_date=day)
            augmented = await service.augment_forms(expanded, question, [], on_date=day)
            result.update(
                closure="checked_saved_citations_only" if seeds else "no_saved_seeds",
                context=[
                    {**c.to_state(), "content_sha256": hashlib.sha256(c.content.encode()).hexdigest()}
                    for c in augmented
                ],
                tokens=sum(c.token_count for c in augmented),
            )
        except IncompleteLegalContext as exc:
            result.update(closure="incomplete", reason=str(exc))
        labels = {c.chunk_id: c.to_state() for c in seeds}
        contexts = [{**labels[c["chunk_id"]], "label": c["label"]} for c in citations]
        result["saved_draft_scope_risks"] = [vars(r) for r in evidence_scope_risks(row["response"], contexts)]
        used = text_labels(row["response"]["answer"]) | set().union(
            *(text_labels(c) for c in row["response"].get("caveats", []))
        )
        result["saved_labels_without_citations"] = sorted(used - {c["label"] for c in citations})
        # Form-only probe also works for saved abstentions, where there are no
        # old source IDs from which to rebuild a generation context.
        result["form_probe"] = [c.to_state() for c in await repo.form_search(form_lookup(question, []), day)]
        output["cases"].append(result)
    probes = []
    for name, number, prefix, terms, question in [
        (
            "inventory_records",
            "133/2016/TT-BTC",
            "Điều 22",
            ["bình quân gia quyền"],
            "Hồ sơ chứng minh giá vốn tính bình quân của siêu thị gồm những gì?",
        ),
        (
            "purchase_list",
            "20/2026/TT-BTC",
            "Điều 3 > Khoản 13 > Điểm a",
            [],
            "Mua nông sản từ người sản xuất trực tiếp thì cần hồ sơ gì?",
        ),
        ("retail_registration", "168/2025/NĐ-CP", "Điều 30", [], "Công ty mở cửa hàng khác cần đăng ký gì?"),
        ("close_branch", "168/2025/NĐ-CP", "Điều 66", [], "Công ty chấm dứt hoạt động chi nhánh cần làm gì?"),
        (
            "inventory_provisions",
            "16/VBHN-BTC",
            "Điều 4",
            [],
            "Siêu thị lập dự phòng giảm giá hàng tồn kho cần điều kiện gì?",
        ),
        ("import_subject", "96/VBHN-VPQH", "Điều 2", [], "Hàng hóa nhập khẩu có thể thuộc đối tượng thuế nào?"),
    ]:
        async with readonly() as db:
            rows = (
                await db.execute(
                    select(LegalChunk, LegalDocument)
                    .join(LegalDocument)
                    .where(
                        LegalDocument.document_number == number,
                        LegalChunk.level == "khoan",
                        LegalChunk.structure_path.startswith(prefix),
                        *validity_filters(day),
                        *(LegalChunk.content.ilike("%" + term + "%") for term in terms),
                    )
                    .order_by(LegalChunk.order_no, LegalChunk.id)
                    .limit(1)
                )
            ).all()
        probe = {"name": name, "source": number, "path": prefix, "seed_found": bool(rows)}
        if rows:
            try:
                expanded = await service.expand_context([as_passage(*row) for row in rows], on_date=day)
                expanded = await service.augment_forms(expanded, question, [], on_date=day)
                probe.update(context=[c.to_state() for c in expanded], tokens=sum(c.token_count for c in expanded))
            except IncompleteLegalContext as exc:
                probe["error"] = str(exc)
        probes.append(probe)
    output["targeted_source_probes"] = probes
    after = await corpus_snapshot(factory)
    output.update(
        after=after, corpus_unchanged=before == after, summary=dict(Counter(r["closure"] for r in output["cases"]))
    )
    output["limitations"] = [
        "Saved v5 citations are not the complete original generation context.",
        "No current hybrid ranking, generated answers or semantic checking was evaluated.",
        "A form hit proves availability, not a mandatory checklist or correct regime.",
    ]
    if before != after:
        raise ValueError("Corpus changed during the read-only preflight")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)
    print(
        json.dumps(
            {
                "cases": len(output["cases"]),
                "summary": output["summary"],
                "corpus_unchanged": True,
                "paid_model_calls": 0,
            },
            ensure_ascii=False,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "tests/eval/results/supermarket_live_50_v5_20261026.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; preserve prior artifacts")

    async def execute():
        try:
            await run(args)
        finally:
            await get_engine().dispose()

    asyncio.run(execute())


if __name__ == "__main__":
    main()
