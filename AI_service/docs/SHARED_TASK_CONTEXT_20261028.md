# Ngữ cảnh tác vụ chung cho hội thoại nối tiếp — 28/10/2026

Đã chuyển việc kế thừa sản phẩm từ điều kiện khớp từ ở ChatService sang quyết định ngữ cảnh của lượt rewrite hiện có. Không thêm lượt gọi LLM/JEV. Đợt triển khai và kiểm thử này có **0 lượt gọi provider, 0 USD**.

## Vấn đề và thay đổi

Trước đây, lịch sử chữ vẫn còn nhưng sản phẩm có cấu trúc chỉ được giữ nếu câu mới chứa một số đại từ chỉ hàng hoặc trả lời hai field dạng/thành phần. Vì vậy `Thế còn nhập khẩu?` và `Khấu trừ` có thể đi vào workflow mà thiếu sản phẩm.

Hiện mỗi request trong `conversation_state.requests` có `task`:

```json
{
  "version": 1,
  "root_turn_ids": ["u1"],
  "entity_refs": [{"kind": "product", "id": 2, "name": "Tra xanh", "skus": ["TEST-TEA-001"], "source_turn_id": "u1"}],
  "pending_field": "tax_method"
}
```

- Giữ câu hỏi USER nguyên văn, ID nguồn và tác vụ gốc qua nhiều lượt làm rõ; không thay yêu cầu gốc bằng tên phương pháp hoặc dạng hàng.
- Rewrite phân biệt `new_topic`, `follow_up`, `clarification`, `correction`, `summary`, `ambiguous` và chỉ rõ lượt liên quan. Hướng dẫn bổ sung được đánh dấu `TASK_CONTEXT v1`; prompt v17 lưu trên đĩa không bị ghi đè.
- Node `bind_task_context` chạy sau rewrite, trước retrieval/generation. ID sản phẩm được kế thừa theo tác vụ đã phân tích, sau đó đọc lại từ ERP. Không lấy snapshot cũ để thay cho lần đọc thất bại.
- Chọn sản phẩm hiện tại bằng ID/tên/SKU vẫn được xử lý ở ứng dụng. Việc gửi lại cùng ID từ picker không làm mất gốc tác vụ đang chờ.
- Nhiều tác vụ sản phẩm được tham chiếu mà chưa rõ đối tượng: hỏi lại; không tự lấy sản phẩm cuối cùng.
- Chủ đề mới không tự kế thừa sản phẩm, nguồn luật hay fact của tác vụ cũ. Thuộc tính riêng của hàng cũ không được gắn sang hàng mới; dữ kiện doanh nghiệp có thể được chọn lại khi có nguồn USER liên quan.
- Schema units cho phép lấy yêu cầu gốc qua chuỗi làm rõ, đồng thời từ chối kế hoạch chỉ chọn câu bổ sung mà làm mất yêu cầu đang chờ.
- Giữ nguyên kiểm tra nguồn câu USER, kỳ số liệu, dữ kiện giả định và cơ chế sửa fact cũ. Dữ kiện hiện tại đã được xác nhận không được hỏi lại cùng field; hỗ trợ thêm field dạng/thành phần/mục đích.
- Dùng JSONB hội thoại hiện có, không migration, không sửa Java backend. Phiên cũ có product_selection vẫn được đọc tương thích từ snapshot và ID lượt USER.

## Bằng chứng kiểm thử

**1048 passed / 50,75 giây**: toàn bộ unit tests và bốn file integration về lưu memory, chat nối tiếp, product chat và product task memory. Ruff các file thay đổi đạt; `git diff --check` không phát hiện lỗi whitespace.

Lệnh hồi quy:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration/test_conversation_memory_storage.py tests/integration/test_conversation_chat.py tests/integration/test_product_chat.py tests/integration/test_product_task_memory.py -q --junitxml=docs/verification/TASK_CONTEXT_REGRESSION_20261028.xml
```

Kiểm thử mới bao gồm:

- Nhiều cách diễn đạt hỏi tiếp mà không chứa tên sản phẩm.
- 10 field làm rõ: phương pháp thuế, doanh thu, loại hình, dạng hàng, thành phần, mục đích, kỳ thuế, hóa đơn bên bán, hạch toán đơn vị và chế độ kế toán.
- Chuỗi nhiều câu làm rõ; picker gửi lại cùng ID; chọn ID sau phân giải mơ hồ; giữ nguồn của yêu cầu gốc.
- Đổi hàng, đổi chủ đề TNDN, quay lại tác vụ sau một tác vụ khác, nhiều hàng chưa rõ tham chiếu.
- ERP không khả dụng hoặc sản phẩm không còn tồn tại; không dùng snapshot để đoán.
- Application → graph thật → các node sinh/kiểm tra câu trả lời với gateway giả lập, kiểm tra sản phẩm thực sự có mặt trong đầu vào các node.
- PostgreSQL và ERP thật: lưu năm lượt `trà xanh → khấu trừ → dạng hàng → nhập khẩu → TNDN`, ID sản phẩm lần lượt `[2], [2], [2], [2], []`; bốn lượt đầu cùng gốc, lượt cuối tách tác vụ. DB integration là DB kiểm thử riêng.

Trace đọc ERP thật, quyết định ngữ nghĩa được đặt sẵn, 8 tình huống:

- [TASK_CONTEXT_OFFLINE_20261028.json](verification/TASK_CONTEXT_OFFLINE_20261028.json)
- [TASK_CONTEXT_REGRESSION_20261028.xml](verification/TASK_CONTEXT_REGRESSION_20261028.xml)

Tạo lại trace không gọi provider:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/verify_task_context.py
```

Trace runtime mới: `task_context_binding` ghi version, mode, root_turn_ids, entity_refs và trạng thái mơ hồ; `erp_product_resolution` ghi ID đã phân giải. Không log khóa API.

BE local đã khởi động lại với code mới: `http://127.0.0.1:8000/ready` trả `ready`, `local_model_warmed=true`. Test UI `http://127.0.0.1:8010/` trả HTTP 200. Không gửi câu hỏi live để kiểm tra trạng thái này.

## Giới hạn kết luận

Các kết quả trên xác nhận cơ chế kế thừa, cô lập dữ kiện và lưu/đọc ngữ cảnh hoạt động với quyết định ngữ nghĩa giả lập. **Chưa gọi mô hình thật sau sửa**, chưa có số đo mới về độ chính xác phân loại hoặc nội dung pháp lý; không thể suy ra chatbot đúng 100% hay mọi câu tương tự đã đạt.

Memory vẫn giới hạn 16 request và 48 fact theo thiết kế cũ. Entity adapter đang triển khai cho sản phẩm ERP; chưa bổ sung adapter hóa đơn hay giao dịch. Nguồn luật vẫn phải truy xuất/kiểm tra hiệu lực ở lượt hiện tại; metadata ERP và câu trả lời cũ không trở thành căn cứ pháp luật.

Khi cần đo mô hình thật, ưu tiên một chuỗi đại diện cho từng nhóm lỗi, xem trace phân loại và đối tượng trước khi mở rộng số lượt. Không cần chạy lại toàn bộ tập 50 câu chỉ để kiểm tra thay đổi này.
