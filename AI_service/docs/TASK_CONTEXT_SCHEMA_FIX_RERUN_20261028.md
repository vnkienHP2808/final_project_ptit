# Chạy lại một câu sau sửa strict schema — 28/10/2026

Đã thực hiện đúng một request chat qua API thật: “Thế còn nhập khẩu?”, với cùng ngữ cảnh fixture Trà xanh, công ty bán lẻ, phương pháp khấu trừ của lần trước. Lượt thiết lập ngữ cảnh không gọi mô hình và không phải câu trả lời pháp luật thật.

## Kết quả

- `status=answered`, `error_code=null`.
- Rewrite nhận đúng follow_up: “Thuế GTGT đối với trà xanh nhập khẩu là bao nhiêu?”.
- Giữ đúng sản phẩm ERP ID 2 / TEST-TEA-001, `matched_by=follow_up`.
- GPT-4.1 sinh StatementAnswerResult thành công ở attempt 0, không có structured-output repair hay answer retry.
- Quote checker: 4 trích dẫn, 0 lỗi. Support checker và JEV chấp nhận 2 claims. Đây là kết quả checker của hệ thống, không phải đánh giá pháp lý độc lập.
- Chi phí trace ghi nhận: **0,024534220 USD**.
- Trace ID: `f6494508-1af1-4f36-badc-735e5b2d3bca`.

**Kết luận trong phạm vi lượt đo:** lỗi provider HTTP 400 `invalid_json_schema` đã được khắc phục; luồng giữ sản phẩm hoạt động với mô hình thật trong tình huống này.

## Giới hạn còn thấy

Nội dung trả lời nêu mức 10% với điều kiện không thuộc nhóm 0%/5%, rồi đưa công thức giá tính thuế nhập khẩu. Bot không hỏi lại dạng/chế biến của trà để xác định trường hợp cụ thể. Caveat còn gộp “không chịu thuế” vào tham chiếu khoản 1 Điều 9, trong khi chính phần giải thích của checker trong trace nói khoản này về mức 0%. Chưa nên coi kết quả này là câu trả lời phân loại thuế hoàn chỉnh chỉ vì status answered và các checker thông qua.

Runner ghi thời gian từ gửi đến nhận phản hồi **310,397 giây**, vượt mức deadline cấu hình 55 giây; tổng duration các node có chồng lặp chỉ khoảng 28 giây. Chưa xác định được nguyên nhân khoảng chênh từ trace hiện có; không quy kết cho provider hay BGE. Không dùng lượt đo này làm số liệu latency ổn định. Không có lượt gọi API tiếp theo để điều tra.

Trước lượt live, Docker/DB/BE local đang tắt: lần khởi chạy đầu dừng ở kết nối DB và chưa gọi provider. Đã bật lại đúng ba container hạ tầng AI đang có, khởi động BE với code sửa, đợi `/ready` đạt. Không sửa/nạp lại corpus hay dữ liệu ERP. Artifact preflight `TASK_CONTEXT_SINGLE_LIVE_SCHEMA_FIX_20261028.json` chỉ có header, chưa có turn model.

## Câu trả lời và trace

- [Nguyên văn câu trả lời, caveat và nguồn](verification/TASK_CONTEXT_SINGLE_SCHEMA_FIX_READABLE_20261028.md).
- [Raw request/response và 33 trace events](verification/TASK_CONTEXT_SINGLE_SCHEMA_FIX_RERUN_20261028.json).
- [Lượt lỗi schema trước sửa](TASK_CONTEXT_SINGLE_LIVE_20261028.md).

Không sửa code hay thực hiện thêm lượt model trong lần kiểm tra lại này.
