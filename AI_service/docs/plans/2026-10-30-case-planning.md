# Bước liệt kê trường hợp (case planning): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trước khi trả lời, một model rẻ liệt kê các trường hợp mà nguồn xử lý khác nhau; tìm thêm nguồn cho trường hợp còn thiếu; bắt model trả lời nêu đủ từng trường hợp và không gộp sai.

**Architecture:**
- Hai node mới chen giữa `expand_context` và `check_missing`:
  - `plan_cases` (module mới `workflows/nodes/case_planning.py`);
  - `retrieve_branches` (trong `workflows/nodes/retrieval.py`, dùng lại `unit_search` và `expand_context`).
- Kế hoạch là dict đã được code kiểm, đặt ở `state["case_plan"]`. Hai module dùng nó:
  - `workflows/case_plan.py`: schema, chuyển đổi, định dạng prompt, xử lý sau retry;
  - `workflows/per_part.py`: hàm thuần `plan_violations`.
- Generation và checker thêm khối `CASE_PLAN` vào prompt. `validate_answer` kiểm thiếu nhánh hoặc gộp nhánh, rồi retry hoặc sửa.
- Mọi thứ nằm sau cờ `TAX_QA_CASE_PLANNING_ENABLED`, và chỉ có tác dụng khi answer là v19.

**Tech Stack:** Python 3.12, Pydantic v2, LangGraph, pytest, ruff. Lệnh chạy ở `C:\Đồ_án\final_project_ptit\AI_service` với `.venv/Scripts/python.exe`.

**Spec:** `docs/specs/2026-10-30-case-planning-design.md`. Đọc cả spec trước khi làm bất kỳ task nào. Spec nền: `docs/specs/2026-10-30-per-part-decision-design.md`.

## Global Constraints
- Không commit, không tạo nhánh, không push. Người dùng commit tay. Mỗi task kết thúc bằng việc liệt kê file đã sửa.
- Không gọi model trả phí. Test dùng `FakeLLMGateway` (`tests/conftest.py`) hoặc fake retrieval. Không khởi động BE.
- Không sửa `.env`, `../backend`, `../frontend`, `../db`. Không đổi schema DB, không đổi API công khai.
- Cờ tắt (mặc định) thì hành vi y như hiện nay. Mọi test hiện có phải xanh mà không sửa kỳ vọng, trừ khi task nói rõ.
- Không đưa câu hỏi hay đáp án của `tests/eval/supermarket_qa.v1.json` vào prompt hay vào code.
- Viết code theo phong cách xung quanh: comment ngắn giải thích lý do, tên tiếng Anh, chuỗi hiển thị tiếng Việt.
- Sau mỗi task: `.venv/Scripts/python.exe -m ruff check app tests scripts` sạch, và `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider` xanh.

