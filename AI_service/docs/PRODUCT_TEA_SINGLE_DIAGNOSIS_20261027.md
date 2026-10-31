# Một lượt chat sản phẩm thật: chưa đạt — 27/10/2026

> Cập nhật sau sửa: [PRODUCT_NATURAL_CHAT_AND_CLARIFICATION_20261028.md](PRODUCT_NATURAL_CHAT_AND_CLARIFICATION_20261028.md). Kết quả live cũ và chi phí bên dưới giữ nguyên; chưa gửi lại model thật để biến lượt lỗi này thành pass.

Đúng một POST `/ai/chat`, chọn product 2 `Tra xanh`, SKU `TEST-TEA-001`, ngày áp dụng 2026-10-27. Không gửi lại và không gọi thêm model để chẩn đoán.

Câu hỏi: “Mặt hàng này bán trong nước thì áp dụng thuế suất GTGT bao nhiêu? Cần thêm thông tin gì để xác định đúng?” Hồ sơ đầu vào nêu doanh nghiệp siêu thị bán lẻ, không tự gán phương pháp thuế.

**Kết quả công khai:** status `error`, error_code `answer_unavailable`. Chat trả “Hiện không thể tạo câu trả lời do dịch vụ mô hình ngôn ngữ gặp sự cố. Vui lòng thử lại sau.” Không có trích dẫn hay kết luận thuế suất được phát hành.

## Bằng chứng nguyên nhân

1. Trace `erp_product_selection` nhận đúng product 2 và thời điểm cập nhật; snapshot ERP chứa tên, SKU, rate đang khai báo và UNCLASSIFIED.
2. Rewrite v17 đưa đúng Trà xanh vào cả hai unit; truy xuất và mở context thành công, có nguồn thuế GTGT và policy giảm thuế. Điều đó chứng minh đường nối dữ liệu vào truy vấn hoạt động, không chứng minh các nguồn đã đủ cho câu trả lời pháp lý.
3. GPT-4.1 thực sự trả JSON, có statements nhưng đồng thời yêu cầu clarification với `missing_field='details'`. Log backend ghi đúng Pydantic validation failure của `StatementAnswerResult`: không chấp nhận một trường làm rõ chung chung thay cho dữ kiện quyết định.
4. Generator bắt lỗi đầu ra qua nhánh `LLMError` và trả thông báo `answer_unavailable` chung. Do đó thông báo công khai gợi lỗi nhà cung cấp, nhưng bằng chứng ở ca này là lỗi khớp hợp đồng đầu ra/luồng hỏi làm rõ, không phải lỗi kết nối ERP.

Không công bố các statements trong draft làm đáp án: draft không qua schema nên chưa được checker/JEV kiểm chứng. Trích đoạn provider trong AITrace bị giới hạn 500 ký tự, không tuyên bố đã khôi phục toàn bộ bản nháp.

Hướng sửa cần làm sau: xác định các trường làm rõ đặc tính sản phẩm (ví dụ dạng hàng/chế biến/thành phần), có câu hỏi rõ tương ứng và xử lý lỗi schema riêng với lỗi dịch vụ; không chỉ cho phép `details` hoặc dùng rate seed làm đáp án. Cần kiểm tra offline bằng lỗi đã lưu trước khi chạy lại đúng ca.

Thời gian **25,425 giây**, tổng chi phí trace **0,033714434 USD**, gồm GPT-4.1/Gemini/JEV. Trace `54fb092b-1733-40b0-b380-ba9e1621b2ff`, session `multiturn-3a8600ed-68ab-427b-9b66-003c9e2d32b6`.

[Câu hỏi và phản hồi](verification/PRODUCT_TEA_SINGLE_READABLE_20261027.md) · [JSON và trace](verification/PRODUCT_TEA_SINGLE_LIVE_20261027.json).
