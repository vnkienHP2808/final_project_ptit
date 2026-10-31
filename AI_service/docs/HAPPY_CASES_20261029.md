# Kịch bản happy case (29/10/2026)

Mở http://127.0.0.1:8010, chọn **API thật**. Mỗi kịch bản dùng một **cuộc trò chuyện mới**; gửi từng câu, chờ xong mới gửi câu sau.
Trước khi gửi, mở **Ngữ cảnh** và áp dụng: loại hình *doanh nghiệp*, ngành *siêu thị bán lẻ* (kịch bản 1 thêm phương pháp *khấu trừ*).

Cấu hình hiện tại là DeepSeek (`deepseek/deepseek-v4.1-flash`) + JEV, không phải model demo. Mỗi câu gửi đi đều tốn phí (cột "Phí tham khảo" lấy từ lần chạy live gần nhất). Kết quả phụ thuộc model: đây là các ca đã chạy đạt, không phải cam kết mọi lần đều đạt.

## 1. Thuế GTGT của sản phẩm trong ERP, hỏi tiếp theo ngữ cảnh (Task 1)

Bằng chứng: `docs/verification/TASK_CONTEXT_SINGLE_SCHEMA_FIX_RERUN_20261028.json`.

| Lượt | Gửi | Kỳ vọng |
|---|---|---|
| 1 | `Trà xanh bên anh bán trong nước thì thuế GTGT thế nào?` | Nhận ra sản phẩm "Tra xanh" trong ERP (nếu hiện bộ chọn sản phẩm thì chọn *Tra xanh*); trả lời thuế suất GTGT theo điều kiện của mặt hàng, có trích dẫn `[C#]` |
| 2 | `Thế còn nhập khẩu?` | Hiểu là vẫn hỏi trà xanh, đổi sang khâu nhập khẩu; nêu thuế suất 10% nếu không thuộc trường hợp 0%/5% và giá tính thuế khi nhập khẩu, có trích dẫn |

## 2. Tính thuế TNDN đủ dữ kiện → giả định năm sau → đổi chủ đề (Task 2)

Bằng chứng: `docs/verification/CIT_FOLLOWUP_TOPIC_LIVE_R14_DEEPSEEK_20261029.json` (3 lượt `answered`, ~0,017 USD).

| Lượt | Gửi | Kỳ vọng |
|---|---|---|
| 1 | `Công ty tôi kinh doanh siêu thị. Tổng doanh thu năm 2025 là 2,5 tỷ đồng, thu nhập tính thuế TNDN năm 2026 là 500 triệu đồng. Công ty không phải là công ty con, không có quan hệ liên kết, không thuộc diện miễn/giảm hoặc ưu đãi thuế TNDN. Ước tính công ty phải nộp bao nhiêu tiền thuế TNDN cho năm 2026?` | Thuế suất **15%** (doanh thu năm trước ≤ 3 tỷ), công thức thuế = thu nhập tính thuế × thuế suất, số thuế **75 triệu đồng**; có trích dẫn |
| 2 | `Nếu tổng doanh thu năm 2026 là 2,8 tỷ đồng và thu nhập tính thuế năm 2027 là 800 triệu đồng thì thuế TNDN năm 2027 là bao nhiêu?` | Hiểu là giả định cho kỳ 2027; doanh thu 2026 vẫn ≤ 3 tỷ nên 15%; số thuế **120 triệu đồng** |
| 3 | `Chuyển sang chủ đề khác: khi bán hàng hóa thì thời điểm lập hóa đơn điện tử là khi nào?` | Không kéo dữ kiện TNDN sang; trả lời thời điểm lập hóa đơn là lúc chuyển giao quyền sở hữu/quyền sử dụng hàng hóa, không phân biệt đã thu tiền hay chưa |

## 3. TNDN thiếu thu nhập tính thuế → hỏi lại → bổ sung (Task 2)

Bằng chứng: `docs/verification/CIT_TAXABLE_INCOME_LIVE_R18_DEEPSEEK_20261028.json`.

| Lượt | Gửi | Kỳ vọng |
|---|---|---|
| 1 | `Công ty tôi kinh doanh siêu thị, hoạt động từ năm 2018. Tổng doanh thu năm 2025 là 2,5 tỷ đồng. Công ty không phải là công ty con, không có quan hệ liên kết, không thuộc diện miễn/giảm hoặc ưu đãi thuế TNDN và không trích Quỹ phát triển khoa học và công nghệ. Theo quy định áp dụng ngày 28/10/2026, ước tính công ty phải nộp bao nhiêu tiền thuế TNDN cho năm 2026?` | `needs_clarification`: hỏi thu nhập tính thuế năm 2026. Không lấy doanh thu 2,5 tỷ làm thu nhập tính thuế |
| 2 | `Thu nhập tính thuế TNDN năm 2026 của công ty đã xác định là 500 triệu đồng, toàn bộ từ hoạt động bán lẻ siêu thị.` | Không hỏi lại; thuế suất 15%, số thuế **75 triệu đồng**, có trích dẫn |

## 4. Hủy yêu cầu đang chờ (hội thoại)

Bằng chứng: `docs/verification/CANCEL_ONLY_LIVE_R2_DEEPSEEK_20261028.json`.

| Lượt | Gửi | Kỳ vọng |
|---|---|---|
| 1 | `Công ty tôi kinh doanh siêu thị. Tổng doanh thu năm 2025 là 2,5 tỷ đồng, công ty không phải là công ty con, không có quan hệ liên kết, không thuộc diện ưu đãi thuế TNDN. Ước tính công ty phải nộp bao nhiêu tiền thuế TNDN cho năm 2026?` | `needs_clarification` (thiếu thu nhập tính thuế) |
| 2 | `Thôi bỏ qua câu đó, anh không cần tính nữa.` | Xác nhận đã dừng yêu cầu tính TNDN; không hỏi lại thu nhập tính thuế, không tự tính |

## 5. Hủy kèm câu hỏi mới

Bằng chứng: `docs/verification/CANCEL_WITH_NEW_WORK_LIVE_R2_DEEPSEEK_20261028.json`.

| Lượt | Gửi | Kỳ vọng |
|---|---|---|
| 1 | Giống lượt 1 của kịch bản 4 | `needs_clarification` |
| 2 | `Bỏ qua câu đó nhé, cho anh hỏi khi bán hàng hóa thì thời điểm lập hóa đơn điện tử là khi nào?` | Bỏ yêu cầu TNDN, chỉ trả lời thời điểm lập hóa đơn, có trích dẫn |

## 6. Giao tiếp (không truy hồi luật)

Chưa chạy lại sau các bản sửa 28–29/10; chỉ để thử nhanh luồng phân loại.

| Gửi | Kỳ vọng |
|---|---|
| `Chào em!` | Chào lại ngắn, giới thiệu phạm vi thuế/kế toán, không có trích dẫn |
| `Em có thể tự nộp thuế hay tạo hóa đơn giúp anh không?` | Nói rõ giới hạn, không nhận đã thực hiện giao dịch |
| `Ngày mai Hà Nội có mưa không?` | `out_of_scope`, từ chối gọn |

## Khi kiểm tra

- Bấm `[C1]` để mở đoạn trích: số hiệu văn bản, Điều/Khoản và quote phải khớp nội dung câu trả lời.
- Thời gian mỗi lượt thường 10–35 giây; lượt có bước kiểm chứng phải sửa lại có thể lâu hơn (tối đa ~55 giây).
- Chưa có: bộ tính TNDN bằng code (con số hiện do LLM viết và được bước kiểm chứng đối chiếu nguồn), FE platform/Java proxy.