## Review Focus
1. **Nhãn [C#] đổi sau khi truy hồi bổ sung hoặc repair.** `expand_context` đánh số lại; nguồn cố định của kế hoạch phải theo `chunk_id`, không theo nhãn cũ. Test ở Task 3 (`settle_plan`) và Task 3 (repair giữ đoạn của nhánh).
2. **`expand_context` báo `IncompleteLegalContext` khi thêm đoạn mới.** Node mới không được trả `response` lỗi làm kết thúc cả lượt; phải giữ ngữ cảnh cũ. Test ở Task 3.
3. **Câu hỏi lại thuần (`needs_clarification`) hoặc `insufficient_context`.** Không kiểm vi phạm kế hoạch, không retry vì kế hoạch. Test ở Task 5.
4. **Sau retry, loại statement gộp làm câu trả lời rỗng.** Giữ statement thay vì để rỗng. Test ở Task 5.
5. **Model lập kế hoạch trả dữ liệu sai, hoặc provider lỗi.** `case_plan=None`, luồng chạy như khi tắt cờ. Test ở Task 2.

---

### Task 1: Cờ, state, route model, `branch_ids` và nối graph (node chưa làm gì)

**Files:**
- Modify: `app/config.py` (ngay sau `tax_qa_per_part_decision_enabled`)
- Modify: `app/infrastructure/llm/gateway.py` (`build_routes`)
- Modify: `app/modules/tax_qa/workflows/state.py`
- Modify: `app/modules/tax_qa/domain/retrieval.py` (`RetrievedChunk`, `to_state`)
- Modify: `app/modules/tax_qa/domain/unit_retrieval.py` (thêm `context_branches`)
- Modify: `app/modules/tax_qa/workflows/nodes/retrieval.py` (dict ngữ cảnh trong `expand_context`; node `retrieve_branches` rỗng)
- Create: `app/modules/tax_qa/workflows/nodes/case_planning.py` (node `plan_cases` trả `{"case_plan": None}`)
- Modify: `app/modules/tax_qa/workflows/nodes/__init__.py` (thêm nhóm `case_planning`)
- Modify: `app/modules/tax_qa/workflows/graph.py` (cạnh mới; `graph_started_at`)
- Test: `tests/unit/test_case_planning.py` (file mới, dùng cho cả plan)

**Interfaces:**
- Produces:
  - `Settings.tax_qa_case_planning_enabled: bool = False`;
  - `Settings.tax_qa_case_planning_retrieval_cutoff_s: float = 20.0`;
  - route model `"case_plan"`;
  - `TaxQAState.case_plan: dict | None` và `TaxQAState.graph_started_at: float`;
  - `RetrievedChunk.branch_ids: list[str]`;
  - `context_branches(chunk, seeds) -> list[str]`;
  - mỗi dict ngữ cảnh có khóa `"branch_ids"`;
  - node `"plan_cases"` và `"retrieve_branches"`.

- [ ] **Step 1: Viết test hỏng**

```python
"""Case planning (spec 2026-10-30-case-planning): list the cases the sources treat differently, then answer each."""

from app.config import Settings
from app.infrastructure.llm.gateway import build_routes
from app.modules.tax_qa.domain.retrieval import RetrievedChunk
from app.modules.tax_qa.domain.unit_retrieval import context_branches
from app.modules.tax_qa.workflows.nodes import make_nodes
from tests.unit.test_tax_qa_graph import base_gateway, deps


def test_flag_defaults_off_and_has_its_own_model_route():
    settings = Settings(_env_file=None)
    assert settings.tax_qa_case_planning_enabled is False
    assert settings.tax_qa_case_planning_retrieval_cutoff_s == 20.0
    assert build_routes(settings)["case_plan"].primary == settings.model_rewrite


def test_graph_has_the_two_nodes_and_they_do_nothing_when_off():
    nodes = make_nodes(deps(base_gateway(), None), None)
    assert {"plan_cases", "retrieve_branches"} <= set(nodes)


async def test_nodes_are_inert_when_the_flag_is_off():
    nodes = make_nodes(deps(base_gateway(), None), None)
    state = {"question": "q", "request_units": [{"unit_id": "U1", "request_quote": "q"}],
             "context_chunks": [{"label": "C1", "content": "x"}]}
    assert await nodes["plan_cases"](state) == {"case_plan": None}
    assert await nodes["retrieve_branches"](state) == {}


def test_a_parent_carries_the_branch_of_its_retrieved_child():
    def chunk(cid, parent=None, branches=()):
        return RetrievedChunk(chunk_id=cid, document_id="d", document_number="n", document_title="t",
                              structure_path="p", content="c", token_count=1, parent_chunk_id=parent,
                              branch_ids=list(branches))
    seeds = [chunk("child", parent="parent", branches=["B3"]), chunk("other")]
    assert context_branches(chunk("parent"), seeds) == ["B3"]
    assert context_branches(chunk("other"), seeds) == []
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_case_planning.py -q -p no:cacheprovider`
Expected: FAIL (`ImportError: cannot import name 'context_branches'`).

- [ ] **Step 3: Code**

`app/config.py`, ngay sau dòng `tax_qa_per_part_decision_enabled`:
```python
    # Spec 2026-10-30-case-planning: list the cases the sources treat differently before answering (answer v19).
    tax_qa_case_planning_enabled: bool = False
    tax_qa_case_planning_retrieval_cutoff_s: float = Field(default=20.0, gt=0)
```

`app/infrastructure/llm/gateway.py`, trong dict của `build_routes`, sau dòng `"rewrite"`:
```python
        "case_plan": ModelRoute(settings.model_rewrite, settings.model_fallback_fast, 10, 2000),
```

`app/modules/tax_qa/workflows/state.py`, cạnh `context_chunks`:
```python
    case_plan: dict | None  # spec case-planning §3.3, code-checked; None = run as without the step
    graph_started_at: float  # time.perf_counter() when the graph started; budget checks inside the graph
```

`app/modules/tax_qa/domain/retrieval.py`: thêm field cuối `RetrievedChunk` và khóa trong `to_state`:
```python
    branch_ids: list[str] = field(default_factory=list)  # planned cases this passage was searched for
```
```python
            "branch_ids": self.branch_ids,
```

`app/modules/tax_qa/domain/unit_retrieval.py`, sau `context_units`:
```python
def context_branches(chunk, seeds) -> list[str]:
    """Planned cases a context passage was found for: its own or its retrieved child's (a parent replaces it)."""
    return list(dict.fromkeys(branch for seed in seeds
                              if chunk.chunk_id in {seed.chunk_id, seed.parent_chunk_id}
                              for branch in getattr(seed, "branch_ids", [])))
```

`app/modules/tax_qa/workflows/nodes/retrieval.py`:
- import `context_branches` cạnh `context_units`;
- trong dict `context` của `expand_context`, sau `"unit_ids"`:
```python
                "branch_ids": context_branches(c, state.get("candidates", [])),
```
- thêm node rỗng trước `return` cuối, và đưa vào dict trả về:
```python
    async def retrieve_branches(state):
        """Spec case-planning §4: one bounded search for each planned case that has no source yet."""
        return {}

    return {"retrieve": retrieve, "expand_context": expand_context, "repair_retrieval": repair_retrieval,
            "retrieve_branches": retrieve_branches}
```

Create `app/modules/tax_qa/workflows/nodes/case_planning.py`:
```python
"""Case planning (spec 2026-10-30-case-planning): before answering, list the cases the sources treat differently."""

from typing import Any

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.state import TaxQAState
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    versions = deps.prompts or PromptVersions()

    def enabled(state: TaxQAState) -> bool:
        return (settings.tax_qa_case_planning_enabled and versions.answer == "v19"
                and bool(state.get("request_units")) and bool(state.get("context_chunks"))
                and state.get("source_type", "legal") != "user_guide" and state.get("intent") != "system_action")

    async def plan_cases(state: TaxQAState) -> dict[str, Any]:
        if not enabled(state):
            return {"case_plan": None}
        return {"case_plan": None}

    return {"plan_cases": plan_cases}
```

`app/modules/tax_qa/workflows/nodes/__init__.py`:
- thêm `case_planning` vào import nhóm `from app.modules.tax_qa.workflows.nodes import (...)`;
- trong `make_nodes`, thêm vào tuple nhóm:
```python
    for group in (understanding, conversation, retrieval, case_planning, generation, verification, decision,
                  task_context):
```

`app/modules/tax_qa/workflows/graph.py`:
- thay cạnh sau `expand_context`:
```python
    graph.add_conditional_edges(
        "expand_context", lambda state: END if state.get("response") else "plan_cases", [END, "plan_cases"]
    )
    graph.add_edge("plan_cases", "retrieve_branches")
    graph.add_edge("retrieve_branches", "check_missing")
```
- trong `run_tax_qa`, thêm vào dict `state` ban đầu:
```python
        "graph_started_at": time.perf_counter(),
```

- [ ] **Step 4: Chạy test, xác nhận xanh**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_case_planning.py -q -p no:cacheprovider` → PASS.
Run cả `tests/unit` và ruff (Global Constraints) → xanh, không sửa kỳ vọng test cũ.

- [ ] **Step 5: Liệt kê file đã sửa** (không commit).

---

### Task 2: Schema `CasePlan`, prompt `case_plan.v1` và node `plan_cases`

**Files:**
- Create: `app/modules/tax_qa/workflows/case_plan.py`
- Create: `app/prompts/case_plan.v1.md`
- Modify: `app/modules/tax_qa/workflows/nodes/case_planning.py`
- Test: `tests/unit/test_case_planning.py`

**Interfaces:**
- Consumes: Task 1.
- Produces (trong `workflows/case_plan.py`):
  - `bound_case_plan(state: dict, contexts: list[dict]) -> type[BaseModel]`;
  - `plan_dict(result, contexts: list[dict]) -> dict | None`;
  - `quote_contexts(contexts: list[dict], rewrite_version: str) -> list[dict]`, thêm `quote_choices`, giống generation.
- Dạng kế hoạch (dict):
```
{"version": 1, "units": [{"unit_id": "U1", "branches": [
   {"id": "B1", "case": str, "relation": "asked"|"related",
    "source": {"chunk_id": str, "label": "C1", "quote_index": int, "quote": str} | None,
    "search": {"query": str, "tax_type": str | None} | None,
    "found_labels": list[str]}   # chỉ có sau retrieve_branches
]}]}
```

- [ ] **Step 1: Viết test hỏng** (thêm vào `tests/unit/test_case_planning.py`)

```python
import pytest
from pydantic import ValidationError

from app.modules.tax_qa.application.ports import PromptVersions
from app.modules.tax_qa.domain.citations import source_quote_blocks_v2
from app.modules.tax_qa.workflows.case_plan import bound_case_plan, plan_dict, quote_contexts

RULE_A = ("a) Trường hợp sai tên, địa chỉ người mua nhưng không sai mã số thuế, số tiền thì người bán thông báo "
          "cho người mua và không phải lập lại hóa đơn.")
RULE_B = "b) Trường hợp sai mã số thuế thì người bán lập hóa đơn điều chỉnh hoặc hóa đơn thay thế."
CONTENT = RULE_A + "\n" + RULE_B
CONTEXT = [{"label": "C1", "chunk_id": "k1", "document_number": "91/2026/TT-BTC", "structure_path": "Điều 10",
            "document_title": "Thông tư", "content": CONTENT, "context_role": "retrieved", "unit_ids": ["U1"],
            "branch_ids": []}]
UNITS = [{"unit_id": "U1", "request_quote": "hóa đơn sai mã số thuế hoặc tên", "tax_type": "INVOICE"}]


def q(text):
    """1-based [Q#] of the quote block that holds this rule."""
    return 1 + next(i for i, block in enumerate(source_quote_blocks_v2(CONTENT)) if text[:25] in block)


def plan_wire(*branches):
    return {"units": [{"unit_id": "U1", "branches": list(branches)}]}


def branch(bid, case, source=None, search=None, relation="asked"):
    return {"id": bid, "case": case, "relation": relation, "source": source, "search": search}


STATE = {"question": "Hóa đơn sai mã số thuế hoặc tên thì xử lý sao?", "request_units": UNITS}


def test_plan_keeps_the_verbatim_rule_and_its_chunk():
    contexts = quote_contexts(CONTEXT, "v19")
    wire = plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)}),
                     branch("B2", "Chỉ sai tên người mua", {"label": "C1", "quote_index": q(RULE_A)}),
                     branch("B3", "Khấu trừ thuế GTGT đầu vào", search={"query": "điều kiện khấu trừ hóa đơn sai",
                                                                         "tax_type": "VAT"}, relation="related"))
    plan = plan_dict(bound_case_plan(STATE, contexts).model_validate(wire), contexts)
    first = plan["units"][0]["branches"][0]
    assert first["source"]["chunk_id"] == "k1" and "mã số thuế" in first["source"]["quote"]
    assert plan["units"][0]["branches"][2]["search"] == {"query": "điều kiện khấu trừ hóa đơn sai", "tax_type": "VAT"}


