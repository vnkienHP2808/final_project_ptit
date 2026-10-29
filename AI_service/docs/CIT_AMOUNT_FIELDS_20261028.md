# Chuẩn hóa field số liệu TNDN — 28/10/2026

Backlog số 1 của [CLAUDE_HANDOFF_20261028.md](CLAUDE_HANDOFF_20261028.md). Đợt này **0 lượt gọi provider, 0 USD**; chưa chạy live.

## Lỗi gốc

Trace lượt TNDN đủ dữ kiện ([raw](verification/CIT_CALCULATION_LATENCY_ROUND1_R2_LIVE_20261028.json)) ghi điều kiện "Số thuế ... tính bằng thu nhập tính thuế nhân với thuế suất" với `field = "tax_method"` và fact "thu nhập tính thuế TNDN năm 2026 đã xác định là 500 triệu đồng". Phép tính đúng, nhưng field sai nghĩa.

Nguyên nhân: cả hai bộ từ vựng field đều **không có giá trị cho thu nhập tính thuế**.

- `SpecificMissingField` (điều kiện áp dụng, câu hỏi làm rõ) chỉ có `revenue`, `tax_method`, ...
- `FactProposal.field` (dữ kiện trong memory) có `revenue`, `cost`, `profit`, `tax_method`; thu nhập tính thuế không phải lợi nhuận kế toán.

Hệ quả khi thiếu số liệu: điều kiện unknown chỉ có thể là `tax_method`, nên backend hỏi "Anh/chị đang áp dụng phương pháp tính thuế nào?" thay vì hỏi thu nhập tính thuế. `tax_method` vẫn là field hợp lệ (hồ sơ doanh nghiệp "Phương pháp tính thuế"), không đổi tên hay bỏ.

## Thay đổi

- `domain/clarification.py`: thêm `taxable_income` vào `MissingField`/`SpecificMissingField`, câu hỏi dựng sẵn "Thu nhập tính thuế của kỳ tính thuế đang hỏi là bao nhiêu? Số này khác với doanh thu và lợi nhuận kế toán." Thêm các khối hướng dẫn có phiên bản `FIELD_GUIDE v1`:
  - `CASE_FIELD_GUIDE` (generator và checker v16/v17): nghĩa của `revenue` (ghi kỳ), `taxable_income`, `tax_method` (không dùng cho số liệu), `tax_period`; hỏi tiền thuế mà chưa có thu nhập tính thuế thì `taxable_income` unknown, không lấy doanh thu thay hay tự suy.
  - `CASE_ANSWER_STYLE` (chỉ generator): khi mức xét theo số liệu một kỳ khác (doanh thu năm trước liền kề), nêu rõ số liệu và kỳ làm căn cứ, có nguồn; mỗi công thức chỉ nêu một lần.
  - `FACT_FIELD_GUIDE` (rewrite v16–v19): nghĩa field của facts, tách mỗi fact một đại lượng một kỳ.
- `workflows/conversation_rewrite.py`: `FactProposal.field` thêm `taxable_income`.
- `workflows/nodes/{understanding,generation,verification}.py`: nối các khối trên vào prompt hệ thống. File prompt v17/v19 trên đĩa không bị sửa.

Không đổi model, ngưỡng, top-k, deadline, guard hay validator. Không hardcode số tiền/mức thuế.

## Kiểm thử (provider giả lập)

`tests/unit/test_cit_amount_fields.py`, 5 test:

1. `taxable_income` là field cụ thể, câu hỏi riêng khác câu `tax_method`.
2. Schema strict (condition, fact, wire gửi provider) chấp nhận `taxable_income`.
3. Toàn đồ thị, hai lượt, cả hai profile tối ưu bật/tắt: chỉ có doanh thu 2025 → `needs_clarification` với đúng câu thu nhập tính thuế, `pending_field=taxable_income`; bổ sung 500 triệu → `answered`, cùng tác vụ (`root_turn_ids=["u1"]`), fact doanh thu lượt 1 vẫn dùng được; khối `FIELD_GUIDE v1` có trong prompt rewrite/answer/verify.
4. Sửa thu nhập tính thuế: giá trị đã bị thay không còn trong nguồn dữ kiện.

