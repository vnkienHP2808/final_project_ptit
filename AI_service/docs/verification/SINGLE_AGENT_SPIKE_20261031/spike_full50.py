"""SPIKE 2 (throwaway, 31/10): one model researches and answers; an independent checker only gives feedback,
the same model revises once; code verifies. Not product code.

Spike 1 notes follow.

One answer model (MODEL_ANSWER) keeps the whole task in one line of thought: it lists the cases the sources treat
differently, asks for up to 2 searches per round (at most 2 rounds), then writes cited statements. Code checks each
citation is a real [C#][Q#] (the quote is inserted by code, verbatim) and that every money amount appears in the
question or the cited quotes. There is no LLM checker with the power to delete.

Initial context: the request units frozen from the g23 runs (same as the stage-retrieval diagnosis), so the rewrite
step is not paid here; its latency (about 3-7 s) is not in latency_s.
Run from AI_service: python <this file> 002 008 ... --out-dir DIR --cap 0.12
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import date
from dataclasses import replace
from pathlib import Path
from typing import ClassVar, Literal

sys.path.insert(0, ".")

from pydantic import BaseModel, ConfigDict  # noqa: E402

from app.bootstrap import get_embedding_service, get_jev_guard, get_retrieval_service  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.infrastructure.llm.gateway import LLMGateway  # noqa: E402
from app.infrastructure.persistence.database import get_engine  # noqa: E402
from app.modules.tax_qa.application.ports import TaxQADeps  # noqa: E402
from app.modules.tax_qa.domain.citations import source_quote_blocks_v2  # noqa: E402
from app.modules.tax_qa.domain.source_integrity import exclude_reviewed_rows  # noqa: E402
from app.modules.tax_qa.workflows.nodes import make_nodes  # noqa: E402
from app.modules.tax_qa.workflows.nodes.common import format_context  # noqa: E402
from app.modules.tax_qa.workflows.per_part import known_amounts  # noqa: E402
from app.shared.errors import IncompleteLegalContext  # noqa: E402
from app.shared.tracing import TraceContext  # noqa: E402
from app.tax_codes import ALL_CODES  # noqa: E402
from scripts.diagnose_stage_retrieval import RUNS, frozen_state  # noqa: E402

FULL50 = Path("docs/verification/SUPERMARKET_FULL50_20261030")

QUESTIONS = Path("tests/eval/supermarket_qa.v1.json")
MAX_ROUNDS = 2  # search rounds; a third call must answer
MAX_SEARCHES = 2  # per round
MAX_NEW_PER_ROUND = 3
EXTRA_TOKENS = 3000  # beyond max_context_tokens, for searched passages


class Ref(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str
    quote_index: int


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    case: str
    source: Ref | None


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str
    tax_type: Literal[ALL_CODES] | None


class Statement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str
    evidence: list[Ref]


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    statement: int
    supported: bool
    problem: str


class CheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    verdicts: list[Verdict]


CHECK_SYSTEM = """Bạn kiểm độc lập từng statement của một câu trả lời thuế/kế toán, chỉ đối chiếu với các câu nguồn mà
statement đó trích (in nguyên văn bên dưới). supported=false khi:
- câu nguồn không nói điều đó, hoặc nói khác (điều kiện, ngoại lệ, đối tượng, sắc thuế, số liệu, thời hạn);
- statement mở rộng quy tắc sang đối tượng, giao dịch hoặc sắc thuế mà câu nguồn không nêu;
- statement khẳng định tình huống của người dùng thuộc một trường hợp, trong khi câu hỏi và hồ sơ chưa cho dữ kiện
  đó. Statement dạng "Nếu/Trường hợp X thì Y" không khẳng định tình huống nên không phạm lỗi này.