@pytest.mark.parametrize(("wire", "message"), [
    (plan_wire(branch("B1", "X", {"label": "C9", "quote_index": 1})), "real \\[Q#\\]"),
    (plan_wire(branch("B1", "X", {"label": "C1", "quote_index": 99})), "real \\[Q#\\]"),
    (plan_wire(branch("B1", "X")), "exactly one of source or search"),
    (plan_wire(branch("B1", "X", {"label": "C1", "quote_index": 1}, {"query": "tìm thêm nguồn", "tax_type": None})),
     "exactly one of source or search"),
    (plan_wire(branch("B1", "Sai tên", {"label": "C1", "quote_index": 1}),
               branch("B2", "sai  TÊN", {"label": "C1", "quote_index": 2})), "case names must differ"),
    (plan_wire(branch("B1", "X", search={"query": "tìm thêm nguồn", "tax_type": "LUXURY"})), "tax_type"),
    ({"units": [{"unit_id": "U9", "branches": []}]}, "unit_id must be one of"),
])
def test_plan_contract_rejects_bad_plans(wire, message):
    with pytest.raises(ValidationError, match=message):
        bound_case_plan(STATE, quote_contexts(CONTEXT, "v19")).model_validate(wire)


def test_a_plan_without_branches_is_no_plan():
    contexts = quote_contexts(CONTEXT, "v19")
    assert plan_dict(bound_case_plan(STATE, contexts).model_validate(plan_wire()), contexts) is None


def planning_deps(response):
    d = deps(base_gateway(case_plan=response), None)
    d.settings = d.settings.model_copy(update={"tax_qa_case_planning_enabled": True})
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return d


def planning_state():
    return {**STATE, "context_chunks": CONTEXT, "source_type": "legal", "intent": "tax_question",
            "company_context": {}}


async def test_plan_cases_stores_the_checked_plan_and_sends_numbered_quotes():
    d = planning_deps(plan_wire(branch("B1", "Sai mã số thuế", {"label": "C1", "quote_index": q(RULE_B)})))
    out = await make_nodes(d, None)["plan_cases"](planning_state())
    assert out["case_plan"]["units"][0]["branches"][0]["id"] == "B1"
    call = d.gateway.calls[-1]
    assert call["task"] == "case_plan" and "[Q1]" in call["user"] and "U1" in call["user"]


async def test_plan_cases_falls_back_to_no_plan_on_a_bad_plan():
    d = planning_deps(plan_wire(branch("B1", "X", {"label": "C9", "quote_index": 1})))
    assert await make_nodes(d, None)["plan_cases"](planning_state()) == {"case_plan": None}
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_case_planning.py -q -p no:cacheprovider`
Expected: FAIL (`ModuleNotFoundError: app.modules.tax_qa.workflows.case_plan`).

- [ ] **Step 3: Code**

Create `app/modules/tax_qa/workflows/case_plan.py`:
```python
"""Case plan (spec 2026-10-30-case-planning §3): per request unit, the cases the sources treat differently.

A branch either points to a supplied [Q#] (its rule, kept verbatim by code) or carries a search for a related case
that has no source yet. `case` is model wording: it steers the answer and the checker, never reaches the user."""

from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.tax_qa.domain.citations import source_quote_blocks, source_quote_blocks_v2
from app.tax_codes import ALL_CODES

MAX_BRANCHES_PER_UNIT = 4
MAX_BRANCHES = 6
TaxCode = Literal[ALL_CODES]


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str
    quote_index: int


class BranchSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=8, max_length=200)
    tax_type: TaxCode | None = None


class Branch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^B\d{1,2}$")
    case: str = Field(min_length=2, max_length=80)
    relation: Literal["asked", "related"]
    source: SourceRef | None = None
    search: BranchSearch | None = None


class UnitPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    unit_id: str
    branches: list[Branch] = Field(max_length=MAX_BRANCHES_PER_UNIT)


class CasePlanResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    units: list[UnitPlan] = Field(max_length=8)


def quote_contexts(contexts: list[dict], rewrite_version: str) -> list[dict]:
    """The [Q#] numbering generation uses for the same rewrite version, so a planned rule is the answer's [Q#]."""
    factory = source_quote_blocks_v2 if rewrite_version == "v19" else source_quote_blocks
    return [{**c, "quote_choices": factory(c["content"])} for c in contexts]


def bound_case_plan(state: dict, contexts: list[dict]) -> type[CasePlanResult]:
    units = {u["unit_id"] for u in state.get("request_units", [])}
    choices = {c["label"]: c["quote_choices"] for c in contexts}

    class BoundCasePlan(CasePlanResult):
        @model_validator(mode="after")
        def valid_plan(self):
            ids, total = set(), 0
            if len({u.unit_id for u in self.units}) != len(self.units):
                raise ValueError("one entry per unit_id")
            for unit in self.units:
                if unit.unit_id not in units:
                    raise ValueError(f"unit_id must be one of {sorted(units)}")
                names = set()
                for b in unit.branches:
                    total += 1
                    if b.id in ids:
                        raise ValueError(f"{b.id}: branch ids must be unique")
                    ids.add(b.id)
                    if (b.source is None) == (b.search is None):
                        raise ValueError(f"{b.id}: give exactly one of source or search")
                    if b.source and not 1 <= b.source.quote_index <= len(choices.get(b.source.label, [])):
                        raise ValueError(f"{b.id}: source must be a real [Q#] of a supplied [C#]")
                    name = " ".join(b.case.lower().split())
                    if name in names:
                        raise ValueError(f"{b.id}: case names must differ within a unit")
                    names.add(name)
            if total > MAX_BRANCHES:
                raise ValueError(f"at most {MAX_BRANCHES} branches in the whole plan")
            return self

    return BoundCasePlan


def plan_dict(result: CasePlanResult, contexts: list[dict]) -> dict | None:
    """The checked plan as state data; a fixed source keeps its chunk_id, since [C#] labels are renumbered later."""
    by_label = {c["label"]: c for c in contexts}
    units = []
    for unit in result.units:
        branches = []
        for b in unit.branches:
            item = {"id": b.id, "case": b.case, "relation": b.relation, "source": None, "search": None}
            if b.source:
                chunk = by_label[b.source.label]
                item["source"] = {"chunk_id": chunk["chunk_id"], "label": b.source.label,
                                  "quote_index": b.source.quote_index,
                                  "quote": chunk["quote_choices"][b.source.quote_index - 1]}
            else:
                item["search"] = b.search.model_dump()
            branches.append(item)
        if branches:
            units.append({"unit_id": unit.unit_id, "branches": branches})
    return {"version": 1, "units": units} if units else None
