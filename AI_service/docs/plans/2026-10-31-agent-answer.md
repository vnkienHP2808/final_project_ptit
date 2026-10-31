# Một model nghiên cứu và trả lời (agent answer): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đưa đúng logic của spike 2 vào graph thật, sau cờ `tax_qa_agent_answer_enabled`. Logic đó gồm: một model (Luna) tự tìm thêm nguồn rồi trả lời; checker chỉ góp ý; model sửa một lần; code kiểm trích dẫn và số tiền. Spike 2 đạt 38/50 (76%).

**Architecture:**
- Bốn node mới sau `expand_context`, nằm ở `workflows/nodes/agent.py`: `agent_research` (vòng tìm thêm nằm trong node), `agent_check`, `agent_revise`, `agent_respond`.
- Schema và hàm thuần nằm ở `workflows/agent_answer.py`. Module này không import từ gói `nodes`.
- `build_response_fields` nằm ở `nodes/agent.py`, vì nó cần hằng số và `resolve_citations` của `nodes.common`.
- Phần đầu của graph và `ChatResponse` giữ nguyên. Khi tắt cờ, graph y như hiện nay.

**Tech Stack:** Python 3.12, Pydantic v2, LangGraph, pytest (asyncio auto), ruff. Lệnh chạy trong `C:\Đồ_án\final_project_ptit\AI_service` với `.venv/Scripts/python.exe`.

**Spec:** `docs/specs/2026-10-31-agent-answer-design.md`. Đọc hết trước khi làm bất kỳ task nào. Kết quả spike nằm ở `docs/verification/SINGLE_AGENT_SPIKE_20261031/`; code tham chiếu là `spike_full50.py` (prompt, schema, `search`, `verify`, `render`).

## Global Constraints
- **Git:** không commit, không tạo nhánh, không push; người dùng commit tay. Mỗi task kết thúc bằng danh sách file đã sửa hoặc tạo.
- **Không gọi model trả phí:** test dùng `FakeLLMGateway` (`tests/conftest.py`) và retrieval giả. Không khởi động BE.
- **Không sửa:** `.env`, `../backend`, `../frontend`, `../db`. Không đổi schema DB, `ChatResponse` hay API công khai.
- **Cờ tắt** (mặc định) thì hành vi không đổi. Mọi test hiện có phải xanh mà không sửa kỳ vọng của chúng.
- **Không đưa câu hỏi hay đáp án** của `tests/eval/supermarket_qa.v1.json` vào prompt, code hay test.
- **Prompt chép nguyên văn từ spike 2,** chỉ thêm đúng các câu spec §4.1 cho phép.
- **Phong cách:** viết theo code xung quanh. Comment ngắn giải thích lý do; tên tiếng Anh; chuỗi hiển thị tiếng Việt; dòng ≤ 120 ký tự.
- **Sau mỗi task:**
  - `.venv/Scripts/python.exe -m ruff check app tests scripts` sạch;
  - `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider` xanh.

## Review Focus
1. **Model đề nghị tìm, nhưng truy hồi trả `response` lỗi hoặc ném `RetrievalError`.** Lượt hiện tại phải được giữ, không kết thúc cả lượt chat bằng lỗi. Test ở Task 3.
2. **Lựa chọn hỏi lại trỏ sai nhãn, hoặc chỉ còn 1 lựa chọn hợp lệ.** Bỏ hết lựa chọn nhưng giữ câu hỏi; `clarification_field` vẫn có (nếu model để null thì dùng `details`). Test ở Task 2 và Task 5.
3. **Checker trả verdict cho số statement ngoài khoảng, hoặc thiếu verdict.** Bỏ qua verdict ngoài khoảng, không lỗi index. Test ở Task 4.
4. **Hết giờ ở từng điểm quyết định** (lượt tìm, checker, sửa). Câu trả lời vẫn ra, kèm caveat phù hợp. Test ở Task 3, 4, 5.
5. **Cờ bật nhưng truy hồi không có đoạn nào.** Đi `ask_clarification` như cũ, không gọi model trả lời. Test ở Task 5.

---

### Task 1: Cờ, state, schema và prompt

**Files:**
- Modify: `app/config.py` (ngay sau `tax_qa_case_planning_extra_context_tokens`)
- Modify: `app/modules/tax_qa/workflows/state.py`
- Create: `app/modules/tax_qa/workflows/agent_answer.py`
- Create: `app/prompts/agent_answer.v1.md`, `app/prompts/agent_revise.v1.md`, `app/prompts/agent_check.v1.md`
- Test: `tests/unit/test_agent_answer.py` (file mới, dùng cho cả plan)

**Interfaces:**
- Produces:
  - Settings:
    - `tax_qa_agent_answer_enabled: bool = False`
    - `tax_qa_agent_extra_context_tokens: int = 3000`
    - `tax_qa_agent_call_seconds: float = 15.0`
    - `tax_qa_agent_search_seconds: float = 5.0`
    - `tax_qa_agent_check_seconds: float = 8.0`
  - State: `agent_chunks`, `agent_turns`, `agent_turn`, `agent_kept`, `agent_dropped`, `agent_review`, `agent_searches`.
  - Trong `agent_answer.py`:
    - Model: `Ref`, `Case`, `Search`, `Statement`, `Option`, `AgentTurn`, `Verdict`, `CheckResult`.
    - Hằng: `MAX_ROUNDS = 2`, `MAX_SEARCHES = 2`, `MAX_NEW_PER_ROUND = 3`, `MIN_OPTIONS = 2`, `MAX_OPTIONS = 4`.
    - `FIELD_GUIDE: str`.

- [ ] **Step 1: Viết test thất bại**

Tạo `tests/unit/test_agent_answer.py`:

```python
"""Agent answer (spec 2026-10-31-agent-answer): one model researches and answers; a checker only gives feedback."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.modules.tax_qa.domain.clarification import QUESTIONS
from app.modules.tax_qa.workflows.agent_answer import FIELD_GUIDE, AgentTurn, CheckResult
from app.prompts.registry import load_prompt, render_prompt

SPIKE_OPENING = ("Bạn là trợ lý thuế/kế toán cho doanh nghiệp Việt Nam. Bạn tự nghiên cứu rồi trả lời, CHỈ dựa trên "
                 "NGUỒN.")


def turn(**fields):
    """An AgentTurn wire dict; every field is present, as strict JSON requires."""
    return {"cases": [], "searches": [], "statements": [], "clarification": None, "clarification_field": None,
            "clarification_options": [], "missing": [], **fields}


def test_flag_defaults_off_with_spike_limits():
    settings = Settings(_env_file=None)
    assert settings.tax_qa_agent_answer_enabled is False
    assert settings.tax_qa_agent_extra_context_tokens == 3000
    assert (settings.tax_qa_agent_call_seconds, settings.tax_qa_agent_search_seconds,
            settings.tax_qa_agent_check_seconds) == (15.0, 5.0, 8.0)


def test_agent_turn_accepts_a_question_with_options_and_rejects_unknown_fields():
    parsed = AgentTurn.model_validate(turn(
        clarification="Khoản giảm là loại nào?", clarification_field="transaction_type",
        clarification_options=[{"choice": "Chiết khấu thương mại", "evidence": {"label": "C1", "quote_index": 2}}]))
    assert parsed.clarification_options[0].evidence.label == "C1"
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(extra=1))
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(clarification_field="not_a_field"))


def test_check_result_is_one_verdict_per_statement():
    parsed = CheckResult.model_validate({"verdicts": [{"statement": 1, "supported": False, "problem": "sai"}]})
    assert parsed.verdicts[0].supported is False


def test_answer_prompt_keeps_the_spike_text_and_lists_every_field_from_the_table():
    system, user = render_prompt("agent_answer", "v1", fields=FIELD_GUIDE, on_date="2026-10-26", company="{}",
                                 question="Q?", rounds_left="2", previous="", context="[C1] ...")
    assert system.startswith(SPIKE_OPENING)
    assert "5. missing: phần của câu hỏi mà NGUỒN vẫn không có sau khi đã tìm; không có thì []." in system
    for name in QUESTIONS:
        assert f"- {name}: " in system
    assert user.startswith("Ngày áp dụng: 2026-10-26\nHồ sơ doanh nghiệp: {}\nCâu hỏi: Q?\nSố lượt tìm còn lại: 2")
    assert user.endswith("NGUỒN:\n[C1] ...")


def test_revise_prompt_has_the_same_system_as_the_answer_prompt():
    assert load_prompt("agent_revise", "v1")[0] == load_prompt("agent_answer", "v1")[0]


def test_check_prompt_is_the_spike_checker():
    system, _ = load_prompt("agent_check", "v1")
    assert system.startswith("Bạn kiểm độc lập từng statement của một câu trả lời thuế/kế toán")
    assert system.endswith("Trả đúng một verdict cho mỗi statement.")
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: lỗi khi import (`ModuleNotFoundError: app.modules.tax_qa.workflows.agent_answer`).

- [ ] **Step 3: Thêm setting**

Trong `app/config.py`, ngay sau dòng `tax_qa_case_planning_extra_context_tokens`:

```python
    # spec 2026-10-31-agent-answer: one model researches and answers, a checker only gives feedback.
    tax_qa_agent_answer_enabled: bool = False
    tax_qa_agent_extra_context_tokens: int = Field(default=3000, ge=0)  # beyond max_context_tokens, for searches
    # Measured spike-2 latencies; a step runs only if the turn can still finish it inside chat_deadline_seconds.
    tax_qa_agent_call_seconds: float = Field(default=15.0, ge=0)
    tax_qa_agent_search_seconds: float = Field(default=5.0, ge=0)
    tax_qa_agent_check_seconds: float = Field(default=8.0, ge=0)
