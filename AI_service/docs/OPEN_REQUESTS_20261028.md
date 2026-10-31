# Yêu cầu còn mở, gửi lại sau lỗi và thử bằng model rẻ (28/10/2026)

Tiếp nối `CIT_AMOUNT_FIELDS_20261028.md` (R7: gửi lại câu sau một lượt thất bại bị báo lỗi ngữ cảnh).
Không tự commit; danh sách file ở cuối.

## 1. Học từ các hệ thống đi trước (tài liệu công khai)

- **Rasa CALM**: flow nằm trên dialogue stack; `pattern_internal_error` chỉ báo lỗi, không có bước huỷ flow; chỉ
  `pattern_cancel_flow` huỷ. `pattern_continue_interrupted` đưa flow bị ngắt trở lại.
- **SGD/DSTC8**: `active_intent` là ý định đang được phục vụ, giữ cho tới khi xong.
- **Dialogflow CX**: tham số chưa điền thì hỏi lại theo `no-match-1..6`, không bỏ form.
- **Anthropic, context engineering**: ghi trạng thái ra ngoài ngữ cảnh (notes, to-do list của Claude Code), đọc lại ở
  lượt sau.
- **OpenAI Agents SDK / Conversation state**: `pop_item()` gỡ lượt hỏng trước khi hỏi lại; khi chuỗi lỗi thì gửi lại đủ
  ngữ cảnh.
- **LangGraph**: checkpoint ở ranh giới bước; node lỗi vẫn giữ kết quả các node đã xong.

ChatGPT/Claude không công bố cơ chế bên trong; trên đây là từ API/SDK/framework công khai.

## 2. Thay đổi (cơ chế chung, không gắn case)

| # | Cơ chế | File |
|---|---|---|
| 1 | Yêu cầu còn nợ tới khi một lượt trả lời được (`CLOSING_STATUSES = {answered, out_of_scope}`); lượt lỗi/chưa đủ căn cứ không đóng yêu cầu | `domain/task_context.py` (`open_requests`, `owed_request_turn_ids`, `task_for_turn`, `resolve_task`) |
| 2 | Lượt nối tiếp ghi yêu cầu đang chờ là **lượt chứa mệnh đề yêu cầu** (nguồn của unit), không phải chính nó; câu hỏi y hệt được coi là một yêu cầu (`same_request`), khớp với việc `unit_sources` chỉ giữ bản đầu | `task_context.py`, `conversation_memory.completed_memory`, `workflows/request_units.py` |
| 3 | Validator unit: được chọn mệnh đề của lượt cũ chỉ khi yêu cầu đó còn nợ và liên quan; yêu cầu đã trả lời vẫn bị chặn, `new_topic` không kế thừa | `request_units.py` |
| 4 | Danh sách việc đang mở hiện rõ cho model (`CONVERSATION_MEMORY.open_requests`, kiểu to-do list); `TASK_CONTEXT` v1 → **v2** | `conversation_memory.prompt_memory`, `task_context.TASK_CONTEXT_INSTRUCTIONS` |
| 5 | Yêu cầu còn mở hết hạn sau `OWED_REQUEST_MAX_AGE = 6` lượt không quay lại | `task_context.open_requests` |
| 6 | Lượt lỗi vẫn checkpoint memory (JEV không khả dụng, quá hạn) | `workflows/graph.py` (`failed`) |
| 7 | Câu trả lời lỗi được thay bằng dấu `[Lượt này chưa trả lời được (...); yêu cầu ... vẫn đang mở.]` trong phần lịch sử model đọc (như regenerate); lượt USER giữ nguyên; câu hỏi làm rõ không bao giờ bị ẩn | `conversation_memory.with_failed_replies_marked`, `graph.py` |
| 8 | Mỗi lượt lấy `status` từ chính câu trả lời đã lưu của nó (memory mới nhất có thể không còn lượt đó) | `conversation_memory.conversation_view` |
| 9 | Dữ kiện được lấy từ cả chuỗi gốc của task đang tiếp tục (root/pending), khớp với `fact_sources` ở bước case | `conversation_memory.resolve_conversation` |
| 10 | Dữ kiện giả định ("nếu X") là known cho chính câu hỏi giả định đó: trả lời theo giả định, không hỏi lại X, không dùng cho câu khác | `nodes/common.conversation_context`, `case_resolution.CASE_INSTRUCTIONS` |
| 11 | Thông báo lỗi contract nêu unit/status/conditions/field (đi vào trace và prompt sửa schema) | `case_resolution.validate_assessments`, `bound_case_answer`, `statement_answer.py` |
| 12 | DeepSeek chạy không reasoning (`reasoning.enabled=false`): mặc định token suy luận chiếm ~90% output, làm cụt JSON rewrite và gấp đôi độ trễ | `infrastructure/llm/gateway.py` |

