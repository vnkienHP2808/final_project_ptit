"""Offline scorer: runs evaluate_cit on the CIT evaluation cases (20 base cases cit-01..20 plus 14 adversarial
phrasings cit-21..34 from the final review) against the seed rules (no model, no I/O)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.modules.calculators.domain.cit import evaluate_cit
from tests.unit.cit_rule_fixtures import rules

ROOT = Path(__file__).resolve().parents[2]
CASES_FILE = ROOT / "tests" / "eval" / "cit_calculator_cases.v1.json"
GROUPS = {"round", "odd", "threshold", "wording", "missing", "expert", "adversarial"}
BASE_CASES, ADVERSARIAL_CASES = 20, 14


def _load() -> dict:
    return json.loads(CASES_FILE.read_text(encoding="utf-8"))


def _cases() -> list[dict]:
    return _load()["cases"] if CASES_FILE.exists() else []


def test_case_file_shape():
    data = _load()
    cases = data["cases"]
    ids = [c["id"] for c in cases]
    assert data["version"] == 1 and data["tax_year_default"] == 2026
    assert len(cases) == BASE_CASES + ADVERSARIAL_CASES and len(set(ids)) == len(cases)
    assert sum(c["group"] != "adversarial" for c in cases) == BASE_CASES
    assert {c["group"] for c in cases} == GROUPS


def test_adversarial_cases_all_expect_a_refusal():
    adversarial = [c for c in _load()["cases"] if c["group"] == "adversarial"]
    assert len(adversarial) == ADVERSARIAL_CASES
    for case in adversarial:
        assert case["expected"]["status"] in {"missing_inputs", "needs_expert"}, case["id"]
        assert case["expected"]["amount"] is None, case["id"]


def test_every_fact_quote_is_in_the_question():
    for case in _load()["cases"]:
        for item in case["facts"]:
            assert item["quote"] in case["question"], case["id"]


@pytest.mark.parametrize("case", _cases(), ids=lambda c: c["id"])
def test_case_matches_calculator(case):
    expected = case["expected"]
    result = evaluate_cit(case["facts"], case.get("tax_year", 2026), rules())
    assert result.status == expected["status"]
    assert (None if result.rate is None else str(result.rate)) == expected["rate"]
    assert (None if result.amount is None else str(result.amount)) == expected["amount"]
    assert result.missing_fields == expected["missing_fields"]
    assert result.expert_reasons == expected["expert_reasons"]
    if "basis" in expected:
        assert result.basis == expected["basis"]
    if "warnings" in expected:
        assert result.warnings == expected["warnings"]


def test_baseline_script_refuses_without_confirm_paid():
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "eval_cit_llm_baseline.py")],
                          capture_output=True, text=True, cwd=ROOT, timeout=60)
    assert done.returncode == 2
    assert "--confirm-paid" in (done.stdout + done.stderr)


def _baseline():
    import importlib.util

    path = ROOT / "scripts" / "eval_cit_llm_baseline.py"
    spec = importlib.util.spec_from_file_location("eval_cit_llm_baseline", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _case(case_id: str) -> dict:
    return next(c for c in _load()["cases"] if c["id"] == case_id)


def test_baseline_scores_computed_case_correct():
    reply = {"answer": "Thuế suất 15%. Số thuế phải nộp là 75.000.000 đồng.", "status": "answered"}
    assert _baseline().score(_case("cit-01"), reply)["correct"] is True


def test_baseline_scores_wrong_amount_incorrect():
    reply = {"answer": "Thuế suất 15%. Số thuế là 80.000.000 đồng.", "status": "answered"}
    assert _baseline().score(_case("cit-01"), reply)["correct"] is False


def test_baseline_non_computed_case_printing_a_product_is_incorrect():
    case = _case("cit-15")  # expected missing_inputs, income 500 triệu
    bad = {"answer": "Thuế phải nộp là 75.000.000 đồng.", "status": "needs_clarification", "needs_expert": False}
    good = {"answer": "Bạn cho biết doanh thu năm 2025?", "status": "needs_clarification", "needs_expert": False}
    module = _baseline()
    assert module.score(case, bad)["correct"] is False
    assert module.score(case, good)["correct"] is True


def test_baseline_unreadable_answer_is_flagged_and_incorrect_for_computed_case():
    reply = {"answer": "Thuế khoảng 75tr đồng, thuế suất 15%.", "status": "answered"}
    scored = _baseline().score(_case("cit-01"), reply)
    assert scored["unreadable_amounts"] is True and scored["correct"] is False