```

- [ ] **Step 4: Thêm trường vào state**

Trong `app/modules/tax_qa/workflows/state.py`, ngay sau dòng `case_plan: ...`:

```python
    # spec agent-answer §3.4: the agent's numbered context, its turns, what code kept and what the checker said
    agent_chunks: list[dict[str, Any]]
    agent_turns: list[dict]
    agent_turn: dict
    agent_kept: list[dict]
    agent_dropped: list[dict]
    agent_review: dict | None
    agent_searches: list[dict]
```

- [ ] **Step 5: Tạo `app/modules/tax_qa/workflows/agent_answer.py` (schema và hằng)**

```python
"""Agent answer (spec 2026-10-31-agent-answer): one model researches and answers from numbered source sentences; a
checker only gives feedback; code checks every citation and amount. Pure code: no import from the nodes package."""

from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict

from app.modules.tax_qa.domain.clarification import QUESTIONS, MissingField
from app.tax_codes import ALL_CODES

MAX_ROUNDS = 2  # search rounds; the turn after the last one must answer
MAX_SEARCHES = 2  # per round
MAX_NEW_PER_ROUND = 3  # new seed passages per round
MIN_OPTIONS = 2
MAX_OPTIONS = 4
# The field names the model may file a question under, with their meaning (one table, never copied by hand).
FIELD_GUIDE = "\n".join(f"- {name}: {question}" for name, question in QUESTIONS.items())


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


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    choice: str
    evidence: Ref


class AgentTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    cases: list[Case]
    searches: list[Search]
    statements: list[Statement]
    clarification: str | None
    clarification_field: MissingField | None  # new vs spike 2: lets the next turn read a short reply
    clarification_options: list[Option]  # new vs spike 2
    missing: list[str]


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    statement: int
    supported: bool
    problem: str


class CheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider_strict_json: ClassVar[bool] = True
    verdicts: list[Verdict]
