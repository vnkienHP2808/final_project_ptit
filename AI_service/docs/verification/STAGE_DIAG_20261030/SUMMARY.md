# Chẩn đoán theo từng bước cho 7 câu còn sai (30/10/2026)

Cách làm: xác định đoạn luật chuẩn cho từng yếu tố mà `check` yêu cầu (`gold.json`, dữ liệu chấm điểm, không đưa vào prompt). Sau đó đo riêng bước truy hồi, rồi đo riêng bước model với output đầy đủ của mọi lần gọi, kể cả các lần sửa schema.

## Bước 2: chỉ truy hồi
- Lệnh: `scripts/diagnose_stage_retrieval.py`, giữ nguyên các phần câu hỏi của lượt g23.
- Kết quả: `retrieval_top5.json`. Chi phí 0,0070 USD (chỉ JEV).

| Câu | Ngữ cảnh g23 (2 đoạn/phần) | Sau sửa (tới 5 đoạn/phần) | Còn thiếu vì |
|---|---|---|---|
| 002 | 1/2 | 1/2 | đoạn xử lý hóa đơn sai thuế suất đứng hạng 29/30; phần câu hỏi không nêu ý "hóa đơn sai" |
| 008 | 1/2 | 1/2 | phần TNDN bị bộ lọc sắc thuế chặn (phần câu hỏi gắn VAT) |
| 022 | 2/2 | 2/2 | – |
| 027 | 1/2 | 1/2 | phần VAT khuyến mại/biếu tặng bị bộ lọc sắc thuế chặn (phần câu hỏi gắn CIT) |
| 039 | 0/1 ở lượt đầu | 1/1 | – |
| 048 | 1/2 | 2/2 | – (108/2025/QH15 Điều 10 K2) |

## Bước 3: cả chuỗi, lưu output đầy đủ
- Lệnh: `scripts/diagnose_stage_answer.py`. Kết quả ở `answer/`. Chi phí 0,0389 USD.
- **022:** cả ba lần gọi model đều gộp "sai mã số thuế" và "sai tên hàng" vào cùng thủ tục điều chỉnh/thay thế, dù điểm a có trong ngữ cảnh. Checker vẫn chấm supported. Lỗi lập luận của model trả lời và checker.
- **039:** đủ nguồn, nhưng model hỏi "dùng ở Việt Nam hay ở nước ngoài", một dữ kiện hiển nhiên với siêu thị, và không viết nhận định nào. Lỗi của model.
- **008:** model viết đúng "Nếu … thì được khấu trừ toàn bộ; phải có hồ sơ chứng minh tổn thất". Code tách nhận định tại ";" nên ý sau mất chữ "Nếu" và bị lớp chặn nhánh loại. **Đã sửa:** điều kiện được đọc theo cả nhận định (`claim_items`); test mới; `tests/unit` 2102 passed. Phần TNDN vẫn thiếu (bước 2).
- **048:** lần này phần câu hỏi do rewrite tạo ra khác lượt g23, nên đoạn đăng ký thuế không vào ngữ cảnh. Kết quả của cùng một câu dao động theo bước rewrite.
- **047:** thiếu phần phân biệt doanh thu với dòng tiền; checker cũng gặp lỗi schema (`rule_evidence` 10 > 4).

## Phân loại
- Lỗi code, đã sửa: 008 (ý sau dấu ";"); giới hạn 2 đoạn/phần (039, 048 ở bước 2).
- Lỗi lập luận của model: 022, 039, một phần 047.
- `check` đòi hệ quả ở sắc thuế khác với sắc thuế được hỏi: 008 (TNDN), 027 (VAT).
- Rewrite dao động làm đổi kết quả truy hồi: 048, 002.
- Tổng chi phí đợt chẩn đoán: 0,0459 USD.

