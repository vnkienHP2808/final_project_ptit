# Spec: Một model nghiên cứu và trả lời (agent answer), checker chỉ góp ý

Ngày: 31/10/2026 · Trạng thái: người dùng duyệt spec 31/10; code xong sau cờ, chưa đo live · Phạm vi code: `AI_service/app/modules/tax_qa/**`, `app/config.py`, `app/prompts/`, `tests/`, script đo

## 1. Vấn đề và căn cứ

Luồng hiện tại tách việc trả lời cho nhiều bước nối tiếp: lập kế hoạch, truy hồi theo nhánh, viết câu trả lời (answer v19), checker (support v18) có quyền xóa, rồi thử lại và quyết định. Mỗi bước chỉ thấy một phần ngữ cảnh. Bước sau còn xóa hoặc từ chối kết quả của bước trước, nên lỗi cộng dồn. Đo trên cùng bộ câu:

| Cách | Bộ câu | Đạt (chấm nhị phân) |
|---|---|---|
| Luồng hiện tại, 30/10 | đủ 50 câu `supermarket_qa.v1` | 14/50 (28%) |
| Luồng hiện tại + lập kế hoạch nhánh | 8 câu lỗi | 0/7 |
| Luồng hiện tại, checker chỉ gắn cờ (tách biến) | 8 câu lỗi | khoảng 1–2/8 |
| Spike 1: một model, không checker | 8 câu lỗi | 5/8 |
| Spike 2: một model + checker chỉ góp ý | 8 câu lỗi + 8 câu đúng | 6/8 + 6/8 |
| Spike 2 | đủ 50 câu | **38/50 (76%)**, 3 câu chờ người dùng chấm |

Chi tiết và giới hạn của các phép đo ở `docs/verification/SINGLE_AGENT_SPIKE_20261031/SUMMARY.md`:
- 47/50 câu dùng lại các phần câu hỏi (unit) đã tách sẵn, không chạy rewrite thật.
- Người vận hành chấm.
- Mỗi câu chạy một lần.

Spec này đưa đúng logic của spike 2 vào graph thật, sau một cờ.

## 2. Mục tiêu và ràng buộc

- **Cờ** `tax_qa_agent_answer_enabled`, mặc định `false`. Khi tắt, graph giữ nguyên luồng hiện tại để so sánh.
- **Trung thành với spike 2.** Giữ nguyên văn các phần sau:
  - prompt hệ thống của model trả lời và của checker;
  - các giới hạn (lượt tìm, số truy vấn, số đoạn mới, token thêm);
  - code kiểm trích dẫn và số tiền.
- **So với spike chỉ có ba khác biệt**, đều có chủ đích:
  - thêm trường cho lựa chọn khi hỏi lại (§4.1);
  - ngân sách thời gian (§6.1);
  - dựng `ChatResponse` (§5).
- **Không đổi** `ChatResponse`, Java BE, frontend platform, SQL platform hay schema DB.
- **Không hardcode** theo câu hỏi, không re-chunk, không re-ingest.
- **Không bịa số tiền.** Mọi số tiền trong câu trả lời phải có trong câu hỏi hoặc trong câu nguồn được trích.
- **Hạn tổng** của chat vẫn là `chat_deadline_seconds` (55 s).

## 3. Phần 1: Vị trí trong luồng

### 3.1 Luồng khi bật cờ

```
classify_intent → resolve_date → rewrite_query → bind_task_context → retrieve → expand_context
  → agent_research   (một lượt model; nếu model đề nghị tìm và còn lượt, còn thời gian: tìm thêm rồi gọi lại, tối đa 2 lượt tìm)
  → agent_check      (code kiểm; checker góp ý)
  → agent_revise     (chỉ khi checker có góp ý và còn thời gian)
  → agent_respond → END
```