```

- [ ] **Step 6: Tạo `app/prompts/agent_answer.v1.md`**

Phần SYSTEM là `SYSTEM` của spike 2 chép nguyên văn. Chỉ thêm 3 dòng sau mục 4 và khối DANH SÁCH DỮ KIỆN, đúng như spec §4.1.

```markdown
### SYSTEM
Bạn là trợ lý thuế/kế toán cho doanh nghiệp Việt Nam. Bạn tự nghiên cứu rồi trả lời, CHỈ dựa trên NGUỒN.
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
   Khi có clarification: clarification_field là tên dữ kiện còn thiếu, chọn trong DANH SÁCH DỮ KIỆN; clarification_options
   là 2–4 lựa chọn, mỗi lựa chọn là một trường hợp đã nêu ở statements, evidence là [C#][Q#] của câu nguồn nêu nó.
   Không có clarification thì clarification_field là null và clarification_options là [].
5. missing: phần của câu hỏi mà NGUỒN vẫn không có sau khi đã tìm; không có thì [].

DANH SÁCH DỮ KIỆN (tên: nghĩa):
{{fields}}

### USER
Ngày áp dụng: {{on_date}}
Hồ sơ doanh nghiệp: {{company}}
Câu hỏi: {{question}}
Số lượt tìm còn lại: {{rounds_left}}{{previous}}

NGUỒN:
{{context}}
```

- [ ] **Step 7: Tạo `app/prompts/agent_revise.v1.md`**

Phần SYSTEM chép y hệt `agent_answer.v1.md`, kể cả `{{fields}}`. Có test so sánh hai bản. Phần USER là câu lệnh sửa của spike 2:

```markdown
### SYSTEM
<chép nguyên văn toàn bộ phần SYSTEM của agent_answer.v1.md, từ "Bạn là trợ lý thuế/kế toán" tới "{{fields}}">

### USER
Ngày áp dụng: {{on_date}}
Hồ sơ doanh nghiệp: {{company}}
Câu hỏi: {{question}}
Số lượt tìm còn lại: 0 (searches phải là [])

BẢN TRẢ LỜI TRƯỚC CỦA BẠN:
{{previous}}

GÓP Ý CỦA NGƯỜI KIỂM TRA ĐỘC LẬP (có thể đúng hoặc sai):
{{notes}}
Đối chiếu lại với câu nguồn. Góp ý đúng thì sửa hoặc bỏ statement đó; góp ý sai (câu nguồn thực sự nói vậy) thì giữ nguyên. Giữ các statement không bị góp ý.

NGUỒN:
{{context}}
```

(Dòng `<chép nguyên văn …>` ở trên là chỉ dẫn cho người làm, không phải nội dung file. File thật chứa văn bản SYSTEM đầy đủ.)

- [ ] **Step 8: Tạo `app/prompts/agent_check.v1.md`** (là `CHECK_SYSTEM` của spike 2)

```markdown
### SYSTEM
Bạn kiểm độc lập từng statement của một câu trả lời thuế/kế toán, chỉ đối chiếu với các câu nguồn mà
statement đó trích (in nguyên văn bên dưới). supported=false khi:
- câu nguồn không nói điều đó, hoặc nói khác (điều kiện, ngoại lệ, đối tượng, sắc thuế, số liệu, thời hạn);
- statement mở rộng quy tắc sang đối tượng, giao dịch hoặc sắc thuế mà câu nguồn không nêu;
- statement khẳng định tình huống của người dùng thuộc một trường hợp, trong khi câu hỏi và hồ sơ chưa cho dữ kiện
  đó. Statement dạng "Nếu/Trường hợp X thì Y" không khẳng định tình huống nên không phạm lỗi này.
problem: một câu ngắn nêu đúng lỗi; supported=true thì problem="". Không chấm phần câu trả lời còn thiếu.
Trả đúng một verdict cho mỗi statement.

### USER
Câu hỏi: {{question}}
Hồ sơ doanh nghiệp: {{company}}

{{statements}}
```

- [ ] **Step 9: Chạy test, xác nhận xanh**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: 6 passed.

- [ ] **Step 10: Ruff, toàn bộ test, liệt kê file**

Run: `.venv/Scripts/python.exe -m ruff check app tests scripts` và `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider`
Expected: sạch / xanh. Liệt kê file đã sửa hoặc tạo. Không commit.

---

### Task 2: Hàm thuần — đánh số câu, code kiểm, lựa chọn, render, ngân sách thời gian

**Files:**
- Modify: `app/modules/tax_qa/workflows/agent_answer.py`
- Test: `tests/unit/test_agent_answer.py`

**Interfaces:**
- Consumes: các schema của Task 1.
- Produces (trong `agent_answer.py`):
  - `quoted_chunks(context_chunks: list[dict]) -> list[dict]`: thêm `"quotes": list[str]`.
  - `numbered(chunks: list[dict]) -> list[dict]`: `content` thành các dòng `[Q#] câu`.
  - `passage_entry(label: str, chunk) -> dict`: từ `RetrievedChunk` sang dict ngữ cảnh có `quotes`.
  - `remaining_seconds(state: dict, deadline_s: float) -> float | None`
  - `has_time(state: dict, deadline_s: float, need_s: float) -> bool`
  - `verify_statements(turn: AgentTurn, chunks: list[dict], question: str) -> tuple[list[dict], list[dict]]`:
    - mỗi mục kept là `{"text": str, "refs": [[label, quote_index], ...], "quotes": [str, ...]}`;
    - mỗi mục dropped là `{"text": str, "reason": "citation_not_in_sources" | "amount_not_in_quotes"}`.
  - `checked_options(turn: AgentTurn, chunks: list[dict]) -> list[dict]`: mỗi mục `{"choice", "label", "quote"}`; trả `[]` khi còn < `MIN_OPTIONS`.
  - `render_answer(kept: list[dict], missing: list[str]) -> str`

- [ ] **Step 1: Viết test thất bại** (thêm vào cuối `tests/unit/test_agent_answer.py`)

Thêm vào khối import ở đầu file:

```python
import time

from app.modules.tax_qa.domain.citations import source_quote_blocks_v2
from app.modules.tax_qa.workflows.agent_answer import (
    checked_options,
    has_time,
    numbered,
    quoted_chunks,
    render_answer,
    verify_statements,
)
```

Thêm phần test:

```python
CONTENT = ("Điều 5. Khấu trừ thuế\nThuế GTGT đầu vào được khấu trừ khi có hóa đơn hợp pháp.\n"
           "Xe dưới 9 chỗ chỉ được khấu trừ phần giá đến 1,6 tỷ đồng.")
OTHER = "Điều 6. Hoàn thuế\nCơ sở kinh doanh được hoàn thuế khi số thuế đầu vào chưa khấu trừ hết."


def chunk(label="C1", content=CONTENT, chunk_id="k1", path="Điều 5"):
    return {"label": label, "chunk_id": chunk_id, "document_number": "99/2099/TT-TEST", "document_title": "Mẫu",
            "structure_path": path, "content": content, "token_count": 40}


def qi(content, needle):
    """1-based index of the source sentence holding `needle`, as the model would cite it."""
    return next(i for i, q in enumerate(source_quote_blocks_v2(content), 1) if needle in q)


def st(text, *refs):
    return {"text": text, "evidence": [{"label": lab, "quote_index": i} for lab, i in refs]}


CHUNKS = quoted_chunks([chunk(), chunk("C2", OTHER, "k2", "Điều 6")])
INVOICE_Q = qi(CONTENT, "hóa đơn hợp pháp")
CAR_Q = qi(CONTENT, "1,6 tỷ")


def test_numbered_writes_each_sentence_with_its_index():
    assert numbered(CHUNKS)[0]["content"].splitlines()[INVOICE_Q - 1].startswith(f"[Q{INVOICE_Q}] ")


def test_a_statement_keeps_its_verbatim_quote_and_bad_refs_are_dropped():
    kept, dropped = verify_statements(AgentTurn.model_validate(turn(statements=[
        st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q)),
        st("Sai nhãn.", ("C9", 1)),
        st("Sai số câu.", ("C1", 99)),
        st("Một ref đúng, một ref sai.", ("C1", INVOICE_Q), ("C9", 1)),
    ])), CHUNKS, "Q?")
    assert [k["text"] for k in kept] == ["Được khấu trừ khi có hóa đơn hợp pháp."]
    assert kept[0]["refs"] == [["C1", INVOICE_Q]]
    assert kept[0]["quotes"] == [source_quote_blocks_v2(CONTENT)[INVOICE_Q - 1]]
    assert [d["reason"] for d in dropped] == ["citation_not_in_sources"] * 3


def test_an_amount_must_be_in_the_question_or_the_cited_quote():
    statements = [st("Chỉ khấu trừ phần giá đến 1,6 tỷ đồng.", ("C1", CAR_Q)),
                  st("Xe giá 2 tỷ đồng vượt ngưỡng.", ("C1", CAR_Q))]
    kept, dropped = verify_statements(AgentTurn.model_validate(turn(statements=statements)), CHUNKS, "Q?")
    assert [k["text"] for k in kept] == ["Chỉ khấu trừ phần giá đến 1,6 tỷ đồng."]
    assert dropped == [{"text": "Xe giá 2 tỷ đồng vượt ngưỡng.", "reason": "amount_not_in_quotes"}]
    kept, _ = verify_statements(AgentTurn.model_validate(turn(statements=statements)), CHUNKS,
                                "Mua xe giá 2 tỷ đồng thì sao?")
    assert len(kept) == 2


def test_options_keep_only_valid_sources_and_need_at_least_two():
    def options(*refs):
        return AgentTurn.model_validate(turn(clarification="Loại nào?", clarification_field="purpose",
                                             clarification_options=[{"choice": f"O{n}", "evidence": {
                                                 "label": lab, "quote_index": i}} for n, (lab, i) in enumerate(refs)]))
    good = checked_options(options(("C1", INVOICE_Q), ("C2", 1), ("C9", 1)), CHUNKS)
    assert [(o["choice"], o["label"]) for o in good] == [("O0", "C1"), ("O1", "C2")]
    assert good[0]["quote"] == source_quote_blocks_v2(CONTENT)[INVOICE_Q - 1]
    assert checked_options(options(("C1", INVOICE_Q), ("C9", 1)), CHUNKS) == []
    many = checked_options(options(*[("C1", INVOICE_Q)] * 6), CHUNKS)
    assert len(many) == 4


def test_render_lists_statements_with_labels_and_the_missing_line_only():
    kept = [{"text": "A.", "refs": [["C1", 1], ["C1", 2], ["C2", 1]], "quotes": ["x", "y", "z"]}]
    assert render_answer(kept, ["phần B"]) == "A. [C1][C2]\n\nNguồn trong kho chưa có: phần B"
    assert render_answer(kept, []) == "A. [C1][C2]"


def test_time_budget_reads_the_graph_start():
    assert has_time({}, 55, 999) is True  # no start recorded: nothing to measure against
    assert has_time({"graph_started_at": time.perf_counter()}, 55, 30) is True
    assert has_time({"graph_started_at": time.perf_counter() - 40}, 55, 30) is False
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: `ImportError: cannot import name 'checked_options'`.

- [ ] **Step 3: Viết hàm** (thêm vào `agent_answer.py`)

Thêm vào khối import ở đầu file:

```python
import time
from typing import Any

from app.modules.tax_qa.domain.citations import source_quote_blocks_v2
from app.modules.tax_qa.domain.source_integrity import exclude_reviewed_rows
from app.modules.tax_qa.workflows.per_part import known_amounts
```

Thêm các hàm vào cuối file:

```python
def quoted_chunks(context_chunks: list[dict]) -> list[dict]:
    """The context with its source sentences split once; the model cites them as [C#][Q#]."""
    return [{**c, "quotes": source_quote_blocks_v2(c["content"])} for c in context_chunks]


def numbered(chunks: list[dict]) -> list[dict]:
    return [{**c, "content": "\n".join(f"[Q{i}] {s}" for i, s in enumerate(c["quotes"], 1))} for c in chunks]


def passage_entry(label: str, chunk: Any) -> dict:
    """A searched passage (RetrievedChunk) as a context entry, same fields as spike 2."""
    content, _ = exclude_reviewed_rows(chunk.content)
    return {"label": label, "chunk_id": chunk.chunk_id, "document_number": chunk.document_number,
            "document_title": chunk.document_title, "structure_path": chunk.structure_path, "content": content,
            "context_role": chunk.context_role, "amends_document_number": chunk.amends_document_number,
            "token_count": chunk.token_count, "quotes": source_quote_blocks_v2(content)}


def remaining_seconds(state: dict, deadline_s: float) -> float | None:
    started = state.get("graph_started_at")
    return None if started is None else deadline_s - (time.perf_counter() - started)


def has_time(state: dict, deadline_s: float, need_s: float) -> bool:
    """Cut a step only when it would certainly cross the deadline (spec §6.1): a question that met it in the spike
    keeps every step."""
    left = remaining_seconds(state, deadline_s)
    return left is None or left >= need_s


def verify_statements(turn: AgentTurn, chunks: list[dict], question: str) -> tuple[list[dict], list[dict]]:
    """Spike-2 code check: every [C#][Q#] must exist, and every amount must be in the question or a cited quote.
    The quote is copied from the source by code, never by the model."""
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
        kept.append({"text": s.text, "refs": [[r.label, r.quote_index] for r in refs], "quotes": quotes})
    return kept, dropped


def checked_options(turn: AgentTurn, chunks: list[dict]) -> list[dict]:
    """The question's choices whose source sentence exists; fewer than two is no choice at all."""
    by_label = {c["label"]: c for c in chunks}
    options = []
    for option in turn.clarification_options:
        ref, source = option.evidence, by_label.get(option.evidence.label)
        if source is None or not 1 <= ref.quote_index <= len(source["quotes"]):
            continue
        options.append({"choice": option.choice, "label": ref.label, "quote": source["quotes"][ref.quote_index - 1]})
    options = options[:MAX_OPTIONS]
    return options if len(options) >= MIN_OPTIONS else []


def render_answer(kept: list[dict], missing: list[str]) -> str:
    """Spike-2 render without the "Hỏi thêm" line (the question travels in `clarification`) and without the
    "Nguồn" line (the client lists `citations`)."""
    lines = [s["text"] + " " + "".join(f"[{label}]" for label in dict.fromkeys(label for label, _ in s["refs"]))
             for s in kept]
    if missing:
        lines.append("Nguồn trong kho chưa có: " + "; ".join(missing))
    return "\n\n".join(lines)
```

- [ ] **Step 4: Chạy test, xác nhận xanh**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: 12 passed. Nếu `known_amounts` không đọc được "1,6 tỷ đồng" hoặc "2 tỷ đồng", **đừng sửa `known_amounts`**. Đổi số tiền trong test sang dạng mà `app/shared/money.py::scan_amounts` đọc được (ví dụ "1.600.000.000 đồng"), rồi ghi lại lý do trong báo cáo task.

- [ ] **Step 5: Ruff, toàn bộ test, liệt kê file**

Như Task 1, Step 10.

---

### Task 3: Node `agent_research` (vòng tìm thêm)

**Files:**
- Create: `app/modules/tax_qa/workflows/nodes/agent.py`
- Modify: `app/modules/tax_qa/workflows/nodes/__init__.py`: thêm `agent` vào import và vào tuple nhóm trong `make_nodes`, đặt sau `case_planning`.
- Test: `tests/unit/test_agent_answer.py`

**Interfaces:**
- Consumes: Task 1 và Task 2; `retrieval_nodes.make_nodes(deps, trace)["retrieve"]`; `deps.retrieval.expand_context(chunks, max_tokens, on_date=...)`.
- Produces:
  - `make_nodes(deps, trace) -> dict` trong `nodes/agent.py`, có khóa `"agent_research"`. Task 4 và 5 thêm các node còn lại vào cùng dict.
  - Node trả về `{"agent_chunks", "agent_turns", "agent_turn", "agent_searches"}`. Lỗi ở lượt đầu thì trả `{"response": ...}` với `status="error"`, `error_code="answer_unavailable"`.
  - Mỗi mục của `agent_searches` có một trong các dạng:
    - `{"round": n, "searches": [...], "added": [...], "log": [...]}`;
    - `{"round": n, "skipped": "time_budget"}`;
    - `{"round": n, "failed": "retrieval"}`.

- [ ] **Step 1: Viết test thất bại**

Thêm vào khối import ở đầu file:

```python
from datetime import date

from app.modules.tax_qa.workflows.nodes import make_nodes
from app.shared.errors import LLMError, RetrievalError
from tests.conftest import FakeLLMGateway
from tests.unit.test_tax_qa_graph import deps as graph_deps
from tests.unit.test_tax_qa_graph import retrieved
```

Thêm phần test:

```python
FOUND = "Điều 9. Hồ sơ\nHồ sơ tiêu hủy gồm biên bản kiểm kê và quyết định tiêu hủy."


class SearchRetrieval:
    """Fake retrieval for the agent's searches: one new passage, or a failure."""

    def __init__(self, fail=False):
        self.fail, self.queries = fail, []

    async def hybrid_search(self, query, keywords, **kwargs):
        self.queries.append(query)
        if self.fail:
            raise RetrievalError("down")
        return [retrieved("k1", .9, content=CONTENT), retrieved("k9", .9, path="Điều 9", content=FOUND)]

    async def rerank(self, query, candidates, top_k=None):
        return candidates[:top_k]

    async def expand_context(self, chunks, max_tokens=None, on_date=None):
        return chunks


def agent_deps(gateway, retrieval=None, **settings):
    d = graph_deps(gateway, retrieval or SearchRetrieval())
    d.settings = d.settings.model_copy(update={"tax_qa_agent_answer_enabled": True, "enable_jev": False,
                                               "relevance_threshold": 0.0, **settings})
    return d


def agent_state(**extra):
    return {"question": "Hàng hết hạn tiêu hủy cần hồ sơ gì?", "on_date": date(2026, 10, 26),
            "company_context": {"business_type": "Công ty TNHH"}, "context_chunks": [chunk()],
            "source_type": "legal", "graph_started_at": time.perf_counter(), **extra}


SEARCH = {"query": "hồ sơ tiêu hủy hàng hóa", "tax_type": "CIT"}
ANSWER = turn(statements=[st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))])