## Thử model trả lời mạnh hơn trên 022 và 039 (người dùng duyệt)
- `google/gemini-2.5-pro`: Google từ chối schema v19 ("too many states for serving"); không có câu trả lời nào. Tốn 0,0061 USD cho rewrite.
- `openai/gpt-6.1-terra` (khoảng 10 lần giá Luna; kết quả ở `answer_terra/`): 022 và 039 đều ra `insufficient_evidence`. Chi phí 0,0613 USD, vượt trần 0,054 vì trần chỉ được kiểm sau mỗi câu.
  - 022: Terra cũng gộp "sai mã số thuế" và "sai tên hàng" vào thủ tục điều chỉnh/thay thế, giống Luna. Lỗi này không chỉ do model rẻ.
  - Cả hai câu: Terra viết các nhận định có nguồn khá tốt, nhưng đánh dấu cả phần là `source_missing`, vì nguồn không nói một ý phụ như "phải xử lý trước khi kê khai". Validator v19 ép `source_missing` thành `insufficient_context`, nên mọi nhận định bị bỏ. Sau đó retry ra đúng kết quả cũ.
- **Mẫu lỗi chung:** "phần đủ nguồn một phần, bị ép từ chối toàn bộ" (`source_missing must use insufficient_context`) xuất hiện ở 6 file: 008_g23, 022, 025 (2 lần), stage 022 với Luna, Terra 022 và Terra 039. Mẫu này có ở cả hai model, nên là lỗi hợp đồng, không phải lỗi model.
- Tổng chi phí đợt chẩn đoán 30/10: 0,1133 USD.

## Luật "partial" cho source_missing, đo lại 022, 039, 025, 008 với Luna (người dùng duyệt)
- **Sửa:**
  - `per_part.unit_outcomes(checks, claim_units)`: unit `source_missing` mà vẫn có nhận định là `partial`. Nhận định được giữ và checker kiểm từng câu; code thêm caveat "Nguồn trong kho chưa đủ để trả lời đầy đủ phần «…»". Caveat của unit không có nhận định nào vẫn bị loại.
  - Validator v19 chỉ ép từ chối khi mọi unit đều thiếu nguồn và không có nhận định nào.
  - Đã cập nhật prompt v19 và spec §3. `tests/unit` 2103 passed.
- **Đo** (`answer_partial/`, 0,0256 USD):

| Câu | Trạng thái | Chấm | Ghi chú |
|---|---|---|---|
| 022 | answered | Sai | Không còn vòng sửa schema rồi từ chối (rẻ hơn 25%), nhưng vẫn gộp "sai mã số thuế" và "sai tên hàng" vào cùng thủ tục. |
| 039 | answered + hỏi | Sai | Hai nhận định dạng "Trường hợp…" diễn đạt vụng; vẫn hỏi nơi tiêu dùng, chưa kết luận về thuế nhà thầu. |
| 025 | answered + hỏi | Sai (gần đạt) | Trước đây luôn từ chối. Giờ nêu điều kiện chung của chi phí được trừ và hỏi đúng dữ kiện quyết định (nguyên nhân thiếu hụt); còn thiếu phần bồi thường và hồ sơ chứng minh. |
| 008 | hỏi | Sai | Hỏi mục đích sử dụng; hai nhận định bị chặn nhánh; thiếu phần TNDN. |

- **Kết luận:**
  - Luật partial hoạt động: ở 022 và 025, phía sinh câu trả lời đã đánh `source_missing` kèm nhận định, và lượt chạy không còn bị ép thành từ chối.
  - Tỉ lệ đạt trên tập lỗi vẫn chưa tăng.
  - Lỗi còn lại là câu trả lời không tách các trường hợp mà luật tách (022, 039) và phạm vi khác sắc thuế (008).
- Tổng chi phí 30/10 cho đợt chẩn đoán: 0,1389 USD.

## Case planning, bước 1 (chỉ truy hồi và lập kế hoạch), 30/10 (người dùng duyệt)
- Lệnh: `scripts/diagnose_stage_retrieval.py` với đủ cờ (case planning, per-part, latency, case-resolution) và model như các đợt trước. Kết quả: `retrieval_caseplan.json`. Chi phí 0,0242 USD.
- Gemini Flash nhận schema kế hoạch (không lỗi 400 do `pattern`).
- **Có kế hoạch: 3/6** (008, 039, 048).
  - 022 và 027: model đặt tên trường hợp dài hơn 80 ký tự, kể cả sau lượt sửa schema, nên kế hoạch bị bỏ. Đây đúng là hai câu cần kế hoạch nhất.
  - 002: không có lỗi in ra; nhiều khả năng model trả kế hoạch rỗng. Script chưa lưu trace nên chưa xác minh được.
