# Đối chiếu giao diện Đợt 6: Trợ lý AI (02/11/2026)

## Cách chụp
- Backend platform thật chạy cục bộ. **Nhánh này chưa có proxy Java `/api/ai/**`**: proxy nằm ở nhánh `feat/platform-api-contract` của nhóm platform.
- `p6-01-assistant-no-proxy`: gọi thật, backend trả 404. Trang hiện trạng thái "Trợ lý AI chưa sẵn sàng", không vỡ trang.
- `p6-02` đến `p6-04`: chỉ giả lập riêng `/api/ai/**` trong trình duyệt bằng câu trả lời mẫu thật trong `PLATFORM_API_CONTRACT.md` (`answered`, 18/VBHN-BTC Điều 23). Các API khác vẫn đi tới backend thật.
  - `p6-02-assistant-empty`: trang Trợ lý trống, có lịch sử phiên và gợi ý câu hỏi.
  - `p6-03-assistant-answer`: câu trả lời có trích dẫn [1] [2] bấm được, lưu ý kèm câu trả lời, căn cứ pháp lý, trạng thái "Đã trả lời", nút đúng/sai.
  - `p6-04-assistant-panel`: panel trợ lý bên phải trên trang Sản phẩm. Ở màn 1440 px panel nổi đè lên nội dung, không bóp bảng.
- Không có lỗi JavaScript trên trang.

## Review và sửa
- **Reviewer độc lập:** đường gửi câu hỏi đúng hợp đồng (mỗi lần gửi một `Idempotency-Key` mới, timeout 65 s, không tự gửi lại; lỗi ánh xạ theo `code`, không hiện object thô).
- **Đã sửa 5 lỗi Important, mỗi lỗi có test:**
  - panel báo "chưa sẵn sàng" khi thiếu proxy;
  - đóng hoặc mở rộng panel khi đang chờ không mất câu trả lời;
  - tải lại sau khi hết giờ không làm mất câu hỏi đang chờ;
  - có ô chọn sản phẩm khi câu trả lời mơ hồ (`product_resolution.ambiguous`);
  - quay lại (Back) một cuộc trò chuyện vừa tạo vẫn tải được nội dung.
- **Đã sửa thêm:**
  - nginx cho `/api/ai/chat` chờ 70 s (hợp đồng yêu cầu hơn 60 s);
  - panel nổi đè khi màn hình dưới 1600 px.
- **Ghi lại, chưa sửa (Minor):**
  - chuyển qua lại giữa các phiên đang chờ;
  - kiểm `?session=` không hợp lệ;
  - focus khi mở panel;
  - danh sách phiên về trang 1 sau mỗi câu hỏi;
  - kết quả tìm sản phẩm có thể về sai thứ tự;
  - ngày áp dụng lấy theo giờ trình duyệt;
  - `[C1]` nằm trong chữ đậm và tiêu đề markdown chưa hiển thị đúng.

## Chưa kiểm được
- Proxy Java thật: chuyển `Idempotency-Key`, mã 504 `ai_timeout` thật, JWT nội bộ. Cần kiểm lại sau khi ghép nhánh `feat/platform-api-contract`.
- Thời gian trả lời thật của AI service.