Lệnh huỷ tường minh: xem §7. Memory có thể chứa bản trùng của cùng một dữ kiện giả định khi gửi lại (vô hại,
chưa gộp).

## 3. Kiểm thử offline

`tests/unit/test_owed_requests.py` (30 test) + bổ sung `test_cit_amount_fields.py`, `test_llm_gateway.py`,
`test_task_context.py` (v2). Kiểm ngược: tắt nhánh còn nợ → 10/18 đỏ; tắt `same_request` → test dạng dữ liệu cũ R9 đỏ;
tắt chuỗi task → test R3 đỏ. Hồi quy (lệnh của handoff): **1.154 passed**, ruff sạch.

## 4. Model rẻ cho thử nghiệm

Dò qua gateway thật: `deepseek/deepseek-v4.1-flash` (0,14/0,42 USD/1M) trả đúng CIT/15%/75; `deepseek-v4-flash` tính sai
500; `deepseek-v3.2` gán nhầm VAT. `.env` tạm thời: mọi `MODEL_*` LLM → `deepseek/deepseek-v4.1-flash`, fallback →
`deepseek/deepseek-v3.2`; `CHAT_DEADLINE_SECONDS=90` (DeepSeek gần như lần nào cũng phải sửa schema một lần, ~40–45 s/lượt).
Giá trị cũ: INTENT/MISSING_INFO `openai/gpt-5-nano`; REWRITE/CLASSIFY/EXPLAIN/VERIFY `google/gemini-2.5-flash`; ANSWER
`openai/gpt-4.1`; ANSWER_FALLBACK trống; SUMMARY `google/gemini-2.5-flash-lite`; FALLBACK_FAST/LITE `openai/gpt-4.1-mini`;
FALLBACK_STRONG `google/gemini-2.5-pro`; không có `CHAT_DEADLINE_SECONDS` (mặc định 55). Kết quả DeepSeek chứng minh
**cơ chế**, không thay cho đánh giá chất lượng của cấu hình chính.

## 5. Live (DeepSeek, 0,061462 USD cho 12 lượt)

