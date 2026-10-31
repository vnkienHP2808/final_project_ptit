# Kế hoạch giao diện thử riêng cho AI

Theo chỉ đạo người dùng ngày 24/10/2026: ưu tiên khung FE để thử luồng AI; gom đo đạc,
đối chứng, tối ưu và báo cáo thực nghiệm sang backlog, chỉ chạy API trả phí khi người dùng cho tiếp tục.
Đây là nhánh công việc kiểm tra tích hợp, không phải UI sản phẩm cuối hoặc hoàn tất Giai đoạn 5.

## Trạng thái triển khai 25/10/2026

**Đã nghiệm thu UI-01→04:** build/typecheck,16 E2E đạt31,4s; axe0 lỗi phát hiện trên5 trạng thái.
Đã kiểm tra thêm mobile320px/tablet768px, quote dài qua breakpoint1200px và giữ tên phiên sau hỏi tiếp.
Bản build8010 đã mở và smoke đạt, live=false; bằng chứng `docs/verification/AI_TEST_UI_CLOSEOUT_20261025.json`.
Không còn task triển khai bắt buộc của khung UI trong đợt này; backlog thực nghiệm bên dưới vẫn hoãn.

Cập nhật sau phản hồi hình thức/UX: đã làm lại UI theo hai skill GitHub chính thức,13 E2E đạt;
xem `docs/AI_TEST_UI_DESIGN.md` và verification v2. Số9 E2E dưới đây là snapshot bản đầu.

- UI-01/02: hoàn thành app riêng, contract HTTP, 8 kịch bản mock, 5 output lịch sử có provenance,
  hội thoại/nguồn/hỏi thêm/ngữ cảnh/lịch sử/feedback/chẩn đoán và bố cục desktop/mobile.
- UI-03: hoàn thành gateway loopback, giữ JWT ở server, model thật mặc định khóa. Mock chạy HTTP
  thật; integration nối gateway tới API chat/JWT/PostgreSQL test thật với provider giả.
- UI-04: build/typecheck đạt; 9 E2E đạt53,9s, kiểm tra bổ sung mobile1 đạt23,4s;
  13 test gateway/API đạt24,42s,0 skip; Ruff đạt. Bản build ở8010 kiểm tra thành công.
- Mở bằng `scripts/start_test_ui.ps1`, hoặc thêm `-Background`; URL `http://127.0.0.1:8010`.
  Hướng dẫn đầy đủ ở `test_ui/README.md`, bằng chứng `docs/verification/AI_TEST_UI_20261025.json`.
- 0 API model trả phí; corpus, 148 artifact và mã runtime AI/dependency Python giữ nguyên hash.
  Chưa gọi model thật hoặc đo chất lượng thêm. Toàn bộ backlog phía dưới vẫn giữ lại.

## Mục tiêu và phạm vi

- Dựng app React + TypeScript + Vite riêng tại `AI_service/test_ui/`, cùng họ công nghệ với FE platform.
- Không sửa `frontend/`, backend ERP, schema hoặc thuật toán RAG/JEV chỉ để phục vụ giao diện.
- Cho phép thử gửi câu hỏi, hỏi tiếp, xem citation, xử lý thiếu dữ kiện, từ chối và lỗi.
- Giữ adapter HTTP riêng để sau này FE platform gọi lại đúng API; UI thử có thể bỏ hoặc thay bố cục.
- Trong lượt xây khung: 0 request model trả phí, không chạy benchmark, không ingest/chunk lại.

## Ba nguồn phản hồi

| Nguồn | Cách sử dụng | Giới hạn |
|---|---|---|
| Kịch bản giả lập | Mặc định; kịch bản trả lời, hỏi thêm rồi trả lời, ngoài phạm vi, thiếu nguồn, cần chuyên gia, lỗi/chờ lâu | Kiểm thử luồng và giao diện, không đánh giá nội dung model |
| Kết quả đã lưu | Chọn một ca lịch sử để xem câu hỏi/answer/citation/caveat thực tế | Là phát lại output cũ; không coi là câu trả lời mới cho câu hỏi tùy ý |
| API thật | Chuẩn bị adapter và dev gateway; mặc định chặn gọi model thật | Chỉ bật có chủ đích sau khi có ngân sách; chat tự do vẫn phát sinh phí dù không chạy benchmark |

Mỗi chế độ có nhãn nhìn thấy rõ. Không tự chuyển từ giả lập/phát lại sang gọi thật khi lỗi.
Các file output lịch sử chỉ đọc; dữ liệu demo được trích sang fixture riêng kèm provenance.

## API hiện có để nối

- `POST /ai/chat`: `session_id`, `question`, `company_context` (business_type/tax_method/industry), `as_of_date`.
- `GET /ai/chat/{session_id}`: lịch sử phiên.
- `POST /ai/chat/{session_id}/messages/{message_id}/feedback`: đánh dấu đúng/sai, ghi chú.
- Response gồm answer, citations, caveats, clarification, confidence, needs_expert, status, error_code và trace_id.
- Các route `/ai` yêu cầu JWT nội bộ. FE thử không giữ OpenRouter key hoặc JWT signing secret.
  Một dev gateway chỉ chạy loopback giữ xác thực phía server và chuyển các route cần thiết.