Đối chứng: tạm bỏ `taxable_income` khỏi enum → 4/5 test hỏng; khôi phục → 5/5 đạt. Kiểm tra không đánh dấu supersede → giá trị cũ vẫn hiện (test 4 không đạt vì lý do sai).

Hồi quy theo lệnh trong bàn giao: **1.106 passed** (unit + 4 integration memory/chat/product), sau sửa thứ tự import **1.098 unit passed**; ruff các file thay đổi và `git diff --check` đạt.

## Giới hạn

Các test xác nhận hợp đồng và đường xử lý, không đo việc model thật có chọn đúng `taxable_income` hay không. BE local đang chạy code cũ cho tới khi restart. Chưa làm: sửa `is_risky` bắt "ưu đãi" trong câu phủ định (backlog 2); chưa kiểm tra ca nhiều bước, ưu đãi thật, số liệu ERP.

## Lượt live xác nhận (người dùng đồng ý) và hai lỗi mới phát hiện

Kịch bản `verification/CIT_TAXABLE_INCOME_SCENARIO_20261028.json`: lượt 1 chỉ nêu doanh thu 2025 và hỏi tiền thuế 2026; lượt 2 bổ sung thu nhập tính thuế 500 triệu. Runtime rewrite v19 / answer v17 / support v17, GPT-4.1, JEV bật. Giữ nguyên mọi artifact lỗi.

| Lần | Lượt | Kết quả | USD |
|---|---|---|---:|
| R1 | 1 | `needs_clarification`, hỏi đúng **"Thu nhập tính thuế của kỳ tính thuế đang hỏi là bao nhiêu?..."**; condition `revenue` known (quote "Tổng doanh thu năm 2025 là 2,5 tỷ đồng"), `taxable_income` unknown, `missing_facts`, không công bố mức tạm; 22,2 giây | 0,028961630 |
| R1 | 2 | Bị chặn trước workflow: "chọn đúng sản phẩm" (Banh quy bo, Sach ke toan); 0,067 giây | 0 |
| R2 | 1 | Phiên mới, lặp lại đúng như R1 lượt 1; 22,1 giây | 0,030884958 |
| R2 | 2 | Qua bước sản phẩm (`erp_product_partial_ignored`), nhưng rewrite bị schema từ chối "Selected facts must exist and must not have been superseded" hai lần → `context_resolution_unavailable`; 10,6 giây | 0,007016628 |
| **Tổng** | | | **0,067863216** |

Artifact: `verification/CIT_TAXABLE_INCOME_LIVE_20261028.json` (R1), `verification/CIT_TAXABLE_INCOME_LIVE_R2_20261028.json` (R2). **Field mới đã được model thật chọn đúng ở cả hai lần lượt 1. Lượt 2 (tính 75 triệu) chưa được xác nhận live.**

## Sửa tổng quát cho ba loại lỗi (thay bản vá hẹp ban đầu)

Bản vá đầu chỉ bỏ qua khớp sản phẩm khi đang chờ một field, và chỉ bỏ ID dữ kiện sai. Theo yêu cầu người dùng, đã thay bằng cơ chế đúng cho mọi trường hợp.

**1. Nhận diện sản phẩm theo chữ chỉ được tự quyết khi chắc chắn** (`application/service.py`, `workflows/graph.py`). Lỗi gốc: `should_search` bật cho mọi câu có chữ "thuế", tìm theo từng từ lẻ, và khi không có tên/SKU khớp đủ thì mọi khớp lẻ ("toàn bộ" → "toan", "bo"; "kế toán" → "ke toan") đều thành bảng chọn sản phẩm, chặn câu hỏi ở **bất kỳ lượt nào**. Quy tắc mới:
- khớp đúng SKU hoặc tên đầy đủ của một sản phẩm → chọn (như cũ);
- nhiều tên đầy đủ trùng nhau, hoặc người dùng đang trả lời bảng chọn → hỏi chọn (như cũ);
- **chỉ khớp lẻ → không chặn**: ứng viên đi vào workflow dưới dạng `product_candidates` (gợi ý, trace `erp_product_partial_deferred`). Chỉ khi phân tích ngữ nghĩa của workflow kết luận cần biết sản phẩm (câu hỏi lại là `product`), graph trả `product_resolution` mơ hồ kèm các ứng viên này; lượt sau dùng lại cơ chế chọn sẵn có.
- Đánh đổi: câu chỉ khớp lẻ nay đi qua workflow (có phí model) thay vì dừng ở bảng chọn miễn phí.

