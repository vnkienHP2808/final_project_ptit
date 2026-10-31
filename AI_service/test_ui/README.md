# SmallBiz AI Test Workspace

Giao diện thử riêng của AI Service, không phải FE platform cuối cùng.
React/TypeScript/Vite; tách HTTP contract, thành phần hội thoại/nguồn và gateway local.

Thiết kế lại25/10/2026 theo `frontend-design` (Anthropic) và `web-design-guidelines` (Vercel):
font Be Vietnam Pro tự phục vụ, chữ đọc15px, menu phiên rõ tương phản, giảm thanh phụ, nguồn mở cạnh chat
trên desktop. Context dùng bản nháp và chỉ áp dụng khi xác nhận; phản hồi tích cực lưu ngay một thao tác.
Markdown có định dạng và nút nguồn, không cho chèn HTML/ảnh từ output.

Bản bàn giao: build/typecheck và16 E2E Edge đạt31,4s. Axe không phát hiện lỗi trong các bộ quy tắc
được chạy trên5 trạng thái (home desktop, nguồn desktop/mobile, home320px/768px); đây không phải chứng nhận
khả năng truy cập toàn bộ ứng dụng. Bản build tại8010 kiểm tra thành công, live vẫn tắt.0 API model trả phí.
Bổ sung kiểm tra quote dài ở320/768/1200px, tên phiên giữ theo câu hỏi đầu, tên nút ngữ cảnh trên mobile
và cuộn hội thoại tôn trọng reduced motion.
Bằng chứng mới nhất: [nghiệm thu UI](../docs/verification/AI_TEST_UI_CLOSEOUT_20261025.json);
[verification v2 trước nghiệm thu](../docs/verification/AI_TEST_UI_REDESIGN_20261025.json);
[ảnh desktop mới](../docs/screenshots/ai-test-ui-v2-desktop.png), [ảnh mobile mới](../docs/screenshots/ai-test-ui-v2-mobile.png).
Kết quả13 test gateway/API của bản trước giữ trong [verification v1](../docs/verification/AI_TEST_UI_20261025.json);
không chạy lại trong đợt chỉnh UI này, gateway/API client và fixture giữ nguyên hash.

## Mở bản thử

Tại `AI_service`, dùng PowerShell:

```powershell
.\scripts\start_test_ui.ps1
# Sau khi sửa FE, build lại và mở:
.\scripts\start_test_ui.ps1 -Rebuild
# Hoặc chạy nền, ghi PID/log trong test_ui/.run:
.\scripts\start_test_ui.ps1 -Background
# Bat API that co chu dich (can BE8000 dang chay):
.\scripts\start_test_ui.ps1 -Live -Background
```

Mở **http://127.0.0.1:8010**. Script cài package nếu chưa có, build nếu cần, rồi phục vụ
UI và gateway trên cùng origin. Cần Node22.14+ và venv Python hiện có; không chạy uv sync.
Ctrl+C dừng server. Không cần PostgreSQL/Redis/MinIO/OpenRouter cho mô phỏng và xem output cũ.
Script mặc định khóa model thật; chỉ bật khi người dùng chạy rõ `-Live`.
Không gửi API key tới browser. `-Live` chỉ mở đường gọi; chưa gửi câu hỏi thì chưa gọi model.
Chế độ chạy nền không có cửa sổ console; PID/log nằm trong `test_ui/.run/`. Kiểm tra đúng tiến trình
`uvicorn devtools.ui_gateway:app` trước khi dừng PID đó hoặc khởi động lại trên cùng cổng8010.

## Cách thử

Ở chế độ **API thật**, có thể gửi `Chào cậu`, `Cậu giúp được gì?`, `Cảm ơn`, `Tạm biệt`.
BE phân luồng theo ngữ nghĩa/ngữ cảnh, rồi gọi LLM sinh phản hồi giao tiếp; vẫn lưu lịch sử và feedback.
Khi bật JEV, lượt giao tiếp gọi cả JEV router và LLM, có phí; không truy hồi nguồn luật.
Câu có nội dung nghiệp vụ kèm lời chào tiếp tục qua RAG/JEV. Hỏi khả năng thao tác được trả lời
đúng giới hạn, không nhận đã thực hiện giao dịch. Model lỗi sẽ hiện lỗi thay vì câu chào cố định. Xem
[kịch bản cơ bản](../docs/CHAT_BASIC_SMOKE_TESTS.md).

1. Chọn **Mô phỏng**. Bấm một tình huống, hoặc chọn kịch bản rồi gửi câu hỏi bất kỳ.
   Phản hồi theo kịch bản, không được suy luận từ nội dung câu hỏi.
2. **Hỏi thêm dữ kiện**: gửi lượt đầu → nhận hỏi mục đích → nhập dữ kiện → nhận phản hồi tiếp.
3. Bấm `[C1]` hoặc thẻ nguồn để đọc quote. Desktop mở nguồn cạnh hội thoại và vẫn gõ được;
   mobile dùng dialog giữ focus. Escape đóng nguồn; khi đang mở dialog khác thì Escape chỉ đóng dialog đó.
4. **Ngữ cảnh**: chọn loại hình, phương pháp thuế, ngành nghề, ngày áp dụng;
   dữ kiện này được gửi trong ChatRequest sau khi bấm áp dụng; đóng/hủy bỏ thay đổi chưa áp dụng.
   Mock không diễn giải pháp luật.
