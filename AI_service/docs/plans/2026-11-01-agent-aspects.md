# Agent khai khía cạnh, code bắt tìm: Implementation Plan

> **ĐÃ GỠ 01/11/2026:** đo 5 câu không cải thiện (0/5), code đã gỡ. Giữ file làm hồ sơ thí nghiệm. Xem `docs/verification/AGENT_ASPECTS5_20261101/SUMMARY.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Model khai `aspects` theo 5 loại cố định.
- Code tự tìm các khía cạnh chưa có nguồn, kể cả khi model không đề nghị tìm.

**Architecture:**
- Schema và hai hàm thuần (`aspect_searches`, `round_searches`) đặt ở `workflows/agent_answer.py`.
- `agent_research` (`workflows/nodes/agent.py`) dùng `round_searches` để quyết định truy vấn và điều kiện dừng.
- Prompt answer và revise thêm mục 0; phần SYSTEM của hai prompt vẫn trùng nhau.

**Tech Stack:** Python 3.12, Pydantic v2, LangGraph, pytest (asyncio auto), ruff. Chạy trong `C:\Đồ_án\final_project_ptit\AI_service` với `.venv/Scripts/python.exe`.

**Spec:** `docs/specs/2026-10-31-agent-aspects-design.md`. Spec nền: `docs/specs/2026-10-31-agent-answer-design.md`.

## Global Constraints
- Không commit, không tạo nhánh, không push; người dùng commit tay.
- Không gọi model trả phí. Test dùng `FakeLLMGateway` và retrieval giả.
- Chỉ thêm `aspects` và quy tắc bắt tìm. Giữ nguyên: `cases`, checker, lượt sửa, `ChatResponse`, ngân sách thời gian, `MAX_ROUNDS = 2`, `MAX_SEARCHES = 2`, `MAX_NEW_PER_ROUND = 3`.
- Không đưa câu hỏi hay đáp án của `tests/eval/supermarket_qa.v1.json` vào prompt, code hoặc test.
- Phần SYSTEM của `agent_revise.v1.md` phải trùng với `agent_answer.v1.md`.
- Sau mỗi task: `ruff check app tests scripts` sạch và `pytest tests/unit -q -p no:cacheprovider` xanh.

## Review Focus
1. **Model khai lại cùng một truy vấn ở lượt sau, chỉ khác hoa thường hoặc khoảng trắng.** Truy vấn đó không được chạy lại. Test ở Task 1 (`aspect_searches`) và Task 2 (vòng lặp).
2. **Khía cạnh có cả `source` lẫn `search`.** Đã có nguồn thì không tìm. Test ở Task 1.
3. **Lượt cuối (hết lượt tìm) vẫn khai khía cạnh chưa có nguồn.** Không tìm thêm; dùng lượt đó làm câu trả lời. Test ở Task 2.
4. **Model đề nghị 2 truy vấn và còn khía cạnh chờ.** Truy vấn của model đi trước; khía cạnh chờ sang lượt sau. Test ở Task 1 (`round_searches`) và Task 2.
5. **Ngân sách thời gian hết khi còn khía cạnh chờ.** Cắt lượt tìm như cũ, không gọi tìm. Test ở Task 2.

---

### Task 1: Schema `aspects`, hàm thuần, prompt

**Files:**
- Modify: `app/modules/tax_qa/workflows/agent_answer.py`
- Modify: `app/prompts/agent_answer.v1.md`, `app/prompts/agent_revise.v1.md` (chèn mục 0 trước dòng `1. cases:`)
- Test: `tests/unit/test_agent_answer.py`

**Interfaces:**
- Produces:
  - `AspectKind` (Literal), `Aspect` (`kind`, `aspect`, `source: Ref | None`, `search: Search | None`);
  - `AgentTurn.aspects: list[Aspect]`, khai báo là trường **đầu tiên** của `AgentTurn`;
  - `query_key(query: str) -> str`;
  - `aspect_searches(turn: AgentTurn, done: set[str]) -> list[Search]`;
  - `round_searches(turn: AgentTurn, done: set[str]) -> list[Search]`.

- [ ] **Step 1: Viết test thất bại**

Sửa helper `turn()` trong test để có `aspects` mặc định:

```python
def turn(**fields):
    """An AgentTurn wire dict; every field is present, as strict JSON requires."""
    return {"aspects": [], "cases": [], "searches": [], "statements": [], "clarification": None,
            "clarification_field": None, "clarification_options": [], "missing": [], **fields}