- Các nhánh dừng sớm của phần đầu giữ nguyên: ngoài phạm vi, lỗi ERP, lỗi truy hồi, lỗi mở rộng ngữ cảnh.
- Sau `retrieve`, khi bật cờ:
  - có đoạn nào thì đi `expand_context`, giống spike (spike không định tuyến theo độ liên quan, vì model tự tìm thêm);
  - không có đoạn nào thì `ask_clarification` như cũ;
  - sau `expand_context`, nếu ngữ cảnh rỗng (`context_chunks` trống) thì cũng `ask_clarification`, không gọi agent khi không có nguồn để trích.
  - Nhánh `prepare_retry → repair_retrieval → generate_with_citation` thuộc bộ trả lời cũ nên không đi vào.
- Câu hỏi về cách dùng phần mềm (`source_type == "user_guide"` hoặc `intent == "system_action"`) không phải tư vấn thuế: giữ **đường cũ** cả ở `route_relevance` lẫn sau `expand_context`, kể cả khi bật cờ.
- Khi bật cờ, với câu hỏi thuế, `expand_context` đi sang `agent_research` thay cho `plan_cases`. Các node `plan_cases` … `escalation_check` không chạy.

### 3.2 Model

| Bước | Setting | Cấu hình đo |
|---|---|---|
| `agent_research`, `agent_revise` | `model_answer` | openai/gpt-6-luna |
| `agent_check` | `model_verify` | deepseek/deepseek-v4.1-flash |

Fallback theo cơ chế sẵn có của `LLMGateway`.

### 3.3 File

| File | Nội dung |
|---|---|
| `app/modules/tax_qa/workflows/agent_answer.py` | Schema (`AgentTurn`, `CheckResult`…), hàm thuần: đánh số câu nguồn, `verify_statements`, `checked_options`, `render_answer`, quyết định ngân sách thời gian. Không import từ gói `nodes` (tránh import vòng). |
| `app/modules/tax_qa/workflows/nodes/agent.py` | 4 node `agent_research`, `agent_check`, `agent_revise`, `agent_respond`, lượt tìm thêm, và `build_response_fields` (cần hằng số và `resolve_citations` của `nodes.common`) |
| `app/modules/tax_qa/workflows/graph.py` | định tuyến theo cờ |
| `app/modules/tax_qa/workflows/nodes/__init__.py` | đăng ký nhóm node `agent` |
| `app/modules/tax_qa/workflows/state.py` | các trường mới (§3.4) |
| `app/config.py` | cờ và các ngưỡng (§6.1) |
| `app/prompts/agent_answer.v1.md`, `agent_revise.v1.md`, `agent_check.v1.md` | prompt, nguyên văn từ spike 2 |

### 3.4 Trường mới trong `TaxQAState`

- `agent_chunks`: ngữ cảnh đã đánh số câu. Đây là các mục của `context_chunks` cộng `quotes`, và các đoạn tìm thêm được nối vào cuối.
- `agent_turns`: danh sách các lượt model đã trả về (dict), dùng cho trace.
- `agent_turn`: lượt hiện hành.
- `agent_kept`: các statement còn lại sau code kiểm.
- `agent_dropped`: các statement bị loại và lý do.
- `agent_review`: góp ý của checker: `verdicts`, `flagged`, `revised`, `failed`.
- `agent_searches`: nhật ký các lượt tìm.

## 4. Phần 2: Hợp đồng của model

### 4.1 `AgentTurn`

Là schema của spike 2, thêm hai trường (đánh dấu **mới**):

```
cases: [{case: str, source: {label, quote_index} | null}]
searches: [{query: str, tax_type: <mã sắc thuế> | null}]          # tối đa 2 được dùng
statements: [{text: str, evidence: [{label, quote_index}]}]
clarification: str | null                                           # câu hỏi lại, như spike
clarification_field: <MissingField> | null                          # mới
clarification_options: [{choice: str, evidence: {label, quote_index}}]  # mới, 0–4 mục
missing: [str]
```