problem: một câu ngắn nêu đúng lỗi; supported=true thì problem="". Không chấm phần câu trả lời còn thiếu.
Trả đúng một verdict cho mỗi statement."""


class AgentTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    cases: list[Case]
    searches: list[Search]
    statements: list[Statement]
    clarification: str | None
    missing: list[str]


SYSTEM = """Bạn là trợ lý thuế/kế toán cho doanh nghiệp Việt Nam. Bạn tự nghiên cứu rồi trả lời, CHỈ dựa trên NGUỒN.
Mỗi câu nguồn được đánh số [Q#] trong đoạn [C#]. Không dùng kiến thức ngoài NGUỒN.

Điền JSON theo thứ tự:
1. cases: các trường hợp mà NGUỒN quy định khác nhau (khác thủ tục, mức, điều kiện hoặc hệ quả) liên quan đến câu
   hỏi, cộng hệ quả của CÙNG giao dịch ở sắc thuế/nghĩa vụ khác (thuế GTGT, thuế TNDN, hóa đơn, kế toán) mà người
   dùng cần biết để xử lý đúng. Mỗi trường hợp ghi source [C#][Q#] nếu NGUỒN có câu nêu nó, nếu không thì null.
2. searches: phần câu hỏi hoặc trường hợp nào chưa có câu nguồn thì đề nghị tìm: query ngắn nêu điều khoản cần tìm,
   tax_type là mã sắc thuế của điều khoản đó hoặc null. Tối đa 2 truy vấn. Đã đủ nguồn hoặc hết lượt tìm thì [].
3. statements: câu trả lời, mỗi statement một ý, evidence là các [C#][Q#] chứng minh ĐÚNG ý đó.
   - Trả lời thẳng điều người dùng hỏi trước, rồi mới tới điều kiện, hồ sơ, hệ quả liên quan.
   - Dữ kiện của người dùng chưa đủ để biết tình huống thuộc trường hợp nào: viết từng trường hợp dạng
     "Nếu/Trường hợp … thì …"; không tự chọn trường hợp hộ người dùng.
   - Không gộp hai trường hợp có quy định khác nhau vào một statement.
   - Không nêu số tiền, mức, tỉ lệ, thời hạn nào không có trong câu nguồn được trích.
   - Khi đang còn tìm (searches khác []), statements có thể là bản nháp.
4. clarification: một câu hỏi lại người dùng CHỈ khi một dữ kiện chưa biết làm đổi kết luận chính và các trường hợp
   đã được nêu ở statements; nếu không thì null.
5. missing: phần của câu hỏi mà NGUỒN vẫn không có sau khi đã tìm; không có thì []."""


def numbered(chunks: list[dict]) -> list[dict]:
    return [{**c, "content": "\n".join(f"[Q{i}] {s}" for i, s in enumerate(c["quotes"], 1))} for c in chunks]


def entry(label: str, c) -> dict:
    content, _ = exclude_reviewed_rows(c.content)
    return {"label": label, "chunk_id": c.chunk_id, "document_number": c.document_number,
            "document_title": c.document_title, "structure_path": c.structure_path, "content": content,
            "context_role": c.context_role, "amends_document_number": c.amends_document_number,
            "token_count": c.token_count, "quotes": source_quote_blocks_v2(content)}


async def search(nodes, retrieval, settings, state, chunks, searches, room) -> tuple[list[dict], int, list]:
    lanes = [{"unit_id": f"S{i}", "request_quote": state["question"], "query": s.query + "\n" + state["question"],
              "fallback_query": s.query, "keywords": [], "tax_type": s.tax_type, "requested_kinds": []}
             for i, s in enumerate(searches[:MAX_SEARCHES], 1)]
    found = await nodes["retrieve"]({**state, "request_units": lanes})
    known = {c["chunk_id"] for c in chunks}
    added, log = [], []
    for seed in found.get("candidates", []):
        if len(added) >= MAX_NEW_PER_ROUND or seed.chunk_id in known:
            continue
        try:
            passages = await retrieval.expand_context([replace(seed, unit_ids=[])], room,
                                                      on_date=state.get("on_date"))
        except IncompleteLegalContext:
            log.append({"seed": seed.chunk_id, "skipped": "budget"})
            continue
        passages = [p for p in passages if p.chunk_id not in known]
        cost = sum(p.token_count for p in passages)
        if not passages or cost > room:
            log.append({"seed": seed.chunk_id, "skipped": "budget" if passages else "known"})
            continue
        room -= cost
        for p in passages:
            known.add(p.chunk_id)
            added.append(entry(f"C{len(chunks) + len(added) + 1}", p))
        log.append({"seed": seed.chunk_id, "added": [p.chunk_id for p in passages]})
    return added, room, log


def verify(turn: AgentTurn, chunks: list[dict], question: str) -> tuple[list[dict], list[dict]]:
    by_label = {c["label"]: c for c in chunks}
    kept, dropped = [], []
    for s in turn.statements:
        refs = [r for r in s.evidence
                if r.label in by_label and 1 <= r.quote_index <= len(by_label[r.label]["quotes"])]
        if not refs or len(refs) != len(s.evidence):
            dropped.append({"text": s.text, "reason": "citation_not_in_sources"})
            continue
        quotes = [by_label[r.label]["quotes"][r.quote_index - 1] for r in refs]
        if not known_amounts(s.text) <= known_amounts(question + "\n" + "\n".join(quotes)):
            dropped.append({"text": s.text, "reason": "amount_not_in_quotes"})
            continue
        kept.append({"text": s.text, "refs": [(r.label, r.quote_index) for r in refs], "quotes": quotes})
    return kept, dropped


def render(kept, turn, chunks) -> str:
    by_label = {c["label"]: c for c in chunks}
    lines = [s["text"] + " " + "".join(f"[{lab}]" for lab in dict.fromkeys(lab for lab, _ in s["refs"]))
             for s in kept]
    if turn.missing:
        lines.append("Nguồn trong kho chưa có: " + "; ".join(turn.missing))
    if turn.clarification:
        lines.append("Hỏi thêm: " + turn.clarification)
    used = dict.fromkeys(lab for s in kept for lab, _ in s["refs"])
    lines.append("Nguồn: " + "; ".join(f"[{lab}] {by_label[lab]['document_number']} {by_label[lab]['structure_path']}"
                                       for lab in used))
    return "\n\n".join(lines)


async def run_one(qid, question, check, deps, settings) -> dict:
    trace = TraceContext(flow="spike_single_agent")
    nodes = make_nodes(deps, trace)
    started = time.perf_counter()
    path = RUNS / f"retail_{qid}_g23.json"
    run = json.loads((path if path.exists() else FULL50 / f"retail_{qid}.json").read_text(encoding="utf-8"))
    try:
        state = frozen_state(run)
        live_rewrite = False
    except KeyError:
        # The stored run never got past the rewrite (001, 014, 029): run classify + rewrite for real, paid and timed.
        turn0 = run["turns"][0]
        state = {"question": question, "current_turn_id": "u1", "on_date": date(2026, 10, 26), "date_supplied": True,
                 "company_context": turn0["request"]["company_context"], "source_type": "legal", "history": [],
                 "retry_count": 0}
        for name in ("classify_intent", "rewrite_query"):
            state.update(await nodes[name](state))
            if state.get("response"):
                return {"id": qid, "query": question, "check": check, "live_rewrite": True,
                        "latency_s": round(time.perf_counter() - started, 1),
                        "usd": round(sum(e.estimated_cost for e in trace.events), 6), "llm_calls": 0,
                        "stopped_at": name, "answer": state["response"].get("answer") if isinstance(
                            state["response"], dict) else str(state["response"])}
        live_rewrite = True
    state.update(await nodes["retrieve"](state))
    state.update(await nodes["expand_context"](state))
    if state.get("response") or not state.get("context_chunks"):
        raise RuntimeError(f"{qid}: initial retrieval failed (DB/Redis down?); not paying the model for nothing")
    chunks =[{**c, "quotes": source_quote_blocks_v2(c["content"])} for c in state.get("context_chunks", [])]
    room = settings.max_context_tokens + EXTRA_TOKENS - sum(c.get("token_count") or len(c["content"]) // 3
                                                             for c in chunks)
    company = json.dumps(state.get("company_context", {}), ensure_ascii=False)
    turns, searches_log, previous = [], [], None
    for round_no in range(MAX_ROUNDS + 1):
        left = MAX_ROUNDS - round_no
        user = (f"Ngày áp dụng: {state['on_date']}\nHồ sơ doanh nghiệp: {company}\nCâu hỏi: {question}\n"
                f"Số lượt tìm còn lại: {left}" + (" (không còn lượt tìm: searches phải là [])" if not left else ""))
        if previous:
            user += ("\n\nBẢN NHÁP LƯỢT TRƯỚC CỦA BẠN (các trường hợp và truy vấn đã tìm; nguồn mới đã thêm vào cuối "
                     "NGUỒN):\n" + previous)
        user += "\n\nNGUỒN:\n" + format_context(numbered(chunks))
        turn = await deps.gateway.structured_completion("answer", SYSTEM, user, AgentTurn, trace=trace,
                                                        node_name="single_agent", prompt_version="spike1")
        turns.append(turn.model_dump())
        if not turn.searches or not left:
            break
        added, room, log = await search(nodes, deps.retrieval, settings, state, chunks, turn.searches, room)
        searches_log.append({"round": round_no + 1, "searches": [s.model_dump() for s in turn.searches],
                             "added": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in added],
                             "log": log})
        chunks.extend(added)
        previous = json.dumps({"cases": [c.model_dump() for c in turn.cases],
                               "searches_done": [s.model_dump() for s in turn.searches],
                               "found": [c["label"] for c in added] or "không thêm được đoạn mới"},
                              ensure_ascii=False)
    kept, dropped = verify(turn, chunks, question)
    # Independent checker: feedback only. The model that holds the whole task decides what to change, once.
    review = None
    if kept:
        listing = "\n\n".join(f"Statement {n}: {s['text']}\nCâu nguồn được trích:\n"
                              + "\n".join(f"- {q}" for q in s["quotes"]) for n, s in enumerate(kept, 1))
        verdicts = (await deps.gateway.structured_completion(
            "verify", CHECK_SYSTEM, f"Câu hỏi: {question}\nHồ sơ doanh nghiệp: {company}\n\n{listing}",
            CheckResult, trace=trace, node_name="spike_checker", prompt_version="spike2")).verdicts
        flags = [v for v in verdicts if not v.supported and 1 <= v.statement <= len(kept)]
        review = {"verdicts": [v.model_dump() for v in verdicts], "flagged": [kept[v.statement - 1]["text"]
                                                                               for v in flags], "revised": False}
        if flags:
            notes = "\n".join(f"- Statement {v.statement} «{kept[v.statement - 1]['text']}»: {v.problem}"
                              for v in flags)
            user = (f"Ngày áp dụng: {state['on_date']}\nHồ sơ doanh nghiệp: {company}\nCâu hỏi: {question}\n"
                    "Số lượt tìm còn lại: 0 (searches phải là [])\n\nBẢN TRẢ LỜI TRƯỚC CỦA BẠN:\n"
                    + json.dumps(turn.model_dump(), ensure_ascii=False)
                    + "\n\nGÓP Ý CỦA NGƯỜI KIỂM TRA ĐỘC LẬP (có thể đúng hoặc sai):\n" + notes
                    + "\nĐối chiếu lại với câu nguồn. Góp ý đúng thì sửa hoặc bỏ statement đó; góp ý sai (câu nguồn"
                    " thực sự nói vậy) thì giữ nguyên. Giữ các statement không bị góp ý.\n\nNGUỒN:\n"
                    + format_context(numbered(chunks)))
            turn = await deps.gateway.structured_completion("answer", SYSTEM, user, AgentTurn, trace=trace,
                                                            node_name="single_agent_revise",
                                                            prompt_version="spike2")
            turns.append(turn.model_dump())
            kept, dropped = verify(turn, chunks, question)
            review["revised"] = True
    return {"id": qid, "query": question, "check": check, "review": review, "live_rewrite": live_rewrite,
            "latency_s": round(time.perf_counter() - started, 1),
            "usd": round(sum(e.estimated_cost for e in trace.events), 6), "llm_calls": len(turns),
            "context": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in chunks],
            "searches": searches_log, "turns": turns, "dropped": dropped, "statements": kept,
            "answer": render(kept, turn, chunks)}


async def main(args) -> None:
    questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]}
    settings = get_settings()
    deps = TaxQADeps(LLMGateway(settings), get_retrieval_service(), settings, jev=get_jev_guard())
    await get_embedding_service().warmup()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    total = 0.0
    for qid in args.ids:
        out = args.out_dir / f"retail_{qid}.json"
        if out.exists():
            print(qid, "exists, skipped", flush=True)
            continue
        q = questions["retail_" + qid]
        try:
            result = await run_one(qid, q["query"], q["check"], deps, settings)
        except RuntimeError:
            raise  # initial retrieval failed: DB/Redis down, stop instead of paying for nothing
        except Exception as exc:  # noqa: BLE001 - one bad question must not stop the batch
            (args.out_dir / f"error_{qid}.txt").write_text(repr(exc), encoding="utf-8")
            print(qid, "ERROR", repr(exc)[:200], flush=True)
            continue
        total += result["usd"]
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        print(qid, f"calls={result['llm_calls']} kept={len(result.get('statements', []))} dropped={len(result.get('dropped', []))} stop={result.get('stopped_at')}",
              f"lat={result['latency_s']}s usd={result['usd']:.5f} total={total:.5f}", flush=True)
        if total >= args.cap:
            print("CAP REACHED")
            break
    await get_engine().dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--cap", type=float, default=0.12)
    asyncio.run(main(parser.parse_args()))
