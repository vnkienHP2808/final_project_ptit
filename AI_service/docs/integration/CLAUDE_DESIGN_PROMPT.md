# Prompt cho Claude Design: bổ sung màn hình và component AI

Chép nguyên khối dưới đường kẻ vào dự án design system SmallBiz Manager trên Claude Design.

---

Design system SmallBiz Manager (phần mềm quản lý siêu thị/SME, tiếng Việt) đã có sẵn. AI service vừa thêm một số tính năng nên cần bổ sung màn hình và component. Yêu cầu chung:

- Dùng lại token, component và layout đang có (sidebar, bảng, form, modal, badge, toast). Chỉ tạo component mới khi chưa có cái tương đương, và đặt tên theo quy ước hiện tại.
- Mọi chữ hiển thị bằng tiếng Việt. Số tiền viết kiểu `1.200.000.000 đ`, ngày `dd/mm/yyyy`.
- Mỗi màn hình vẽ đủ các trạng thái: đang tải, rỗng, lỗi, không có quyền, và các trạng thái nghiệp vụ liệt kê bên dưới.
- Ghi rõ role nào thấy màn/nút nào. Các role: `OWNER` (chủ), `ACCOUNTANT` (kế toán), `WAREHOUSE_STAFF` (kho), `TAX_REVIEWER` (chuyên gia/trưởng luật), nhân viên thường.
- Không hiển thị các trường nội bộ: `confidence`, `citation_check`, `trace_id`.

## 1. Trợ lý thuế AI (chat) — mọi người dùng

**Layout:** sidebar trái chứa danh sách phiên chat (tiêu đề, trích tin nhắn cuối tối đa 200 ký tự, thời gian cập nhật, nút "Cuộc trò chuyện mới", phân trang/tải thêm). Bên phải là luồng tin nhắn và ô nhập.

**Component cần có:**
- **Bong bóng câu trả lời AI**, các biến thể theo `status`:
  - `answered`: nội dung có nhãn trích dẫn nội dòng `[C1]`, `[C2]` (bấm hoặc hover mở thẻ nguồn). Dưới cùng là khối "Lưu ý" (`caveats`, danh sách gạch đầu dòng).
  - `needs_clarification`: AI hỏi lại để lấy thêm thông tin (ví dụ "Doanh thu năm 2026 của công ty là bao nhiêu?"). Kiểu nhấn mạnh nhẹ, không phải lỗi.
  - `insufficient_evidence`: "Chưa đủ căn cứ pháp lý để trả lời", tông trung tính hoặc cảnh báo.
  - `out_of_scope`: câu hỏi ngoài phạm vi thuế/kế toán.
  - `error`: thông báo lỗi và nút "Thử lại".
- **Thẻ nguồn trích dẫn** (citation): nhãn `C1`, số hiệu văn bản (ví dụ `67/2025/QH15`), vị trí (Điều 10 › Khoản 2), đoạn trích nguyên văn (`quote`) và link "Xem văn bản". Văn bản đã hết hiệu lực hoặc bị thay thế thì có badge.
- **Badge "Đang chờ chuyên gia xác nhận"** (`needs_expert`) gắn trên câu trả lời. Khi chuyên gia đã duyệt thì đổi thành "Chuyên gia đã xác nhận" hoặc "Chuyên gia đã chỉnh sửa", kèm nội dung đã chỉnh.
- **Bộ chọn sản phẩm** (khi tên sản phẩm mơ hồ): danh sách ứng viên (tên, danh mục, mã) cho chọn tối đa 3, kèm ô tìm sản phẩm. Chọn xong thì gửi cùng câu kế tiếp.
- **Phản hồi từng câu trả lời**: nút Đúng/Sai và ô ghi chú tùy chọn.
- **Trạng thái chờ:**
  - Đang trả lời: thường 10–30 giây, tối đa khoảng 55 giây. Cần skeleton hoặc chỉ báo tiến trình kiểu "Đang tra cứu văn bản… / Đang kiểm tra trích dẫn…".
  - Quá 65 giây: "Câu trả lời đang được xử lý lâu hơn bình thường, kết quả sẽ hiện trong lịch sử."
  - Phiên đang bận (đang xử lý câu trước): khóa ô nhập.
- **(Sắp có) Khối tính thuế TNDN** trong câu trả lời. Các biến thể:
  - Đã tính: thuế suất (ví dụ 15%), số thuế phải nộp, bảng các bước (tên bước, công thức, công thức đã thay số, kết quả), dữ liệu đầu vào đã dùng (doanh thu năm trước, thu nhập tính thuế, đánh dấu "ước lượng" nếu số gần đúng), căn cứ pháp lý từng bước, cảnh báo nhỏ ("Chưa xét ưu đãi thuế", "Số liệu ước lượng", "Lỗ nên không phát sinh thuế").
  - Thiếu dữ liệu: liệt kê trường còn thiếu (thu nhập tính thuế, doanh thu năm trước, có quan hệ liên kết không) và để AI hỏi lại.
  - Cần chuyên gia: không hiện con số, chỉ nêu lý do (chưa có luật cho kỳ này, văn bản căn cứ đã thay đổi, doanh nghiệp có quan hệ liên kết, có ưu đãi, doanh nghiệp mới thành lập).
  - Tính trên giả định ("nếu năm 2027…"): nhãn "Giả định".