- Strict JSON. Mọi trường đều có mặt; trường không dùng thì để null hoặc `[]`.
- Prompt `agent_answer.v1` là nguyên văn `SYSTEM` của spike 2, chỉ thêm vào mục 4 một câu:
  - Khi có `clarification`, ghi `clarification_field` (tên dữ kiện thiếu, theo bảng có sẵn trong `domain/clarification.py`) và 2–4 `clarification_options`.
  - Mỗi lựa chọn là một trường hợp đã nêu ở statements, kèm câu nguồn [C#][Q#] của nó.
  - Không có `clarification` thì `clarification_field` = null và `clarification_options` = [].
- Danh sách tên dữ kiện được đưa vào prompt cùng nghĩa của từng tên, lấy từ chính bảng `QUESTIONS` (không chép tay).

### 4.2 Đầu vào của mỗi lượt

Như spike 2:
- ngày áp dụng;
- hồ sơ doanh nghiệp;
- câu hỏi gốc, tức `pending_question(state)`: câu hỏi đã nối với lượt hỏi lại (yêu cầu còn nợ + "Bổ sung của người dùng: <trả lời>"); câu hỏi một lượt thì giữ nguyên `state["question"]`. Cùng chuỗi này dùng cho prompt trả lời, prompt checker, prompt sửa, các lane tìm thêm và phép kiểm số tiền của `verify_statements`;
- số lượt tìm còn lại ("không còn lượt tìm: searches phải là []" khi hết lượt);
- bản nháp lượt trước: cases, các truy vấn đã tìm, các đoạn tìm được hoặc "không thêm được đoạn mới";
- NGUỒN đã đánh số [C#][Q#].

Không thêm thông tin nào khác vào đầu vào, kể cả danh sách các unit. Unit chỉ dùng cho truy hồi ban đầu, giống spike.

### 4.3 Lượt tìm thêm

Như spike 2:
- Mỗi truy vấn thành một lane `request_unit` gồm:
  - `query`: truy vấn của model cộng câu hỏi;
  - `fallback_query`: truy vấn của model;
  - `tax_type`: theo model.
- Truy hồi bằng chính node `retrieve`, nên lớp JEV vẫn bọc khi bật.
- Mỗi lượt lấy tối đa 3 đoạn gốc mới. Mỗi đoạn được `expand_context` riêng trong phần token còn lại.
- Phần token còn lại = `max_context_tokens` + `tax_qa_agent_extra_context_tokens` (mặc định 3000) − số token đã dùng.
- Chỉ thêm vào cuối; nhãn tiếp nối C(n+1).
- Một đoạn lỗi `IncompleteLegalContext` hoặc vượt ngân sách thì bỏ đoạn đó và ghi nhật ký.

## 5. Phần 3: Code kiểm, checker và dựng `ChatResponse`

### 5.1 Code kiểm (`verify_statements`, như spike 2)

Statement bị loại khi:
- có ref không tồn tại (sai nhãn, hoặc `quote_index` ngoài khoảng);
- có số tiền (`known_amounts`) không xuất hiện trong câu hỏi hoặc trong các câu nguồn được trích.

Ngoài ra:
- Câu trích luôn do code chép nguyên văn từ nguồn.
- **Cách tách câu nguồn (bổ sung ngày 31/10, sau chẩn đoán nhóm 1).** Agent dùng `quote_blocks`, không dùng thẳng `source_quote_blocks_v2`. Khác biệt duy nhất là cách xử lý danh sách bị tách ở ";":
  - Nếu một mục mang mệnh đề dùng chung cho cả danh sách (", hồ sơ gồm:" hoặc ", hồ sơ bao gồm:", ", thì"), câu mở đầu và các mục tới hết mục đó được gộp thành một [Q#].
  - Các thành phần liệt kê sau mệnh đề chung vẫn là [Q#] riêng.
  - Các danh sách khác giữ nguyên cách tách cũ.
  - Câu gộp vẫn phải nằm nguyên văn trong nguồn (`joinable_in_source`).
  - Luồng cũ không đổi.
- Lựa chọn hỏi lại có ref sai thì bị bỏ. Còn dưới 2 lựa chọn thì `clarification_options` = [], nhưng câu hỏi `clarification` vẫn giữ.

### 5.2 Checker (`agent_check`, như spike 2)

- Chỉ chạy khi còn statement.
- Đầu vào: câu hỏi, hồ sơ doanh nghiệp, từng statement kèm các câu nguồn nó trích.
- Đầu ra: một verdict cho mỗi statement, gồm `supported` và `problem`.
- Checker không xóa gì. Statement bị gắn cờ được chuyển cho `agent_revise`.

### 5.3 Sửa (`agent_revise`, như spike 2)

- Một lượt model, 0 lượt tìm.
- Đầu vào: bản trả lời trước (JSON), danh sách góp ý ("có thể đúng hoặc sai"), toàn bộ NGUỒN.
- Model sửa, bỏ, hoặc giữ statement nếu góp ý sai.
- Kết quả qua code kiểm lại (§5.1). Lượt sửa lỗi thì giữ bản trước.

### 5.4 Dựng `ChatResponse` (`agent_respond`)

| Kết quả cuối | `status` | Trường |
|---|---|---|
| còn ≥ 1 statement | `answered` | `answer` = render; `citations`; khi model hỏi thêm: `clarification`, `clarification_field`, `clarification_options` |
| 0 statement, có `clarification` | `needs_clarification` | `answer` = câu hỏi; `clarification`, `clarification_field`, `clarification_options` |
| 0 statement, không hỏi lại | `insufficient_evidence` | `answer` = `NO_BASIS_ANSWER`, kèm dòng "Nguồn trong kho chưa có: …" nếu có |

**Cách dựng từng trường:**
- **`answer`:** giống `render` của spike 2.
  - Mỗi statement kèm [C#].
  - Dòng "Nguồn trong kho chưa có: …" nằm trong `answer`, như spike. Không đưa dòng "Hỏi thêm" vào `answer`, vì câu hỏi đã nằm trong trường `clarification`.
  - Không có dòng "Nguồn:" (FE hiển thị từ `citations`).
- **`citations`:** mỗi cặp (label, câu trích) của statement và lựa chọn, qua `resolve_citations`.
- **`clarification_options`:** `[{choice, rate: null, label}]`, cùng dạng với luồng hiện tại.
- **`caveats`:**
  - checker lỗi → `SUPPORT_UNCHECKED_CAVEAT`;
  - checker góp ý mà model vẫn giữ statement → một caveat nói một phần nhận định chưa được kiểm chứng độc lập xác nhận.
- **`needs_expert`:** `true` khi có `missing`, khi checker lỗi, hoặc khi còn statement bị gắn cờ.
- **`confidence`:**
  - `answered` không có cờ: 0.8.
  - `answered` có `needs_expert`: theo trần `INSUFFICIENT_CONFIDENCE_CAP`.
  - `needs_clarification` và `insufficient_evidence`: như luồng hiện tại.
- **`citation_check`:** gồm số statement bị loại theo từng lý do, số câu bị gắn cờ, đã sửa hay chưa, và số lượt tìm.

## 6. Phần 4: Thời gian, lỗi, hội thoại nhiều lượt

### 6.1 Ngân sách thời gian

- Chỉ cắt khi lượt kế tiếp **chắc chắn** làm vượt hạn, để không đụng tới các câu đã đạt trong spike.
- Đo từ `graph_started_at`; còn lại = `chat_deadline_seconds` − đã trôi qua.
- Ngưỡng là các setting, mặc định lấy theo độ trễ đo được ở spike 2:
  - `tax_qa_agent_call_seconds` = 10: một lượt model trả lời;
  - `tax_qa_agent_search_seconds` = 5: một lượt tìm và mở rộng;
  - `tax_qa_agent_check_seconds` = 6: một lượt checker;
  - `tax_qa_agent_margin_seconds` = 2: thời gian giữ lại cho `agent_respond` và đường trả về.
- **Chặn trên**: mỗi bước sau lượt model đầu tiên (lượt model sau lượt tìm, lượt tìm, checker, lượt sửa) chạy trong `asyncio.wait_for(..., timeout = còn lại − margin)`; không biết `graph_started_at` thì không chặn. Hết giờ thì bước đó bị bỏ như khi lỗi (bảng §6.2), nhờ vậy một bước chậm chỉ mất chính nó chứ không mất cả câu trả lời đã kiểm. Lượt model đầu tiên không bị chặn ở đây (hạn ngoài 55 s bao nó; không có nó thì không còn gì để trả lời).
- Mỗi bước chỉ đòi đủ thời gian cho chính nó và bước bắt buộc ngay sau nó. Checker và lượt sửa có ngưỡng riêng, nên không tính vào ngưỡng của lượt tìm; tính vào thì lượt tìm thứ hai gần như không bao giờ chạy.
- **Lượt tìm** chỉ mở khi còn lại ≥ tìm + gọi model (lượt trả lời sau khi tìm).
- **Không đủ thời gian cho lượt tìm** thì dùng statements của lượt hiện tại, coi như lượt cuối.
- **Checker** chỉ chạy khi còn lại ≥ checker. Không đủ thì bỏ qua và thêm caveat như khi checker lỗi.
- **`agent_revise`** chỉ chạy khi còn lại ≥ gọi model. Không đủ thì giữ bản đã kiểm và ghi rằng góp ý chưa được xử lý.

### 6.2 Lỗi

| Lỗi | Xử lý |
|---|---|
| Lượt model đầu tiên lỗi (đã hết fallback) | `status="error"`, `GENERATION_FAILED_ANSWER` |
| Lượt model sau một lượt tìm bị lỗi | dùng lượt trước đó |
| Truy hồi trong lượt tìm lỗi | bỏ lượt tìm, dùng lượt hiện tại |
| JEV lỗi trong lượt tìm (`JevUnavailableError`) | bỏ lượt tìm (`failed: "jev"`), dùng lượt hiện tại; truy hồi đầu tiên trước agent vẫn fail-closed |
| Lượt tìm quá chặn trên (§6.1) | bỏ lượt tìm (`failed: "timeout"`), dùng lượt hiện tại |
| Lượt model sau lượt tìm quá chặn trên | dùng lượt trước đó, như khi lượt đó lỗi |
| Checker lỗi hoặc quá chặn trên | giữ statement, thêm caveat, `needs_expert=true` |
| Lượt sửa lỗi hoặc quá chặn trên | giữ bản trước khi sửa |
| Quá hạn 55 s | như hiện tại (`deadline_exceeded`) |

### 6.3 Hội thoại nhiều lượt

- Kết quả có `clarification_field` và `clarification_options`, nên `task_for_turn` coi yêu cầu là **còn nợ** và lưu `pending_options`, như luồng per-part. Không sửa code bộ nhớ.
- `completed_memory` đọc `request_units`, `conversation_resolution` và `rewritten_query` từ phần đầu của graph; các trường này không đổi.
- Lượt trả lời ngắn của người dùng đi qua rewrite như hiện tại, rồi vào lại `agent_research` với câu hỏi đã được nối (`pending_question(state)`, §4.2); mọi chỗ agent dùng câu hỏi đều dùng chuỗi nối này.

### 6.4 Trace

Mỗi node ghi một sự kiện, tính thời lượng từ lúc node bắt đầu; mỗi lượt tìm thành công ghi thêm `seconds` trong `agent_searches`:
- `agent_research`: số lượt, số truy vấn, số đoạn thêm, các lượt tìm bị bỏ vì thời gian;
- `agent_check`: kept, dropped theo lý do, số cờ;
- `agent_revise`: đã chạy hay bỏ, và lý do;
- `agent_respond`: status.

Chi phí LLM ghi như các node khác.

## 7. Phần 5: Kiểm thử

**Test offline** dùng gateway và truy hồi giả, không gọi mạng:
1. **`verify_statements`:** ref sai bị loại; số tiền ngoài câu trích bị loại; số tiền có trong câu hỏi được giữ; câu trích do code chép nguyên văn.
2. **`render_answer` và `build_response_fields`:**
   - đủ ba trạng thái;
   - lựa chọn có ref sai bị bỏ;
   - còn < 2 lựa chọn thì `clarification_options` = [];
   - có `missing`, có cờ checker, checker lỗi.
3. **`agent_research`:**
   - không tìm;
   - một lượt tìm thêm được đoạn;
   - lượt tìm không thêm được gì;
   - hết lượt tìm;
   - lượt tìm bị bỏ vì thời gian;
   - lượt model sau tìm bị lỗi;
   - chỉ thêm vào cuối, nhãn tiếp nối.
4. **`agent_check` và `agent_revise`:**
   - không cờ thì không sửa;
   - có cờ thì sửa một lần, kết quả qua code kiểm lại;
   - checker lỗi;
   - lượt sửa lỗi;
   - bỏ sửa vì thời gian.
5. **Graph:**
   - cờ tắt: thứ tự node như cũ (test hiện có vẫn đạt);
   - cờ bật: `expand_context` → `agent_research` → … → END; các nhánh dừng sớm của phần đầu không đổi.
6. **Hội thoại hai lượt** (offline): kết quả `answered` có `clarification_field` thì yêu cầu còn nợ và có `pending_options`.
7. **Prompt:** tên dữ kiện trong prompt khớp với `QUESTIONS` (không chép tay).
8. Đủ bộ unit test và `ruff` sạch.

## 8. Phần 6: Đo (có phí, xin duyệt trước mỗi đợt)

1. **Smoke qua BE** (`scripts/run_multiturn_chat.py`, cấu hình đo §3.2, `.env` không đổi):
   - 4 câu một lượt, mỗi kiểu một câu: answered thường, answered có hỏi thêm, có tìm thêm, có cờ checker;
   - 1 hội thoại hai lượt;
   - khoảng 0,04 USD.
2. **Đủ 50 câu qua BE**, có rewrite thật:
   - khoảng 0,35 USD;
   - chấm nhị phân theo `check` như mốc 30/10;
   - người dùng chấm lại.

**Đạt khi:**
- tỉ lệ đúng không thấp hơn rõ so với 76% của spike (chênh lệch ≤ 3 câu được coi là dao động);
- không câu nào `deadline_exceeded`;
- không số tiền hoặc thuế suất bịa;
- hội thoại hai lượt nối đúng yêu cầu cũ.

**Có thể bật mặc định** khi đạt các điều kiện trên và người dùng duyệt. Luồng cũ vẫn giữ sau cờ cho tới khi người dùng quyết định xóa.

## 9. Ngoài phạm vi

- Tool calling hoặc function calling native (Cách 3 trong brainstorm).
- Thay đổi rewrite. Lỗi rewrite ở 029 là việc riêng.
- Tính số thuế TNDN trong chat: bộ tính thuế vẫn là API riêng `app/modules/calculators`.
- Xóa luồng cũ hoặc cờ `case_planning`.
- Cập nhật `Báo cáo.md`: làm khi kết thúc giai đoạn, sau khi có số đo qua BE.

## 10. Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Các khác biệt so với spike (lựa chọn hỏi lại, ngân sách thời gian) kéo tỉ lệ đúng xuống | Đo 50 câu qua BE. Nếu tụt rõ, tách biến bằng cách tắt từng khác biệt. |
| Rewrite thật cộng 3–7 s, nhiều câu vượt hạn hơn | Ngân sách §6.1; theo dõi p90 trong lần đo. |
| Checker DeepSeek gắn cờ sai | Model giữ statement khi góp ý sai (spike: 003, 006 không mất gì); caveat báo phần chưa xác nhận. |
| Người vận hành chấm lỏng | Người dùng chấm lại; giữ bảng từng câu như mốc 30/10. |
| `.env` đang dùng DeepSeek cho mọi model | Đo bằng biến môi trường như các đợt trước; trả `.env` về cấu hình chính trước khi demo. |