- **Không câu nào có nhánh `related` hay nhánh `search`.** Ở 008, kế hoạch chỉ chia các nhánh VAT (tổn thất, hao hụt trong/ngoài định mức), không đề xuất hệ quả TNDN. 027 không có kế hoạch. Vì vậy truy hồi theo nhánh chưa chạy lần nào, và đoạn chuẩn TNDN (008), VAT khuyến mại (027) vẫn chưa vào ngữ cảnh.
- 048: kế hoạch tách đúng hai nhánh đăng ký thuế (một cửa liên thông / trực tiếp) và hai nhánh đăng ký kinh doanh (địa điểm / chi nhánh).

## Bước 1 lần 2: sau khi nới tên trường hợp và sửa prompt nhánh liên quan (30/10)

- **Thay đổi.** `case` nhận tối đa 300 ký tự, code cắt còn 120 khi lưu. Prompt `case_plan.v1` yêu cầu xét hệ quả của cùng giao dịch ở thuế GTGT, thuế TNDN và hóa đơn, và thêm nhánh `related` kèm `search` khi nguồn chưa có. Script lưu `plan_trace`.
- **Kết quả** (`retrieval_caseplan2.json`, 0,0271 USD): 6/6 câu có kế hoạch, trước đó 3/6. Ở 002, 008 và 039, lượt đầu đề xuất 5 nhánh cho một unit, vượt mức 4, và chỉ qua được nhờ lượt sửa schema. Việc này tốn thêm tiền và thời gian.
- **Mục tiêu chính vẫn chưa đạt.** Không câu nào có nhánh `related` hay `search`, nên truy hồi theo nhánh không chạy. Đoạn gold TNDN của 008 và đoạn gold VAT của 027 vẫn thiếu. Ở 008, model dùng hết 4 chỗ cho các nhánh VAT. Ở 027, ba unit đều là TNDN và không có nhánh VAT.
- **Nguyên nhân.** Lời dặn trong prompt không đủ, vì nhánh `related` phải tranh chỗ với nhánh `asked` trong cùng mức tối đa 4. Model có xu hướng liệt kê kỹ điều được hỏi và bỏ hệ quả ở sắc thuế khác.

## Bước 1 lần 3: danh sách `related` bắt buộc, giới hạn do code áp (30/10)

- **Thay đổi.** Mỗi unit phải điền `related`: với từng sắc thuế khác, ghi `applies` và nguồn hoặc truy vấn. Tối đa 2 hệ quả `related` cho cả kế hoạch, tách khỏi 4 nhánh được hỏi. Vượt giới hạn thì code cắt bớt, không bỏ kế hoạch.
- **Kết quả** (`retrieval_caseplan3.json`, 0,0229 USD): 6/6 câu có kế hoạch, không câu nào cần lượt sửa schema. 5/6 câu có nhánh `related`, trước đó 0/6.
- **027 đạt ở bước truy hồi.** Hai nhánh `related` (VAT hàng khuyến mại, hóa đơn hàng khuyến mại) và một nhánh cần tìm thêm (chi phí hàng tặng) chạy truy hồi theo nhánh, thêm được 3 đoạn. Đoạn gold VAT «phân biệt khuyến mại» vào ngữ cảnh, nên 027 đủ 2/2 gold.
- **008 chưa đạt.** Nhánh TNDN có đề xuất, nhưng model chỉ ra một câu có sẵn trong ngữ cảnh, câu «thuế GTGT đầu vào không được khấu trừ được tính vào chi phí». Vì có nguồn sẵn, nhánh này không tìm thêm. Điều khoản chính về TNDN (hồ sơ tổn thất được trừ, 20/2026/TT-BTC Điều 3) vẫn thiếu. Nguyên nhân: ngữ cảnh ban đầu chỉ được truy hồi theo phần được hỏi, nên một câu sắc thuế khác tình cờ có mặt không cho biết điều khoản chính của sắc thuế đó đã có.
- **002: truy hồi gốc thay đổi giữa các lần chạy.** Cùng các unit đã cố định, đoạn 91/2026/TT-BTC Điều 10 chỉ có ở lần 2. Lần 1, lần 3 và `retrieval_top5.json` không có, và kế hoạch không gây ra việc này. Cần tìm nguồn của sự dao động này riêng.