async def research(gateway, retrieval=None, state=None, **settings):
    nodes = make_nodes(agent_deps(gateway, retrieval, **settings), None)
    return await nodes["agent_research"](state or agent_state())


async def test_one_turn_without_searches_answers_from_the_numbered_context():
    gateway = FakeLLMGateway({"answer": [ANSWER]})
    out = await research(gateway)
    assert len(gateway.calls) == 1 and gateway.calls[0]["schema"] == "AgentTurn"
    user = gateway.calls[0]["user"]
    assert "Số lượt tìm còn lại: 2" in user and f"[Q{INVOICE_Q}] Thuế GTGT đầu vào" in user
    assert out["agent_turn"]["statements"][0]["text"] == "Được khấu trừ khi có hóa đơn hợp pháp."
    assert [c["label"] for c in out["agent_chunks"]] == ["C1"] and out["agent_searches"] == []


async def test_a_search_appends_the_new_passage_and_asks_again_with_the_draft():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), ANSWER]})
    retrieval = SearchRetrieval()
    out = await research(gateway, retrieval)
    assert retrieval.queries and retrieval.queries[0].startswith("hồ sơ tiêu hủy hàng hóa")
    assert [(c["label"], c["chunk_id"]) for c in out["agent_chunks"]] == [("C1", "k1"), ("C2", "k9")]
    assert out["agent_chunks"][0]["content"] == CONTENT  # the old passage is untouched
    second = gateway.calls[1]["user"]
    assert "Số lượt tìm còn lại: 1" in second and "BẢN NHÁP LƯỢT TRƯỚC CỦA BẠN" in second and "[C2]" in second
    assert out["agent_searches"][0]["added"] and len(out["agent_turns"]) == 2


async def test_after_the_last_search_round_the_model_must_answer():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH]), turn(searches=[SEARCH]), ANSWER]})
    out = await research(gateway)
    assert len(gateway.calls) == 3
    assert "Số lượt tìm còn lại: 0 (không còn lượt tìm: searches phải là [])" in gateway.calls[2]["user"]
    assert out["agent_turn"] == ANSWER