- API hiện trả JSON sau xử lý; UI hiển thị chờ. Streaming không thuộc bản khung đầu.
- UI ban đầu hiển thị trạng thái cần chuyên gia, chưa dựng màn phê duyệt chuyên gia/quản trị.

## Thứ tự triển khai

### UI-01 — Khung và hợp đồng dữ liệu

Tạo package riêng, type theo ChatRequest/ChatResponse, API adapter có thể thay nguồn phản hồi,
fixtures có kịch bản và một số kết quả cũ. Thư mục dự kiến:

```text
AI_service/
  test_ui/
    src/
      api/          # contract và HTTP adapter
      mocks/        # kịch bản, dữ liệu phát lại có nhãn
      features/chat/
      components/
    README.md
  devtools/         # dev gateway loopback, cấu hình gọi thật mặc định tắt
```

### UI-02 — Màn chat có thể thử được

- Danh sách phiên được tạo trong công cụ thử; tạo phiên mới, mở lại phiên đang có.
  Backend hiện không có endpoint liệt kê mọi phiên, nên không giả định đã có chức năng đó.
- Vùng hội thoại, ô nhập, gửi câu hỏi tiếp, trạng thái chờ và ngăn gửi trùng.
- Panel hồ sơ công ty và ngày áp dụng để thử điều kiện pháp lý.
- Citation bấm mở số văn bản, Điều/Khoản và quote; hiển thị caveat/hỏi bổ sung/chuyển chuyên gia.
- Xử lý đủ năm status hiện có và error_code; lỗi không tự retry làm phát sinh request trùng.
- Ngăn chẩn đoán đóng/mở: request/response, trace_id, thời gian chờ phía UI;
  không dựng số token, phí hay thời gian từng node khi API không cung cấp.

### UI-03 — Nối HTTP và lịch sử/feedback

Dùng cùng adapter để kiểm tra HTTP với dev gateway và backend/provider giả trong môi trường test riêng.
Nối lịch sử, câu hỏi nhiều lượt và feedback vào route thật, giữ xác thực nội bộ.
Gateway giới hạn đường dẫn và bind localhost; cổng gọi model thật mặc định tắt ở server.
Nếu backend/storage chưa chạy, UI báo lỗi kết nối rõ ràng. Dữ liệu thử dùng session riêng;
không ghi corpus hoặc thay đổi fixture integration để trỏ vào DB dữ liệu thật.

### UI-04 — Nghiệm thu và bàn giao khung

Build/typecheck, test các luồng chính và HTTP contract, kiểm tra trực quan trên desktop/mobile.
Đặc biệt thử hỏi thêm → trả lời, quote dài, lỗi 401, timeout, provider lỗi, cần chuyên gia,
và việc chế độ giả lập/phát lại không gọi provider thật. Có README lệnh chạy, chế độ và giới hạn.
Không coi màn chat chạy được hoặc mock pass là bằng chứng chất lượng nội dung AI.

## Backlog giữ lại cho đợt credit sau

| ID | Công việc | Đầu vào/bằng chứng giữ lại |
|---|---|---|
| EVAL-01 | Kiểm tra request/output cũ nào có thể tái sử dụng; lập số lượt gọi cần thêm | 50 ca cache, baseline25, test25 lịch sử, 6 verdict Gemini thành công; chỉ dùng đúng phạm vi/provenance |
| PERF-01 | Đánh giá và tối ưu độ trễ local reranker, GPU chưa ổn định | CPU hiện21–28s cho hai ca; giữ log các lượt trước |
| EVAL-02 | Khóa protocol cuối sau mọi sửa runtime và chọn ngân sách | Prepared protocol hiện có là snapshot trước công việc UI; kiểm tra lại source/cấu hình trước chạy |
| EVAL-03 | Đối chứng baseline/RAG+JEV cùng điều kiện, không chọn lại kết quả đẹp | Bộ50 đã dùng; kết quả chỉ có ý nghĩa mô tả, không phải holdout độc lập |
| EVAL-04 | Gemini/RAGAS chấm hai mode, giữ verdict hợp lệ và resume phần thiếu | Verdict chỉ tái sử dụng cho đúng answer/context/prompt/judge tương ứng |
| REPORT-01 | Rà nội dung còn lại, kết luận, biểu đồ/báo cáo và chuẩn bị Giai đoạn5 | Giữ cả lỗi, coverage, độ trễ và chi phí; chưa tuyên bố JEV tốt hơn |

Dự toán5–7USD trước đó là một cặp chạy mới toàn bộ, chưa phải ngân sách bắt buộc.
Không tự tiêu số dư để thử nhỏ hoặc tự bật model thật khi mở UI.
Measurement plan và toàn bộ kết quả cũ được giữ; không chấm lại những phần đã đủ điều kiện tái sử dụng.