## Bước 1 lần 4: hệ quả `related` luôn tìm thêm (`probe`) (30/10)

- **Thay đổi.** Mục `related` có `applies=true` bắt buộc kèm `search`. Nếu model chỉ ra câu nguồn sẵn có, câu đó vẫn là nguồn và truy vấn được lưu thành `probe`.
- **Kết quả** (`retrieval_caseplan4.json`, 0,0292 USD): ở cả ba câu có lượt tìm thêm (002, 008, 027), lượt tìm bị bỏ với lý do `context_budget`. 027 lại thiếu đoạn gold VAT, trong khi lần 3 đã có. 002 đủ gold vì lần này truy hồi gốc có 91/2026 Điều 10, không nhờ kế hoạch.
- **Chạy lại riêng 008 với kế hoạch đã lưu** (`scratchpad/budget_probe.py`, 0,0026 USD): ghép đoạn cũ và đoạn mới rồi mở rộng cùng lúc thì phần ngân sách giữ cho đoạn mới làm Điều 23 (4.326 token, đoạn cũ) thu về Khoản 1. Chốt chặn "không đẩy đoạn cũ ra" vì thế bỏ cả lượt tìm.
- **Sửa** (đã có test): ngữ cảnh cũ giữ nguyên, từng đoạn mới được mở rộng riêng trong phần ngân sách còn dư rồi nối vào sau.
- **Chạy lại 008 sau khi sửa** (0,0026 USD): vẫn không thêm được đoạn nào, vì ngữ cảnh cũ đã dùng 5.686/6.000 token và chỉ còn 314 token. Ngoài ra, hai đoạn mà lượt tìm TNDN trả về là 20/2026/TT-BTC Điều 3 Khoản 9 Điểm e, g (796 token) và 19/VBHN-BTC Điều 9 Khoản 2 Điểm i (934 token). Đoạn gold Điều 3 Khoản 6–8 (938 token) không có trong hai đoạn này.
- **Còn hai vấn đề:** (1) không còn ngân sách token cho đoạn của nhánh; (2) truy vấn TNDN chưa đưa được đoạn gold lên đầu kết quả.

## Sửa gold của 008 (30/10)

- Gold cũ của phần TNDN ở 008 là 20/2026/TT-BTC Điều 3 Khoản 6–8, nhưng gold này **sai**. Khoản 7 nói về hồ sơ tổn thất do thiên tai, dịch bệnh, bất khả kháng. Điều khoản đúng cho hàng hết hạn hoặc hư hỏng phải hủy là Khoản 9 Điểm g: "chi phí hủy hàng tồn kho hư hỏng…, hàng hết hạn sử dụng…, hồ sơ gồm: quyết định hủy, biên bản kiểm kê…, quyết định thành lập Hội đồng…".
- `gold.json` đã đổi ref thành `20/2026/TT-BTC | Điều 3 > Khoản 9 > Điểm e, g`. Không lần đo nào trước đây có đoạn này trong ngữ cảnh, nên các kết quả cũ của 008 không đổi.
- Hệ quả: ở bước 1 lần 4, lượt tìm TNDN của 008 đã lấy **đúng** điều khoản. Lượt tìm bị bỏ chỉ vì hết ngân sách token. Ngân sách riêng 2.000 token cho đoạn của nhánh (`tax_qa_case_planning_extra_context_tokens`, người dùng duyệt 30/10) đã thêm để sửa việc này.

## Bước 1 lần 5: ngữ cảnh cũ giữ nguyên, dự trữ 2.000 token cho đoạn của nhánh (30/10)