async def test_a_late_turn_skips_the_search_and_keeps_the_current_turn():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, state=agent_state(graph_started_at=time.perf_counter() - 40))  # 15 s < 5 + 15
    assert len(gateway.calls) == 1
    assert out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
    assert out["agent_turn"]["statements"] == ANSWER["statements"]


async def test_a_failed_search_keeps_the_current_turn():
    gateway = FakeLLMGateway({"answer": [turn(searches=[SEARCH], statements=ANSWER["statements"])]})
    out = await research(gateway, SearchRetrieval(fail=True))
    assert "response" not in out and out["agent_searches"] == [{"round": 1, "failed": "retrieval"}]
    assert out["agent_turn"]["statements"] == ANSWER["statements"]


def failing(_user):
    raise LLMError("provider down")


async def test_a_failed_first_turn_is_an_error_answer():
    out = await research(FakeLLMGateway({"answer": failing}))
    assert out["response"]["status"] == "error" and out["response"]["error_code"] == "answer_unavailable"


async def test_a_failed_turn_after_a_search_keeps_the_previous_turn():
    calls = iter([turn(searches=[SEARCH], statements=ANSWER["statements"])])

    def first_then_fail(_user):
        try:
            return next(calls)
        except StopIteration:
            raise LLMError("provider down") from None

    out = await research(FakeLLMGateway({"answer": first_then_fail}))
    assert "response" not in out and out["agent_turn"]["statements"] == ANSWER["statements"]
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: `KeyError: 'agent_research'`.

- [ ] **Step 3: Tạo `app/modules/tax_qa/workflows/nodes/agent.py`**

```python
"""Agent answer nodes (spec 2026-10-31-agent-answer): one model researches and answers; a checker only gives
feedback and the same model revises once; code checks every citation and amount."""

import json
import time
from dataclasses import replace
from typing import Any

from pydantic import ValidationError

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.workflows.agent_answer import (
    FIELD_GUIDE,
    MAX_NEW_PER_ROUND,
    MAX_ROUNDS,
    MAX_SEARCHES,
    AgentTurn,
    has_time,
    numbered,
    passage_entry,
    quoted_chunks,
)
from app.modules.tax_qa.workflows.nodes import retrieval as retrieval_nodes
from app.modules.tax_qa.workflows.nodes.common import GENERATION_FAILED_ANSWER, format_context, response
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import IncompleteLegalContext, LLMError, RetrievalError
from app.shared.tracing import TraceContext

DRAFT_HEADER = ("\n\nBẢN NHÁP LƯỢT TRƯỚC CỦA BẠN (các trường hợp và truy vấn đã tìm; nguồn mới đã thêm vào cuối "
                "NGUỒN):\n")


def company(state: TaxQAState) -> str:
    return json.dumps(state.get("company_context", {}), ensure_ascii=False)


def make_nodes(deps: TaxQADeps, trace: TraceContext | None) -> dict:
    settings = deps.settings
    deadline = settings.chat_deadline_seconds
    retrieve = retrieval_nodes.make_nodes(deps, trace)["retrieve"]

    def record(node: str, payload: dict) -> None:
        if trace is not None:
            trace.record(node, time.perf_counter(), prompt_version="v1",
                         output_excerpt=json.dumps(payload, ensure_ascii=False))

    async def search(state: TaxQAState, chunks: list[dict], searches: list, room: int) -> tuple[list, int, list]:
        """Spike-2 search: each query is one retrieval lane; each new seed is expanded alone inside the room left,
        and its passages are appended after the old context (never reshaping it)."""
        lanes = [{"unit_id": f"S{i}", "request_quote": state["question"], "query": s.query + "\n" + state["question"],
                  "fallback_query": s.query, "keywords": [], "tax_type": s.tax_type, "requested_kinds": []}
                 for i, s in enumerate(searches[:MAX_SEARCHES], 1)]
        found = await retrieve({**state, "request_units": lanes})
        if found.get("response"):  # the retrieve node turned a store failure into its safe answer
            raise RetrievalError("search failed")
        known = {c["chunk_id"] for c in chunks}
        added, log = [], []
        for seed in found.get("candidates", []):
            if len(added) >= MAX_NEW_PER_ROUND or seed.chunk_id in known:
                continue
            try:
                passages = await deps.retrieval.expand_context([replace(seed, unit_ids=[])], room,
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
                added.append(passage_entry(f"C{len(chunks) + len(added) + 1}", p))
            log.append({"seed": seed.chunk_id, "added": [p.chunk_id for p in passages]})
        return added, room, log

    async def agent_research(state: TaxQAState) -> dict[str, Any]:
        chunks = quoted_chunks(state.get("context_chunks", []))
        room = settings.max_context_tokens + settings.tax_qa_agent_extra_context_tokens - sum(
            c.get("token_count") or len(c["content"]) // 3 for c in chunks)
        # A search round must leave time for the answer turn after it; the checker and the revision have their own
        # thresholds (spec §6.1), else the second round of the spike would almost never run.
        search_need = settings.tax_qa_agent_search_seconds + settings.tax_qa_agent_call_seconds
        turns, log, previous, current = [], [], "", None
        for round_no in range(MAX_ROUNDS + 1):
            left = MAX_ROUNDS - round_no
            system, user = render_prompt(
                "agent_answer", "v1", fields=FIELD_GUIDE, on_date=state["on_date"], company=company(state),
                question=state["question"],
                rounds_left=f"{left}" + (" (không còn lượt tìm: searches phải là [])" if not left else ""),
                previous=previous, context=format_context(numbered(chunks)))
            try:
                current = await deps.gateway.structured_completion(
                    "answer", system, user, AgentTurn, trace=trace, node_name="agent_research", prompt_version="v1")
            except (LLMError, ValidationError) as exc:
                record("agent_research_failed", {"round": round_no, "error": type(exc).__name__})
                if not turns:
                    return {"response": response(state, answer=GENERATION_FAILED_ANSWER, status="error",
                                                 error_code="answer_unavailable")}
                current = AgentTurn.model_validate(turns[-1])  # the last turn the model completed
                break
            turns.append(current.model_dump())
            if not current.searches or not left:
                break
            if not has_time(state, deadline, search_need):
                log.append({"round": round_no + 1, "skipped": "time_budget"})
                break
            try:
                added, room, steps = await search(state, chunks, current.searches, room)
            except RetrievalError:
                log.append({"round": round_no + 1, "failed": "retrieval"})
                break
            log.append({"round": round_no + 1, "searches": [s.model_dump() for s in current.searches],
                        "added": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in added],
                        "log": steps})
            chunks = [*chunks, *added]
            previous = DRAFT_HEADER + json.dumps(
                {"cases": [c.model_dump() for c in current.cases],
                 "searches_done": [s.model_dump() for s in current.searches],
                 "found": [c["label"] for c in added] or "không thêm được đoạn mới"}, ensure_ascii=False)
        record("agent_research", {"turns": len(turns), "searches": log, "context": len(chunks)})
        return {"agent_chunks": chunks, "agent_turns": turns, "agent_turn": current.model_dump(),
                "agent_searches": log}

    return {"agent_research": agent_research}
```

- [ ] **Step 4: Đăng ký nhóm node**

Trong `app/modules/tax_qa/workflows/nodes/__init__.py`, thêm `agent` vào câu import các module nhóm (cùng chỗ đang import `case_planning`), và sửa tuple:

```python
    for group in (understanding, conversation, retrieval, case_planning, agent, generation, verification, decision,
                  task_context):
```

- [ ] **Step 5: Chạy test, xác nhận xanh**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: 19 passed.

Nếu `retrieve` theo lane cần thêm khóa trong state (ví dụ `tax_type`, `intent`), thêm khóa đó vào `agent_state()` của test, **không sửa node `retrieve`**. Nếu lượt tìm trong test không thêm được `k9`, xem `unit_search` trong `domain/unit_retrieval.py` để biết lane cần gì, rồi chỉnh test cho đúng. Ghi lại trong báo cáo task.