**2. ID dữ kiện ngắn cho model** (`domain/conversation_memory.py`, `workflows/nodes/understanding.py`). Lỗi gốc: model phải chép lại hash 20 ký tự trong `fact_ids`/`replaces_fact_ids`, chép sai hoặc tự đặt ID cho dữ kiện mới (có từ 27/10, `verification/TARGETED_FILING_REPAIR_20261027.json`). Nay prompt chỉ thấy `F1`, `F2`... theo vị trí (`prompt_memory`); `resolve_conversation` ánh xạ ngược tất định (`fact_aliases`), vẫn nhận hash cũ để tương thích dữ liệu đã lưu. Hướng dẫn nói rõ fact mới không có ID. Lớp an toàn thứ hai: ID không trỏ tới dữ kiện nào bị bỏ qua và ghi `ignored_fact_ids` vào trace; chọn lại dữ kiện **đã bị thay thế** vẫn bị từ chối.

**3. Từ vựng field có nghĩa cho mọi tên** (`domain/clarification.py`, `workflows/case_resolution.py`, `workflows/conversation_rewrite.py`). Lỗi gốc: thiếu tên cho một đại lượng thì model gắn nhầm (`taxable_income` → `tax_method`; "không phải công ty con, không có quan hệ liên kết" → `business_type`). Sửa:
- thêm `related_party` (điều kiện, câu hỏi dựng sẵn, fact);
- `FIELD_MEANINGS`/`FACT_MEANINGS`: một dòng nghĩa cho **mọi** giá trị enum, sinh khối `FIELD_GUIDE v1`; test bắt buộc bảng nghĩa và câu hỏi dựng sẵn đủ cho mọi field, để field thêm sau không thiếu nghĩa;
- condition **đã biết** không có field đúng nghĩa dùng `details` thay vì gắn nhầm; condition **chưa biết** bắt buộc field cụ thể (backend từ chối `details`) để câu hỏi lại luôn đúng dữ kiện.

**Kiểm thử:** `tests/unit/test_cit_amount_fields.py` 20 test, gồm: khớp lẻ ở lượt đầu và lượt bổ sung với 3 câu (có "toàn bộ", "kế toán") không chặn; nhiều tên đầy đủ vẫn hỏi chọn; phân tích cần sản phẩm thì bảng chọn kèm ứng viên và lưu vào trạng thái; tên đầy đủ vẫn chọn; model thấy F#, ánh xạ ngược đúng, sửa dữ kiện bằng alias làm giá trị cũ hết hiệu lực; mọi field có nghĩa và câu hỏi; `details` chỉ hợp lệ khi known. Đối chứng: tắt từng cơ chế (hoãn khớp lẻ / bảng chọn từ gợi ý / ánh xạ F#) thì test tương ứng hỏng (6, 1, 1), khôi phục 20/20. Hồi quy **1.121 passed**, ruff và `git diff --check` đạt. 0 USD.

**Lượt live R3 sau ba sửa (người dùng cho phép), lỗi do bản sửa của tác giả:** phiên mới, lượt 1 trả `answer_contract_invalid` ("Unknown decisive facts must ask one of those exact missing fields"), 20,7 giây, **0,045211050 USD** (`verification/CIT_TAXABLE_INCOME_LIVE_R3_20261028.json`). Model viết statement "thuế suất 15% cho năm 2026" trong khi đánh dấu `taxable_income` unknown. Nguyên nhân: `CASE_ANSWER_STYLE` yêu cầu "một statement nêu rõ số liệu và kỳ là căn cứ chọn mức" mà không giới hạn cho câu trả lời đã đủ dữ kiện, mâu thuẫn với hợp đồng "còn dữ kiện quyết định chưa biết thì hỏi lại, statements=[]". Đã sửa: quy tắc hỏi lại đặt trước và áp dụng cho mọi trường hợp còn condition unknown; quy tắc nêu căn cứ chọn mức chỉ áp dụng khi mọi condition đã known. Thêm 1 test; hồi quy **1.122 passed**. Chưa chạy lượt 2 của R3; chưa chạy lại.