```

Thêm vào khối import từ `agent_answer`: `aspect_searches`, `query_key`, `round_searches`. Thêm test:

```python
def aspect(kind, name, source=None, query=None, tax_type=None):
    return {"kind": kind, "aspect": name, "source": source,
            "search": {"query": query, "tax_type": tax_type} if query else None}


def test_agent_turn_takes_aspects_of_the_fixed_kinds_only():
    parsed = AgentTurn.model_validate(turn(aspects=[aspect("filing", "kỳ kê khai", query="kỳ kê khai", tax_type="VAT")]))
    assert parsed.aspects[0].search.query == "kỳ kê khai"
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(aspects=[aspect("anything", "x")]))
    with pytest.raises(ValidationError):
        AgentTurn.model_validate(turn(aspects=[{**aspect("asked", "x"), "extra": 1}]))


def test_aspect_searches_take_unsourced_aspects_once_in_order():
    current = AgentTurn.model_validate(turn(aspects=[
        aspect("asked", "a", source={"label": "C1", "quote_index": 1}, query="có nguồn rồi"),
        aspect("other_obligation", "b", query="Chi phí  được trừ", tax_type="CIT"),
        aspect("filing", "c", query="kỳ kê khai"),
        aspect("procedure", "d", query="chi phí được trừ"),
        aspect("condition", "e"),
    ]))
    assert [s.query for s in aspect_searches(current, set())] == ["Chi phí  được trừ", "kỳ kê khai"]
    assert [s.query for s in aspect_searches(current, {query_key("KỲ KÊ KHAI")})] == ["Chi phí  được trừ"]


def test_round_searches_put_the_model_queries_first_and_cap_at_two():
    current = AgentTurn.model_validate(turn(
        searches=[{"query": "truy vấn model", "tax_type": None}],
        aspects=[aspect("filing", "c", query="kỳ kê khai"), aspect("procedure", "d", query="hồ sơ")]))
    assert [s.query for s in round_searches(current, set())] == ["truy vấn model", "kỳ kê khai"]
    assert [s.query for s in round_searches(current, {query_key("truy vấn model")})] == ["kỳ kê khai", "hồ sơ"]


def test_answer_prompt_asks_for_the_five_aspect_kinds_before_cases():
    system, _ = load_prompt("agent_answer", "v1")
    item = system.split("0. aspects:")[1].split("1. cases:")[0]
    for kind in ("asked", "condition", "procedure", "filing", "other_obligation"):
        assert kind in item
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Run: `.venv/Scripts/python.exe -m pytest tests/unit/test_agent_answer.py -q -p no:cacheprovider`
Expected: lỗi import `aspect_searches`.

- [ ] **Step 3: Viết code** (`agent_answer.py`)

Thêm `normalize` vào câu import từ `app.modules.tax_qa.domain.citations`. Thêm `Aspect` ngay sau class `Option`:

```python
AspectKind = Literal["asked", "condition", "procedure", "filing", "other_obligation"]


class Aspect(BaseModel):
    """What a practitioner must settle for the situation, by a fixed kind (spec agent-aspects §3): listed before the
    answer so a part with no source yet is searched, not left out because no passage mentioned it."""

    model_config = ConfigDict(extra="forbid", strict=True)
    kind: AspectKind
    aspect: str
    source: Ref | None
    search: Search | None
```

Trong `AgentTurn`, thêm dòng đầu tiên, trước `cases`:

```python
    aspects: list[Aspect]  # spec agent-aspects: filled first, so the search plan starts from the situation
```

Thêm vào cuối file:

```python
def query_key(query: str) -> str:
    return normalize(query)


def aspect_searches(turn: AgentTurn, done: set[str]) -> list[Search]:
    """Searches of the aspects with no source yet, each query once and never one already run."""
    found, seen = [], set(done)
    for item in turn.aspects:
        if item.source is None and item.search is not None and (key := query_key(item.search.query)) \
                and key not in seen:
            seen.add(key)
            found.append(item.search)
    return found


def round_searches(turn: AgentTurn, done: set[str]) -> list[Search]:
    """This round's queries: the model's own first, then the unsourced aspects (spec agent-aspects §4.1)."""
    picked, seen = [], set(done)
    for search in [*turn.searches, *aspect_searches(turn, done)]:
        if (key := query_key(search.query)) and key not in seen:
            seen.add(key)
            picked.append(search)
    return picked[:MAX_SEARCHES]
```