- **Kết quả** (`retrieval_caseplan5.json`, 0,0284 USD): truy hồi theo nhánh chạy thật ở cả 5 câu có nhánh `related` (002, 008, 022, 027, 039). Không câu nào bị bỏ vì `context_budget`.
- **Gold theo câu:** 002 2/2, 022 2/2, **027 2/2**, 039 1/1, 048 2/2, **008 1/2**.
- **008.** Lượt tìm TNDN thêm 19/VBHN-BTC Điều 9 Khoản 2 Điểm i. Điểm i7 ở đó quy định chi phí hủy hàng hết hạn, hư hỏng được tính vào chi phí được trừ theo giá vốn và doanh nghiệp phải lưu đủ hồ sơ. Danh mục hồ sơ chi tiết (20/2026/TT-BTC Điều 3 Khoản 9 Điểm g) chưa vào ngữ cảnh. Ở lần chạy lại riêng trước đó thì có, vì kết quả tìm kiếm dao động. Theo gold chặt, phần này vẫn tính là thiếu.
- **002.** Lần này truy hồi gốc có 91/2026 Điều 10. Đây vẫn là dao động của truy hồi gốc, không nhờ kế hoạch.

## Bước 2: cả chuỗi với lập kế hoạch (31/10)

- **Lần chạy hỏng** (`answer_caseplan/`, 0,0177 USD). Docker Desktop tắt nên Postgres AI (5433) và Redis (6380) không chạy: cả 8 câu báo `retrieval_unavailable` hoặc `deadline_exceeded`. Câu đầu còn mất 37 giây để nạp model embedding. Đã bật lại container, và script giờ nạp sẵn model như lifespan của API.
- **Lần chạy chính** (`answer_caseplan2/`, 0,0884 USD, chạm giới hạn 0,08 nên 048 chưa chạy).

| Câu | Kết quả | Nguyên nhân chính |
|---|---|---|
| 002 | Sai | Truy hồi gốc dao động: lần này không có 91/2026 Điều 10, nên câu trả lời không nói cách xử lý hóa đơn sai thuế suất. Hỏi lại một dữ kiện người dùng đã nêu. |
| 008 | Sai (từ chối) | Truy hồi gốc chỉ có Điều 27 (hàng xuất khẩu). Điều 23 (khấu trừ cả thuế đầu vào của hàng tổn thất không được bồi thường, kèm hồ sơ) vào ngữ cảnh qua nhánh hóa đơn B3. Model trả lời vẫn ghi `source_missing` ở cả hai lần gọi. |
| 022 | Sai | Câu chính "sai mã số thuế → lập hóa đơn điều chỉnh/thay thế" có trong bản trả lời và checker chấm supported. Nhưng checker tự đặt điều kiện unknown "hóa đơn điện tử hay giấy" (C1 Q3, câu nguồn không phân biệt điều này), nên lớp code bỏ câu đó và hỏi lại một câu không cần. |
| 027 | Có thể đạt (chờ người dùng chấm) | Nêu điều kiện chi phí được trừ cho cả ba khoản, VAT khuyến mại giá tính thuế bằng 0, hàng tặng chỉ bằng 0 khi là khuyến mại theo luật thương mại. |
| 039 | Sai | Lần gọi lại viết đúng các nhánh "Nếu…" theo kế hoạch, application=null. Checker vẫn chấm supported=false, depends_on_unknown=true, reason rỗng, trái hướng dẫn trong prompt checker. Code bỏ cả ba nhánh. |
| 043 | Sai | Truy hồi gốc chỉ có 1 đoạn (92/2015 Điều 7). Nhánh VAT/TNDN thêm 8 đoạn, nhưng câu trả lời chỉ có một ý về bảng kê và không phân biệt người sản xuất trực tiếp với người mua bán lại. |
| 047 | Chưa đạt theo chấm chặt (chờ người dùng xem) | Có đối chiếu POS, hóa đơn, sao kê ngân hàng và chiết khấu. Thiếu trạng thái giao dịch, đổi trả, hủy. |

- **Ba nhóm lỗi còn lại:** (1) checker đánh trượt sai: đặt điều kiện yếu (022), trượt nhánh "Nếu…" (039); (2) model trả lời không dùng nguồn đã có (008, 043); (3) truy hồi gốc dao động (002, 008). Bước lập kế hoạch đã đưa đúng nguồn vào ngữ cảnh ở 008, 027 và 043, nhưng lỗi (1) và (2) làm mất phần đó ở bước sau.