```

Create `app/prompts/case_plan.v1.md`:
```markdown
### SYSTEM
Bạn lập kế hoạch các trường hợp cho một câu hỏi thuế/kế toán TRƯỚC khi người khác trả lời. Không trả lời câu hỏi.
Với mỗi unit trong UNITS, liệt kê các trường hợp mà NGUỒN quy định KHÁC NHAU (khác thủ tục, mức, điều kiện
hoặc hệ quả) và có thể đúng với tình huống của người dùng:
- source: label [C#] và quote_index [Q#] của câu nguồn nêu đúng trường hợp đó, khi câu ấy có trong NGUỒN.
- search: chỉ khi NGUỒN chưa có câu nào cho trường hợp đó; query ngắn để tìm điều khoản, tax_type là mã sắc thuế
  của điều khoản cần tìm (VAT, CIT, PIT, SCT, FEE, INVOICE, TAX_ADMIN, PENALTY, HKD, ACCOUNTING, OTHER) hoặc null.
- relation=asked cho trường hợp thuộc đúng điều người dùng hỏi; related chỉ cho hệ quả trực tiếp của CÙNG giao
  dịch ở sắc thuế/nghĩa vụ khác (ví dụ thuế GTGT ↔ thuế TNDN, hóa đơn ↔ khấu trừ); không mở sang chủ đề khác.
- Bỏ trường hợp mà dữ kiện của USER hoặc hồ sơ doanh nghiệp đã loại trừ. Hai trường hợp cùng một quy định thì
  gộp làm một. Không liệt kê trường hợp nguồn xử lý giống nhau.
- case: tên ngắn của trường hợp (không kết luận, không số liệu). id: B1, B2, ... duy nhất trong cả kế hoạch.
Tối đa 4 trường hợp mỗi unit, 6 trong cả kế hoạch. Unit không có trường hợp nào khác nhau thì branches=[].

### USER
Câu hỏi: {{question}}
UNITS: {{units}}
Hồ sơ doanh nghiệp: {{company_context}}

NGUỒN (mỗi câu đánh số [Q#] trong đoạn [C#]):
{{context}}
```

Replace `app/modules/tax_qa/workflows/nodes/case_planning.py` body:
```python
"""Case planning (spec 2026-10-30-case-planning): before answering, list the cases the sources treat differently."""

import json
import time
from typing import Any

from app.modules.tax_qa.application.ports import PromptVersions, TaxQADeps
from app.modules.tax_qa.workflows.case_plan import bound_case_plan, plan_dict, quote_contexts
from app.modules.tax_qa.workflows.nodes.common import format_context, format_request_company
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.tracing import TraceContext


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    versions = deps.prompts or PromptVersions()

    def enabled(state: TaxQAState) -> bool:
        return (settings.tax_qa_case_planning_enabled and versions.answer == "v19"
                and bool(state.get("request_units")) and bool(state.get("context_chunks"))
                and state.get("source_type", "legal") != "user_guide" and state.get("intent") != "system_action")

    def record(node: str, payload: dict) -> None:
        if trace is not None:
            trace.record(node, time.perf_counter(), prompt_version="v1",
                         output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def plan_cases(state: TaxQAState) -> dict[str, Any]:
        if not enabled(state):
            return {"case_plan": None}
        contexts = quote_contexts(state["context_chunks"], versions.rewrite)
        numbered = [{**c, "content": "\n".join(f"[Q{i}] {s}" for i, s in enumerate(c["quote_choices"], 1))}
                    for c in contexts]
        units = [{"unit_id": u["unit_id"], "request_quote": u["request_quote"], "tax_type": u.get("tax_type")}
                 for u in state["request_units"]]
        system, user = render_prompt("case_plan", "v1", question=state["question"],
                                     units=json.dumps(units, ensure_ascii=False),
                                     company_context=format_request_company(state),
                                     context=format_context(numbered))
        try:
            result = await deps.gateway.structured_completion(
                "case_plan", system, user, bound_case_plan(state, contexts),
                trace=trace, node_name="plan_cases", prompt_version="v1")
        except LLMError as exc:
            # A plan only adds constraints; without one the turn runs exactly as with the flag off (§6.2).
            record("case_plan_unavailable", {"error": type(exc).__name__})
            return {"case_plan": None}
        plan = plan_dict(result, contexts)
        record("case_plan", {"units": [{"unit_id": u["unit_id"], "branches": [
            {"id": b["id"], "relation": b["relation"], "case": b["case"][:80],
             "source": b["source"] and {"label": b["source"]["label"], "quote_index": b["source"]["quote_index"]},
             "search": b["search"]} for b in u["branches"]]} for u in (plan or {}).get("units", [])]})
        return {"case_plan": plan}

    return {"plan_cases": plan_cases}
```
Ghi chú cho người thực hiện:
- `FakeLLMGateway.structured_completion` gọi `schema.model_validate(dict)`. Một kế hoạch sai sẽ ném `ValidationError` chứ không phải `LLMError`.
- Gateway thật đổi lỗi schema sau một lần sửa thành `LLMOutputError` (lớp con của `LLMError`).
- Vì vậy bắt thêm `ValidationError` của pydantic trong cùng `except`: `except (LLMError, ValidationError) as exc:`, với import `from pydantic import ValidationError`. Test `test_plan_cases_falls_back_to_no_plan_on_a_bad_plan` kiểm điều này.

- [ ] **Step 4: Chạy test, xác nhận xanh;** chạy cả `tests/unit` và ruff.

- [ ] **Step 5: Liệt kê file đã sửa.**

---

### Task 3: `retrieve_branches`, gắn lại nhãn kế hoạch, repair giữ đoạn của nhánh

**Files:**
- Modify: `app/modules/tax_qa/workflows/case_plan.py` (thêm `settle_plan`, `without_search`)
- Modify: `app/modules/tax_qa/workflows/nodes/retrieval.py` (`retrieve_branches`, `repair_retrieval`)
- Test: `tests/unit/test_case_planning.py`

**Interfaces:**
- Consumes:
  - `unit_search(state, units, *, repair=False, claim_queries=())`: trả `(ranked, reports)`; mỗi `RetrievedChunk` trong `ranked` có `unit_ids=[unit_id của làn]`;
  - node `expand_context(state)`;
  - dạng kế hoạch ở Task 2.
- Produces:
  - `settle_plan(plan: dict | None, contexts: list[dict]) -> dict | None`: đặt lại nhãn của nguồn cố định theo `chunk_id`; với nhánh `search`, gán `found_labels` (các nhãn ngữ cảnh có `branch_ids` chứa id nhánh); bỏ nhánh mất nguồn hoặc không tìm được gì; bỏ unit rỗng; kế hoạch rỗng trả `None`.
  - `without_search(plan) -> dict | None`: bỏ mọi nhánh `search`.

- [ ] **Step 1: Viết test hỏng**

```python
from dataclasses import replace as dc_replace

from app.modules.tax_qa.workflows.case_plan import settle_plan, without_search
from app.shared.errors import IncompleteLegalContext, RetrievalError
from tests.unit.test_tax_qa_graph import retrieved

PLAN = {"version": 1, "units": [{"unit_id": "U1", "branches": [
    {"id": "B1", "case": "Sai mã số thuế", "relation": "asked", "search": None,
     "source": {"chunk_id": "k1", "label": "C1", "quote_index": 2, "quote": RULE_B}},
    {"id": "B3", "case": "Khấu trừ thuế GTGT đầu vào", "relation": "related", "source": None,
     "search": {"query": "điều kiện khấu trừ hóa đơn sai", "tax_type": "VAT"}}]}]}


def test_settle_plan_follows_the_chunk_not_the_old_label():
    contexts = [{"label": "C1", "chunk_id": "new", "branch_ids": ["B3"]},
                {"label": "C2", "chunk_id": "k1", "branch_ids": []}]
    settled = settle_plan(PLAN, contexts)
    b1, b3 = settled["units"][0]["branches"]
    assert b1["source"]["label"] == "C2" and b3["found_labels"] == ["C1"]


def test_settle_plan_drops_a_branch_whose_source_vanished_or_found_nothing():
    assert settle_plan(PLAN, [{"label": "C1", "chunk_id": "other", "branch_ids": []}]) is None
    assert [b["id"] for b in without_search(PLAN)["units"][0]["branches"]] == ["B1"]


class BranchRetrieval:
    """Fake retrieval: a VAT search finds two passages; expand_context passes candidates through."""

    def __init__(self, fail=None):
        self.fail, self.tax_types = fail, []

    async def hybrid_search(self, query, keywords, **kwargs):
        self.tax_types.append(kwargs.get("tax_types"))
        if self.fail == "search":
            raise RetrievalError("down")
        return [retrieved("vat1", .9, content="Thuế GTGT đầu vào được khấu trừ khi có hóa đơn hợp pháp."),
                retrieved("vat2", .9, content="Hóa đơn ghi sai được xử lý trước khi kê khai khấu trừ."),
                retrieved("vat3", .9, content="Đoạn thứ ba không được lấy vì quá giới hạn.")]

    async def rerank(self, query, candidates, top_k=None):
        return candidates[:top_k]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        if self.fail == "expand" and any(c.branch_ids for c in chunks):
            raise IncompleteLegalContext("too long")
        return chunks


def branch_state(**extra):
    old = dc_replace(retrieved("k1", .9, content=CONTENT), unit_ids=["U1"])
    return {"question": STATE["question"],
            "request_units": [{**UNITS[0], "query": "q", "fallback_query": "q", "keywords": []}],
            "candidates": [old], "context_chunks": [{**CONTEXT[0]}], "case_plan": PLAN, "source_type": "legal",
            "on_date": None, "company_context": {}, **extra}


def branch_deps(retrieval):
    d = deps(base_gateway(), retrieval)
    d.settings = d.settings.model_copy(update={"tax_qa_case_planning_enabled": True, "enable_jev": False,
                                                "relevance_threshold": 0.0})
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    return d


async def test_branch_search_uses_the_branch_tax_type_and_adds_at_most_two_passages():
    retrieval = BranchRetrieval()
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](branch_state())
    assert retrieval.tax_types == [["VAT"]]
    assert [c.chunk_id for c in out["candidates"]] == ["k1", "vat1", "vat2"]
    assert out["candidates"][1].branch_ids == ["B3"] and out["candidates"][1].unit_ids == ["U1"]
    b3 = out["case_plan"]["units"][0]["branches"][1]
    assert b3["found_labels"] and "response" not in out


@pytest.mark.parametrize("fail", ["search", "expand"])
async def test_branch_search_failure_keeps_the_old_context(fail):
    out = await make_nodes(branch_deps(BranchRetrieval(fail)), None)["retrieve_branches"](branch_state())
    assert "response" not in out and "context_chunks" not in out
    assert [b["id"] for b in out["case_plan"]["units"][0]["branches"]] == ["B1"]


async def test_branch_search_is_skipped_late_in_the_turn():
    import time
    retrieval = BranchRetrieval()
    state = branch_state(graph_started_at=time.perf_counter() - 60)
    out = await make_nodes(branch_deps(retrieval), None)["retrieve_branches"](state)
    assert retrieval.tax_types == [] and [b["id"] for b in out["case_plan"]["units"][0]["branches"]] == ["B1"]
```

Ghi chú cho người thực hiện: `FakeLLMGateway` không có route JEV. `branch_deps` tắt `enable_jev` và hạ `relevance_threshold` để fake `retrieved(..., .9)` qua ngưỡng cosine. Nếu chữ ký của `retrieved` khác, đọc `tests/unit/test_tax_qa_graph.py:17` và điều chỉnh. Nếu `SETTINGS` của file đó đã tắt JEV thì giữ nguyên.

- [ ] **Step 2: Chạy test, xác nhận hỏng** (`ImportError: settle_plan`).

- [ ] **Step 3: Code**

Thêm vào `app/modules/tax_qa/workflows/case_plan.py`:
```python
def _kept(plan: dict | None, keep) -> dict | None:
    if not plan:
        return None
    units = []
    for unit in plan["units"]:
        branches = [b2 for b in unit["branches"] if (b2 := keep(b)) is not None]
        if branches:
            units.append({**unit, "branches": branches})
    return {**plan, "units": units} if units else None


def without_search(plan: dict | None) -> dict | None:
    """The plan when no supplementary search ran or it failed: a case without a source is dropped (§4)."""
    return _kept(plan, lambda b: None if b["search"] else b)


def settle_plan(plan: dict | None, contexts: list[dict]) -> dict | None:
    """Re-attach the plan to the context after [C#] labels were renumbered (supplementary search, repair)."""
    labels = {c["chunk_id"]: c["label"] for c in contexts}

    def keep(b):
        if b["source"]:
            label = labels.get(b["source"]["chunk_id"])
            return {**b, "source": {**b["source"], "label": label}} if label else None
        found = [c["label"] for c in contexts if b["id"] in c.get("branch_ids", [])]
        return {**b, "found_labels": found} if found else None
    return _kept(plan, keep)
```

Trong `app/modules/tax_qa/workflows/nodes/retrieval.py`:
- import `from app.modules.tax_qa.workflows.case_plan import settle_plan, without_search` và `from dataclasses import replace` (nếu chưa có);
- thay node `retrieve_branches` rỗng bằng:
```python
    async def retrieve_branches(state):
        """Spec case-planning §4: one bounded search for each planned case that has no source yet. The search
        runs before the answer, so it costs no answer-model retry; existing passages are never pushed out."""
        plan = state.get("case_plan")
        searches = [(unit, b) for unit in (plan or {}).get("units", []) for b in unit["branches"] if b["search"]]
        if not searches:
            return {}

        def skipped(reason):
            if trace is not None:
                trace.record("case_branch_retrieval", time.perf_counter(),
                             output_excerpt=json.dumps({"skipped": reason}))
            return {"case_plan": without_search(plan)}

        started = state.get("graph_started_at")
        if started is not None and time.perf_counter() - started > settings.tax_qa_case_planning_retrieval_cutoff_s:
            return skipped("time_budget")
        units = {u["unit_id"]: u for u in state.get("request_units", [])}
        lanes = []
        for unit, b in searches:
            base = units.get(unit["unit_id"])
            if base is None:
                continue
            query = b["search"]["query"] + "\n" + base["request_quote"]
            lanes.append({**base, "unit_id": b["id"], "query": query, "fallback_query": query, "keywords": [],
                          "tax_type": b["search"]["tax_type"] or base.get("tax_type"), "requested_kinds": []})
        try:
            found, _ = await unit_search(state, lanes)
        except JevUnavailableError:
            raise
        except (LLMError, RetrievalError, OSError):
            return skipped("unavailable")
        owner = {b["id"]: unit["unit_id"] for unit, b in searches}
        have = {c.chunk_id for c in state.get("candidates", [])}
        added, per_branch = [], {}
        for chunk in found:
            branch = chunk.unit_ids[0]
            if chunk.chunk_id in have or per_branch.get(branch, 0) >= 2 or len(added) >= 3:
                continue
            per_branch[branch] = per_branch.get(branch, 0) + 1
            added.append(replace(chunk, unit_ids=[owner[branch]], branch_ids=[branch]))
            have.add(chunk.chunk_id)
        if not added:
            return skipped("nothing_found")
        candidates = [*state.get("candidates", []), *added]
        expanded = await expand_context({**state, "candidates": candidates})
        if expanded.get("response") or not expanded.get("context_chunks"):
            return skipped("context_budget")  # keep the verified context; never end the turn here
        settled = settle_plan(plan, expanded["context_chunks"])
        if trace is not None:
            trace.record("case_branch_retrieval", time.perf_counter(), output_excerpt=json.dumps({
                "added": [{"chunk_id": c.chunk_id, "branch_ids": c.branch_ids} for c in added]}))
        return {"candidates": candidates, **expanded, "case_plan": settled}
```
- Trong `repair_retrieval`, ngay sau `ranked = fair_context(lanes, settings.rerank_top_k)`:
```python
            # Passages found for a planned case stay through a repair: the plan and the answer may cite them.
            ranked += [c for c in state.get("candidates", []) if c.branch_ids
                       and c.chunk_id not in {r.chunk_id for r in ranked}]
```
- Và ngay trước `return {**update, **expanded}` của `repair_retrieval`:
```python
            if state.get("case_plan"):
                update["case_plan"] = settle_plan(state["case_plan"], expanded.get("context_chunks", []))
```

Thêm test cho repair (vào file test của task này):
```python
async def test_a_repair_keeps_branch_passages_and_relabels_the_plan():
    retrieval = BranchRetrieval()
    nodes = make_nodes(branch_deps(retrieval), None)
    state = branch_state()
    state.update(await nodes["retrieve_branches"](state))
    state.update(retrieval_repair_units=["U1"], retrieval_repair_claims=[])
    out = await nodes["repair_retrieval"](state)
    assert any(c.branch_ids == ["B3"] for c in out["candidates"])
    assert out["case_plan"]["units"][0]["branches"][0]["source"]["label"] in {c["label"] for c in out["context_chunks"]}
```

- [ ] **Step 4: Chạy test, xác nhận xanh;** chạy cả `tests/unit` và ruff.

- [ ] **Step 5: Liệt kê file đã sửa.**

---

### Task 4: Khối `CASE_PLAN` trong prompt answer v19 và checker v18

**Files:**
- Modify: `app/modules/tax_qa/workflows/case_plan.py` (thêm `format_case_plan`, `CASE_PLAN_ANSWER_RULES`, `CASE_PLAN_CHECK_RULE`)
- Modify: `app/modules/tax_qa/workflows/nodes/generation.py` (sau khối `if answer_version in CASE_VERSIONS:`)
- Modify: `app/modules/tax_qa/workflows/nodes/verification.py` (`check_support`, sau khối `if support_version in {"v16", "v17", "v18"}:`)
- Test: `tests/unit/test_case_planning.py`

**Interfaces:**
- Produces: `format_case_plan(plan: dict) -> str`; hằng `CASE_PLAN_ANSWER_RULES: str`, `CASE_PLAN_CHECK_RULE: str`.

- [ ] **Step 1: Viết test hỏng**

```python
from app.modules.tax_qa.workflows.case_plan import CASE_PLAN_ANSWER_RULES, CASE_PLAN_CHECK_RULE, format_case_plan

SETTLED = settle_plan(PLAN, [{"label": "C1", "chunk_id": "k1", "branch_ids": []},
                             {"label": "C2", "chunk_id": "vat1", "branch_ids": ["B3"]}])


def test_plan_block_names_each_case_with_its_source():
    text = format_case_plan(SETTLED)
    assert "không phải nguồn luật" in text
    assert "U1 B1 «Sai mã số thuế» (hỏi) → nguồn [C1][Q2]" in text
    assert "U1 B3 «Khấu trừ thuế GTGT đầu vào» (liên quan) → nguồn bổ sung [C2]" in text


async def answer_call(state):
    from tests.unit.test_per_part_decision import cit_raw
    d = deps(base_gateway(answer=cit_raw()), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    from app.modules.tax_qa.workflows.nodes.generation import make_nodes as generation_nodes
    await generation_nodes(d, None)["generate_with_citation"](state)
    return next(c for c in d.gateway.calls if c["task"] == "answer")


async def test_v19_generation_prompt_gets_the_plan_block_only_with_a_plan():
    from tests.unit.test_per_part_decision import cit_state
    call = await answer_call({**cit_state(), "case_plan": SETTLED})
    assert "CASE_PLAN" in call["user"] and CASE_PLAN_ANSWER_RULES.strip()[:40] in call["system"]
    assert "CASE_PLAN" not in (await answer_call(cit_state()))["user"]


async def test_v18_checker_prompt_gets_the_plan_block():
    from app.modules.tax_qa.workflows.nodes.verification import make_nodes as verification_nodes
    from tests.unit.test_per_part_decision import RESOLVED_U1, checker_raw, two_unit_state
    raw = checker_raw([RESOLVED_U1, {**RESOLVED_U1, "unit_id": "U2"}], claims=2, caveats=1)
    d = deps(base_gateway(verify=raw), None)
    d.prompts = PromptVersions(rewrite="v19", answer="v19", support="v18")
    await verification_nodes(d, None)["verify_support"]({**two_unit_state(), "case_plan": SETTLED})
    call = next(c for c in d.gateway.calls if c["task"] == "verify")
    assert CASE_PLAN_CHECK_RULE[:40] in call["system"] and "CASE_PLAN" in call["user"]
```

- [ ] **Step 2: Chạy test, xác nhận hỏng.**

- [ ] **Step 3: Code**

Thêm vào `case_plan.py`:
```python
CASE_PLAN_ANSWER_RULES = """
CASE_PLAN (trong USER) liệt kê các trường hợp mà nguồn xử lý khác nhau; đó là chỉ dẫn, không phải nguồn luật.
- Mỗi trường hợp có nguồn [C#][Q#]: ít nhất một statement của đúng unit_id đó trích chính [Q#] ấy. Chưa biết tình
  huống thuộc trường hợp nào: viết "Nếu/Trường hợp … thì …", application=null; dữ kiện đã cho thấy tình huống thuộc
  trường hợp nào: kết luận cho trường hợp đó kèm application.
- Không gộp hai trường hợp có quy định khác nhau vào cùng một statement.
- Trường hợp có "nguồn bổ sung": viết statement riêng nếu đoạn đó đủ căn cứ, nếu không thì bỏ qua.
- Khi hỏi lại, options của clarification ưu tiên đúng các trường hợp trong CASE_PLAN.
"""
CASE_PLAN_CHECK_RULE = (
    "\nMột ý gộp nhiều đối tượng dưới cùng một quy tắc thì quy tắc đó phải đúng cho từng đối tượng; nếu nguồn hoặc "
    "CASE_PLAN xếp một đối tượng vào trường hợp có quy định khác thì supported=false.")
RELATION_WORDS = {"asked": "hỏi", "related": "liên quan"}


def format_case_plan(plan: dict) -> str:
    lines = ["CASE_PLAN (các trường hợp nguồn xử lý khác nhau; không phải nguồn luật):"]
    for unit in plan["units"]:
        for b in unit["branches"]:
            where = (f"nguồn [{b['source']['label']}][Q{b['source']['quote_index']}]" if b["source"]
                     else "nguồn bổ sung " + "".join(f"[{label}]" for label in b.get("found_labels", [])))
            lines.append(f"{unit['unit_id']} {b['id']} «{b['case']}» ({RELATION_WORDS[b['relation']]}) → {where}")
    return "\n".join(lines)
```

`generation.py`: import `CASE_PLAN_ANSWER_RULES, format_case_plan` từ `app.modules.tax_qa.workflows.case_plan`. Ngay sau khối `if answer_version in CASE_VERSIONS: ... user += case_context(...)`:
```python
        if answer_version == "v19" and state.get("case_plan"):
            # Spec case-planning §5.1: the cases to state one by one; plan_violations checks it after rendering.
            system += CASE_PLAN_ANSWER_RULES
            user += "\n" + format_case_plan(state["case_plan"])
```

`verification.py` (`check_support`): import `CASE_PLAN_CHECK_RULE, format_case_plan`. Ngay sau dòng `user += case_context(state, include_units=support_version not in {"v17", "v18"})`:
```python
            if support_version == "v18" and state.get("case_plan"):
                system += CASE_PLAN_CHECK_RULE  # spec case-planning §6.1
                user += "\n" + format_case_plan(state["case_plan"])
```

- [ ] **Step 4: Chạy test, xác nhận xanh;** chạy cả `tests/unit` và ruff.

- [ ] **Step 5: Liệt kê file đã sửa.**

---

### Task 5: `plan_violations`, retry có đích danh và xử lý sau retry

**Files:**
- Modify: `app/modules/tax_qa/workflows/per_part.py` (thêm `plan_violations`)
- Modify: `app/modules/tax_qa/workflows/case_plan.py` (thêm `describe_violations`, `enforce_plan`, `PLAN_GAP_CAVEAT`)
- Modify: `app/modules/tax_qa/workflows/nodes/verification.py` (`validate_answer`, trước `if error is None and (guarded := gate_application(...))`)
- Test: `tests/unit/test_case_planning.py`

**Interfaces:**
- Produces:
  - `plan_violations(answer: dict, checks: list[dict], plan: dict | None) -> list[dict]`, mỗi phần tử là một trong hai dạng:
    - `{"kind": "missing_branch", "unit_id", "branch_id", "label", "quote_index", "quote"}`;
    - `{"kind": "merged_branches", "unit_id", "statement": int, "branch_ids": list[str], "claims": list[int]}`;
  - `describe_violations(violations, plan) -> str`;
  - `enforce_plan(answer, violations) -> dict`.

- [ ] **Step 1: Viết test hỏng**

```python
from app.modules.tax_qa.workflows.case_plan import PLAN_GAP_CAVEAT, describe_violations, enforce_plan
from app.modules.tax_qa.workflows.per_part import plan_violations

TWO = {"version": 1, "units": [{"unit_id": "U1", "branches": [
    {"id": "B1", "case": "Sai mã số thuế", "relation": "asked", "search": None,
     "source": {"chunk_id": "k1", "label": "C1", "quote_index": 2, "quote": RULE_B}},
    {"id": "B2", "case": "Chỉ sai tên người mua", "relation": "asked", "search": None,
     "source": {"chunk_id": "k1", "label": "C1", "quote_index": 1, "quote": RULE_A}}]}]}


def answer_of(claims, cited, items, caveats=()):
    """Rendered v19 answer: claim i cites the quotes in cited[i]; items maps claims to statements."""
    citations, refs = [], []
    for quotes in cited:
        row = []
        for quote in quotes:
            if {"label": "C1", "quote": quote} not in citations:
                citations.append({"label": "C1", "quote": quote})
            row.append(citations.index({"label": "C1", "quote": quote}) + 1)
        refs.append(row)
    return {"answer": "\n\n".join(c + " [C1]" for c in claims), "citations": citations, "caveats": list(caveats),
            "confidence": .8, "insufficient_context": False, "needs_clarification": False,
            "evidence_bindings": {"claims": refs, "caveats": [], "claim_units": ["U1"] * len(claims),
                                  "claim_applications": [None] * len(claims), "claim_items": items,
                                  "caveat_units": []}}


RESOLVED = [{"unit_id": "U1", "status": "resolved", "rule_evidence": [], "conditions": [], "reason": "x x"}]


def test_a_branch_nobody_cites_is_missing():
    answer = answer_of(["Sai mã số thuế thì lập hóa đơn điều chỉnh."], [[RULE_B]], [1])
    assert [(v["kind"], v["branch_id"]) for v in plan_violations(answer, RESOLVED, TWO)] == [("missing_branch", "B2")]


def test_one_statement_citing_two_branch_rules_merges_them():
    answer = answer_of(["Sai mã số thuế hoặc tên thì lập hóa đơn điều chỉnh."], [[RULE_B, RULE_A]], [1])
    (v,) = plan_violations(answer, RESOLVED, TWO)
    assert v["kind"] == "merged_branches" and v["branch_ids"] == ["B1", "B2"] and v["claims"] == [1]


def test_two_statements_one_per_branch_pass():
    answer = answer_of(["Nếu sai mã số thuế thì lập hóa đơn điều chỉnh.", "Nếu chỉ sai tên thì không lập lại."],
                       [[RULE_B], [RULE_A]], [1, 2])
    assert plan_violations(answer, RESOLVED, TWO) == []


def test_the_unknown_condition_the_question_asks_about_is_not_missing():
    asks = [{**RESOLVED[0], "status": "missing_facts", "conditions": [
        {"field": "transaction_type", "state": "unknown", "label": "C1", "quote": RULE_A, "facts": [],
         "reason": "Chưa biết."}]}]
    answer = answer_of(["Nếu sai mã số thuế thì lập hóa đơn điều chỉnh."], [[RULE_B]], [1])
    assert plan_violations(answer, asks, TWO) == []


def test_two_branches_on_one_rule_are_not_merged():
    same = {"version": 1, "units": [{"unit_id": "U1", "branches": [
        {**TWO["units"][0]["branches"][0]}, {**TWO["units"][0]["branches"][1], "source": TWO["units"][0]["branches"][0]["source"]}]}]}
    answer = answer_of(["Sai mã số thuế hoặc ... thì điều chỉnh."], [[RULE_B]], [1])
    assert plan_violations(answer, RESOLVED, same) == []


def test_after_the_retry_a_merged_statement_goes_and_a_missing_rule_is_quoted():
    answer = answer_of(["Sai mã số thuế hoặc tên thì điều chỉnh.", "Thời hạn xử lý theo quy định."],
                       [[RULE_B, RULE_A], [RULE_B]], [1, 2])
    fixed = enforce_plan(answer, plan_violations(answer, RESOLVED, TWO))
    assert "Sai mã số thuế hoặc tên" not in fixed["answer"] and "Thời hạn" in fixed["answer"]
    fixed = enforce_plan(answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1]),
                         plan_violations(answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1]), RESOLVED, TWO))
    assert fixed["caveats"][-1] == PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_A)
    assert {"label": "C1", "quote": RULE_A} in fixed["citations"]
    assert len(fixed["evidence_bindings"]["caveats"]) == len(fixed["caveats"])


