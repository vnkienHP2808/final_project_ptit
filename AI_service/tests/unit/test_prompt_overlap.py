"""A prompt in use must not carry text copied from a test question (OVERFIT_AUDIT_20261211): an example written from a
question we measure on makes the measure say nothing about questions we have not seen.

Six consecutive words shared with any question of tests/eval fail, unless the pair is in KNOWN below. KNOWN is debt
found on 11/12, not permission: some entries are plain legal terms, others were written from a test and wait for the
holdout decision. Removing the text from the prompt makes the test ask for the entry to be removed too. A paraphrase
copies no run of words and escapes this check (intent_classify.v4 rewords gqa_016), so it does not replace review."""

import json
import re
from pathlib import Path

from app.modules.tax_qa.domain.legal_query import LEGAL_QUERY_RULE

ROOT = Path(__file__).resolve().parents[2]
RUN = 6
# The prompt files the running configuration renders (current_prompt_versions with the .env of 10/12, agent v8).
ACTIVE = ("query_rewrite.v19", "answer_with_citation.v19", "citation_support.v18", "agent_answer.v8", "agent_revise.v8",
          "agent_check.v1", "agent_tax_scope.v4", "intent_classify.v4", "clarify_question.v2", "missing_info.v1",
          "conversation.v2", "conversation_reply.v2", "agent_action_check.v2", "case_plan.v1", "web_lookup_query.v1",
          "product_classify.v1", "tax_alert_evaluate.v4", "tax_alert_verify.v1", "business_data_read.v2",
          # TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES (Báo cáo 9.123): the candidates for v4 / v19
          "query_rewrite.v20", "intent_classify.v5",
          # teacher questions round (Báo cáo 9.133)
          "agent_answer.v9", "agent_revise.v9", "agent_check.v2", "conversation.v3", "conversation_reply.v3",
          "clarify_question.v4",
          # agent_tax_scope v5 (Báo cáo 9.128): the law's words of each item from the model, not from a table
          "agent_tax_scope.v5",
          # v6 (Báo cáo 9.139): v4 and when the invoice is made
          "agent_tax_scope.v6",
          # v7 (22/12): a question on the rate or class of one item keeps only the area asked
          "agent_tax_scope.v7",
          # v10 (Báo cáo 9.151): missing only for what was asked, missing_related for the rest
          "agent_answer.v10", "agent_revise.v10")
FRAGMENTS = {"legal_query.v1": LEGAL_QUERY_RULE}
KNOWN = {
    # Plain legal or product terms that any question on the topic uses.
    ("query_rewrite.v19", "tính thuế thu nhập doanh nghiệp"),
    ("query_rewrite.v20", "tính thuế thu nhập doanh nghiệp"),
    ("query_rewrite.v19", "có được khấu trừ hết không"),
    ("missing_info.v1", "thuế giá trị gia tăng theo"),
    ("web_lookup_query.v1", "lệ phí trước bạ ô tô"),
    ("business_data_read.v2", "phần mềm quản lý bán hàng"),
    # Written from a test question (cit_2025_spotcheck, request_routing, accounting_multiturn, business_data):
    # kept until the holdout decides, see Báo cáo 9.120.
    ("query_rewrite.v19", "tối đa bao nhiêu phần trăm"),
    ("query_rewrite.v19", "ngưỡng doanh thu để chọn mức"),
    ("query_rewrite.v19", "hóa đơn và kê khai thuế"),
    ("query_rewrite.v19", "có được đưa vào chi phí"),
    ("business_data_read.v2", "nào mua nhiều nhất tháng 11"),
    ("business_data_read.v2", "từ 1 11 đến 14 11"),
    ("business_data_read.v2", "tháng 8 đến tháng 10 là"),
}


QUESTION_KEYS = {"query", "question", "text", "content", "message", "user", "prompt"}


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def questions(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in QUESTION_KEYS or isinstance(item, (dict, list)):
                yield from questions(item)
    elif isinstance(value, list):
        for item in value:
            yield from questions(item)


def question_runs():
    runs = set()
    for path in sorted((ROOT / "tests/eval").glob("*.json*")):
        if "result" in path.name or "audit" in path.name:
            continue
        raw = path.read_text(encoding="utf-8")
        try:
            jsonl = path.suffix == ".jsonl"
            rows = [json.loads(x) for x in raw.splitlines() if x.strip()] if jsonl else [json.loads(raw)]
        except json.JSONDecodeError:
            continue
        for text in questions(rows):
            w = words(text)
            runs.update(" ".join(w[i:i + RUN]) for i in range(len(w) - RUN + 1))
    return runs


def prompt_texts() -> dict[str, str]:
    texts = {name: (ROOT / "app/prompts" / f"{name}.md").read_text(encoding="utf-8") for name in ACTIVE}
    return {**texts, **FRAGMENTS}


def test_no_prompt_in_use_copies_a_run_of_words_from_a_test_question():
    runs = question_runs()
    assert len(runs) > 1000  # the eval files were read
    found, in_prompt = set(), set()
    for name, text in prompt_texts().items():
        for line in text.splitlines():
            w = words(line)
            line_runs = {" ".join(w[i:i + RUN]) for i in range(len(w) - RUN + 1)}
            found.update((name, run) for run in line_runs if run in runs)
            in_prompt.update((name, run) for run in line_runs)
    assert found - KNOWN == set(), "prompt text copied from a test question: write the example on another topic"
    # Checked against the prompts, not the questions: some eval files are local only (gitignored), so a fresh
    # checkout reads fewer questions and would otherwise report a KNOWN pair as gone.
    assert KNOWN - in_prompt == set(), "this text left the prompt: remove it from KNOWN"
