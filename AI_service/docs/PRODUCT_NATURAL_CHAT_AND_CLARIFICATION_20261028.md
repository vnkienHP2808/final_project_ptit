# Hỏi tự nhiên về sản phẩm và hỏi làm rõ — 28/10/2026

**Cập nhật:** cơ chế kế thừa sản phẩm theo mẫu câu trong bản này đã được thay bằng ngữ cảnh tác vụ dùng chung. Xem [SHARED_TASK_CONTEXT_20261028.md](SHARED_TASK_CONTEXT_20261028.md) để biết thiết kế hiện tại, kiểm thử và giới hạn xác nhận.

## Kết quả triển khai

Người dùng có thể gõ “Trà xanh bên anh bán thì thuế GTGT bao nhiêu?” mà không chọn product trước. Backend tìm trong ERP bằng tên hoặc SKU, không gọi model để đoán product ID. Câu hỏi gốc vẫn được lưu nguyên văn.

- Khớp đầy đủ một tên nhiều từ hoặc SKU duy nhất: tự gắn product vào ngữ cảnh của lượt và hiện nhãn tên/SKU trong phản hồi.
- Trùng tên hoặc chỉ khớp một phần: trả `needs_clarification` và candidates có ID/tên/SKU; không chạy workflow/LLM trong lượt phân biệt sản phẩm này. Click một lựa chọn sẽ gửi lại câu hỏi đang chờ kèm ID được chọn.
- Không tìm thấy: không tạo product hoặc gán rate; tiếp tục luồng tra cứu từ câu hỏi như trước. Thông tin cần thiết vẫn do bước hỏi làm rõ quyết định.
- Có ID chọn thủ công: giữ đường đọc/kiểm tra ID đã có. UI thu gọn bộ chọn thành “Gắn sản phẩm (tùy chọn)”.
- “Mặt hàng này” sau một lượt có product, hoặc câu trả lời mô tả dạng/thành phần sau câu hỏi tương ứng, có thể lấy lại ID của lượt liên quan rồi đọc lại ERP. Không chuyển product cũ sang câu TNDN mới chỉ vì cùng session.

## Nhận diện có giới hạn

Tìm kiếm dùng SQL SELECT với tham số, giới hạn 21 ứng viên; chuẩn hóa dấu tiếng Việt, hoa/thường và dấu phân cách. Không cần extension unaccent hay API embedding cho việc tìm product. SKU được ưu tiên so với tên. Tên ngắn bị bao trong tên dài không lấn mất kết quả cụ thể; các tên được nhắc riêng không bị gom thành một.

Đây là nhận diện tên/SKU có kiểm soát, chưa phải tìm kiếm ngữ nghĩa tự do. Tên một từ/khớp một phần không được tự chọn chỉ vì có một ứng viên. Tối đa 10 ứng viên hiển thị; khi còn nhiều, yêu cầu SKU/tên đầy đủ. SKU đưa về product master; chưa có luồng kết luận thuế khác nhau cho từng variant dựa trên thuộc tính chi tiết.

Thông tin ERP vẫn là dữ liệu nghiệp vụ, không phải nguồn luật. Không xem rate seed là đáp án pháp luật hoặc suy điều kiện xuất khẩu từ tên. Các quy tắc truy xuất pháp luật, JEV và kiểm chứng quote giữ nguyên.

## Sửa lỗi hỏi làm rõ đã tìm được ở Trà xanh

Lượt thật trước sửa: `PRODUCT_TEA_SINGLE_LIVE_20261027.json` đã đọc product đúng nhưng GPT-4.1 trả `needs_clarification=true, missing_field=details`; schema bác và generator báo lỗi dịch vụ chung. Không có câu trả lời pháp luật nào được phát hành.

Bản sửa:

1. Bổ sung `product_form` (dạng hàng/mức chế biến) và `product_composition` (thành phần/công dụng) vào allowlist làm rõ. Câu hỏi được render từ mã trường, không lấy câu hỏi pháp lý tự do từ model.
2. StatementAnswerResult dùng enum riêng không có `details` ngay trên schema gửi provider; `details` vẫn bị bác ở validation. Không tự đổi một field sai thành product_form hoặc nới tiêu chuẩn dẫn nguồn.
3. Prompt hướng dẫn chỉ hỏi đặc tính quyết định còn thiếu, không hỏi lại tên khi đã có sản phẩm, không coi câu “cần thêm thông tin gì?” là bắt buộc phải hỏi lại.
4. Giữ câu hỏi gốc đang chờ khi người dùng trả lời dạng hàng; unit của mode clarification được trỏ về USER turn liên quan, không gán câu hỏi cũ cho lượt mới. Câu hỏi làm rõ đã được trả lời không được lặp nguyên trạng ở generator/final decision.
5. Giữ ngân sách schema repair hiện có (một lần), ghi trace strict contract rõ hơn. Lỗi schema cuối cùng trả `answer_contract_invalid`, khác `answer_unavailable` của lỗi dịch vụ; không xuất bản draft chưa kiểm chứng.

Artifact provider cũ chỉ có excerpt 500 ký tự nên không khẳng định đã khôi phục toàn bộ draft. Kiểm tra lỗi là minimal reproducer từ validation failure đã ghi, cộng kiểm thử gateway mock trả sai details rồi sửa thành product_form trong một lượt repair.

## Snapshot và UI

`product_resolution` được backend tạo và trả ở ChatResponse, lưu trong `conversation_state` để lịch sử có thể hiện lại tên/candidates. Snapshot sản phẩm thời điểm đọc tiếp tục được lưu riêng; trace có ID, cách khớp (name/sku/selection/follow_up) và candidate IDs. Không dùng lời trợ lý cũ làm căn cứ pháp luật.

UI hiện nhãn “Đang đối chiếu: tên · SKU” và chỉ cho chọn candidates của phản hồi mới nhất. Bộ chọn thủ công vẫn dùng được. Chưa thay đổi frontend platform hay Java BE; đây là UI thử AI.

## Kiểm chứng và chi phí

- **1020 passed in 49,68 giây**: toàn bộ unit suite và các integration hội thoại/lưu trữ/product chat. Gồm kiểm tra owner/auth, natural name qua ERP thật → HTTP → workflow giả → snapshot, ID đã xóa, câu đổi chủ đề không mang product cũ và câu bổ sung dạng hàng giữ yêu cầu gốc.
- **4 kịch bản Playwright desktop đạt**: hai luồng UI cũ về mode/public guest, chọn thủ công và hỏi tự nhiên/giải quyết trùng tên. Hai kịch bản product được kiểm tra lại sau khi chỉnh chờ viewport cho ảnh chụp; vẫn đạt. Đã kiểm tra ảnh giao diện.
- TypeScript/Vite build và Ruff các file sửa đạt. DB reader tiếp tục qua 14 kiểm tra quyền/đọc thực tế.
- [Offline trên ERP thật](verification/PRODUCT_NATURAL_RESOLUTION_OFFLINE_20261028.json): Trà xanh có dấu, TRA XANH và TEST-TEA-001 đều khớp ID 2; câu TNDN chung không khớp product. Không ghi thêm sản phẩm mẫu vào ERP để làm ca trùng tên.
- Đã restart AI BE và gateway local, `/ready` đạt, GET catalog qua gateway trả đủ 8 sản phẩm.
- **Không gọi thêm API model trả phí trong lượt sửa này.** Không chạy lại bộ 10/50 câu hay RAGAS. Chưa có lượt model thật sau bản sửa để kết luận ca Trà xanh đã trả đúng/đủ thuế suất; các kiểm tra trên xác nhận đường nối, UI và hợp đồng đầu ra.

Luồng thử tại `http://127.0.0.1:8010`: API thật → gõ trực tiếp tên/SKU. Gửi câu hỏi trong chế độ API thật vẫn tính phí bình thường; chỉ việc đọc catalog/phân biệt candidates không gọi LLM.