def test_dropping_merged_statements_never_empties_the_answer():
    answer = answer_of(["Sai mã số thuế hoặc tên thì điều chỉnh."], [[RULE_B, RULE_A]], [1])
    assert enforce_plan(answer, plan_violations(answer, RESOLVED, TWO))["answer"].strip()


def test_violation_message_names_the_case_and_its_rule():
    answer = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1])
    message = describe_violations(plan_violations(answer, RESOLVED, TWO), TWO)
    assert "B2" in message and "Chỉ sai tên người mua" in message and "[C1][Q1]" in message
```

Thêm test ở mức node (cùng file), theo mẫu dùng `make_nodes(...)["validate_answer"]`:
```python
async def test_validate_answer_retries_once_then_enforces_the_plan():
    d = planning_deps({})
    nodes = make_nodes(d, None)
    answer = answer_of(["Sai mã số thuế thì điều chỉnh."], [[RULE_B]], [1])
    answer["case_assessments"] = RESOLVED
    state = {"question": "q", "intent": "tax_question", "context_chunks": quote_contexts(CONTEXT, "v19"),
             "case_plan": TWO, "answer": answer, "retry_count": 0, "request_units": UNITS}
    first = await nodes["validate_answer"](state)
    assert "B2" in first["validation_error"]
    second = await nodes["validate_answer"]({**state, "retry_count": 1})
    assert second["validation_error"] is None
    assert second["answer"]["caveats"][-1] == PLAN_GAP_CAVEAT.format(label="C1", quote=RULE_A)


