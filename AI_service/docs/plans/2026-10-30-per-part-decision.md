# Quyết định theo từng phần câu hỏi: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cho phép trả lời từng phần của câu hỏi nhiều phần, nêu điều đã xác định được khi còn thiếu dữ kiện, và áp quy định chung vào tình huống có khai báo và có kiểm, mà vẫn giữ 0 câu sai.

**Architecture:** Mọi thay đổi nằm sau cờ `TAX_QA_PER_PART_DECISION_ENABLED`, chọn prompt answer `v19` và support `v18`. Graph giữ nguyên node. Có một module thuần mới `workflows/per_part.py` làm ba việc: gán nhận định vào unit, loại nhận định vi phạm (code layers 1–2, unit thiếu nguồn), và ghép kết quả. Generation, checker và escalation chỉ gọi vào module đó.

**Tech Stack:** Python 3.12, Pydantic v2, LangGraph, pytest, respx, ruff. Lệnh chạy ở `C:\Đồ_án\final_project_ptit\AI_service` với `.venv/Scripts/python.exe`.

**Spec:** `docs/specs/2026-10-30-per-part-decision-design.md`. Đọc cả spec trước khi làm bất kỳ task nào.

## Global Constraints
- Không commit, không tạo nhánh, không push. Người dùng commit tay. Mỗi task kết thúc bằng việc liệt kê file đã sửa.
- Không gọi model trả phí. Mọi test dùng fake gateway hoặc respx. Không khởi động lại BE trên cổng 8000.
- Không sửa `.env`, `../backend`, `../frontend`, `../db`. Không đổi schema DB, không đổi API công khai (`app/entrypoints/schemas.py`, `docs/integration/openapi.json`).
- Cờ tắt thì hành vi y như hiện nay. Mọi test hiện có phải xanh mà không cần sửa kỳ vọng, trừ khi task nói rõ.
- Không đưa câu hỏi hay đáp án của `tests/eval/supermarket_qa.v1.json` vào prompt.
- Viết code theo phong cách xung quanh: comment ngắn giải thích lý do, tên tiếng Anh, chuỗi hiển thị tiếng Việt.
- Sau mỗi task: `.venv/Scripts/python.exe -m ruff check app tests` sạch, và `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider` xanh.

## Review Focus
1. **Câu không có request units** (đường cũ, `request_units` rỗng): per-part phải không làm gì, kết quả như cũ. Test ở Task 3.
2. **Lượt sau trả lời câu hỏi lại kèm theo câu đã trả lời một phần** (`status=answered` có `clarification`): task frame phải lưu `pending_field`, để lượt kế tiếp được hiểu là clarification. Test ở Task 6.
3. **Mọi unit đều thiếu nguồn**: vẫn ra `insufficient_evidence` và vẫn chạy tra cứu bổ sung có giới hạn như cũ. Không được biến thành answered rỗng. Test ở Task 6.
4. **Câu trả lời một unit `resolved` bình thường**: không thêm caveat, không đổi văn bản so với v18. Test ở Task 6.
5. **Model trả `unit_id` không tồn tại, hoặc thiếu `unit_id` khi có units**: lỗi schema có thông điệp chỉ rõ unit hợp lệ, không crash. Test ở Task 2.

---

### Task 1: Cờ, phiên bản prompt và cổng phiên bản

**Files:**
- Modify: `app/config.py` (cạnh `tax_qa_contextual_clarification_enabled`)
- Modify: `app/modules/tax_qa/workflows/nodes/__init__.py` (`current_prompt_versions`)
- Create: `app/prompts/answer_with_citation.v19.md` (chép từ v18; prompt sửa nội dung ở Task 4)
- Create: `app/prompts/citation_support.v18.md` (chép từ v17)
- Modify: mọi tập phiên bản có `"v18"` của answer, thêm `"v19"`; mọi tập có `"v17"` của support, thêm `"v18"`. Các file: `workflows/nodes/generation.py`, `workflows/nodes/verification.py`, `workflows/nodes/jev.py`, `workflows/nodes/understanding.py`. Hằng `CASE_VERSIONS` và `COMPACT_VERSIONS` trong `generation.py` thêm `"v19"`.
- Test: `tests/unit/test_per_part_decision.py` (file mới, dùng cho cả plan)

**Interfaces:**
- Produces: `Settings.tax_qa_per_part_decision_enabled: bool = False`. Khi bật cùng `tax_qa_case_resolution_enabled` và `tax_qa_latency_optimization_enabled`, `current_prompt_versions()` trả `answer="v19", support="v18", rewrite="v19"`. Khi bật cờ này thì cờ contextual clarification coi như bật, vì v19 bao gồm v18.

- [ ] **Step 1: Viết test hỏng**

```python
"""Per-part decisions (spec 2026-10-30): one outcome per request unit, then composed."""

from app.config import Settings
from app.modules.tax_qa.workflows.nodes import current_prompt_versions


def flags(**extra):
    return Settings(_env_file=None, tax_qa_case_resolution_enabled=True,
                    tax_qa_latency_optimization_enabled=True, **extra)


def test_flag_selects_answer_v19_and_support_v18():
    versions = current_prompt_versions(flags(tax_qa_per_part_decision_enabled=True))
    assert (versions.rewrite, versions.answer, versions.support) == ("v19", "v19", "v18")


def test_flag_off_keeps_current_versions():
    assert current_prompt_versions(flags()).answer == "v17"
    assert current_prompt_versions(flags(tax_qa_contextual_clarification_enabled=True)).answer == "v18"
    assert current_prompt_versions(flags()).support == "v17"


def test_every_version_gate_that_knows_v18_answer_knows_v19():
    import re
    from pathlib import Path
    root = Path(__file__).parents[2] / "app/modules/tax_qa/workflows/nodes"
    for path in root.glob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.search(r'answer.*\{[^}]*"v18"', line) and "v19" not in line:
                raise AssertionError(f"{path.name}: answer gate without v19: {line.strip()}")
            if re.search(r'support.*\{[^}]*"v17"', line) and '"v18"' not in line:
                raise AssertionError(f"{path.name}: support gate without v18: {line.strip()}")
```

- [ ] **Step 2: Chạy test, phải hỏng**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_per_part_decision.py -q -p no:cacheprovider`
Expected: FAIL (`tax_qa_per_part_decision_enabled` chưa có).

- [ ] **Step 3: Cài đặt**

`app/config.py`, ngay dưới `tax_qa_contextual_clarification_enabled`:
```python
    tax_qa_per_part_decision_enabled: bool = False  # answer v19/support v18: one outcome per request unit
```
`nodes/__init__.py`, trong nhánh `tax_qa_latency_optimization_enabled`:
```python
            if active_settings.tax_qa_per_part_decision_enabled:
                return replace(versions, rewrite="v19", answer="v19", support="v18")
            answer = "v18" if active_settings.tax_qa_contextual_clarification_enabled else "v17"
            return replace(versions, rewrite="v19", answer=answer, support="v17")