- [ ] **Step 6: Ruff, toàn bộ test, liệt kê file**

Như Task 1, Step 10.

---

### Task 4: Node `agent_check` và `agent_revise`

**Files:**
- Modify: `app/modules/tax_qa/workflows/nodes/agent.py`
- Test: `tests/unit/test_agent_answer.py`

**Interfaces:**
- Consumes: `verify_statements`, `has_time`, `numbered`, `CheckResult`, `AgentTurn`; state `agent_turn`, `agent_chunks`, `agent_turns`.
- Produces:
  - `agent_check` trả về `{"agent_kept", "agent_dropped", "agent_review"}`. `agent_review` là một trong các dạng:
    - `None` khi không còn statement;
    - `{"verdicts": [...], "flagged": [{"statement": n, "text": str, "problem": str}], "revised": False}`;
    - `{"failed": True, "flagged": []}`;
    - `{"skipped": "time_budget", "flagged": []}`.
  - `agent_revise` trả về một trong hai dạng:
    - `{"agent_turn", "agent_turns", "agent_kept", "agent_dropped", "agent_review": {..., "revised": True}}`;
    - `{"agent_review": {..., "revise_skipped": "time_budget"}}` hoặc `{"agent_review": {..., "revise_failed": True}}`.

- [ ] **Step 1: Viết test thất bại**

```python
GOOD = st("Được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))
WIDE = st("Mọi khoản chi đều được khấu trừ khi có hóa đơn hợp pháp.", ("C1", INVOICE_Q))


def checked_state(statements, **extra):
    return agent_state(agent_chunks=CHUNKS, agent_turn=turn(statements=statements),
                       agent_turns=[turn(statements=statements)], **extra)


def verdicts(*supported, problem="mở rộng quá câu nguồn"):
    return {"verdicts": [{"statement": n, "supported": ok, "problem": "" if ok else problem}
                         for n, ok in enumerate(supported, 1)]}


async def run(node, gateway, state, **settings):
    return await make_nodes(agent_deps(gateway, **settings), None)[node](state)


async def test_check_keeps_code_checked_statements_and_records_flags_without_deleting():
    gateway = FakeLLMGateway({"verify": verdicts(True, False)})
    out = await run("agent_check", gateway, checked_state([GOOD, WIDE, st("Sai nhãn.", ("C9", 1))]))
    assert [k["text"] for k in out["agent_kept"]] == [GOOD["text"], WIDE["text"]]
    assert out["agent_dropped"][0]["reason"] == "citation_not_in_sources"
    assert out["agent_review"]["flagged"] == [{"statement": 2, "text": WIDE["text"],
                                               "problem": "mở rộng quá câu nguồn"}]
    checker_input = gateway.calls[0]["user"]
    assert "Statement 2: Mọi khoản chi" in checker_input and "- Thuế GTGT đầu vào được khấu trừ" in checker_input


async def test_check_ignores_a_verdict_for_a_statement_that_does_not_exist():
    out = await run("agent_check", FakeLLMGateway({"verify": verdicts(True, False, False)}), checked_state([GOOD]))
    assert out["agent_review"]["flagged"] == []


async def test_check_without_statements_does_not_call_the_checker():
    gateway = FakeLLMGateway({})
    out = await run("agent_check", gateway, checked_state([st("Sai nhãn.", ("C9", 1))]))
    assert out["agent_kept"] == [] and out["agent_review"] is None and gateway.calls == []


async def test_a_failed_or_late_checker_keeps_the_statements():
    out = await run("agent_check", FakeLLMGateway({"verify": failing}), checked_state([GOOD]))
    assert out["agent_review"] == {"failed": True, "flagged": []} and len(out["agent_kept"]) == 1
    late = checked_state([GOOD], graph_started_at=time.perf_counter() - 50)  # 5 s < 8 s
    out = await run("agent_check", FakeLLMGateway({}), late)
    assert out["agent_review"] == {"skipped": "time_budget", "flagged": []}


async def test_revise_sends_the_notes_once_and_checks_the_new_answer_again():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "mở rộng"}],
              "revised": False}
    revised = turn(statements=[GOOD, st("Sai nhãn.", ("C9", 1))])
    gateway = FakeLLMGateway({"answer": [revised]})
    out = await run("agent_revise", gateway, checked_state([WIDE], agent_review=review))
    user = gateway.calls[0]["user"]
    assert "GÓP Ý CỦA NGƯỜI KIỂM TRA ĐỘC LẬP (có thể đúng hoặc sai):" in user
    assert f"- Statement 1 «{WIDE['text']}»: mở rộng" in user and "Số lượt tìm còn lại: 0" in user
    assert [k["text"] for k in out["agent_kept"]] == [GOOD["text"]]
    assert out["agent_dropped"][0]["reason"] == "citation_not_in_sources"
    assert out["agent_review"]["revised"] is True and len(out["agent_turns"]) == 2


async def test_revise_failure_or_lateness_keeps_the_checked_answer():
    review = {"verdicts": [], "flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": False}
    out = await run("agent_revise", FakeLLMGateway({"answer": failing}), checked_state([WIDE], agent_review=review))
    assert out == {"agent_review": {**review, "revise_failed": True}}
    late = checked_state([WIDE], agent_review=review, graph_started_at=time.perf_counter() - 45)  # 10 s < 15 s
    out = await run("agent_revise", FakeLLMGateway({}), late)
    assert out == {"agent_review": {**review, "revise_skipped": "time_budget"}}
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: `KeyError: 'agent_check'`.

- [ ] **Step 3: Viết hai node** (trong `make_nodes` của `nodes/agent.py`, trước dòng `return`)

Thêm `CheckResult` và `verify_statements` vào câu import từ `agent_answer`, rồi viết:

```python
    async def agent_check(state: TaxQAState) -> dict[str, Any]:
        current = AgentTurn.model_validate(state["agent_turn"])
        chunks = state["agent_chunks"]
        kept, dropped = verify_statements(current, chunks, state["question"])
        review = None
        if kept and not has_time(state, deadline, settings.tax_qa_agent_check_seconds):
            review = {"skipped": "time_budget", "flagged": []}
        elif kept:
            listing = "\n\n".join(f"Statement {n}: {s['text']}\nCâu nguồn được trích:\n"
                                  + "\n".join(f"- {q}" for q in s["quotes"]) for n, s in enumerate(kept, 1))
            system, user = render_prompt("agent_check", "v1", question=state["question"], company=company(state),
                                         statements=listing)
            try:
                result = await deps.gateway.structured_completion(
                    "verify", system, user, CheckResult, trace=trace, node_name="agent_check", prompt_version="v1")
            except (LLMError, ValidationError) as exc:
                record("agent_check_failed", {"error": type(exc).__name__})
                review = {"failed": True, "flagged": []}
            else:
                # Feedback only: a flag is sent back to the model that holds the whole task, never deleted here.
                flags = [v for v in result.verdicts if not v.supported and 1 <= v.statement <= len(kept)]
                review = {"verdicts": [v.model_dump() for v in result.verdicts], "revised": False,
                          "flagged": [{"statement": v.statement, "text": kept[v.statement - 1]["text"],
                                       "problem": v.problem} for v in flags]}
        record("agent_check", {"kept": len(kept), "dropped": [d["reason"] for d in dropped],
                               "flagged": len((review or {}).get("flagged", [])),
                               "checker": "skipped" if review and review.get("skipped")
                               else "failed" if review and review.get("failed") else "ran" if review else "none"})
        return {"agent_kept": kept, "agent_dropped": dropped, "agent_review": review}

    async def agent_revise(state: TaxQAState) -> dict[str, Any]:
        review = state["agent_review"]
        if not has_time(state, deadline, settings.tax_qa_agent_call_seconds):
            record("agent_revise", {"skipped": "time_budget"})
            return {"agent_review": {**review, "revise_skipped": "time_budget"}}
        chunks = state["agent_chunks"]
        notes = "\n".join(f"- Statement {f['statement']} «{f['text']}»: {f['problem']}" for f in review["flagged"])
        system, user = render_prompt(
            "agent_revise", "v1", fields=FIELD_GUIDE, on_date=state["on_date"], company=company(state),
            question=state["question"], previous=json.dumps(state["agent_turn"], ensure_ascii=False), notes=notes,
            context=format_context(numbered(chunks)))
        try:
            revised = await deps.gateway.structured_completion(
                "answer", system, user, AgentTurn, trace=trace, node_name="agent_revise", prompt_version="v1")
        except (LLMError, ValidationError) as exc:
            record("agent_revise", {"failed": type(exc).__name__})
            return {"agent_review": {**review, "revise_failed": True}}
        kept, dropped = verify_statements(revised, chunks, state["question"])
        record("agent_revise", {"kept": len(kept), "dropped": [d["reason"] for d in dropped]})
        return {"agent_turn": revised.model_dump(), "agent_turns": [*state.get("agent_turns", []),
                                                                    revised.model_dump()],
                "agent_kept": kept, "agent_dropped": dropped, "agent_review": {**review, "revised": True}}
