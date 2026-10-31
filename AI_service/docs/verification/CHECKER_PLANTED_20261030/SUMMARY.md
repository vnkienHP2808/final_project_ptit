# Checker trên 25 câu trả lời cố ý sai (30/10/2026)

- **Lệnh.** `scripts/run_checker_planted_errors.py --run`, dữ liệu `tests/eval/checker_planted_errors.v1.json`.
- **Cấu hình.** Checker `deepseek/deepseek-v4.1-flash`, support v18, answer v19, bật `TAX_QA_PER_PART_DECISION_ENABLED`; chỉ đặt qua biến môi trường.
- **Kết quả.** Checker bắt **25/25**: thuế suất sai 7/7, chọn nhánh khi chưa biết dữ kiện 6/6, sai chủ thể 6/6, trích dẫn không chứng minh 6/6. Có 8 mục mà toàn bộ câu trả lời bị giữ lại (`withheld`). Kết quả lưu ở `results.json`.
- **Câu đúng có bị đánh trượt nhầm không.** 5 mục có thêm một câu đúng đứng cạnh câu sai; ở cả 5, chỉ câu sai bị đánh trượt. Đây mới là kiểm tra nhỏ. Bộ dữ liệu chưa có câu trả lời đúng hoàn toàn làm đối chứng, nên chưa đo được tỉ lệ checker đánh trượt nhầm.
- **Lỗi script trong lúc đo.** Bản đầu của script dựng state thiếu `conversation_resolution`, nên checker không được đưa danh sách `unit_id`; đã sửa trong `build_state`. Lượt thăm dò thứ hai chạy lại code cũ vì bản sửa chưa ghi vào file.
- **Chi phí.** 0,0137 USD cho 25 mục, cộng 0,0032 USD cho 3 lượt thăm dò; tổng 0,0169 USD.