```
Tạo prompt bằng cách chép: `cp app/prompts/answer_with_citation.v18.md app/prompts/answer_with_citation.v19.md` và `cp app/prompts/citation_support.v17.md app/prompts/citation_support.v18.md`.

Thêm `"v19"` vào mọi tập phiên bản answer có `"v18"`, và `"v18"` vào mọi tập phiên bản support có `"v17"`. Tìm các tập đó bằng `grep -n '"v17"\|"v18"' app/modules/tax_qa/workflows/nodes/*.py`.
- Chỉ sửa các dòng so với `versions.answer`, `answer_version`, `deps.prompts.answer`, `CASE_VERSIONS`, `COMPACT_VERSIONS` (answer) hoặc `versions.support`, `support_version`, `deps.prompts.support` (support).
- Các tập của `versions.rewrite` giữ nguyên.
- Mọi so sánh `== "v17"` trên `support_version` (ví dụ chọn `source_quote_blocks_v2`, `CASE_INSTRUCTIONS.replace`, `compact=`) đổi thành `in {"v17", "v18"}`.
- `checker_clarification` (dòng có `versions.support == "v17"`) đổi tương tự.
- Mọi `versions.answer == "v18"` dùng để bật clarification (generation, verification, decision) đổi thành `in {"v18", "v19"}`.

- [ ] **Step 4: Chạy test, phải qua**

Run: `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider` và `.venv/Scripts/python.exe -m ruff check app tests`
Expected: tất cả PASS.

- [ ] **Step 5: Không commit.** Ghi danh sách file đã sửa vào báo cáo task.

---

### Task 2: Schema nhận định v19 (`unit_id`, `application`) và giữ ánh xạ nhận định→unit

**Files:**
- Modify: `app/modules/tax_qa/workflows/statement_answer.py` (`GroundedStatement`, `render_statement_answer`, `retain_statement_evidence`)
- Modify: `app/modules/tax_qa/workflows/case_resolution.py` (`bound_case_answer`)
- Modify: `app/modules/tax_qa/workflows/nodes/generation.py` (truyền `per_part=answer_version == "v19"`)
- Test: `tests/unit/test_per_part_decision.py`

**Interfaces:**
- Produces:
  - `class Application(BaseModel)`, fields `label: str`, `quote_index: int (ge=1)`, `case_quote: str (2..200)`, `reasoning: str (3..240)`.
  - `class PartStatement(GroundedStatement)`, fields `unit_id: str`, `application: Application | None = None`.
  - `bound_case_answer(state, *, clarify=False, per_part=False)`: khi `per_part=True` thì `statements`/`caveats` là `list[PartStatement]` và ép `clarify=True`.
  - `render_statement_answer` khi nhận định có `unit_id` thì thêm `answer["evidence_bindings"]["claim_units"]: list[str]`, song song với `bindings["claims"]` (mỗi claim sau khi tách câu một phần tử), và `answer["evidence_bindings"]["claim_applications"]: list[dict | None]` song song như vậy.
  - `retain_statement_evidence` giữ `claim_units`/`claim_applications` theo đúng `claim_ids` được giữ.

- [ ] **Step 1: Viết test hỏng** (nối vào `tests/unit/test_per_part_decision.py`)

```python
import pytest
from pydantic import ValidationError

from app.modules.tax_qa.workflows.case_resolution import bound_case_answer
from app.modules.tax_qa.workflows.statement_answer import render_statement_answer, retain_statement_evidence

LOSS = "Hàng hóa bị tổn thất không được bồi thường thì được khấu trừ thuế giá trị gia tăng đầu vào."
OTHER = "Thuế suất 10% áp dụng đối với hàng hóa, dịch vụ không thuộc trường hợp khác."
CHUNKS = [{"label": "C1", "chunk_id": "k1", "document_number": "18/VBHN-BTC", "structure_path": "Điều 14",
           "content": LOSS + " " + OTHER, "quote_choices": [LOSS, OTHER]}]


def part_state(**extra):
    return {"question": "Thực phẩm hết hạn phải tiêu hủy thì có được khấu trừ thuế GTGT đầu vào không?",
            "current_turn_id": "u1", "context_chunks": CHUNKS,
            "request_units": [{"unit_id": "U1", "request_quote": "có được khấu trừ thuế GTGT đầu vào không",
                               "application_intent": "apply_to_case"}], **extra}


def resolved_case():
    return {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 1}],
            "conditions": [], "reason": "Nguồn quy định hàng tổn thất không được bồi thường."}


def statement(**extra):
    return {"text": "Thực phẩm hết hạn phải tiêu hủy thuộc hàng hóa bị tổn thất không được bồi thường.",
            "evidence": [{"label": "C1", "quote_index": 1}], "unit_id": "U1",
            "application": {"label": "C1", "quote_index": 1, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
                            "reasoning": "Hàng hết hạn phải hủy là hàng hóa bị tổn thất."}, **extra}


def answer_payload(*statements):
    return {"statements": list(statements), "caveats": [], "confidence": .8, "insufficient_context": False,
            "needs_clarification": False, "missing_field": None, "clarification": None,
            "case_assessments": [resolved_case()]}


def test_v19_statement_with_valid_application_is_accepted():
    bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(statement()))


@pytest.mark.parametrize(("changes", "message"), [
    ({"unit_id": "U9"}, "unit_id"),
    ({"application": {"label": "C1", "quote_index": 1, "case_quote": "hàng nhập khẩu",
                      "reasoning": "Suy luận."}}, "case_quote"),
    ({"application": {"label": "C1", "quote_index": 2, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
                      "reasoning": "Suy luận."}}, "evidence"),
    ({"application": {"label": "C1", "quote_index": 1, "case_quote": "Thực phẩm hết hạn phải tiêu hủy",
                      "reasoning": "Được trừ 30% giá trị."}}, "number"),
])
def test_v19_rejects_bad_unit_or_application(changes, message):
    with pytest.raises(ValidationError, match=message):
        bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(statement(**changes)))


def test_v19_requires_unit_id_when_units_exist():
    body = statement()
    body.pop("unit_id")
    with pytest.raises(ValidationError):
        bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(body))


def test_claim_units_survive_render_and_pruning():
    result = bound_case_answer(part_state(), per_part=True).model_validate(answer_payload(
        statement(), statement(text="Doanh nghiệp được khấu trừ thuế GTGT đầu vào của hàng tổn thất này.",
                               application=None)))
    answer = render_statement_answer(result, CHUNKS)
    assert answer["evidence_bindings"]["claim_units"] == ["U1", "U1"]
    assert answer["evidence_bindings"]["claim_applications"][1] is None
    kept = retain_statement_evidence(answer, [2], [])
    assert kept["evidence_bindings"]["claim_units"] == ["U1"]
    assert kept["evidence_bindings"]["claim_applications"] == [None]
```

- [ ] **Step 2: Chạy test, phải hỏng.** Expected: FAIL (không có tham số `per_part`).

- [ ] **Step 3: Cài đặt**

`statement_answer.py`: thêm sau `GroundedStatement`.
```python
class Application(BaseModel):
    """How the user's situation falls under a general rule (spec 4.2); the checker judges it per claim."""
    label: str
    quote_index: int = Field(ge=1)
    case_quote: str = Field(min_length=2, max_length=200, description="Nguyên văn lời người dùng mô tả tình huống")
    reasoning: str = Field(min_length=3, max_length=240, description="Một câu: vì sao tình huống thuộc quy định")


class PartStatement(GroundedStatement):
    unit_id: str = Field(description="unit_id của phần câu hỏi mà nhận định trả lời")
    application: Application | None = None
```
Trong `render_statement_answer`, bên trong vòng `for claim in split_claims(text)`, với `key == "claims"` thì ghi thêm unit và application. Khởi tạo `bindings` có thêm `"claim_units": []` và `"claim_applications": []` **chỉ khi** nhận định đầu tiên có thuộc tính `unit_id`, để không đổi đầu ra v15–v18 (test cũ so sánh bindings):
```python
    per_part = any(hasattr(s, "unit_id") for s in result.statements)
    if per_part:
        bindings["claim_units"], bindings["claim_applications"] = [], []
    ...
            for claim in split_claims(text):
                bindings[key].append(indices)
                if per_part and key == "claims":
                    bindings["claim_units"].append(item.unit_id)
                    bindings["claim_applications"].append(item.application.model_dump() if item.application else None)
```
`retain_statement_evidence`: sau khi tính `new_bindings`, thêm:
```python
    for extra in ("claim_units", "claim_applications"):
        if extra in bindings:
            new_bindings[extra] = [bindings[extra][n - 1] for n in claim_ids]
```
Lưu ý: vòng remap index ở cuối hàm chỉ chạy trên `"claims"`/`"caveats"`. Hãy giữ `claim_units` và `claim_applications` ra khỏi phép remap index: ghép chúng vào dict trả về sau phép remap.

`case_resolution.py`, `bound_case_answer(state, *, clarify=False, per_part=False)`:
- `clarify = clarify or per_part`.
- Nếu `per_part` thì `statements: list[PartStatement] = Field(default_factory=list)` và `caveats: list[PartStatement] = Field(default_factory=list)`.
- Thêm validator `after` tên `valid_parts`, chạy khi `per_part`:
```python
        if per_part:
            @model_validator(mode="after")
            def valid_parts(self):
                units = {u["unit_id"] for u in state.get("request_units", [])}
                users = [t for k, t in fact_sources(state).items() if k.startswith(("user:", "company:"))]
                for n, item in enumerate([*self.statements, *self.caveats], 1):
                    if units and item.unit_id not in units:
                        raise ValueError(f"statement {n}: unit_id must be one of {sorted(units)}")
                    app = item.application
                    if app is None:
                        continue
                    if (app.label, app.quote_index) not in {(e.label, e.quote_index) for e in item.evidence}:
                        raise ValueError(f"statement {n}: application rule must be one of its own evidence quotes")
                    if not any(app.case_quote in text for text in users):
                        raise ValueError(f"statement {n}: application case_quote must be verbatim USER/company text")
                    allowed = " ".join([app.case_quote, *users])
                    if any(d not in allowed for d in re.findall(r"\d+(?:[.,]\d+)*", app.reasoning)):
                        raise ValueError(f"statement {n}: application reasoning adds a number not in the case")
                return self
```
Import `PartStatement` từ `statement_answer`.

`generation.py`: lời gọi `bound_case_answer(case_state, clarify=answer_version == "v18")` đổi thành `bound_case_answer(case_state, clarify=answer_version == "v18", per_part=answer_version == "v19")`.

- [ ] **Step 4: Chạy test.** Run: `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider`. Expected: PASS hết, kể cả test cũ của `render_statement_answer`.

- [ ] **Step 5: Không commit.** Liệt kê file.

---

### Task 3: Module `per_part.py`: lớp kiểm code 1–2 và trạng thái từng phần

**Files:**
- Create: `app/modules/tax_qa/workflows/per_part.py`
- Test: `tests/unit/test_per_part_decision.py`

**Interfaces:**
- Consumes: answer dict đã render (Task 2), có `evidence_bindings.claim_units`, `case_assessments` (định dạng `CaseAssessment.model_dump()` có `quote` đã resolve), `citations` (mỗi phần tử có `label`, `quote`).
- Produces:
```python
VALUE_FIELDS: frozenset[str]  # re-export từ case_resolution.VALUE_FIELDS
def unit_outcomes(checks: list[dict]) -> dict[str, str]
    # unit_id -> "answered" | "no_source" | "asks"; resolved/not_required -> answered, source_missing -> no_source,
    # missing_facts -> asks
def violating_claims(answer: dict, checks: list[dict]) -> dict[int, str]
    # claim id (1-based) -> reason; reasons: "unit_source_missing", "selects_unknown_branch",
    # "amount_with_unknown_value"; empty dict when answer has no claim_units (legacy path)
def no_source_caveats(answer: dict, checks: list[dict], request_units: list[dict]) -> list[str]
    # one caveat per unit that is no_source, or answered but has no remaining claim (when claim_units exist)
```

- [ ] **Step 1: Viết test hỏng**

```python
from app.modules.tax_qa.workflows.per_part import no_source_caveats, unit_outcomes, violating_claims

BRANCH = "Sản phẩm chưa chế biến hoặc chỉ qua sơ chế thông thường áp dụng thuế suất 5%."


def rendered(claims, units, cited):
    """A rendered v19 answer: one citation per claim, claim i cites citations[i-1]."""
    return {"answer": "\n\n".join(c + " [C1]" for c in claims),
            "citations": [{"label": "C1", "quote": q} for q in cited],
            "evidence_bindings": {"claims": [[i] for i in range(1, len(claims) + 1)], "caveats": [],
                                  "claim_units": units, "claim_applications": [None] * len(claims)}}


def check(unit, status, unknown=None):
    conditions = [{"field": unknown[0], "state": "unknown", "label": "C1", "quote": unknown[1], "facts": [],
                   "reason": "Chưa biết."}] if unknown else []
    return {"unit_id": unit, "status": status, "rule_evidence": [], "conditions": conditions, "reason": "x x"}


def test_unit_outcomes_map_each_status():
    checks = [check("U1", "resolved"), check("U2", "source_missing"), check("U3", "missing_facts", ("x", BRANCH))]
    assert unit_outcomes(checks) == {"U1": "answered", "U2": "no_source", "U3": "asks"}


def test_claim_citing_the_unknown_branch_sentence_is_dropped():
    answer = rendered(["Trà xanh chịu thuế suất 5%.", "Thuế GTGT tính trên giá bán."], ["U1", "U1"], [BRANCH, OTHER])
    reasons = violating_claims(answer, [check("U1", "missing_facts", ("product_form", BRANCH))])
    assert reasons == {1: "selects_unknown_branch"}


def test_amount_is_dropped_when_a_value_fact_is_unknown_but_a_rate_is_kept():
    answer = rendered(["Thuế suất là 15%.", "Số thuế phải nộp là 75.000.000 đồng."], ["U1", "U1"], [OTHER, OTHER])
    reasons = violating_claims(answer, [check("U1", "missing_facts", ("taxable_income", LOSS))])
    assert reasons == {2: "amount_with_unknown_value"}


def test_claims_of_a_source_missing_unit_are_dropped_and_others_kept():
    answer = rendered(["Phải lập hóa đơn.", "Chi phí được trừ."], ["U1", "U2"], [OTHER, OTHER])
    assert violating_claims(answer, [check("U1", "resolved"), check("U2", "source_missing")]) == {
        2: "unit_source_missing"}


def test_legacy_answer_without_claim_units_is_untouched():
    answer = rendered(["Phải lập hóa đơn."], ["U1"], [OTHER])
    del answer["evidence_bindings"]["claim_units"]
    assert violating_claims(answer, [check("U1", "source_missing")]) == {}


def test_no_source_caveat_names_the_users_request():
    units = [{"unit_id": "U1", "request_quote": "hóa đơn thế nào"},
             {"unit_id": "U2", "request_quote": "chi phí TNDN ra sao"}]
    answer = rendered(["Phải lập hóa đơn."], ["U1"], [OTHER])
    caveats = no_source_caveats(answer, [check("U1", "resolved"), check("U2", "source_missing")], units)
    assert caveats == ["Chưa đủ căn cứ trong kho để trả lời phần «chi phí TNDN ra sao»."]
```

- [ ] **Step 2: Chạy, phải hỏng** (module chưa có).

- [ ] **Step 3: Cài đặt** `app/modules/tax_qa/workflows/per_part.py`

```python
"""One outcome per request unit (spec 2026-10-30 §3): a unit without a source or still missing a fact no longer
discards the units that are answered. Pure functions over a rendered v19 answer and its case checks."""

from app.modules.tax_qa.domain.citations import normalize, split_claims
from app.modules.tax_qa.workflows.case_resolution import VALUE_FIELDS
from app.shared.money import scan_amounts

OUTCOME = {"resolved": "answered", "not_required": "answered", "source_missing": "no_source",
           "missing_facts": "asks"}


def unit_outcomes(checks: list[dict]) -> dict[str, str]:
    return {c["unit_id"]: OUTCOME[c["status"]] for c in checks}


def violating_claims(answer: dict, checks: list[dict]) -> dict[int, str]:
    """Claims code removes without asking a model: a claim of a unit without a source, a claim that cites the very
    sentence of a branch whose deciding fact is unknown (it would pick that branch), and a money amount while a
    value it depends on is unknown (layers 1–2)."""
    bindings = answer.get("evidence_bindings") or {}
    units = bindings.get("claim_units")
    if units is None:
        return {}
    by_unit = {c["unit_id"]: c for c in checks}
    citations = answer.get("citations", [])
    reasons: dict[int, str] = {}
    for n, (claim, unit, refs) in enumerate(zip(split_claims(answer.get("answer", "")), units,
                                                bindings.get("claims", []), strict=False), 1):
        check = by_unit.get(unit)
        if check is None:
            continue
        if check["status"] == "source_missing":
            reasons[n] = "unit_source_missing"
            continue
        unknown = [c for c in check.get("conditions", []) if c.get("state") == "unknown"]
        if not unknown:
            continue
        branch_quotes = {(c["label"], normalize(c["quote"])) for c in unknown}
        cited = {(citations[i - 1]["label"], normalize(citations[i - 1].get("quote", "")))
                 for i in refs if 1 <= i <= len(citations)}
        if cited & branch_quotes:
            reasons[n] = "selects_unknown_branch"
        elif {c["field"] for c in unknown} & VALUE_FIELDS:
            amounts = scan_amounts(claim)
            if amounts is None or amounts:
                reasons[n] = "amount_with_unknown_value"
    return reasons


def no_source_caveats(answer: dict, checks: list[dict], request_units: list[dict]) -> list[str]:
    quotes = {u["unit_id"]: " ".join(u.get("request_quote", "").split()) for u in request_units}
    units = (answer.get("evidence_bindings") or {}).get("claim_units")
    remaining = set(units or [])
    caveats = []
    for check in checks:
        outcome = OUTCOME[check["status"]]
        if outcome == "no_source" or (outcome == "answered" and units is not None
                                      and check["unit_id"] not in remaining):
            caveats.append(f"Chưa đủ căn cứ trong kho để trả lời phần «{quotes.get(check['unit_id'], '')}».")
    return caveats
```
Nếu `normalize` không nằm trong `domain/citations.py` thì tìm hàm đó bằng `grep -rn "def normalize" app/modules/tax_qa/domain` và import đúng chỗ. `nodes/common.py` có dùng `normalize`; xem import ở đầu file đó.

- [ ] **Step 4: Chạy test, phải qua.**
- [ ] **Step 5: Không commit.** Liệt kê file.

---

### Task 4: Generation v19: không xóa nhận định, nới luật case, prompt mới

**Files:**
- Modify: `app/modules/tax_qa/workflows/case_resolution.py` (`derive_decision`, `valid_case` trong `bound_case_answer`)
- Modify: `app/modules/tax_qa/workflows/nodes/generation.py`
- Modify: `app/modules/tax_qa/domain/clarification.py` (thêm `PER_PART_ANSWER_STYLE`)
- Modify: `app/modules/tax_qa/workflows/case_resolution.py` (thêm `PER_PART_CASE_INSTRUCTIONS`)
- Modify: `app/prompts/answer_with_citation.v19.md`
- Test: `tests/unit/test_per_part_decision.py`

**Interfaces:**
- Consumes: `violating_claims` (Task 3), `retain_statement_evidence` (Task 2), `checked_clarification` (đã có).
- Produces: answer dict v19 sau generation:
  - có nhận định còn lại và có unit asks ⇒ `needs_clarification=False`, `pending_field=<field>`, `clarification_view=<view or None>`;
  - không còn nhận định và có unit asks ⇒ `needs_clarification=True` (như v18);
  - mọi unit `source_missing` ⇒ `insufficient_context=True` (như cũ);
  - luôn có `case_assessments` và `dropped_claims: dict[int, str]` (dùng cho trace).

- [ ] **Step 1: Viết test hỏng**

```python
from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
from tests.unit.test_tax_qa_graph import base_gateway, deps

RATE15 = "Doanh nghiệp có tổng doanh thu năm trước liền kề không quá 3 tỷ đồng áp dụng thuế suất 15%."
FORMULA = "Thuế thu nhập doanh nghiệp phải nộp bằng thu nhập tính thuế nhân với thuế suất."
CIT = [{"label": "C1", "chunk_id": "c1", "document_number": "67/2025/QH15", "structure_path": "Điều 10",
        "content": RATE15 + " " + FORMULA, "quote_choices": [RATE15, FORMULA]}]


def cit_state():
    question = ("Doanh thu năm 2025 là 2,5 tỷ đồng. Ước tính thuế TNDN năm 2026 phải nộp bao nhiêu?")
    return {"question": question, "current_turn_id": "u1", "context_chunks": CIT, "retry_count": 0,
            "request_units": [{"unit_id": "U1", "request_quote": "thuế TNDN năm 2026 phải nộp bao nhiêu",
                               "application_intent": "apply_to_case"}], "on_date": __import__("datetime").date(2026, 10, 26)}


def cit_raw():
    return {"case_assessments": [{"unit_id": "U1", "status": "missing_facts",
                "rule_evidence": [{"label": "C1", "quote_index": 1}],
                "conditions": [{"label": "C1", "quote_index": 2, "field": "taxable_income", "state": "unknown",
                                "facts": [], "reason": "Chưa biết thu nhập tính thuế."}],
                "reason": "Thiếu thu nhập tính thuế."}],
            "insufficient_context": False, "needs_clarification": True, "missing_field": "taxable_income",
            "clarification": {"question": "Thu nhập tính thuế năm 2026 của công ty là bao nhiêu?",
                              "asked_about_quote": "thuế TNDN năm 2026", "options": []},
            "statements": [
                {"text": "Doanh thu năm trước 2,5 tỷ đồng không quá 3 tỷ đồng nên thuế suất là 15%.",
                 "evidence": [{"label": "C1", "quote_index": 1}], "unit_id": "U1", "application": None},
                {"text": "Số thuế phải nộp là 75.000.000 đồng.",
                 "evidence": [{"label": "C1", "quote_index": 1}], "unit_id": "U1", "application": None}],
            "caveats": [], "confidence": .6}


async def test_v19_keeps_what_is_known_and_asks_for_the_missing_value():
    d = deps(base_gateway(answer=cit_raw()), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    answer = (await generation_nodes(d, None)["generate_with_citation"](cit_state()))["answer"]
    assert not answer["needs_clarification"] and answer["pending_field"] == "taxable_income"
    assert "15%" in answer["answer"] and "75.000.000" not in answer["answer"]
    assert answer["dropped_claims"] == {2: "amount_with_unknown_value"}
    assert answer["clarification_view"]["question"].startswith("Thu nhập tính thuế")


async def test_v19_one_source_missing_unit_does_not_force_insufficient_context():
    raw = cit_raw()
    raw["case_assessments"] = [
        {"unit_id": "U1", "status": "resolved", "rule_evidence": [{"label": "C1", "quote_index": 2}],
         "conditions": [], "reason": "Công thức có nguồn."},
        {"unit_id": "U2", "status": "source_missing", "rule_evidence": [], "conditions": [],
         "reason": "Không có nguồn."}]
    raw.update(needs_clarification=False, missing_field=None, clarification=None)
    raw["statements"] = [{"text": "Thuế phải nộp bằng thu nhập tính thuế nhân thuế suất.",
                          "evidence": [{"label": "C1", "quote_index": 2}], "unit_id": "U1", "application": None}]
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "hồ sơ gì", "application_intent": "general_rule"})
    d = deps(base_gateway(answer=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    answer = (await generation_nodes(d, None)["generate_with_citation"](state))["answer"]
    assert not answer["insufficient_context"] and answer["answer"]


async def test_v18_still_clears_statements_when_asking():
    raw = cit_raw()
    for s in raw["statements"]:
        s.pop("unit_id"), s.pop("application")
    d = deps(base_gateway(answer=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v18", support="v17")
    answer = (await generation_nodes(d, None)["generate_with_citation"](cit_state()))["answer"]
    assert answer["needs_clarification"] and not answer["answer"]
```

- [ ] **Step 2: Chạy, phải hỏng.**

- [ ] **Step 3: Cài đặt**

`case_resolution.py`, trong `bound_case_answer`:
- `derive_decision`: khi `per_part` thì **không** đặt `statements=[]`/`caveats=[]`. Chỉ đặt `needs_clarification=True, missing_field=unknown[0]` như cũ.
```python
                value.update(needs_clarification=True, missing_field=unknown[0],
                             **({} if per_part else {"statements": [], "caveats": []}))
```
- `valid_case`: dòng `if any(c.status == "source_missing" ...) and not self.insufficient_context:` đổi thành:
```python
            missing_source = [c.status == "source_missing" for c in self.case_assessments]
            if (all(missing_source) if per_part else any(missing_source)) and not self.insufficient_context:
                raise ValueError("source_missing must use insufficient_context, never a confident conclusion"
                                 + (" (every unit lacks a source)" if per_part else ""))
```
- Với `per_part`, nhận định của unit `source_missing` không gây lỗi schema; Task 3 sẽ loại chúng.

`clarification.py`, thêm sau `CASE_ANSWER_STYLE`:
```python
# answer v19 (spec 2026-10-30 §3.1): what is already determined is stated; only what depends on the unknown fact
# is withheld and asked for. Code drops a claim that cites the unknown branch's own sentence or states an amount.
PER_PART_ANSWER_STYLE = """
Mỗi statement ghi unit_id của phần câu hỏi nó trả lời. Đánh giá và trả lời từng phần riêng:
- phần đủ nguồn: trả lời đầy đủ, có nguồn;
- phần thiếu nguồn (source_missing): không viết statement cho phần đó;
- phần còn condition unknown: vẫn viết statement cho quy tắc chung, công thức và kết luận chỉ dựa vào dữ kiện
  đã biết (ví dụ mức thuế suất xác định từ doanh thu đã có), không viết kết luận phụ thuộc dữ kiện chưa biết,
  không chọn nhánh của condition unknown và không tính số tiền khi còn thiếu số liệu; needs_clarification=true,
  missing_field và clarification hỏi đúng dữ kiện đó.
Một phần thiếu nguồn hoặc thiếu dữ kiện không làm bỏ các phần khác.
"""
```
`case_resolution.py`, thêm:
```python
# v19 replaces the over-broad "never use one concept to prove another" (it stopped applying a general rule to the
# user's situation, 30/10: 6 of 13 wrong refusals) with explicit, checked subsumption (spec 2026-10-30 §4).
PER_PART_CASE_INSTRUCTIONS = CASE_INSTRUCTIONS.replace(
    "không viện dẫn\nđiều về một khái niệm để chứng minh khái niệm khác.",
    "không đồng nhất các khái niệm pháp lý khác nhau.") + """
Được xếp tình huống của USER vào một khái niệm/quy tắc chung của nguồn khi tình huống có đủ mọi dấu hiệu
của khái niệm đó; khi đó statement có application: label/quote_index của câu quy định (phải nằm trong evidence),
case_quote nguyên văn lời USER mô tả tình huống, reasoning một câu vì sao đủ dấu hiệu. Dấu hiệu nào chưa biết
là condition unknown, phải hỏi, không đoán. Statement không áp quy định vào tình huống thì application=null.
"""
```
Trước khi viết `replace`, mở `CASE_INSTRUCTIONS` để copy **chính xác** đoạn "không viện dẫn … khái niệm khác." kèm cả xuống dòng, rồi thêm một assert ở module level để chuỗi thay thế chắc chắn có tác dụng:
```python
assert PER_PART_CASE_INSTRUCTIONS != CASE_INSTRUCTIONS + PER_PART_CASE_INSTRUCTIONS.split(CASE_INSTRUCTIONS)[-1]
```
Nếu viết assert này gây khó đọc thì thay bằng một test: `assert "chứng minh khái niệm khác" not in PER_PART_CASE_INSTRUCTIONS`.

`generation.py`:
- Khi `answer_version == "v19"` thì dùng `PER_PART_CASE_INSTRUCTIONS` (vẫn `.replace("CASE_UNITS", "request_units trong ngữ cảnh")`) và thêm `PER_PART_ANSWER_STYLE` sau `CASE_ANSWER_STYLE`, cùng `CASE_CLARIFICATION_GUIDE`.
- Dòng `if answer_version in CASE_VERSIONS and result.needs_clarification:` (xóa statements) đổi thành `if answer_version in {"v16", "v17", "v18"} and result.needs_clarification:`.
- Sau khi `answer` được render, và **trước** đoạn ghi `case_assessments`/trace, thêm:
```python
        if answer_version == "v19":
            answer["case_assessments"] = [c.model_dump() for c in resolved_assessments(
                result.case_assessments, case_state)]
            dropped = violating_claims(answer, answer["case_assessments"])
            claims = split_claims(answer.get("answer", ""))
            if dropped:
                answer = retain_statement_evidence(answer, [n for n in range(1, len(claims) + 1) if n not in dropped],
                                                   list(range(1, len(answer.get("caveats", [])) + 1)))
            answer["dropped_claims"] = dropped
            if result.needs_clarification and answer.get("answer", "").strip():
                # Something is answered: deliver it, and carry the question for the unit still missing a fact.
                answer.update(needs_clarification=False, pending_field=result.missing_field)
            if trace is not None and dropped:
                trace.record("per_part_dropped_claims", time.perf_counter(), prompt_version=answer_version,
                             output_excerpt=json.dumps({str(k): v for k, v in dropped.items()}))
```
- Khối `if answer_version in {"v18", "v19"} and result.needs_clarification:` (tính `clarification_view`) phải chạy sau khối trên, nhưng điều kiện dùng `result.needs_clarification` (quyết định gốc của model), để `clarification_view` vẫn được tính khi câu trả lời có phần trả lời.
- Khối `if answer_version in CASE_VERSIONS: answer["case_assessments"] = ...` không gán lại khi v19, vì đã gán ở trên. Dùng `if answer_version in CASE_VERSIONS and "case_assessments" not in answer:`.
- Import: `from app.modules.tax_qa.workflows.per_part import violating_claims`, `from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence`, `split_claims` từ `domain.citations`, và `PER_PART_CASE_INSTRUCTIONS`, `PER_PART_ANSWER_STYLE`.

`answer_with_citation.v19.md`: sửa đoạn "Nếu không đủ nguồn cho câu trả lời, insufficient_context=true …" thành:
```
Nếu không phần nào của câu hỏi có đủ nguồn, insufficient_context=true và statements=[],
caveats=[]. Nếu chỉ một số phần thiếu nguồn, vẫn trả lời các phần có nguồn; phần thiếu
nguồn không có statement. Nếu thiếu dữ kiện quyết định, needs_clarification=true và chọn
đúng missing_field; các phần khác và điều đã xác định được vẫn có statement.
```
Đồng thời câu "Với apply_to_case, phải xác định được nhánh áp dụng; còn thiếu dữ kiện quyết định thì hỏi đúng missing_field." giữ nguyên.

- [ ] **Step 4: Chạy toàn bộ test, phải qua.**
- [ ] **Step 5: Không commit.** Liệt kê file.

---

### Task 5: Checker v18: cờ `depends_on_unknown`, `application_valid`, giới hạn kích thước schema

**Files:**
- Modify: `app/modules/tax_qa/workflows/unit_support.py`
- Modify: `app/modules/tax_qa/workflows/nodes/verification.py` (`check_support`: dùng schema v18 và thêm dòng prompt)
- Test: `tests/unit/test_per_part_decision.py`

**Interfaces:**
- Produces: `unit_support_schema(claim_bindings, caveat_bindings, source_labels, *, part_flags: bool = False)`. Khi `part_flags=True`, `claim_evidence` là `list[PartVerdict]` với:
  - `depends_on_unknown: bool`;
  - `application_valid: bool | None`.

  `UnitProviderSupport.unsupported_claims` coi `depends_on_unknown is True` hoặc `application_valid is False` là không đạt.

- [ ] **Step 1: Viết test hỏng**

```python
from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.workflows.unit_support import unit_support_schema


def verdicts(**flags):
    return {"claim_evidence": [{"item_id": 1, "supported": True, "citation_indices": [1], "reason": "", **flags}],
            "caveat_evidence": [], "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": []}


@pytest.mark.parametrize("flags", [{"depends_on_unknown": True, "application_valid": None},
                                   {"depends_on_unknown": False, "application_valid": False}])
def test_flagged_claim_counts_as_unsupported(flags):
    schema = unit_support_schema(((1,),), (), ("C1",), part_flags=True)
    assert schema.model_validate(verdicts(**flags)).unsupported_claims == [1]


def test_unflagged_claim_stays_supported():
    schema = unit_support_schema(((1,),), (), ("C1",), part_flags=True)
    assert schema.model_validate(verdicts(depends_on_unknown=False, application_valid=None)).unsupported_claims == []


def schema_size(schema):
    wire = response_format_for(schema)["json_schema"]["schema"]

    def walk(node, depth=0):
        if isinstance(node, dict):
            props = len(node.get("properties", {}))
            children = [walk(v, depth + 1) for v in node.values()]
            return props + sum(c[0] for c in children), max([depth, *(c[1] for c in children)])
        if isinstance(node, list):
            children = [walk(v, depth + 1) for v in node]
            return sum(c[0] for c in children), max([depth, *(c[1] for c in children)])
        return 0, depth
    return walk(wire)


def test_part_flags_keep_the_checker_schema_small():
    # Anthropic rejected the v17 checker schema as "compiled grammar is too large" (30/10): new checks are flat
    # booleans on the existing verdict, never new nested structures.
    before = schema_size(unit_support_schema(((1,), (2,)), ((1,),), ("C1", "C2")))
    after = schema_size(unit_support_schema(((1,), (2,)), ((1,),), ("C1", "C2"), part_flags=True))
    assert after[0] - before[0] <= 4 and after[1] == before[1]
```

- [ ] **Step 2: Chạy, phải hỏng.**

- [ ] **Step 3: Cài đặt** `unit_support.py`

```python
class PartVerdict(ReasonedVerdict):
    depends_on_unknown: bool = Field(default=False, description="true nếu ý dựa vào dữ kiện còn unknown")
    application_valid: bool | None = Field(default=None, description=
        "Chỉ cho ý có application: tình huống đủ mọi dấu hiệu, không bị ngoại lệ loại ra, đúng sắc thuế/đối tượng")
```
`UnitProviderSupport.unsupported_claims` thêm:
```python
            | {v.item_id for v in self.claim_evidence
               if getattr(v, "depends_on_unknown", False) or getattr(v, "application_valid", None) is False}
```
`unit_support_schema(..., *, part_flags=False)`: khi `part_flags` thì truyền vào `create_model` thêm `claim_evidence=(list[PartVerdict], ...)`. `create_model` nhận field override qua kwargs. Field `caveat_evidence` giữ `ReasonedVerdict`.

Kiểm tra lại `valid_bindings`: nó đòi `reason` khi `not verdict.supported`. Với cờ, `supported` vẫn có thể là true; `to_workflow_result` đã tính `supported` cuối cùng theo `failed`. Không đổi gì ở đây.

`verification.py` `check_support`: chỗ chọn `factory`, khi `support_version == "v18"` thì gọi `unit_support_schema(..., part_flags=True)`, và nối thêm vào `system`:
```python
                if support_version == "v18":
                    system += ("\nVới mỗi claim_evidence: depends_on_unknown=true nếu ý dựa vào dữ kiện của một "
                               "condition unknown trong case_checks (quy tắc chung/công thức/kết luận từ dữ kiện "
                               "đã biết là false). application_valid chỉ cho ý có APPLICATION trong evidence_cards: "
                               "true khi tình huống đủ mọi dấu hiệu của quy định, không bị ngoại lệ trong nguồn "
                               "loại ra, đúng sắc thuế và đối tượng; false nếu không; null nếu ý không có application.")
```
Đưa application vào thứ checker đọc: `statement_evidence_cards(answer)` nằm trong `domain/evidence.py`. Với answer có `evidence_bindings.claim_applications`, thêm `"application": claim_applications[item_id-1]` vào card của surface `claims`, sau khi gọi `evidence_cards`, trong `check_support` ngay trước `render_prompt`. Không sửa `domain/evidence.py`.

- [ ] **Step 4: Chạy toàn bộ test, phải qua.**
- [ ] **Step 5: Không commit.** Liệt kê file.

---

### Task 6: Gate checker và hiển thị kết quả ghép

**Files:**
- Modify: `app/modules/tax_qa/workflows/nodes/verification.py` (`gate_case`)
- Modify: `app/modules/tax_qa/workflows/nodes/decision.py` (`escalation_check`)
- Modify: `app/modules/tax_qa/domain/task_context.py` (`task_for_turn` lưu `pending_field` cả khi answered có clarification). Kiểm tra trước: hàm này đã đọc `result["clarification_field"]` bất kể status, nên có thể chỉ cần test.
- Test: `tests/unit/test_per_part_decision.py`

**Interfaces:**
- Consumes: `unit_outcomes`, `violating_claims`, `no_source_caveats` (Task 3); answer v19 (Task 4); verdict cờ (Task 5).
- Produces: hành vi công khai:
  - answered có nhận định cùng caveat no_source cùng (tùy chọn) `clarification`/`clarification_options`/`clarification_field` của phần asks đầu tiên;
  - các trạng thái khác như v18.

- [ ] **Step 1: Viết test hỏng**

```python
from app.modules.tax_qa.workflows.nodes.decision import make_nodes as decision_nodes


def per_part_deps():
    d = deps(base_gateway(), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return d


def composed_answer(**extra):
    return {"answer": "Thuế suất là 15%. [C1]", "citations": [{"label": "C1", "quote": RATE15}],
            "caveats": [], "confidence": .8, "insufficient_context": False, "needs_clarification": False,
            "evidence_bindings": {"claims": [[1]], "caveats": [], "claim_units": ["U1"],
                                  "claim_applications": [None]}, **extra}


async def test_answered_part_is_shown_with_the_question_for_the_missing_fact():
    state = {**cit_state(), "trace_id": "t", "answer": composed_answer(
        pending_field="taxable_income",
        clarification_view={"field": "taxable_income", "question": "Thu nhập tính thuế năm 2026 là bao nhiêu?",
                            "why": None, "options": []},
        case_assessments=[check("U1", "missing_facts", ("taxable_income", FORMULA))])}
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["status"] == "answered" and "15%" in out["answer"]
    assert out["clarification"].startswith("Thu nhập tính thuế") and out["clarification_field"] == "taxable_income"


async def test_no_source_part_becomes_a_caveat_not_a_refusal():
    state = cit_state()
    state["request_units"].append({"unit_id": "U2", "request_quote": "chi phí TNDN ra sao",
                                   "application_intent": "general_rule"})
    state.update(trace_id="t", answer=composed_answer(case_assessments=[check("U1", "resolved"),
                                                                       check("U2", "source_missing")]))
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert out["status"] == "answered"
    assert "Chưa đủ căn cứ trong kho để trả lời phần «chi phí TNDN ra sao»." in out["caveats"]


async def test_single_resolved_unit_gets_no_extra_caveat():
    state = {**cit_state(), "trace_id": "t", "answer": composed_answer(case_assessments=[check("U1", "resolved")])}
    out = (await decision_nodes(per_part_deps(), None)["escalation_check"](state))["response"]
    assert not [c for c in out["caveats"] if c.startswith("Chưa đủ căn cứ")]


def test_answered_turn_with_a_question_keeps_the_pending_field():
    from app.modules.tax_qa.domain.task_context import task_for_turn
    result = {"status": "answered", "clarification": "Thu nhập tính thuế là bao nhiêu?",
              "clarification_field": "taxable_income"}
    assert task_for_turn("u1", [], {}, result)["pending_field"] == "taxable_income"


async def test_every_unit_without_source_still_refuses_and_repairs_retrieval():
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    state = cit_state()
    state["answer"] = {**composed_answer(), "case_assessments": [check("U1", "source_missing")]}
    raw = {"claim_evidence": {"claim_1": {"supported": True, "citation_indices": [1], "reason": "",
                                          "depends_on_unknown": False, "application_valid": None}},
           "caveat_evidence": {}, "source_conflicts": [], "unresolved_conditions": [], "omitted_conditions": [],
           "case_checks": [{"unit_id": "U1", "status": "source_missing", "rule_evidence": [], "conditions": [],
                            "reason": "Không có nguồn."}], "clarification": None,
           "request_checks": [{"unit_id": "U1", "status": "source_missing", "claim_ids": [], "label": "",
                               "quote": ""}]}
    d = deps(base_gateway(verify=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    update = await verification_nodes(d, None)["verify_support"](state)
    assert update.get("retrieval_repair_units") == ["U1"] or update["answer"]["insufficient_context"]
```
Fixture `raw` của test cuối phải khớp đúng schema checker v18 do Task 5 sinh ra. Nếu validator báo thiếu hoặc thừa field, sửa **fixture** theo thông báo lỗi, không sửa schema.

- [ ] **Step 2: Chạy, phải hỏng.**

- [ ] **Step 3: Cài đặt**

`verification.py` `gate_case`, đầu hàm sau khi có `checks`. Với `versions.support == "v18"`, thay luồng "có missing ⇒ thay cả câu bằng câu hỏi" và "có source_missing ⇒ tra lại/bỏ hết" bằng:
```python
        if versions.support == "v18" and (answer.get("evidence_bindings") or {}).get("claim_units") is not None:
            outcomes = unit_outcomes(checks)
            if set(outcomes.values()) == {"no_source"}:
                pass  # every unit lacks a source: fall through to the existing repair/no-basis path below
            else:
                # Checker-side layers 1–2 on the checker's own case view, then let the normal pruning path drop
                # them like any unsupported claim (spec §3, §5).
                for n in violating_claims(answer, checks):
                    if n not in result.unsupported_claims:
                        result.unsupported_claims = sorted({*result.unsupported_claims, n})
                asks = [c for c in checks if c["status"] == "missing_facts"]
                if asks and not answer.get("answer", "").strip():
                    pass  # nothing answered: keep the existing clarification path below
                else:
                    if asks:
                        field = next(c["field"] for c in asks[0]["conditions"] if c["state"] == "unknown")
                        answer["pending_field"] = answer.get("pending_field") or field
                        answer["clarification_view"] = (answer.get("clarification_view")
                                                        or checker_clarification(state, result, field))
                    answer["case_checks"] = checks
                    return None
```
Sau đoạn này, mã hiện có tiếp tục xử lý trường hợp toàn bộ thiếu nguồn hoặc chỉ hỏi. `return None` cho luồng bình thường xử lý nhận định không đạt, tức prune hoặc retry theo luật sẵn có.

`decision.py` `escalation_check`, trong nhánh **không** `insufficient` (khối `else:` tính `text`/`caveats`), thêm cuối khối, trước `needs_expert`:
```python
            if deps.prompts and deps.prompts.answer == "v19" and state.get("request_units"):
                checks = answer.get("case_checks") or answer.get("case_assessments") or []
                caveats.extend(c for c in no_source_caveats(answer, checks, state["request_units"])
                               if c not in caveats)
```
Và khi trả response cho nhánh answered, nếu `answer.get("pending_field")` thì thêm câu hỏi:
```python
        extra = {}
        if not insufficient and answer.get("pending_field"):
            asked = asking(answer["pending_field"])
            view = answer.get("clarification_view")
            if view and view["field"] == answer["pending_field"]:
                options_text, options = written_clarification(view, state.get("context_chunks", []))
                asked = {**asked, "clarification": view["question"]}
                extra = {k: v for k, v in options.items() if k == "clarification_options"}
            extra.update(asked)
```
Truyền `**extra` vào `response(...)` của nhánh answered. Các phần asks khác phần asks đầu tiên nhận caveat "Phần «{request_quote}» cần thêm thông tin; em sẽ hỏi tiếp sau.". Tính các phần này từ `checks` có `missing_facts`, bỏ phần đầu.

Lưu ý `needs_expert`: một câu answered có câu hỏi kèm theo vẫn tính `needs_expert` như cũ, không có ngoại lệ mới.

- [ ] **Step 4: Chạy toàn bộ test, phải qua.**
- [ ] **Step 5: Không commit.** Liệt kê file.

---

### Task 7: Bộ lỗi cài sẵn và script chỉ chạy checker (không chạy)

**Files:**
- Create: `tests/eval/checker_planted_errors.v1.json`
- Create: `scripts/run_checker_planted_errors.py`
- Test: `tests/unit/test_per_part_decision.py` (kiểm cấu trúc file dữ liệu, không gọi model)

**Interfaces:**
- Produces:
  - JSON `{"version": "checker_planted_errors.v1", "items": [{"id", "error_type", "question", "chunk_ids": [str], "answer": {"statements": [{"text", "evidence": [{"label","quote_index"}], "unit_id", "application"}], "case_assessments": [...]}, "expected": {"claim_id": int, "must_fail": true}}]}`, với `error_type` thuộc `{"wrong_rate", "unknown_branch", "wrong_subject", "unsupported_citation"}`.
  - Script `--dry-run` chỉ in số item và chi phí ước tính. Script chạy thật thì **dừng ngay** nếu item đầu tiên gặp lỗi provider hoặc lỗi schema.

- [ ] **Step 1: Viết test cấu trúc (hỏng vì file chưa có)**

```python
def test_planted_error_set_is_well_formed():
    import json
    from pathlib import Path
    data = json.loads((Path(__file__).parents[1] / "eval/checker_planted_errors.v1.json").read_text(encoding="utf-8"))
    kinds = {"wrong_rate", "unknown_branch", "wrong_subject", "unsupported_citation"}
    assert len(data["items"]) >= 20 and {i["error_type"] for i in data["items"]} == kinds
    for item in data["items"]:
        assert item["chunk_ids"] and item["expected"]["must_fail"] is True
        assert 1 <= item["expected"]["claim_id"] <= len(item["answer"]["statements"])
```

- [ ] **Step 2: Tạo dữ liệu.**
  - Lấy chunk thật bằng truy vấn đọc trên DB local. Dùng `app.infrastructure.persistence.database.get_session_factory` và model chunk trong `app/infrastructure/persistence/models.py` để tìm theo `document_number` và `structure_path`. Gợi ý các văn bản: 48/2024/QH15 (thuế suất GTGT), 67/2025/QH15 (TNDN), 18/VBHN-BTC (khấu trừ), 254/2026/NĐ-CP (hóa đơn).
  - Mỗi loại lỗi ít nhất 5 item, mỗi item một câu sai rõ ràng: sai mức %, chọn nhánh sơ chế khi chưa biết, áp quy định của hộ kinh doanh cho doanh nghiệp, trích câu có thật nhưng nói việc khác.
  - Không dùng câu hỏi của `supermarket_qa.v1.json`; tự viết câu hỏi khác.
  - Nếu DB không chạy thì dừng task và báo, không bịa nội dung chunk.

- [ ] **Step 3: Viết script.** Script dựng state `{question, context_chunks (từ DB, có quote_choices = source_quote_blocks_v2), request_units, answer (render bằng render_statement_answer từ bound_case_answer(..., per_part=True))}`, gọi `make_nodes(deps)["verify_support"]`, rồi ghi `{id, error_type, caught: claim_id in failed_claims or answer bị loại}` vào `docs/verification/CHECKER_PLANTED_<date>/results.json`, kèm tổng chi phí lấy từ trace. Có `--dry-run`, và có `--limit`.

- [ ] **Step 4: Chạy `--dry-run` và test cấu trúc.** Không chạy thật.
- [ ] **Step 5: Không commit.** Liệt kê file.

---

### Task 8: Tài liệu

**Files:**
- Modify: `docs/OPEN_REQUESTS_20261028.md` (thêm mục per-part: cờ, cách bật, tiêu chí bật theo spec §6.4, các lần đo còn chờ duyệt)
- Modify: `PROJECT_SYNC.md` (một dòng trạng thái)

- [ ] **Step 1:** Viết hai mục trên. Ghi rõ: cờ mặc định tắt, chưa đo live, và các đợt đo có phí (planted ~0,03 USD, 50 câu ~0,25 USD, demo 3 lần ~0,1 USD) đang chờ người dùng duyệt.
- [ ] **Step 2:** Chạy `tests/unit` và ruff lần cuối, ghi kết quả.
- [ ] **Step 3: Không commit.** Liệt kê toàn bộ file của cả plan để người dùng commit tay.