**Lượt live R4 (người dùng cho chạy lại sau sửa R3):** BE restart với bản sửa phạm vi văn phong; lượt 1 phiên mới trả `jev_unavailable` sau 1,6 giây, 0 USD: JEV `TypeSafePermissionDeniedError`, HTTP 403. Kiểm tra số dư OpenRouter: nạp 5 USD, đã dùng 5,003 USD, **còn −0,003 USD** — hết credit, không phải lỗi code. Dừng, không thử lại (`verification/CIT_TAXABLE_INCOME_LIVE_R4_20261028.json`). Bản sửa R3 **chưa được xác nhận live**.

Tổng chi phí live của task này đến hiện tại: **0,113074266 USD** (R1 0,028961630; R2 0,037901586; R3 0,045211050).

**Giới hạn:** mới kiểm chứng bằng provider giả lập; model thật chưa chạy lại sau ba sửa này. BE local cần restart để nạp code.

Đề xuất xác nhận live tiếp (cần người dùng đồng ý thêm, có phí; vượt mức đã duyệt): một hội thoại hai lượt — chỉ nêu doanh thu 2025 và hỏi tiền thuế 2026; sau đó bổ sung thu nhập tính thuế. Kỳ vọng lượt 1 hỏi đúng thu nhập tính thuế, lượt 2 trả 15% × 500 triệu = 75 triệu, nêu rõ doanh thu 2025 là căn cứ chọn mức, không lặp công thức.

**Lượt live R5 (sau khi người dùng nạp thêm credit):** số dư tài khoản lên 10 USD, BE vẫn chạy bản sửa R3. Lượt 1 phiên mới vẫn `jev_unavailable` sau 1,2 giây, 0 USD. Gọi thử JEV một lệnh tối thiểu đọc được thông báo 403: "Key limit exceeded (total limit) — $5.00 of $5.00 used; does not reset". Nguyên nhân là **giới hạn chi tiêu riêng của API key** (5 USD, không tự reset), không phải số dư tài khoản; cần nâng giới hạn của key trên trang quản lý key OpenRouter. Dừng, không thử lại (`verification/CIT_TAXABLE_INCOME_LIVE_R5_20261028.json`). Bản sửa R3 vẫn **chưa được xác nhận live**.

**Lượt live R6 (sau khi người dùng nâng giới hạn key):** hai lượt, phiên mới, 0,100117832 USD (`verification/CIT_TAXABLE_INCOME_LIVE_R6_20261028.json`).
- Lượt 1 (0,037819568 USD, 23,4 s): `needs_clarification`, hỏi đúng câu `taxable_income`; revenue known, **related_party known** (trước đây bị gán vào business_type), taxable_income unknown. Bản sửa phạm vi văn phong (R3) đã đúng: không còn nêu mức thuế kèm câu hỏi.
- Lượt 2 (0,062298264 USD, 40,3 s): qua được phần nhớ ngữ cảnh (`ignored_fact_ids=[]`, không còn `context_resolution_unavailable`); facts được tách đúng (`taxable_income` kỳ 2026, `related_party`). Generator giải case `resolved` và viết đúng: 15% do doanh thu 2025 (năm trước liền kề) không quá 3 tỷ; công thức; 500 triệu × 15% = 75 triệu; bộ kiểm chứng đánh dấu nhận định supported. Nhưng `CaseCheckedSupport` của checker (Gemini) lỗi "Known conditions require attributed fact evidence" ở cả 4 output (2 lượt × sửa schema), nên kết quả là `insufficient_evidence` + chuyển chuyên gia. Trace chỉ giữ 500 ký tự output nên không xác định được condition nào.
- Sửa chung (offline): mọi lỗi condition trong `validate_assessments` nay ghi `unit_id/field/state` (và `source_id` khi sai nguồn) và nói rõ condition không có fact thì là unknown. Thông điệp này đi vào trace `structured_output_repair` và vào prompt sửa schema, nên model sửa được đúng condition. Hồi quy 1.122 passed, ruff sạch. Chưa xác nhận live.

