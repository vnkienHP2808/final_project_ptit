# Kết quả phân loại trên 23 câu khác — 26/10/2026

**Chưa đạt: 12/23 câu khớp nhãn kỳ vọng (52,17%); 11 câu không khớp.**

Chỉ chạy rewrite v10 bằng GPT-5 nano qua gateway thật. Không gọi RAG, DB, embedding, JEV hoặc generator. Loại câu 2,5 tỷ đã đo trước khỏi batch; không sửa prompt/code hoặc chạy lại câu thất bại trong batch. Gateway vẫn dùng cơ chế sửa schema hiện có.

[Artifact gốc](verification/REQUEST_ROUTING_V10_LIVE_OTHER_20261026_224050.json) · [Bảng kiểm tra JSON](verification/REQUEST_ROUTING_V10_OTHER_AUDIT_20261026.json)

## Chi phí và thời gian

- Tổng chi phí ghi nhận: **0.00234656 USD**; trace không báo billing unknown.
- Thời gian rewrite theo trace: trung bình **24.838 giây/câu**, trung vị **22.706 giây**, chậm nhất **66.951 giây**.
- Mỗi ca có thể gồm lượt sửa schema của gateway; excerpt chỉ giữ kết quả cuối, không đủ để đếm chính xác toàn bộ lần phải sửa. Các thời gian trên gồm phần gateway ghi nhận, không phải latency chat đầy đủ.

## Phân tích 11 ca không khớp

- **5 ca mất đầu ra phân loại:** model viết sai tên field (như `RequestedOutputs`, `RequestedOutput`) hoặc bỏ field. Schema mặc định bỏ qua field lạ và dùng `requested_outputs=[]`, nên không báo lỗi và chuyển thành `general`.
- **5 ca lỗi schema sau lượt sửa:** thiếu `query`, sai `kind` hoặc sai cấu trúc; node dùng fallback `general`.
- **1 ca có kind thuế suất đúng nhưng bằng chứng không nguyên văn:** model đổi “thuế suất GTGT mấy phần trăm” thành “thuế suất bao nhiêu phần trăm”, bị kiểm tra provenance loại.

Lỗi không chỉ là nhầm thuế suất với số tiền: hợp đồng JSON hiện quá dễ chấp nhận đầu ra thiếu field, còn model không tuân thủ tên field và yêu cầu nguyên văn ổn định. Không nên đổi nhãn kết quả hoặc bỏ kiểm tra provenance để làm đẹp điểm.

## Bảng đối chiếu

| ID | Câu hỏi | Kỳ vọng | Thực tế | Kết quả |
| --- | --- | --- | --- | --- |
| rr_amount_same_revenue | Doanh nghiệp có tổng doanh thu năm trước là 2,5 tỷ đồng thì ước tính phải nộp bao nhiêu tiền thuế TNDN? | calculation | calculation | Khớp |
| rr_rate_4b | Doanh thu năm trước 4 tỷ thì công ty áp dụng mức thuế suất nào? | rate | rate | Khớp |
| rr_amount_4b | Doanh thu năm trước 4 tỷ thì công ty phải nộp bao nhiêu tiền thuế? | calculation | calculation | Khớp |
| rr_threshold_money | Ngưỡng doanh thu để chọn mức thuế thấp hơn là bao nhiêu tỷ đồng? | rate | rate | Khớp |
| rr_formula_no_numbers | Công thức tính số thuế thu nhập doanh nghiệp phải nộp là gì? | calculation | calculation | Khớp |
| rr_rate_explain | Doanh thu năm trước 2,5 tỷ áp dụng thuế suất nào, vì sao? | rate | general | missing_or_ignored_requested_outputs |
| rr_rate_calc_two_goals | Doanh thu năm trước 2,5 tỷ áp dụng mức thuế suất nào và công thức tính tiền thuế ra sao? | rate, calculation | general | missing_or_ignored_requested_outputs |
| rr_percentage_calculation | Năm ngoái nộp 100 triệu, năm nay nộp 120 triệu; tính tỷ lệ phần trăm tăng tiền thuế thế nào? | calculation | calculation | Khớp |
| rr_rate_vat | Siêu thị bán nhóm hàng này thì áp dụng thuế suất GTGT mấy phần trăm? | rate | general | evidence_not_in_user_question |
| rr_amount_vat | Giá chưa thuế 10 triệu và thuế suất đã xác định 10%, tính giúp số tiền thuế GTGT trên hóa đơn? | calculation | general | missing_or_ignored_requested_outputs |
| rr_rate_product | Các loại bánh kẹo siêu thị đang bán áp dụng mức phần trăm thuế GTGT nào? | rate | general | missing_or_ignored_requested_outputs |
| rr_eligibility_car | Công ty mua xe 7 chỗ giá 2 tỷ có được khấu trừ hết thuế GTGT không? | eligibility | eligibility | Khớp |
| rr_amount_car | Công ty mua xe 7 chỗ giá 2 tỷ, tính số tiền thuế GTGT được khấu trừ thế nào? | calculation | general | rewrite_schema_failure_after_repair |
| rr_docs_calc_context | Siêu thị tính giá vốn bình quân thì hồ sơ nào cần lưu? | procedure | general | rewrite_schema_failure_after_repair |
| rr_calc_inventory | Siêu thị tính giá vốn bình quân theo công thức nào? | calculation | calculation | Khớp |
| rr_docs_and_calc | Siêu thị cần lưu hồ sơ gì và tính giá vốn bình quân theo công thức nào? | procedure, calculation | procedure, calculation | Khớp |
| rr_steps_deadline | Quyết toán thuế TNDN nộp ở đâu và hạn cuối khi nào? | procedure | procedure | Khớp |
| rr_eligibility_docs | Hàng siêu thị hết hạn có được đưa vào chi phí được trừ không và cần hồ sơ gì? | eligibility, procedure | general | rewrite_schema_failure_after_repair |
| rr_general_definition | Doanh thu và thu nhập tính thuế khác nhau thế nào? | general | general | Khớp |
| rr_followup_rate | Cho doanh nghiệp | rate | general | rewrite_schema_failure_after_repair |
| rr_followup_amount | Cho doanh nghiệp | calculation | general | missing_or_ignored_requested_outputs |
| rr_new_topic | Chuyển sang thủ tục nhé, cần nộp những hồ sơ gì? | procedure | general | rewrite_schema_failure_after_repair |
| rr_unclear | Anh đang cần hiểu rõ hơn phần này. | general | general | Khớp |

## Giới hạn và việc cần làm

Đây là tập dev đối chứng, có ví dụ gần prompt; 52,17% là tỷ lệ khớp nhãn trên lần chạy này, không phải độ chính xác chatbot hoặc kết quả holdout. Khớp nhóm `procedure` chưa chứng minh model đã tách đủ hồ sơ/nơi nộp/thời hạn. Không gộp lượt đơn cũ vào 23 câu để gọi là cùng batch.

Ưu tiên sửa hợp đồng đầu ra: bắt buộc field, phát hiện field lạ và tách rõ lỗi schema khỏi trường hợp thực sự chưa rõ yêu cầu; làm rõ cách lấy cụm nguyên văn thay vì sao chép ví dụ. Sau đó đo riêng classifier lại trên snapshot mới. Chưa chạy lại chat đầy đủ và chưa thay code sau khi đo trong bước này.