async def test_validate_answer_ignores_the_plan_for_a_pure_question_or_no_basis():
    nodes = make_nodes(planning_deps({}), None)
    base = {"question": "q", "intent": "tax_question", "context_chunks": quote_contexts(CONTEXT, "v19"),
            "case_plan": TWO, "retry_count": 0, "request_units": UNITS}
    for answer in ({"answer": "", "needs_clarification": True, "missing_field": "transaction_type"},
                   {"answer": "", "insufficient_context": True}):
        out = await nodes["validate_answer"]({**base, "answer": answer})
        assert "B2" not in (out.get("validation_error") or "")
```
Ghi chú cho người thực hiện: `validate_answer` kiểm cả trích dẫn có thật trong ngữ cảnh (`check_quotes`). `CONTEXT` dùng `RULE_A`, `RULE_B` nguyên văn, nên quote `RULE_A`, `RULE_B` hợp lệ. Nếu `check_quotes` cần thêm khóa ngữ cảnh, đọc `domain/citations.py` và bổ sung vào `CONTEXT`, không nới kiểm tra.

- [ ] **Step 2: Chạy test, xác nhận hỏng.**

- [ ] **Step 3: Code**

`per_part.py`, thêm cuối file:
```python
def plan_violations(answer: dict, checks: list[dict], plan: dict | None) -> list[dict]:
    """Spec case-planning §5.3: a planned case with a fixed rule that no claim or caveat of its unit cites, and a
    statement citing the rules of two planned cases with different rules (live 30/10 022: "sai mã số thuế hoặc tên
    hàng" put under one procedure). A case whose rule is the asked unknown condition is the question's own option."""
    bindings = answer.get("evidence_bindings") or {}
    claim_units = bindings.get("claim_units")
    if not plan or claim_units is None:
        return []
    citations = answer.get("citations", [])

    def cited(refs):
        return {(citations[i - 1]["label"], normalize(citations[i - 1].get("quote", "")))
                for i in refs if 1 <= i <= len(citations)}

    said: dict[str, set] = {}
    for unit, refs in [*zip(claim_units, bindings.get("claims", []), strict=False),
                       *zip(bindings.get("caveat_units") or [], bindings.get("caveats", []), strict=False)]:
        said.setdefault(unit, set()).update(cited(refs))
    items = bindings.get("claim_items") or list(range(1, len(claim_units) + 1))
    statements: dict[int, dict] = {}
    for n, (unit, refs) in enumerate(zip(claim_units, bindings.get("claims", []), strict=False), 1):
        entry = statements.setdefault(items[n - 1], {"unit": unit, "keys": set(), "claims": []})
        entry["keys"].update(cited(refs))
        entry["claims"].append(n)
    by_unit = {c["unit_id"]: c for c in checks}
    violations = []
    for unit in plan["units"]:
        check = by_unit.get(unit["unit_id"])
        if check is None or check["status"] == "source_missing":
            continue
        unknown = {(c["label"], normalize(c["quote"])) for c in check.get("conditions", [])
                   if c.get("state") == "unknown" and c.get("quote")}
        fixed = [(b, (b["source"]["label"], normalize(b["source"]["quote"]))) for b in unit["branches"]
                 if b["source"]]
        for b, key in fixed:
            if key not in said.get(unit["unit_id"], set()) and key not in unknown:
                violations.append({"kind": "missing_branch", "unit_id": unit["unit_id"], "branch_id": b["id"],
                                   "label": b["source"]["label"], "quote_index": b["source"]["quote_index"],
                                   "quote": b["source"]["quote"]})
        for item, entry in statements.items():
            hits = [(b, key) for b, key in fixed if entry["unit"] == unit["unit_id"] and key in entry["keys"]]
            if len({key for _, key in hits}) >= 2:
                violations.append({"kind": "merged_branches", "unit_id": unit["unit_id"], "statement": item,
                                   "branch_ids": [b["id"] for b, _ in hits], "claims": entry["claims"]})
    return violations