| Artifact | Lượt | Kết quả |
|---|---|---|
| `CIT_TAXABLE_INCOME_LIVE_R8_DEEPSEEK` | 1 | `deadline_exceeded`: reasoning bật, JSON rewrite cụt → sửa #12 |
| `CIT_TAXABLE_INCOME_LIVE_R9_DEEPSEEK` (cùng phiên R8) | gửi lại L1 | `answer_contract_invalid`: lỗi contract không nêu chỗ sai → sửa #11. Rewrite nối đúng lượt lỗi (`follow_up`) |
| | gửi lại L1 lần 2 | hỏi đúng `taxable_income`; sửa schema **thành công** nhờ thông báo chi tiết |
| | L2 | `context_resolution_unavailable`: re-send chờ chính nó, mệnh đề thuộc bản đầu → sửa #2 |
| | L2 (sau sửa) | **answered: 15%, 500 × 15% = 75 triệu**, có trích dẫn, checker đạt. Dữ liệu cũ của phiên → nhánh tương thích đạt |
| `CIT_FOLLOWUP_TOPIC_LIVE_R1_DEEPSEEK` | 1–2 | L1 đúng 75 triệu; L2 "nếu doanh thu 2026 là 2,8 tỷ…" hỏi lại doanh thu → sửa #10 |
| `CIT_FOLLOWUP_TOPIC_LIVE_R2_DEEPSEEK` | 1–3 | L1 đúng; L2 case `resolved` (sửa #10 có tác dụng) nhưng quá hạn 55 s; L3 đổi chủ đề hóa đơn đúng, `new_topic`, 0 fact TNDN |
| `CIT_FOLLOWUP_TOPIC_LIVE_R3_DEEPSEEK` (cùng phiên R2, hạn 90 s) | gửi lại L2 | lần 1: mất fact của L1 → sửa #9 (và statements rỗng → #11); lần 2: **answered "theo giả định": 15%, 800 × 15% = 120 triệu**, giữ "không phải công ty con" của L1 dù có lượt đổi chủ đề xen giữa |

Kịch bản mới: `verification/CIT_FOLLOWUP_TOPIC_SCENARIO_20261028.json`.

Chi phí live của cả task (tính cả `CIT_AMOUNT_FIELDS`): 0,220447486 + 0,061462 ≈ **0,282 USD**.

## 6. Còn mở

- Bản sửa thông báo lỗi cho checker Gemini (R6) chưa chạy lại với cấu hình chính.
- DeepSeek luôn cần một lần sửa schema (`statements` rỗng, thiếu verdict) → chậm; chỉ dùng để thử cơ chế.
- Trả `.env` về model chính và bỏ `CHAT_DEADLINE_SECONDS=90` trước khi đánh giá chất lượng hay demo.

## 7. Lệnh huỷ tường minh (như `pattern_cancel_flow` của Rasa)

Chỉ một câu USER nói rõ bỏ một yêu cầu đang mở mới đóng nó mà không trả lời; đổi chủ đề hay cảm ơn **không** phải huỷ
(việc bị ngắt vẫn quay lại được cho tới khi hết hạn).

- `ConversationPlan`: thêm mode `cancel` (câu chỉ để huỷ), `cancelled_turn_ids`, `cancel_quote` (mặc định rỗng; schema
  strict trên wire vẫn bắt model trả đủ).
- `conversation_memory.validated_cancellation`: như một fact, lệnh huỷ phải có `cancel_quote` nguyên văn của câu hiện tại,
  chỉ được huỷ yêu cầu còn trong `open_requests`; câu chỉ huỷ chỉ liên quan tới các lượt bị huỷ; không vừa huỷ vừa tiếp
  tục cùng yêu cầu; không có quote thiếu ID hay ngược lại. Lượt lưu `cancelled_turn_ids`; `open_requests` đóng các lượt đó.
- Hai đường vào: (1) rewrite (`TASK_CONTEXT` **v3**): mode `cancel` → trả lời xác nhận và dừng trước truy hồi; huỷ kèm
  việc mới → giữ mode của việc mới, unit không được chọn yêu cầu đã huỷ. (2) Nhánh giao tiếp: chỉ khi có yêu cầu đang
  mở mới thêm `OPEN_REQUESTS` và schema có trường huỷ (`cancellable_schema`); hội thoại thường giữ schema cũ.
- Lời xác nhận cố định do hệ thống viết: "Em đã dừng yêu cầu: «…». Khi cần, anh/chị cứ hỏi lại hoặc hỏi việc khác."
- Test: `tests/unit/test_cancel_requests.py` (11 test: huỷ đơn thuần đóng yêu cầu và không tiếp tục được; huỷ kèm việc
  mới; quote không nguyên văn/rỗng, thiếu ID, ID không còn mở, liên quan lượt khác, đã trả lời, vừa huỷ vừa tiếp tục;
  node rewrite dừng trước truy hồi; node giao tiếp huỷ; cảm ơn không phải huỷ; route nghiệp vụ không được kèm huỷ;
  không có việc mở thì schema thường). Kiểm ngược: bỏ dòng đóng khi huỷ → 2 test đỏ. Hồi quy **1.165 passed**, ruff sạch.
- Live DeepSeek (0,010415 USD, 4 lượt): `CANCEL_ONLY_LIVE_R1_DEEPSEEK` — lượt 1 hỏi `taxable_income`; "Thôi bỏ qua câu
  đó, anh không cần tính nữa." đi nhánh giao tiếp, xác nhận dừng, 3,3 s, 0,0004 USD, không truy hồi.
  `CANCEL_WITH_NEW_WORK_LIVE_R1_DEEPSEEK` — "Bỏ qua câu đó nhé, cho anh hỏi … hóa đơn điện tử …" đi rewrite, `new_topic`,
  trả lời đúng thời điểm lập hóa đơn. Đọc lại memory đã lưu (chỉ đọc): cả hai phiên lưu `cancelled` đúng lượt TNDN và
  `open_requests` sau đó rỗng.
- Giới hạn: sau khi huỷ, muốn hỏi lại thì người dùng nêu lại câu hỏi (như Rasa); "thử lại câu vừa huỷ" không khôi phục.

Chi phí live của cả task: ≈ 0,292 USD.

## 8. Chạy sạch trong phiên mới trên DeepSeek (sau tất cả các sửa)

Trước mục này, hai kịch bản chính chỉ ra kết quả đúng sau khi đã có lượt lỗi và gửi lại trong cùng phiên; chưa lần
nào sạch từ đầu. Chạy lại phiên mới (0,044121 USD):

| Artifact | Kết quả |
|---|---|
| `CIT_TAXABLE_INCOME_LIVE_R10_DEEPSEEK` | L1 hỏi đúng `taxable_income`; L2 `context_resolution_unavailable`: "Fact period must be verbatim within its quote", sửa schema thất bại vì lỗi không nêu fact nào → thông điệp lỗi fact nêu `field/period/quote/source_turn_id` và cách sửa (mở rộng quote hoặc để period rỗng) |
| `CIT_TAXABLE_INCOME_LIVE_R11_DEEPSEEK` | **Sạch**: L1 hỏi `taxable_income`; L2 answered **75 triệu** (sửa schema nay thành công với đúng lỗi trên: `field=industry, period='năm 2026'`). L2 mất 55,5 s (trên hạn 55 s của cấu hình chính; DeepSeek sửa schema 3 lần) |
| `CIT_FOLLOWUP_TOPIC_LIVE_R4_DEEPSEEK` | 75 / 120 / hóa đơn đều đúng, nhưng L1 (mọi fact `reported`) mở đầu "Theo giả định của bạn" — do câu hướng dẫn giả định ở §2 #10 luôn có mặt → chỉ thêm khi có fact `hypothetical`, và nói rõ `reported` không gọi là giả định |
| `CIT_FOLLOWUP_TOPIC_LIVE_R5_DEEPSEEK` | **Sạch**: L1 75 triệu (không còn "giả định"); L2 "Theo giả định của câu hỏi … 800 × 15% = 120 triệu", giữ "không phải công ty con"; L3 thời điểm lập hóa đơn, `new_topic`, 0 fact TNDN |

Hồi quy **1.166 passed**, ruff sạch. Chi phí live của cả task: ≈ **0,336 USD**.
DeepSeek vẫn lần nào cũng cần ít nhất một lần sửa schema mỗi bước (`statements` rỗng, thiếu verdict): đúng, nhưng chậm.

## 9. Giảm số lần gọi và chi phí (học từ Anthropic/OpenAI)

Log cho thấy mỗi lần sửa schema là một lần gọi nữa gửi lại toàn bộ prompt, và một lỗi của checker làm GPT-4.1 viết lại
câu trả lời đúng (R6: 35% chi phí lượt). Các thay đổi (đều chung, có test):

1. **Chỉ chạy lại bước hỏng** (như checkpoint của LangGraph): checker tự lỗi → chạy lại riêng checker một lần
   (`support_checker_retry`); lỗi lần hai → `support_checker_failed`, kết thúc an toàn (`insufficient_evidence` +
   chuyên gia), không sinh lại câu trả lời. `verification.verify_support`, `graph.route_after`, `state.py`.
2. **Quyết định trước, viết sau**: `wire_field_order` sắp lại key gửi lên (OpenAI: output theo thứ tự key của schema;
   Anthropic: theo thứ tự schema) — câu trả lời: `case_assessments`, `insufficient_context`, `needs_clarification`,
   `missing_field` rồi mới `statements`; checker: `case_checks` trước. `gateway.response_format_for`.
3. **Trạng thái sai không viết ra được**: `claim_evidence`/`caveat_evidence` gửi lên là object với một key bắt buộc
   `claim_<ID>` mỗi nhận định (`gateway.keyed_list_schema`; danh sách rỗng giữ dạng mảng vì Gemini từ chối object không
   thuộc tính); validator đổi lại thành danh sách nên mọi luật cũ giữ nguyên (`unit_support.py`).
4. **Đo cache**: event `llm_usage` (dùng cột sẵn có, không migration) ghi số lần gọi thật của mỗi node và
   `cached_input_tokens` (`prompt_tokens_details.cached_tokens`).
5. Thông báo lỗi nêu chỗ sai (ID cần/đã trả); một fact **mới** có kỳ không nằm trong quote bị bỏ qua (`ignored_facts`)
   thay vì làm hỏng cả lượt — lời USER vẫn có nguyên văn trong `FACT_SOURCES`; lệnh **sửa** (correction) vẫn báo lỗi.

Test: `test_llm_gateway.py` (đếm call/cache, thứ tự key, verdict theo key), `test_request_units.py` (checker lỗi hai lần
→ đúng 1 lần gọi answer, 2 lần verify, không `retry_strategy`; checker mất kết nối tạm phục hồi trong cùng bước),
`test_conversation_memory.py`, `test_owed_requests.py`. Hồi quy **1.170 passed**, ruff sạch.

Live DeepSeek, cùng 2 kịch bản (5 lượt/vòng):

| Vòng | Gọi model/lượt | Sửa schema | Chi phí/lượt | Độ trễ/lượt |
|---|---|---|---|---|
| Trước (R11 + R5) | 7,6 | 10 | 0,0048 | 38,7 s |
| + thứ tự field (R12 + R6) | 7,0 | 6 (bước answer 5 → 0) | 0,0051 | 35,6 s |
| + verdict theo key (R13 + R7) | **5,4** | **2** (checker 0) | **0,0038 (−21%)** | **23,8 s (−38%)** |

R13 L2 vẫn hỏng vì fact phụ sai kỳ → sửa #5; `CIT_TAXABLE_INCOME_LIVE_R14_DEEPSEEK`: L1 hỏi đúng (5 call), L2
**75 triệu** (7 call, 32,5 s), `ignored_facts` ghi đúng fact `industry` sai kỳ. Cache: 68–72% token đầu vào là cache
read — caching đã chạy, trước đây chỉ là không đo.

Model chính **chưa đo lại** (chưa chạy GPT-4.1/Gemini). Ước tính từ log: #1 bỏ được lần gọi GPT-4.1 thứ hai ở lượt
checker lỗi (R6: −0,022 USD/−35%); #2 nhắm đúng loại lỗi chiếm 4/8 lần sửa của model chính. #3 nhắm lỗi checker của
DeepSeek; lỗi checker của Gemini ở R6 là loại khác ("known không có fact").

Chi phí đợt này: 0,054834 USD. Chi phí live của cả task: ≈ **0,391 USD**.

**Chạy lại kịch bản huỷ trên code §9** (`CANCEL_ONLY_LIVE_R2_DEEPSEEK`, `CANCEL_WITH_NEW_WORK_LIVE_R2_DEEPSEEK`; 4 lượt,
0,011356767 USD, không lần sửa schema nào ở lượt huỷ): huỷ đơn thuần đi nhánh giao tiếp, xác nhận dừng, 2,0 s; huỷ kèm
câu hỏi hóa đơn đi rewrite, trả lời đúng. Memory đọc lại (chỉ đọc): cả hai phiên lưu `cancelled` đúng lượt TNDN và
`open_requests` rỗng. Chi phí live của cả task: ≈ 0,402 USD.

## 10. Độ ổn định trên DeepSeek và hạn 55 s

Mỗi kịch bản chính chạy thêm 2 lần (lần 2 với hạn mặc định 55 s; dòng `CHAT_DEADLINE_SECONDS=90` đã **bỏ khỏi `.env`**),
10 lượt, 0,046981 USD. Tính cả R14/R7 trước đó: mỗi kịch bản 3 lần trên code §9.

| Artifact | L1 | L2 | L3 |
|---|---|---|---|
| `CIT_TAXABLE_INCOME_LIVE_R15_DEEPSEEK` (90 s) | hỏi `taxable_income` | **75 triệu** | – |
| `CIT_TAXABLE_INCOME_LIVE_R16_DEEPSEEK` (55 s) | **error** `answer_contract_invalid` (23,7 s): `needs_clarification=taxable_income` nhưng không có condition unknown tương ứng; sửa schema thất bại | **75 triệu** — lượt trước lỗi vẫn được nối đúng (cơ chế yêu cầu còn nợ) | – |
| `CIT_FOLLOWUP_TOPIC_LIVE_R8_DEEPSEEK` (90 s) | 75 triệu | **thiếu số tiền**: chỉ nêu 15% và không bị loại trừ; 61,1 s (sẽ quá hạn 55 s) | hóa đơn đúng |
| `CIT_FOLLOWUP_TOPIC_LIVE_R9_DEEPSEEK` (55 s) | 75 triệu | **120 triệu** | hóa đơn đúng (16–37 s mỗi lượt) |

R8 L2: truy hồi chỉ được 1 đoạn (19/VBHN-BTC Điều 11, thuế suất), không có đoạn công thức; nhận định "800 × 15%" dẫn Q
không chứa công thức → checker rồi JEV không xác nhận → bị loại. Hệ thống báo trung thực (caveat "Phần trả lời còn
thiếu…", `missing_requests`, chuyên gia, confidence 0,3), nhưng lần thử lại là `repair_answer` trên cùng ngữ cảnh, không
truy hồi bổ sung — điểm cần cải thiện tiếp (khi đầu ra được hỏi thiếu nguồn, thử lại nên truy hồi bổ sung).

Tổng hợp 3 lần/kịch bản (R14/R15/R16 và R7/R8/R9): 13/15 lượt đúng đủ; 1 lượt lỗi contract (L1 TNDN), 1 lượt trả lời
thiếu nhưng có cảnh báo (L2 giả định). Chưa thể nói "luôn ổn" trên DeepSeek. Chi phí live của cả task: ≈ 0,449 USD.

## 11. Truy hồi bổ sung theo nhận định trước lần thử lại (sửa lỗi R8)

- `verification.verify_support` (nhánh nhận định không được hỗ trợ): nếu còn lượt thử lại và chưa truy hồi bổ sung,
  đánh dấu unit sở hữu nhận định lỗi (`claim_ids` giao nhau, hoặc `status=unverified` vì coverage được tính sau khi
  nhận định lỗi đã bị loại; một unit thì lấy unit đó) và lưu tối đa 3 nhận định lỗi (bỏ nhãn `[C#]`) vào
  `retrieval_repair_claims`. `prepare_retry` khi đó chọn `supplement_evidence` thay cho `repair_answer`.
- `retrieval.repair_retrieval`/`unit_search`: nhận định lỗi được thêm vào `additional_queries` và vào query rerank
  ("Nhận định cần căn cứ: …"); đoạn đã có của unit được **giữ lại** cùng đoạn mới (không thay thế). Vẫn chỉ một lần
  truy hồi bổ sung và một lần thử lại câu trả lời.
- Thông báo lỗi "Clarification must identify…" nay liệt kê trạng thái từng condition và hai cách sửa (R16).
- Test: `test_request_units.py` (nhận định lỗi → `supplement_evidence`, query chứa đúng nhận định, rerank theo nhận
  định, vẫn đúng 2 lần gọi answer; `repair_retrieval` giữ đoạn cũ + thêm đoạn mới), `test_cit_amount_fields.py`.
- Chưa chạy live. Hồi quy trên working tree chung: 1.224 passed, 16 failed — cả 16 do thay đổi khoá phiên đang làm dở
  của phiên tích hợp platform (`ChatService` gọi `acquire_session_lock`, fake DB trong test chưa có), không thuộc phần
  này; đã báo phiên đó.

## 12. Live sau migration 0007 (29/10) và quyết định suy ra từ điều kiện

DB `ai` đã lên 0007 (phiên tích hợp platform áp, người dùng cho phép); BE restart với code chung.

- `CIT_TAXABLE_INCOME_LIVE_R17_DEEPSEEK`: L1 **error** `answer_contract_invalid` (lần 2 trong 4 lần gần nhất của lượt này):
  DeepSeek ghi `status=resolved` cạnh chính condition `taxable_income:unknown`, sửa schema thất bại; L2 75 triệu (49,6 s,
  JEV loại nhận định 2 hai lần).
- `CIT_FOLLOWUP_TOPIC_LIVE_R10_DEEPSEEK`: L1 75 triệu; L2 **deadline_exceeded** 55,2 s — nhánh §11 đã chạy đúng
  (`supplement_evidence`, truy hồi bổ sung ~1 s) nhưng lần thử lại của DeepSeek (viết lại 10,6 s + kiểm chứng ~19 s)
  vượt hạn; nhánh thử lại trước §11 cũng mất 61 s (R8) — giới hạn tốc độ của DeepSeek, không phải của bản sửa; L3 đúng.
- Sửa: `bound_case_answer.derive_decision` (validator `before`, chạy trước mọi kiểm tra): quyết định được **suy ra**
  từ điều kiện thay vì bắt model khai lại, chỉ theo hướng an toàn — có condition unknown (khác `details`) thì
  `status=missing_facts`, `needs_clarification=true`, `missing_field` là field unknown đầu tiên, bỏ `statements`/`caveats`.
  `insufficient_context` giữ nguyên. Test `test_case_resolution.py::hide_unknown` đổi từ "báo lỗi" sang kiểm bất biến
  cũ theo cách mới (không công bố gì, hỏi đúng field); thêm test ở `test_cit_amount_fields.py`. Hồi quy **1.266 passed**.
- `CIT_TAXABLE_INCOME_LIVE_R18_DEEPSEEK`: L1 hỏi đúng `taxable_income`, L2 **75 triệu**, 0 lần sửa schema, ~35 s/lượt.

Chi phí đợt này 0,033876 USD; chi phí live của cả task ≈ **0,483 USD**.
- `CIT_FOLLOWUP_TOPIC_LIVE_R11_DEEPSEEK` (code §12, hạn 55 s; 0,013529166 USD): L1 75 triệu (26,9 s); L2 **"theo giả định …
  800 × 15% = 120 triệu"** trong 47,9 s; L3 hóa đơn đúng (15,7 s). L2 đi nhánh thử lại do **JEV** chưa xác nhận nhận định 3
  (`repair_answer`), không phải nhánh checker → truy hồi bổ sung §11 **không được kích hoạt** ở lần này; nhánh §11 mới
  được thấy chạy ở R10 (đúng logic nhưng quá hạn). Chi phí live của cả task ≈ 0,497 USD.

## 13. Đo độ trễ theo nhà cung cấp

- Phân tích `CIT_FOLLOWUP_TOPIC_LIVE_R11` L2 (47,9 s): ~5.400 token output chiếm ~40 s; rewrite 716 token trong 11,7 s
  (~61 tok/s) trong khi các bước khác ~140 tok/s; lần thử lại do JEV chiếm 15,9 s (33%); truy hồi ~4,6 s; input hầu như
  đã cache (50–83%).
- `gateway`: event `llm_usage` thêm `call_details` cho **mỗi** lần gọi HTTP: `provider` (trường `provider` của
  OpenRouter), `duration_ms`, `output_tokens`, `tokens_per_s`. Test ở `test_llm_gateway.py`. Hồi quy 1.266 passed.
- `CIT_FOLLOWUP_TOPIC_LIVE_R12_DEEPSEEK` (0,012790668 USD): 75 triệu / **120 triệu** (30,3 s, không thử lại) / hóa đơn
  (30,5 / 30,3 / 16,2 s). Cả 9 lần gọi do **DeepInfra** phục vụ, 103–141 tok/s (TB 121). Lý do: chính sách
  `quantizations=[bf16, fp16, fp8]` loại các endpoint khai `unknown` (Fireworks, Together…) nên thứ tự ghim thực tế chỉ
  còn DeepInfra. Danh sách endpoint của `deepseek-v4.1-flash` trên OpenRouter có >40 dòng, nhiều dòng fp4/mxfp4 (bị loại
  có chủ đích); API không công bố throughput.

Chi phí live của cả task ≈ 0,510 USD.

## 14. Rút gọn output của bước kiểm chứng (29/10)

Đo: `call_details` của sự kiện `llm_usage` có thêm `output_chars` (số ký tự output theo tên field, mọi độ sâu, kèm
`total`), vì excerpt 500 ký tự của trace không cho biết phần nào chiếm output. R13 cho thấy ở checker field lớn nhất là
`reason` (1.129–1.155 ký tự/lượt TNDN): mỗi verdict **đạt** vẫn viết lý do ~120 ký tự. Mô tả field "rỗng nếu đạt" có
trong schema nhưng schema gọn (`provider_compact_schema`) xóa mọi `description`, nên model không thấy.

Sửa (chung cho mọi câu hỏi, không đổi độc lập của checker):

| Thay đổi | File |
|---|---|
| `request_quote` của `request_checks` (chép nguyên văn quote của unit) bỏ khỏi wire; backend điền theo `unit_id` (`wire_omit_fields` + before-validator). Model vẫn viết thì vẫn bị so khớp | `request_coverage.py`, `gateway.response_format_for` |
| System của checker unit-support: `reason` chỉ ghi khi supported=false, đạt thì `""` | `nodes/verification.py` |
| CASE_INSTRUCTIONS: reason một câu ngắn, không chép nguồn/câu hỏi; `facts.quote` là đoạn ngắn nhất chứa dữ kiện | `case_resolution.py` |
| Log `output_chars` | `gateway._field_chars` |

Live (DeepSeek, kịch bản 3 lượt, cả hai lần đều 75 → 120 triệu → hóa đơn):

| Lần | Output checker (token) lượt 1 / 2 / 3 | `reason` checker (ký tự) | Độ trễ lượt 1 / 2 / 3 (s) | Chi phí |
|---|---|---|---|---|
| R12 (trước) | 1.266 / 1.491 / 677 | — (chưa đo) | 30,5 / 30,3 / 16,2 | — |
| R13 (bỏ request_quote, quote ngắn) | 1.104 / 1.415 / 527 | 1.129 / 1.155 / 653 | 34,9* / 26,9 / 12,1 | 0,0212 USD |
| R14 (+ reason rỗng khi đạt) | **807 / 896 / 468** | 307 / 510 / 398 | 21,3 / 31,8* / 11,4 | 0,0174 USD |

\* lượt có một lần thử lại: R13 lượt 1 do JEV nghi nhận định 2 (noul 0,14; mục chờ quyết định "chính sách khi chỉ JEV
nghi"); R14 lượt 2 do checker bác đúng một nhận định gắn sai quote (công thức trích đoạn thuế suất), bản sửa ra 120 triệu.
Output checker giảm 31–40 %, mỗi lần gọi checker nhanh hơn ~2–4 s. Độ trễ cả lượt vẫn do số lần thử lại quyết định.

Còn thấy ở R13 lượt 2: rewrite phải sửa schema một lần ("Select distinct UNIT_SOURCES IDs", +4,2 s), chưa xử lý.

Chi phí live của cả task ≈ 0,549 USD.

## 15. Quyết định theo từng phần của yêu cầu (per-part, 30/10)

Spec `docs/specs/2026-10-30-per-part-decision-design.md`, plan `docs/plans/2026-10-30-per-part-decision.md`.

**Cờ:** `TAX_QA_PER_PART_DECISION_ENABLED` (mặc định `false`) chọn prompt answer v19 / support v18. Cần bật kèm
`TAX_QA_CASE_RESOLUTION_ENABLED` và `TAX_QA_LATENCY_OPTIMIZATION_ENABLED`. Cờ tắt thì hành vi y như trước. API công khai không đổi.

**Làm gì:**
- Mỗi request unit có đúng một kết cục: trả lời được / thiếu nguồn (nêu caveat) / hỏi thêm. Dữ kiện đã biết vẫn được nêu khi một dữ kiện khác còn thiếu.
- Các lớp code bỏ nhận định/caveat dẫn câu của nhánh chưa biết, bỏ câu nêu số tiền mới khi một dữ kiện giá trị còn chưa biết, và bỏ nội dung thuộc unit thiếu nguồn.
- Checker v18 đánh dấu `depends_on_unknown` / `application_valid`; trường `application` tường minh cho việc áp quy tắc chung vào tình huống của người dùng.

**Cũng làm 30/10:** gateway không gửi `temperature` cho `openai/gpt-6-luna` và `anthropic/claude-haiku-5.5`, seed cố định 2026 cho Luna. Thử Haiku 5.5 làm checker thất bại (Anthropic: "compiled grammar is too large"), checker giữ DeepSeek v4.1 Flash.

**Trạng thái:** cờ vẫn tắt mặc định; `tests/unit` 2100 passed, ruff sạch.

**Đã đo live 30/10 (người dùng duyệt), tổng 0,111 USD:**
1. `CHECKER_PLANTED_20261030`: checker bắt 25/25. Chưa có đối chứng câu đúng hoàn toàn, nên chưa đo được tỉ lệ đánh trượt nhầm. Script đã sửa: thiếu `conversation_resolution`.
2. `PER_PART_REFUSALS13_20261030`: đạt 1/13 (trước 0/13); từ chối toàn bộ 13 → 2; 0 số sai. Lỗi dùng chung đã sửa: câu luật có sẵn "..." bị coi là trích ghép (022, 047) → `quote_in_source`, đánh số [Q#] không đổi; `tests/unit` 2096 passed. Còn lại: truy hồi (7 câu), hỏi lại thay vì nêu quy tắc chung (4), lỗi hiển thị câu hỏi lại ("xem câu trên", dòng lý do theo mẫu, caveat nêu cả phần đã trả lời).
3. Sửa nhóm 2 và 3, đo lại 8 câu (`*_g23.json`, 0,0618 USD): đạt vẫn 1/8. Hết "xem câu trên", dòng lý do theo mẫu và caveat nêu sai phần. 022 và 027 đã trả lời thay vì hỏi lại nhưng thiếu yếu tố cần phân biệt. Còn lại: nội dung/truy hồi, câu hỏi lại theo mẫu `grounded_question` (002, 048). Chi tiết ở SUMMARY §6.
**Chờ duyệt:**
3. Demo các ca happy ×3, ~0,1 USD.

Tiêu chí bật mặc định: spec §6.4.

**Tồn đọng đã biết:**
- `verify_support` với `unresolved_conditions` ở retry >= 1 biến thành câu hỏi làm rõ thuần.
- `omitted_exceptions` không được đánh số lại sau khi code cắt tỉa (có thể từ chối thừa).
- Sửa truy hồi cho 002/010/039/047 và lỗi rewrite 001/029 nằm ngoài phạm vi.
- Đã sửa trong review cuối (I1): checker support v18 vẫn nhận câu cấm viện dẫn khái niệm và dòng `statements=[]`, mâu thuẫn với hậu tố v18 chấp nhận áp dụng hợp lệ; nay dùng chung `per_part_case_instructions` với generator v19.
- Đã sửa trong review cuối (I2): lượt `answered` có `pending_field` (kèm câu hỏi tiếp) bị đóng khỏi `open_requests`, nên không hiện `waiting_for`; nay chỉ đóng khi không còn `pending_field`.
- Rủi ro trước khi bật mặc định: lớp 2 chấp nhận số tiền bằng bất kỳ con số công ty/trích dẫn nào; phải chốt trước khi cờ thành mặc định (spec §6.4).

**Case planning (spec 2026-10-30-case-planning):** cờ `TAX_QA_CASE_PLANNING_ENABLED` tắt mặc định; code xong, `tests/unit` xanh; chờ duyệt đo theo spec §6.5 (bước 1 khoảng 0,01–0,02 USD; bước 2 khoảng 0,08 USD).