- [ ] **Step 4: Prompt**

Trong cả `app/prompts/agent_answer.v1.md` và `app/prompts/agent_revise.v1.md`, chèn ngay trước dòng bắt đầu bằng `1. cases:` (hai file phải giống hệt nhau):

```text
0. aspects: trước khi trả lời, xét lần lượt 5 loại khía cạnh mà người làm thuế/kế toán phải giải quyết để xử lý
   đúng tình huống: asked (điều người dùng hỏi trực tiếp); condition (điều kiện hoặc trường hợp làm đổi kết luận);
   procedure (thủ tục, hồ sơ, chứng từ phải lập, lưu hoặc xử lý, kể cả chứng từ đã lập); filing (kê khai, thời
   điểm, kỳ, quyết toán); other_obligation (hệ quả của cùng giao dịch ở sắc thuế/nghĩa vụ khác: thuế GTGT, thuế
   TNDN, thuế TNCN, hóa đơn, kế toán). Mỗi khía cạnh cần cho tình huống này ghi một mục; loại nào không áp dụng thì
   bỏ. source là [C#][Q#] của câu nguồn nêu nó nếu NGUỒN có; nếu chưa có thì source=null và search là query ngắn để
   tìm đúng điều khoản đó, tax_type là mã sắc thuế của điều khoản. Chỉ ghi một khía cạnh vào missing sau khi đã tìm.
```

- [ ] **Step 5: Chạy test, xác nhận xanh; ruff; toàn bộ test**

Expected: các test mới xanh. Các test hiện có vẫn xanh (helper `turn()` đã có `aspects=[]`). Có test kiểm SYSTEM của revise trùng với answer.

---

### Task 2: Vòng `agent_research` dùng `round_searches`

**Files:**
- Modify: `app/modules/tax_qa/workflows/nodes/agent.py` (`agent_research`)
- Test: `tests/unit/test_agent_answer.py`

**Interfaces:**
- Consumes: `round_searches`, `query_key` (Task 1).
- Produces:
  - mỗi lượt tìm thành công trong `agent_searches` có thêm khóa `"from_aspects": list[str]`;
  - `"searches"` của mục đó là các truy vấn thực sự đã chạy.

- [ ] **Step 1: Viết test thất bại**

