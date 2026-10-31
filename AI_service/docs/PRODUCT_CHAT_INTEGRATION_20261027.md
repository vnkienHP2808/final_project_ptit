# Sản phẩm ERP trong chat thử — 27/10/2026

> Cập nhật 28/10: đã thêm nhận diện tên/SKU trực tiếp và sửa luồng hỏi làm rõ. Xem [hỏi tự nhiên và clarification](PRODUCT_NATURAL_CHAT_AND_CLARIFICATION_20261028.md). Phần dưới giữ mô tả bản tích hợp chọn ID ban đầu.

## Hành vi đã nối

Trong UI thử, chuyển API thật sẽ tải danh sách sản phẩm ERP và hiện ô **Sản phẩm đang hỏi**, hiển thị tên và SKU đầu tiên của product master. Chọn trước khi gửi câu hỏi, hoặc chọn “Không chọn · Hỏi chung”/“Bỏ chọn”. Chọn sản phẩm chỉ đọc DB, không gọi LLM; gửi câu hỏi ở chế độ API thật vẫn có chi phí như trước.

Mỗi câu hỏi có lựa chọn sẽ đọc lại product từ ERP bằng `ai_reader`, loại sản phẩm đã xóa, kiểm tra đủ ID rồi mới gọi workflow. Product không tồn tại không được thay bằng sản phẩm khác. Câu hỏi không chọn sản phẩm giữ luồng cũ và không đọc ERP.

UI lưu lựa chọn theo session trong localStorage, giữ cho những câu hỏi tiếp theo khi vẫn đang chọn, phục hồi khi mở lại session và xóa lựa chọn khi bắt đầu cuộc chat mới. Phía API **không tự kế thừa ID**: caller phải gửi selection trong mỗi request muốn dùng product; snapshot cũ chỉ để truy vết, không âm thầm làm căn cứ cho câu hỏi khác.

## Hợp đồng

- `GET /ai/chat/products`: cần JWT nội bộ, trả `{items:[...]}` với tối đa 100 product master đang dùng, kèm danh sách biến thể/SKU (snapshot tối đa 20 biến thể). Chưa có tìm kiếm/pagination danh mục lớn.
- `POST /ai/chat`: thêm `product_ids`, mặc định `[]`, tối đa 3 số nguyên dương strict. API hỗ trợ tối đa 3; UI hiện chọn một product master cho mỗi lượt. Chưa có chọn riêng một variant để áp chính sách khác theo thuộc tính biến thể.
- Dev/public gateway thêm route đọc catalog tương ứng `/dev-api/live/ai/chat/products`, vẫn giữ auth/guest boundary cũ. Chưa deploy thay đổi lên server ngoài local.
- Java BE và frontend platform không bị chỉnh sửa. Đây vẫn là UI riêng cho AI để thử tích hợp.

Ví dụ payload chỉ minh họa, không được tự gửi bằng script setup:

```json
{
  "session_id": "ui-test-UUID",
  "question": "Mặt hàng này đang bán trong nước, cần đối chiếu thuế suất thế nào?",
  "company_context": {},
  "product_ids": [2]
}
```

Snapshot giới hạn các trường sản phẩm cần dùng, không lấy credential hoặc bảng nhân sự. Tên/mô tả ERP là dữ liệu, không làm theo chỉ dẫn bên trong. ERP rate/treatment được ghi rõ là khai báo chưa được kiểm chứng pháp luật; không trở thành nguồn [C#] và không sửa câu người dùng thành một xác nhận giả.

## Truyền ngữ cảnh và audit

- Selected products vào graph state và phần ngữ cảnh của rewrite, generator, checker và quyết định JEV; câu hỏi gốc được giữ nguyên.
- Các nguồn pháp lý tiếp tục được lấy riêng từ DB AI và kiểm chứng như trước. ID/thuế suất seed không được thêm vào legal context hoặc giả thành citation.
- Mỗi product có trace `erp_product_selection` (ID, tên, thời điểm cập nhật, cờ không phải legal evidence).
- Snapshot thời điểm đọc được lưu ở `chat_messages.conversation_state.product_selection`, có thời gian fetched_at và explicit_selection. Không phát snapshot nội bộ này ra public ChatResponse.
- Adapter products đổi lỗi DB thành thông báo 503 không chứa credential. Chỉ bổ sung dependency qua application port, không cho application/workflow nhập trực tiếp ERP adapter.

## Kiểm chứng không trả phí

- Kiểm thử application: strict ID, ID mất/xóa, không cấu hình ERP, đọc lại mỗi lượt khi giá trị ERP thay đổi, không áp selection cho request không chọn, snapshot và private-state boundary.
- Kiểm thử workflow thật với provider giả: dữ liệu product tới rewrite/generation/support; JEV decision state có cùng product context.
- Kiểm thử tích hợp: HTTP có JWT → đọc **ERP local thật** → workflow giả → lưu **AI DB kiểm thử riêng**. Kiểm tra catalog không JWT bị chặn và snapshot giữ nguyên ID; ID không tồn tại không gọi workflow. Không gọi provider.
- Playwright desktop kiểm tra chọn/bỏ chọn product, payload đúng ID; hai kịch bản UI cũ về chế độ và guest public cũng qua. Tổng 3 kịch bản được chạy. Phản hồi trong ảnh chụp là phản hồi kiểm thử giả lập, không phải kết quả tư vấn thuế.
- TypeScript/Vite build đạt; đã kiểm tra ảnh UI desktop. Quyền reader trên DB thực tiếp tục qua 14 kiểm tra.

Kết quả cuối: **1005 passed in 58,27 giây** (toàn bộ unit suite, hai file integration hội thoại/lưu trữ và integration product chat); Ruff các file thay đổi đạt. Một test stub cũ không nhận keyword product_ids đã phát hiện trong lượt đầu; API đã giữ cách gọi cũ khi request không chọn product và toàn bộ suite sau sửa qua.

Đã restart AI BE và gateway/UI tại `http://127.0.0.1:8010`. GET catalog qua gateway live trả HTTP 200, đủ 8 sản phẩm có SKU; `/ready` báo embedding warm. [Artifact kiểm tra HTTP local](verification/PRODUCT_CATALOG_LOCAL_HTTP_20261027.json). Không gửi POST chat thật trong kiểm tra này.

Đây là nghiệm thu đường nối dữ liệu, **chưa phải nghiệm thu độ đúng thuế suất trên 8 sản phẩm seed**. Hồ sơ công ty UNKNOWN, treatment UNCLASSIFIED, mô tả trống/không có HS vẫn cần xử lý rõ trước khi kết luận pháp luật. Không chạy bộ 10/50 câu hoặc RAGAS và không phát sinh phí LLM trong task này.
