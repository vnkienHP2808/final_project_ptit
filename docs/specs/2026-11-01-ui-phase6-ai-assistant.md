# Đợt 6: Trợ lý AI trong platform

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux` · **Duyệt:** người dùng duyệt trước (tối 01/11/2026).

**Nguồn:**
- Hợp đồng API: `AI_service/docs/integration/PLATFORM_API_CONTRACT.md`. Đọc P0.3 Header, P0.4 Timeout, P0.7 mã lỗi, P1 Chat; FE gọi `/api/ai/**` qua proxy Java.
- Giao diện: `docs/design-system-export/components/ai/*` (nhóm `ai`, Đợt 1 chưa chuyển) và `docs/design-system-export/ui_kits/web-app/{assistant,ai}.jsx` (`AssistantScreen`, `ContextualAIPanel`).
- Code tham khảo: `AI_service/test_ui/src`, giao diện thử nghiệm đang gọi trực tiếp AI. Có thể lấy logic hiển thị câu trả lời, trích dẫn và hỏi lại, nhưng không lấy cách gọi API.

## 1. Mục tiêu
- **Trang Trợ lý** `/assistant`:
  - Hiện cho mọi role (nhóm quyền `chat` là `*`).
  - Mục menu "Trợ lý thuế" có icon `robot`, `ai: true` (icon cyan), nằm ở nhóm đầu ngay dưới Trang chủ, theo `shell.jsx`.
- **Panel phải** (`ContextualAIPanel`): mở từ nút "Hỏi trợ lý" trong TopBar, rộng `--layout-ai-panel-w` (400 px). Dùng chung phần lõi hội thoại với trang Trợ lý.
- **Commit:** `Hoàn thiện Trang Trợ lý AI`.

## 2. Chuyển nhóm component `ai` sang TypeScript
- Chuyển `AIMessage`, `AIPanel`, `AISuggestion`, `CalculationCard`, `CitationList`, `ClarificationCard`, `Composer`, `ContextChip`, `LimitationNote` cùng `ai.css` sang `design-system/ai/`.
- Cách làm giống Đợt 1: giữ DOM và class `sb-*`, kiểu lấy từ `.d.ts`.
- Màu cyan chỉ dùng cho AI.

## 3. Lớp gọi API (`src/shared/services/ai.service.ts`)
Dùng `http.service` sẵn có: baseURL `VITE_BACKEND_URL`, interceptor JWT và làm mới token.

| Hàm | Gọi | Ghi chú |
|---|---|---|
| `sendChat(body, idempotencyKey)` | `POST /ai/chat` | Header `Idempotency-Key`: UUID mới mỗi lần bấm gửi (`crypto.randomUUID()`). Timeout **65 s**. Không tự gửi lại |
| `listSessions(page, size=20)` | `GET /ai/chat/sessions` | Thanh lịch sử phiên |
| `getSession(sessionId)` | `GET /ai/chat/{session_id}` | Tải lại hội thoại |
| `sendFeedback(sessionId, messageId, body)` | `POST /ai/chat/{session_id}/messages/{message_id}/feedback` | Nút đúng/sai |
| `listProducts(q)` | `GET /ai/chat/products` | Chọn tối đa 3 sản phẩm làm ngữ cảnh |

- Kiểu dữ liệu đặt ở `src/shared/types/ai.type.ts`, chép đúng tên trường snake_case của hợp đồng (`ChatRequest`, `ChatResponse`, `Citation`, `ChatSessionSummary`…).
- **Hết giờ (65 s) hoặc 504:**
  - hiện `LimitationNote` "Câu hỏi đang được xử lý lâu hơn bình thường";
  - sau 5 s gọi `getSession` để lấy câu trả lời nếu đã lưu.
- **409 `request_in_progress`:** báo đang xử lý, không gửi lại.
- **Lỗi có `code`** (P0.7): hiện câu tiếng Việt theo bảng ánh xạ trong `ai-errors.ts`. Mã lạ thì hiện `detail` của server nếu là chuỗi, không thì dùng câu chung.
- **Backend chưa có proxy** (404 ở `/api/ai/**`): trang hiện `StateView kind='offline'` "Trợ lý AI chưa sẵn sàng", không vỡ trang.

## 4. Giao diện trang Trợ lý
Bố cục theo `AssistantScreen`:
- **Trái:** danh sách phiên (tiêu đề, trích đoạn, thời gian tương đối bằng `DateText mode='relative'`), nút "Cuộc trò chuyện mới", phân trang tải thêm.
- **Giữa:** luồng tin nhắn.
  - Tin người dùng là bong bóng phải.
  - Tin AI dùng `AIMessage`, gồm `answer`, `CitationList` từ `citations` (nhãn `[C1]` trong câu trả lời bấm được để mở trích dẫn trong `SidePanel`), `caveats` hiển thị bằng `LimitationNote`, và nhãn trạng thái `StatusBadge kind='ai'`.
  - Với `needs_clarification`: `ClarificationCard` hiện `clarification` cùng các nút từ `clarification_options`. Bấm một lựa chọn thì gửi câu tiếp theo trong cùng phiên.
  - Nút "Đúng / Sai" gửi feedback.
- **Dưới:** `Composer`.
  - Enter gửi, Shift+Enter xuống dòng; nút gửi bị khóa khi đang chờ.
  - Chip ngữ cảnh (`ContextChip`): loại hình doanh nghiệp, ngành (lấy từ trang Doanh nghiệp nếu có), sản phẩm đã chọn (tối đa 3, chọn bằng `Combobox` gọi `listProducts`).
- **Phiên:** `session_id` là UUID do FE tạo khi bấm "Cuộc trò chuyện mới". Phiên đang mở lưu ở URL `?session=` để F5 vẫn còn.

## 5. Kiểm thử
- **Test service** (mock axios): đúng đường dẫn; mỗi lần gửi có `Idempotency-Key` mới; timeout 65 s; không tự gửi lại.
- **Test component:**
  - gửi câu hỏi hiện bong bóng chờ, rồi hiện câu trả lời kèm trích dẫn;
  - `needs_clarification` hiện các lựa chọn; bấm lựa chọn gửi tiếp cùng `session_id`;
  - lỗi 409 và 504 hiện thông báo đúng, không gửi lại;
  - 404 proxy hiện trạng thái "chưa sẵn sàng";
  - feedback gọi đúng `message_id`;
  - đang chờ thì không gửi được câu thứ hai.
- **Test port nhóm `ai`:** mỗi component render với props mẫu trong `.prompt.md`.
- **Ảnh đối chiếu:** dùng API giả, lấy câu trả lời mẫu thật trong hợp đồng (ví dụ `answered` và `needs_clarification`).
- **Chưa kiểm được:** proxy Java nằm ở nhánh `feat/platform-api-contract` của nhóm platform, chưa có trong nhánh này. Ghi rõ trong NOTES.

## 6. Ngoài phạm vi
- Màn duyệt câu trả lời của chuyên gia, quản lý kho luật, cảnh báo thuế (P2/P3 của hợp đồng): làm sau nếu người dùng yêu cầu.
- Sửa backend Java hoặc AI service.