```python
ASPECT_ONLY = turn(aspects=[aspect("other_obligation", "chi phí được trừ", query="hồ sơ tiêu hủy hàng hóa",
                                   tax_type="CIT")], statements=ANSWER["statements"])


async def test_an_unsourced_aspect_is_searched_even_without_model_searches():
    gateway = FakeLLMGateway({"answer": [ASPECT_ONLY, ANSWER]})
    retrieval = SearchRetrieval()
    out = await research(gateway, retrieval)
    assert retrieval.queries and retrieval.queries[0].startswith("hồ sơ tiêu hủy hàng hóa")
    assert out["agent_searches"][0]["from_aspects"] == ["hồ sơ tiêu hủy hàng hóa"]
    assert len(gateway.calls) == 2 and "[C2]" in gateway.calls[1]["user"]
    assert '"aspects"' in gateway.calls[1]["user"]  # the draft tells the model which aspects were searched


async def test_an_aspect_already_searched_is_not_searched_again():
    gateway = FakeLLMGateway({"answer": [ASPECT_ONLY, ASPECT_ONLY, ANSWER]})
    retrieval = SearchRetrieval()
    out = await research(gateway, retrieval)
    assert len(retrieval.queries) == 1 and len(gateway.calls) == 2
    assert len(out["agent_searches"]) == 1


async def test_sourced_aspects_and_no_model_search_stop_after_one_turn():
    sourced = turn(aspects=[aspect("asked", "a", source={"label": "C1", "quote_index": INVOICE_Q})],
                   statements=ANSWER["statements"])
    gateway = FakeLLMGateway({"answer": [sourced]})
    out = await research(gateway)
    assert len(gateway.calls) == 1 and out["agent_searches"] == []


async def test_the_last_turn_answers_even_with_unsourced_aspects():
    def fresh(n):
        return turn(aspects=[aspect("filing", "k", query=f"truy vấn {n}")], statements=ANSWER["statements"])
    gateway = FakeLLMGateway({"answer": [fresh(1), fresh(2), fresh(3)]})
    out = await research(gateway)
    assert len(gateway.calls) == 3 and len(out["agent_searches"]) == 2
    assert out["agent_turn"]["aspects"][0]["search"]["query"] == "truy vấn 3"


async def test_model_queries_go_first_and_waiting_aspects_take_the_next_round():
    first = turn(searches=[{"query": "m1", "tax_type": None}, {"query": "m2", "tax_type": None}],
                 aspects=[aspect("filing", "k", query="khía cạnh chờ")])
    gateway = FakeLLMGateway({"answer": [first, first, ANSWER]})
    retrieval = SearchRetrieval()
    out = await research(gateway, retrieval)
    assert [s["query"] for s in out["agent_searches"][0]["searches"]] == ["m1", "m2"]
    assert [s["query"] for s in out["agent_searches"][1]["searches"]] == ["khía cạnh chờ"]


async def test_a_late_turn_skips_aspect_searches_too():
    gateway = FakeLLMGateway({"answer": [ASPECT_ONLY]})
    retrieval = SearchRetrieval()
    out = await research(gateway, retrieval, state=agent_state(graph_started_at=time.perf_counter() - 40))
    assert retrieval.queries == [] and out["agent_searches"] == [{"round": 1, "skipped": "time_budget"}]
```

- [ ] **Step 2: Chạy test, xác nhận thất bại**

Expected: `KeyError: 'from_aspects'` hoặc assert số lượt gọi.

- [ ] **Step 3: Sửa `agent_research`**

Thêm `round_searches`, `query_key` vào câu import từ `agent_answer`. Trước vòng lặp, khởi tạo `done: set[str] = set()`. Thay đoạn:

```python
            turns.append(current.model_dump())
            if not current.searches or not left:
                break
```

bằng:

```python
            turns.append(current.model_dump())
            # The model's own searches first, then the aspects it found no source for (spec agent-aspects §4): a turn
            # that asks for nothing still searches what it could not source (live 31/10: 021, 037 never searched).
            planned = round_searches(current, done)
            if not planned or not left:
                break
```

Trong lời gọi `search(...)`, thay `current.searches` bằng `planned`. Sau khi tìm thành công, thay khối `log.append({...})` và `previous = ...` bằng:

```python
            asked = {query_key(s.query) for s in current.searches}
            done |= {query_key(s.query) for s in planned}
            log.append({"round": round_no + 1, "searches": [s.model_dump() for s in planned],
                        "from_aspects": [s.query for s in planned if query_key(s.query) not in asked],
                        "added": [f"{c['label']} {c['document_number']} | {c['structure_path']}" for c in added],
                        "log": steps, "seconds": round(time.perf_counter() - step, 1)})
            chunks = [*chunks, *added]
            previous = DRAFT_HEADER + json.dumps(
                {"aspects": [a.model_dump() for a in current.aspects],
                 "cases": [c.model_dump() for c in current.cases],
                 "searches_done": [s.model_dump() for s in planned],
                 "found": [c["label"] for c in added] or "không thêm được đoạn mới"}, ensure_ascii=False)
```

Các nhánh lỗi của lượt tìm (timeout, JEV, retrieval) giữ nguyên.

- [ ] **Step 4: Chạy test, xác nhận xanh; ruff; toàn bộ test**

Run: `.venv/Scripts/python.exe -m ruff check app tests scripts` và `.venv/Scripts/python.exe -m pytest tests/unit -q -p no:cacheprovider`
Expected: sạch / xanh (2221 + 10 test mới).

- [ ] **Step 5: Spec và liệt kê file**

Sửa dòng trạng thái của `docs/specs/2026-10-31-agent-aspects-design.md` thành: `người dùng duyệt spec 01/11; code xong sau cờ agent, chưa đo live`. Liệt kê file đã sửa. Không commit.