```

`case_plan.py`, thêm import `from app.modules.tax_qa.domain.citations import split_claims` và `from app.modules.tax_qa.workflows.statement_answer import retain_statement_evidence`, rồi:
```python
PLAN_GAP_CAVEAT = "Trường hợp khác, nguồn quy định riêng tại [{label}]: «{quote}»"


def describe_violations(violations: list[dict], plan: dict) -> str:
    names = {b["id"]: b["case"] for unit in plan["units"] for b in unit["branches"]}
    parts = []
    for v in violations:
        if v["kind"] == "missing_branch":
            parts.append(f"Trường hợp {v['branch_id']} «{names.get(v['branch_id'], '')}» [{v['label']}]"
                         f"[Q{v['quote_index']}] của {v['unit_id']} chưa có statement nào nêu; thêm một statement "
                         "trích đúng [Q#] đó")
        else:
            parts.append(f"Statement {v['statement']} gộp các trường hợp {', '.join(v['branch_ids'])} có quy định "
                         "khác nhau; tách thành từng statement, mỗi statement trích câu của đúng một trường hợp")
    return "Câu trả lời chưa theo CASE_PLAN: " + "; ".join(parts) + "."


def enforce_plan(answer: dict, violations: list[dict]) -> dict:
    """After the one retry (§5.4): drop statements that merge cases, unless nothing would remain, and quote each
    missing case's rule verbatim as a code-written caveat. No model wording reaches the user here."""
    claims = split_claims(answer.get("answer", ""))
    merged = {n for v in violations if v["kind"] == "merged_branches" for n in v["claims"]}
    keep = [n for n in range(1, len(claims) + 1) if n not in merged]
    out = answer
    if merged and keep:
        out = retain_statement_evidence(answer, keep, list(range(1, len(answer.get("caveats", [])) + 1)))
    bindings = {k: list(v) for k, v in (out.get("evidence_bindings") or {}).items()}
    citations, caveats = list(out.get("citations", [])), list(out.get("caveats", []))
    for v in violations:
        if v["kind"] != "missing_branch":
            continue
        citation = {"label": v["label"], "quote": v["quote"]}
        if citation not in citations:
            citations.append(citation)
        caveats.append(PLAN_GAP_CAVEAT.format(label=v["label"], quote=v["quote"]))
        bindings.setdefault("caveats", []).append([citations.index(citation) + 1])
        if "caveat_units" in bindings:
            bindings["caveat_units"].append(v["unit_id"])
    return {**out, "citations": citations, "caveats": caveats, "evidence_bindings": bindings}
