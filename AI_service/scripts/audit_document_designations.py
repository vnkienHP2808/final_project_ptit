"""Replay saved successful draft through rendering; no provider calls or DB writes."""

import hashlib
import json
import re
from pathlib import Path

from app.modules.tax_qa.domain.evidence_scope import evidence_scope_risks
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult, render_statement_answer


def main():
    source = Path("docs/verification/TARGETED_FORMULA_GUARD_FIXED_20261027.json")
    turn = json.loads(source.read_text(encoding="utf-8"))["turns"][0]
    response = turn["response"]
    contexts = {}
    for citation in response["citations"]:
        context = contexts.setdefault(citation["label"], {
            "label": citation["label"], "document_number": citation["document_number"],
            "document_title": citation["document_number"], "structure_path": citation["structure_path"],
            "content": "", "quote_choices": []})
        if citation["quote"] not in context["quote_choices"]:
            context["quote_choices"].append(citation["quote"])
        context["content"] = "\n".join(context["quote_choices"])
    items = {"claims": [], "caveats": []}
    for event in turn["traces"]:
        if event["node"] != "answer_evidence_binding":
            continue
        card = json.loads(event["output_excerpt"])
        assert card["attempt"] == 0
        evidence = []
        for binding in card["citations"]:
            citation = response["citations"][binding["citation_index"] - 1]
            assert hashlib.sha256(citation["quote"].encode()).hexdigest() == binding["quote_sha256"]
            evidence.append({"label": binding["label"], "quote_index":
                contexts[binding["label"]]["quote_choices"].index(citation["quote"]) + 1})
        items[card["surface"]].append((card["item_id"], {
            "text": re.sub(r"\[C\d+\]", "", card["text"]).strip(), "evidence": evidence}))
    draft = StatementAnswerResult.model_validate({
        "statements": [item for _, item in sorted(items["claims"])],
        "caveats": [item for _, item in sorted(items["caveats"])], "confidence": response["confidence"]})
    rendered = render_statement_answer(draft, list(contexts.values()))
    assert "Nghị định 19/VBHN-BTC" in response["answer"]
    assert "Nghị định 19/VBHN-BTC" not in rendered["answer"]
    assert rendered["answer"] == response["answer"].replace(
        "Nghị định 19/VBHN-BTC", "Văn bản hợp nhất 19/VBHN-BTC")
    assert rendered["caveats"] == response["caveats"]
    assert [(c["label"], c["quote"]) for c in rendered["citations"]] == [
        (c["label"], c["quote"]) for c in response["citations"]]
    assert evidence_scope_risks(response, list(contexts.values()))
    assert evidence_scope_risks(rendered, list(contexts.values())) == []
    output = Path("docs/verification/DOCUMENT_DESIGNATION_REPLAY_20261027.json")
    output.write_text(json.dumps({
        "source_artifact": str(source), "source_trace": response["trace_id"], "provider_calls": 0,
        "method": "Exact saved draft bindings and quote hashes replayed through rendering. "
                  "No new semantic checker/JEV run; old support certificate is not reused for changed text.",
        "before": response["answer"], "after": rendered["answer"],
        "caveats_unchanged": True, "selected_quotes_unchanged": True,
        "only_change": "Nghị định 19/VBHN-BTC -> Văn bản hợp nhất 19/VBHN-BTC",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"artifact": str(output), "provider_calls": 0, "only_designation_changed": True}))


if __name__ == "__main__":
    main()