Chi phí live của task đến R6: 0,213192098 USD.

**Lượt live R7 (cách 2: gửi lại câu lượt 2 vào đúng phiên R6, BE đã restart với thông điệp lỗi mới):** 0,007255388 USD, 10,7 s, `error` "chưa thể xác định đầy đủ ngữ cảnh" (`verification/CIT_TAXABLE_INCOME_LIVE_R7_20261028.json`; lượt 1 chép từ R6). Hỏng ở rewrite, chưa tới checker: `BoundUnitRewrite` "New/follow-up work must select current user clauses". Nguyên nhân: câu trả lời gần nhất của trợ lý là `insufficient_evidence`, không phải câu hỏi làm rõ, nên `is_clarification_reply` sai; câu hiện tại chỉ bổ sung dữ kiện, không có mệnh đề yêu cầu, còn model chọn mệnh đề yêu cầu của lượt 1 → bị chặn. Giả định "lịch sử thêm câu trả lời lỗi gần như không ảnh hưởng" là **sai**: nó đổi nhánh ràng buộc request unit. Đây là một lỗ hổng thật (người dùng bổ sung/gửi lại dữ kiện sau một câu trả lời thất bại), ghi vào backlog; không sửa trong lượt này. Bản sửa chẩn đoán checker vẫn chưa được kiểm live.

Chi phí live của task đến R7: 0,220447486 USD.

**Sửa chung sau R7: yêu cầu còn nợ câu trả lời cho tới khi được trả lời.** Trước đây một yêu cầu cũ chỉ được nối tiếp khi câu trợ lý gần nhất là câu hỏi làm rõ (`pending_field`); lượt kết thúc `insufficient_evidence`/`error`/quá hạn làm yêu cầu gốc "biến mất", nên người dùng gửi lại hoặc bổ sung dữ kiện bị báo lỗi ngữ cảnh.
- `domain/task_context.py`: `CLOSING_STATUSES = {answered, out_of_scope}`; `owed_request_turn_ids(requests, related)` duyệt theo thứ tự thời gian: lượt chưa trả lời giữ `pending_request_turn_ids` (lượt lỗi chưa kịp lưu memory thì giữ chính nó), lượt trả lời được thì đóng các yêu cầu nó phục vụ (chính nó, pending, root). Chỉ trả yêu cầu mà lượt hiện tại liên quan (trực tiếp hoặc qua pending của lượt liên quan).
- `task_for_turn`: lượt chưa trả lời lưu `pending_request_turn_ids` cả khi không có câu hỏi làm rõ (`pending_field` vẫn None, nên không có câu hỏi giả). `resolve_task`: pending của clarification gồm thêm các yêu cầu còn nợ.
- `workflows/request_units.py`: với mode clarification/follow_up/correction, unit được chọn mệnh đề của yêu cầu cũ **chỉ khi yêu cầu đó còn nợ**; yêu cầu đã trả lời vẫn bị chặn như cũ (follow-up tự nêu việc mới), new_topic không bao giờ kế thừa.
- Không đổi prompt (ở R7 model đã chọn đúng mệnh đề lượt 1; chính validator chặn).
- `tests/unit/test_owed_requests.py` (18 test): gửi lại sau insufficient/error × clarification/follow_up × có/không lưu memory; dạng dữ liệu cũ của R7; thử lại một yêu cầu mới bị lỗi; yêu cầu đã trả lời bị đóng; new_topic/lượt không liên quan bị chặn; lượt trả lời sau đóng yêu cầu; khung task theo từng status. Kiểm ngược: tắt nhánh mới → 10/18 đỏ. Hồi quy 1.140 passed, ruff sạch. Chưa xác nhận live.

**Tiếp theo:** xem `OPEN_REQUESTS_20261028.md` (yêu cầu còn mở, gửi lại sau lỗi, thử bằng DeepSeek; lượt 2 kịch bản này đã trả lời đúng 75 triệu trên DeepSeek).