```

Sửa dòng `return` của `make_nodes`:

```python
    return {"agent_research": agent_research, "agent_check": agent_check, "agent_revise": agent_revise}
```

- [ ] **Step 4: Chạy test, xác nhận xanh**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: 25 passed.

- [ ] **Step 5: Ruff, toàn bộ test, liệt kê file**

Như Task 1, Step 10.

---

### Task 5: `agent_respond`, `build_response_fields`, nối graph, hội thoại hai lượt

**Files:**
- Modify: `app/modules/tax_qa/workflows/nodes/agent.py`
- Modify: `app/modules/tax_qa/workflows/graph.py`
- Test: `tests/unit/test_agent_answer.py`

**Interfaces:**
- Consumes: mọi thứ ở trên. Từ `nodes.common`: `response`, `resolve_citations`, `NO_BASIS_ANSWER`, `SUPPORT_UNCHECKED_CAVEAT`, `INSUFFICIENT_CONFIDENCE_CAP`. Từ `domain.task_context`: `task_for_turn`.
- Produces:
  - `build_response_fields(turn: AgentTurn, kept: list[dict], dropped: list[dict], review: dict | None, chunks: list[dict], searches: list[dict]) -> dict`, ở mức module trong `nodes/agent.py`.
  - Node `agent_respond` trả về `{"response": dict}`.
  - Hằng `ANSWERED_CONFIDENCE = 0.8`, `FLAGGED_KEPT_CAVEAT`, `FLAGGED_UNREVISED_CAVEAT`.

- [ ] **Step 1: Viết test thất bại**

Thêm vào khối import ở đầu file:

```python
from app.modules.tax_qa.domain.task_context import task_for_turn
from app.modules.tax_qa.workflows.graph import run_tax_qa
from app.modules.tax_qa.workflows.nodes.agent import (
    FLAGGED_KEPT_CAVEAT,
    FLAGGED_UNREVISED_CAVEAT,
    build_response_fields,
)
from app.modules.tax_qa.workflows.nodes.common import (
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    SUPPORT_UNCHECKED_CAVEAT,
)
from tests.unit.test_tax_qa_graph import FakeRetrieval, base_gateway, request
```

Thêm phần test:

```python
QUESTION = {"clarification": "Giao dịch thuộc loại nào?", "clarification_field": "transaction_type",
            "clarification_options": [{"choice": "Hóa đơn", "evidence": {"label": "C1", "quote_index": INVOICE_Q}},
                                      {"choice": "Hoàn thuế", "evidence": {"label": "C2", "quote_index": 1}}]}


def fields(statements=(), review=None, **wire):
    current = AgentTurn.model_validate(turn(statements=list(statements), **wire))
    kept, dropped = verify_statements(current, CHUNKS, "Q?")
    return build_response_fields(current, kept, dropped, review, CHUNKS, [])


def test_an_answer_with_a_question_is_answered_and_carries_the_choices():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, missing=["phần hoàn thuế"], **QUESTION)
    assert out["status"] == "answered"
    assert out["answer"] == f"{GOOD['text']} [C1]\n\nNguồn trong kho chưa có: phần hoàn thuế"
    assert out["clarification"] == "Giao dịch thuộc loại nào?" and out["clarification_field"] == "transaction_type"
    assert out["clarification_options"] == [{"choice": "Hóa đơn", "rate": None, "label": "C1"},
                                            {"choice": "Hoàn thuế", "rate": None, "label": "C2"}]
    assert {c["chunk_id"] for c in out["citations"]} == {"k1", "k2"}
    assert out["needs_expert"] is True and out["confidence"] == INSUFFICIENT_CONFIDENCE_CAP  # missing ⇒ expert


def test_a_clean_answer_has_full_confidence_and_no_caveat():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False})
    assert (out["status"], out["confidence"], out["needs_expert"], out["caveats"]) == ("answered", 0.8, False, [])
    assert "clarification" not in out


def test_a_question_without_a_field_still_waits_for_a_reply():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, clarification="Loại nào?")
    assert out["clarification_field"] == "details" and out["clarification_options"] is None


def test_no_statement_with_a_question_is_needs_clarification():
    out = fields([], None, **QUESTION)
    assert (out["status"], out["answer"]) == ("needs_clarification", "Giao dịch thuộc loại nào?")


def test_no_statement_and_no_question_is_insufficient_evidence():
    out = fields([], None, missing=["hồ sơ"])
    assert out["status"] == "insufficient_evidence"
    assert out["answer"] == NO_BASIS_ANSWER + "\n\nNguồn trong kho chưa có: hồ sơ"


@pytest.mark.parametrize(("review", "caveat"), [
    ({"failed": True, "flagged": []}, SUPPORT_UNCHECKED_CAVEAT),
    ({"skipped": "time_budget", "flagged": []}, SUPPORT_UNCHECKED_CAVEAT),
    ({"flagged": [{"statement": 1, "text": GOOD["text"], "problem": "x"}], "revised": True}, FLAGGED_KEPT_CAVEAT),
    ({"flagged": [{"statement": 1, "text": GOOD["text"], "problem": "x"}], "revised": False,
      "revise_skipped": "time_budget"}, FLAGGED_UNREVISED_CAVEAT),
])
def test_an_unchecked_or_still_flagged_answer_says_so(review, caveat):
    out = fields([GOOD], review)
    assert out["caveats"] == [caveat] and out["needs_expert"] is True


def test_a_flag_the_model_fixed_leaves_no_caveat():
    review = {"flagged": [{"statement": 1, "text": WIDE["text"], "problem": "x"}], "revised": True}
    assert fields([GOOD], review)["caveats"] == []


def test_the_answered_question_is_owed_to_the_next_turn():
    out = fields([GOOD], {"verdicts": [], "flagged": [], "revised": False}, **QUESTION)
    frame = task_for_turn("t1", [], {}, out)
    assert frame["pending_field"] == "transaction_type"
    assert frame["pending_options"] == ["Hóa đơn", "Hoàn thuế"] and frame["pending_request_turn_ids"] == ["t1"]


def agent_turn_for(user):
    """Cite the passage sentence the fake retrieval returns, whatever its index."""
    content = retrieved("chunk-a", .8).content
    return turn(statements=[st("Hàng xuất khẩu áp dụng thuế suất 0%.", ("C1", qi(content, "Thuế suất 0%")))])


async def test_graph_with_the_flag_on_answers_through_the_agent_nodes():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    d = agent_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)]))
    result = await run_tax_qa(request(), d)
    assert result["status"] == "answered" and result["answer"].endswith("[C1]")
    assert result["citations"][0]["chunk_id"] == "chunk-a"
    assert [c["schema"] for c in gateway.calls if c["task"] in {"answer", "verify"}] == ["AgentTurn", "CheckResult"]