```
Nếu import `retain_statement_evidence` tạo vòng import (`statement_answer` → … → `case_plan`), chuyển import vào trong thân `enforce_plan`.

`verification.py`, `validate_answer`: import `plan_violations` (cùng chỗ import `unit_outcomes, violating_claims`) và `describe_violations, enforce_plan`. Ngay trước dòng `if error is None and (guarded := gate_application({**state, "citation_check": report}, answer)):`, thêm:
```python
        plan_fix = {}
        if (error is None and state.get("case_plan") and not answer.get("needs_clarification")
                and not answer.get("insufficient_context")):
            violations = plan_violations(answer, answer.get("case_assessments") or [], state["case_plan"])
            if violations:
                report["case_plan_violations"] = violations
                if trace is not None:
                    trace.record("case_plan_violations", time.perf_counter(), output_excerpt=json.dumps(
                        {"attempt": state.get("retry_count", 0), "violations": violations}, ensure_ascii=False))
                if state.get("retry_count", 0) < 1:
                    # One answer retry naming each case (§5.4); a schema repair lost content live (022, 30/10).
                    return {"validation_error": describe_violations(violations, state["case_plan"]),
                            "failed_labels": [], "citation_check": report, "failed_claims": sorted(
                                {n for v in violations if v["kind"] == "merged_branches" for n in v["claims"]})}
                answer = enforce_plan(answer, violations)
                plan_fix = {"answer": answer}
```
Và thêm `**plan_fix` vào cả hai lệnh `return` phía sau trong `validate_answer` (nhánh `guarded` và `return` cuối), để câu trả lời đã sửa đi tiếp.

- [ ] **Step 4: Chạy test, xác nhận xanh;** chạy cả `tests/unit` và ruff.

- [ ] **Step 5: Liệt kê file đã sửa.**

---

### Task 6: Script chẩn đoán chạy cả bước liệt kê, và tài liệu

**Files:**
- Modify: `scripts/diagnose_stage_retrieval.py`
- Modify: `docs/specs/2026-10-30-case-planning-design.md` (dòng trạng thái)
- Modify: `docs/OPEN_REQUESTS_20261028.md` (mục per-part: thêm mục case planning, trạng thái "code xong, chưa đo")
- Test: không có test mới; chạy `--help` của script.

**Interfaces:**
- Consumes: node `plan_cases`, `retrieve_branches` (Task 1–3).

- [ ] **Step 1: Sửa script**

Trong `main` của `scripts/diagnose_stage_retrieval.py`, sau `state.update(await nodes["expand_context"](state))`:
```python
        if settings.tax_qa_case_planning_enabled:
            # Paid when on: one cheap planning call plus a bounded branch search (spec case-planning §6.5 step 1).
            state.update(await nodes["plan_cases"](state))
            state.update(await nodes["retrieve_branches"](state))
```
Thêm `"case_plan": state.get("case_plan")` vào mỗi `rows.append({...})`, và sửa docstring đầu file: "with TAX_QA_CASE_PLANNING_ENABLED=true it also runs plan_cases (one model_rewrite call) and the branch search".

- [ ] **Step 2: Kiểm**

Run: `.venv/Scripts/python.exe scripts/diagnose_stage_retrieval.py --help` → in usage, không lỗi import.
Run: ruff sạch.

- [ ] **Step 3: Tài liệu**
- Spec: đổi dòng trạng thái thành "người dùng duyệt spec 30/10; code xong sau cờ, chưa đo live".
- `OPEN_REQUESTS_20261028.md`: thêm mục "Case planning (spec 2026-10-30-case-planning)": cờ `TAX_QA_CASE_PLANNING_ENABLED` tắt mặc định; chờ duyệt đo theo spec §6.5 (bước 1 khoảng 0,01–0,02 USD; bước 2 khoảng 0,08 USD).

- [ ] **Step 4: Liệt kê file đã sửa** (toàn plan) để người dùng commit tay.