## 2. Hàng đợi chuyên gia duyệt — `TAX_REVIEWER`, `OWNER`

- **Danh sách:** tab Chờ duyệt / Đã duyệt / Đã từ chối. Mỗi dòng có câu hỏi, trích câu trả lời, người hỏi, thời gian và trạng thái. Cũ nhất xếp trước, có phân trang.
- **Màn duyệt:** câu hỏi gốc, câu trả lời AI kèm trích dẫn và lưu ý, link mở cả phiên chat. Bên cạnh là trình soạn câu trả lời đã chỉnh, danh sách trích dẫn sửa được, nút "Duyệt" và "Từ chối". Từ chối bắt buộc nhập lý do. Có trạng thái lỗi khi trích dẫn không còn hiệu lực hoặc đoạn trích không khớp văn bản.

## 3. Quản trị kho văn bản pháp luật — xem: mọi người; ghi: `TAX_REVIEWER`, `OWNER`

- **Danh sách văn bản:**
  - Các cột: số hiệu, tên, loại, cơ quan ban hành, ngày ban hành, hiệu lực từ–đến, sắc thuế (VAT, TNDN…), số chunk, trạng thái.
  - Lọc theo trạng thái và tìm kiếm.
  - **Badge trạng thái:** Đang nạp, Chờ duyệt, Đang hiệu lực, Chưa có hiệu lực, Đã bị thay thế, Hết hiệu lực, Lỗi nạp, Đã từ chối, Ngừng sử dụng. "Đã bị thay thế" khác "Hết hiệu lực". Văn bản đang có bản nháp chờ duyệt thì thêm dấu riêng.
- **Tải lên văn bản mới / bản thay thế:**
  - Form: file (tối đa 20 MB), số hiệu, tên, loại, cơ quan, ngày ban hành, hiệu lực từ/đến, sắc thuế (chọn nhiều).
  - Quan hệ với văn bản khác: thay thế, bãi bỏ, sửa đổi (kèm các Điều bị ảnh hưởng), ngày áp dụng và ghi chú.
  - Lỗi: file trùng (kèm link tới bản trùng), file rỗng, file quá lớn, ngày sai, số hiệu khớp nhiều văn bản (hiện danh sách để chọn), đã có bản nháp đang chờ.
  - Tải lên chỉ tạo **bản nháp**; bản nháp chưa được dùng trong chat cho tới khi công bố.
- **Theo dõi nạp:** thanh tiến trình của job, kết quả cuối (thành công, lỗi một phần, thất bại) kèm báo cáo nạp.
- **Chi tiết văn bản:**
  - Thông tin, danh sách phiên bản (số phiên bản, người tải, ngày công bố, người công bố, trạng thái duyệt), quan hệ đi/đến và lịch sử thao tác.
  - Nút theo trạng thái: Công bố, Từ chối, Khôi phục phiên bản cũ, Ngừng sử dụng, Dùng lại, Sửa thông tin, Xóa (chỉ văn bản chưa từng công bố).
  - Mọi thao tác ghi đều có modal nhập lý do.
- **Xem trước bản nháp:** cây cấu trúc (Chương › Điều › Khoản) với nội dung chunk. **So sánh với phiên bản đang dùng:** phần thêm, sửa, xóa (diff), cảnh báo từ báo cáo nạp, các quan hệ sẽ áp khi công bố.
- **Xung đột:** "Văn bản vừa được người khác cập nhật", nút tải lại rồi quyết định lại.
- **Cảnh báo:** ngừng dùng một văn bản đang thay thế văn bản khác sẽ để chủ đề đó trống văn bản trong chat.
- **Xem đoạn đã trích dẫn:** mở đúng đoạn mà một câu trả lời cũ đã trích, dù văn bản đã có phiên bản mới (kèm nhãn "phiên bản cũ").
- **Nhật ký thao tác:** bảng lọc theo văn bản, người thao tác, hành động và khoảng ngày. Mỗi dòng có lý do và giá trị trước/sau, mở rộng được.

## 4. Thông báo và việc nền (dùng chung)

- Toast hoặc chuông thông báo khi job nạp văn bản xong hoặc lỗi, và khi kho luật vừa thay đổi (danh sách văn bản tự làm mới).
- Mã lỗi chung cần có mẫu thông báo: hết phiên đăng nhập, không đủ quyền, không tìm thấy, xung đột dữ liệu, dữ liệu không hợp lệ, dịch vụ AI chưa sẵn sàng.

## Đầu ra mong muốn

1. Danh sách component mới hoặc mở rộng, mỗi cái kèm variants và states.
2. Các màn hình 1–3, mỗi màn đủ trạng thái, cho desktop; màn chat có thêm bản mobile.
3. Ghi chú bàn giao cho dev: role hiển thị, hành vi tương tác, nội dung chữ cho trạng thái rỗng/lỗi.

Trước khi vẽ, hãy đối chiếu với design system hiện có và liệt kê cái gì dùng lại, cái gì phải tạo mới, để tôi duyệt.