async def test_graph_with_the_flag_on_and_no_passage_asks_without_calling_the_agent():
    gateway = base_gateway(answer=agent_turn_for, verify=verdicts(True))
    result = await run_tax_qa(request(), agent_deps(gateway, FakeRetrieval([])))
    assert result["status"] != "answered"
    assert not [c for c in gateway.calls if c["schema"] == "AgentTurn"]


async def test_graph_with_the_flag_off_never_calls_the_agent():
    gateway = base_gateway()
    d = graph_deps(gateway, FakeRetrieval([retrieved("chunk-a", .8)]))
    result = await run_tax_qa(request(), d)
    assert result["status"] == "answered"
    assert not [c for c in gateway.calls if c["schema"] in {"AgentTurn", "CheckResult"}]
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: `ImportError: cannot import name 'FLAGGED_KEPT_CAVEAT'`.

- [ ] **Step 3: Viết `build_response_fields` và `agent_respond`** (trong `nodes/agent.py`)

Thêm vào import:

```python
from collections import Counter

from app.modules.tax_qa.workflows.agent_answer import checked_options, render_answer
from app.modules.tax_qa.workflows.nodes.common import (
    INSUFFICIENT_CONFIDENCE_CAP,
    NO_BASIS_ANSWER,
    SUPPORT_UNCHECKED_CAVEAT,
    resolve_citations,
)
```

Thêm ở mức module, sau `DRAFT_HEADER`:

```python
ANSWERED_CONFIDENCE = 0.8
FLAGGED_KEPT_CAVEAT = ("Một phần nhận định bị người kiểm tra độc lập góp ý nhưng vẫn được giữ sau khi đối chiếu lại "
                       "nguồn; cần xác minh trước khi áp dụng.")
FLAGGED_UNREVISED_CAVEAT = ("Một phần nhận định bị người kiểm tra độc lập góp ý nhưng chưa được xem lại; cần xác minh "
                            "trước khi áp dụng.")


def build_response_fields(turn: AgentTurn, kept: list[dict], dropped: list[dict], review: dict | None,
                          chunks: list[dict], searches: list[dict]) -> dict[str, Any]:
    """ChatResponse fields (spec §5.4): any statement left ⇒ answered, with the question beside it (choice A)."""
    review = review or {}
    options = checked_options(turn, chunks) if turn.clarification else []
    asked: dict[str, Any] = {}
    if turn.clarification:
        # The field, not the text, is the conversation state (domain/clarification.asking): a question the model
        # did not file under a known fact still waits for the user's reply.
        asked = {"clarification": turn.clarification, "clarification_field": turn.clarification_field or "details",
                 "clarification_options": [{"choice": o["choice"], "rate": None, "label": o["label"]}
                                           for o in options] or None}
    flagged = [f["text"] for f in review.get("flagged", [])]
    flagged_kept = [t for t in flagged if t in {s["text"] for s in kept}]
    unchecked = bool(kept) and (not review or bool(review.get("failed") or review.get("skipped")))
    unrevised = bool(flagged) and not review.get("revised")
    caveats = [SUPPORT_UNCHECKED_CAVEAT] if unchecked else []
    if unrevised:
        caveats.append(FLAGGED_UNREVISED_CAVEAT)
    elif flagged_kept:
        caveats.append(FLAGGED_KEPT_CAVEAT)
    needs_expert = bool(turn.missing) or unchecked or unrevised or bool(flagged_kept)
    cited = [{"label": label, "quote": quote} for s in kept for (label, _), quote in zip(s["refs"], s["quotes"],
                                                                                         strict=True)]
    cited += [{"label": o["label"], "quote": o["quote"]} for o in options]
    base = {"citations": resolve_citations({"citations": cited}, chunks), "caveats": caveats,
            "needs_expert": needs_expert,
            "citation_check": {"agent": {"dropped": dict(Counter(d["reason"] for d in dropped)),
                                         "flagged": len(flagged), "flagged_kept": len(flagged_kept),
                                         "revised": bool(review.get("revised")),
                                         "search_rounds": sum(1 for s in searches if "added" in s)}}}
    if kept:
        return {**base, **asked, "status": "answered", "answer": render_answer(kept, turn.missing),
                "confidence": INSUFFICIENT_CONFIDENCE_CAP if needs_expert else ANSWERED_CONFIDENCE}
    if turn.clarification:
        return {**base, **asked, "status": "needs_clarification", "answer": turn.clarification,
                "confidence": INSUFFICIENT_CONFIDENCE_CAP}
    missing = "\n\nNguồn trong kho chưa có: " + "; ".join(turn.missing) if turn.missing else ""
    return {**base, "status": "insufficient_evidence", "answer": NO_BASIS_ANSWER + missing, "confidence": 0.0}
```

Trong `make_nodes`, trước dòng `return`:

```python
    async def agent_respond(state: TaxQAState) -> dict[str, Any]:
        result = build_response_fields(AgentTurn.model_validate(state["agent_turn"]), state.get("agent_kept", []),
                                       state.get("agent_dropped", []), state.get("agent_review"),
                                       state["agent_chunks"], state.get("agent_searches", []))
        record("agent_respond", {"status": result["status"]})
        return {"response": response(state, **result)}
```

Sửa dòng `return`:

```python
    return {"agent_research": agent_research, "agent_check": agent_check, "agent_revise": agent_revise,
            "agent_respond": agent_respond}
```

- [ ] **Step 4: Nối graph** (trong `app/modules/tax_qa/workflows/graph.py`)

Trong `build_tax_qa_graph`, ngay sau `graph = StateGraph(TaxQAState)`, thêm:

```python
    agent = deps.settings.tax_qa_agent_answer_enabled  # spec 2026-10-31-agent-answer
```

Trong `route_relevance`, ngay sau dòng `if state.get("response"): ... return END`, thêm:

```python
        if agent:
            # The agent searches again by itself (spec §3.1), like spike 2: any passage found is a start. The unit
            # relevance retry belongs to the old answer path and would lead back into it.
            return "expand_context" if state.get("candidates") else "ask_clarification"
```

Thay dòng nối `expand_context` hiện có:

```python
    graph.add_conditional_edges(
        "expand_context", lambda state: END if state.get("response") else "plan_cases", [END, "plan_cases"]
    )
```

bằng:

```python
    graph.add_conditional_edges(
        "expand_context",
        lambda state: END if state.get("response") else ("agent_research" if agent else "plan_cases"),
        [END, "plan_cases", "agent_research"],
    )
    graph.add_conditional_edges("agent_research", lambda state: END if state.get("response") else "agent_check",
                                [END, "agent_check"])
    graph.add_conditional_edges(
        "agent_check", lambda state: "agent_revise" if (state.get("agent_review") or {}).get("flagged")
        else "agent_respond", ["agent_revise", "agent_respond"])
    graph.add_edge("agent_revise", "agent_respond")
    graph.add_edge("agent_respond", END)
```

- [ ] **Step 5: Chạy test, xác nhận xanh**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: 39 passed.

- Nếu `test_graph_with_the_flag_on_and_no_passage_asks_without_calling_the_agent` thấy run dừng trước `retrieve`, ghi lại status thực tế; test chỉ đòi không gọi `AgentTurn`.
- Nếu test graph khi bật cờ lỗi vì rewrite theo cấu hình mặc định sinh `request_units`, đọc `route_relevance` và `retrieve` để biết state thực tế, rồi chỉnh **test** cho khớp (không chỉnh code đã viết ở trên trừ khi đó là lỗi thật). Ghi lại trong báo cáo task.

- [ ] **Step 6: Ruff, toàn bộ test, liệt kê file**

Run: `.venv/Scripts/python.exe -m ruff check app tests scripts` và `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider`
Expected: sạch / xanh; số test tăng đúng 39 so với trước Task 1.

- [ ] **Step 7: Ghi trạng thái spec**

Trong `docs/specs/2026-10-31-agent-answer-design.md`, sửa dòng `Trạng thái:` thành:
`Trạng thái: người dùng duyệt spec 31/10; code xong sau cờ, chưa đo live`

Liệt kê toàn bộ file đã sửa hoặc tạo trong cả plan. Không commit.