5. **Đúng / Hữu ích** lưu một thao tác. **Cần xem lại** mở phần ghi chú.
   Nút Lịch sử đọc lại phiên qua HTTP. Phiên mới chỉ được ghi vào danh sách sau câu hỏi đầu tiên.
6. **Kết quả cũ**: mở một trong5 ca baseline đã lưu; readonly, có nguồn/provenance và ghi chú lỗi đã biết.
   Output003/045 cố ý giữ kết luận cũ có vấn đề để xem/debug, không coi là đáp án đúng hiện tại.
7. Thử **Chưa đủ nguồn / Ngoài phạm vi / Cần chuyên gia / Lỗi hết thời gian / Phản hồi chậm / Token hết hạn**.

Mô phỏng lưu hội thoại/feedback trong RAM của gateway, mất khi restart. Browser chỉ lưu tối đa30
tham chiếu phiên + ngữ cảnh trong localStorage; chọn lại phiên đọc qua gateway, không giả dựng lịch sử
khi server đã mất dữ liệu. Danh sách phiên chỉ của trình duyệt này; backend không có API liệt kê mọi phiên.
Trên điện thoại bấm biểu tượng hội thoại ở thanh đầu để mở danh sách phiên.

Nguồn replay được xuất bởi `devtools/export_ui_replays.py` từ baseline25 và vàng, có SHA256.
Exporter không ghi đè tệp đã có và không thay nguồn cũ. Chế độ replay không hỗ trợ gửi câu hỏi/feedback mới.
UI chỉ render text, không chèn HTML từ answer/question/quote. Chẩn đoán hiển thị request/response thực,
trace_id và thời gian đợi đo phía UI; không dựng phí/token/node timing không có trong API.

## Phát triển và kiểm thử

Hai terminal, tại `AI_service` và `AI_service/test_ui`:

```powershell
# Terminal1 — gateway, không bật live
$env:AI_TEST_UI_ALLOW_LIVE='0'
.venv/Scripts/python.exe -m uvicorn devtools.ui_gateway:app --host 127.0.0.1 --port 8010
# Terminal2 — UI hot reload ở http://127.0.0.1:5174
npm ci --no-fund
npm run dev
```

```powershell
# Tại test_ui
npm run build
npm test
npm run format
# Khi bản build đã được gateway phục vụ ở8010, kiểm tra thêm bản build:
node scripts/smoke_preview.mjs
# Tại AI_service, cần PostgreSQL ai_test cho integration
.venv/Scripts/python.exe -X utf8 -m pytest tests/unit/test_ui_gateway.py tests/integration/test_ui_gateway_chat.py -q
.venv/Scripts/ruff.exe check devtools tests/unit/test_ui_gateway.py tests/integration/test_ui_gateway_chat.py
```

Playwright dùng Microsoft Edge đã có trên Windows (`channel: msedge`), chặn browser request ra ngoài
loopback. Tự khởi động gateway tắt live và Vite nếu chưa chạy; config kiểm tra lại trạng thái live tắt.
Integration dùng API chat/JWT/DB test thật, với LLM/JEV/embedding giả; HTTP upstream được chuyển tới
ASGI test, không đi qua mạng tới provider. Không chạy model thật khi kiểm thử.

## Đường nối API thật — đã chuẩn bị, hiện tắt

Gateway chỉ chuyển POST chat, GET history và POST feedback tới AI Service ở loopback.
`OPENROUTER_API_KEY` phải là API key thông thường dùng cho inference. Management/Provisioning key
có thể đọc thông tin khóa/số dư nhưng không gọi được model; không dùng loại đó để chat.
Không chuyển route tài liệu/ingest/admin/expert-review. JWT ký ở server từ cấu hình AI Service,
browser không nhận JWT hoặc key OpenRouter. Mỗi request chuyển đúng một lần, không retry/fallback.
Origin ngoài localhost bị chặn; không bind0.0.0.0 hoặc đưa gateway này lên public.

Sau khi người dùng cho phép API trả phí: chạy AI Service rồi mở gateway bằng
`.\scripts\start_test_ui.ps1 -Live -Background` và chọn **API thật** trên UI8010.
Lệnh mặc định không có `-Live` vẫn khóa model, kể cả khi shell có sẵn cờ bật.
Nếu8010 đã có gateway đang chạy, dừng đúng gateway đó trước khi mở lại với chế độ mới.
Mở gateway không tự gửi câu hỏi; chỉ thao tác gửi trong chế độ API thật mới gọi provider.
Upstream có thể cấu hình bằng `AI_TEST_UI_UPSTREAM`, chỉ chấp nhận HTTP loopback origin.
Chế độ baseline/JEV theo cấu hình backend, không có cờ tùy ý trong request FE.
Phiên thật bắt buộc `ui-test-UUID` để tách dữ liệu thử. Chat thật sẽ ghi session/message/trace/feedback
qua API hiện có; không viết corpus. Không dùng UI để chứng minh chất lượng model hoặc thay phép đối chứng.

Frontend đợi tối đa110s; gateway100s. Timeout chỉ kết thúc chờ, backend có thể vẫn xử lý;
kiểm tra lịch sử trước khi gửi lại. API hiện không streaming.
Độ trễ local reranker và các việc đo/tối ưu/RAGAS vẫn nằm ở backlog kế hoạch.
