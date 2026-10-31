# Spec: Hợp đồng tích hợp platform ↔ AI service (phía AI)

Ngày: 28/10/2026 · Trạng thái: chờ duyệt bản viết · Phạm vi code: chỉ `AI_service`

## 1. Mục tiêu

Chốt hợp đồng để nhóm platform (Java BE, FE) ghép với AI service theo kiến trúc **Java làm cổng proxy**: FE chỉ gọi Java; Java xác thực người dùng, ký JWT nội bộ và gọi AI trong mạng nội bộ; AI gọi lại Java qua callback khi job nền kết thúc.

Phía AI làm: phân quyền theo role cho mọi endpoint, siết quyền sở hữu chat, idempotency và khóa phiên chat, API mới cho sidebar/hàng đợi chuyên gia/đối soát job, hợp đồng callback, compose overlay, OpenAPI và tài liệu bàn giao. **Nhóm platform tự sửa Java/SQL/FE** theo tài liệu này.

### Tiêu chí đạt

1. Mọi route `/ai/**` có policy role; không route nào chạy khi thiếu JWT (trừ `/health`, `/ready`).
2. Người dùng chỉ đọc được phiên chat của mình; chuyên gia chỉ đọc thêm phiên có tin nhắn chờ duyệt.
3. Gửi lại cùng `Idempotency-Key` không chạy lại pipeline và không tính phí lần hai.
4. Job kết thúc luôn được Java biết: qua callback (retry tới khoảng 10 phút) hoặc qua polling đối soát.
5. Script giả lập Java chạy trọn các luồng chat, duyệt, kho luật và job bằng JWT ký theo role mẫu, không gọi model trả phí.

### Ngoài phạm vi

- Code Java/FE/SQL platform; giao diện (chờ design system).
- Xây Luồng 2 (cảnh báo thuế) và Luồng 3 (dự báo): hiện là khung rỗng; spec này chỉ chốt policy role và hợp đồng job/callback để dùng lại khi xây.
- Bảng outbox cho callback; chat streaming (SSE).

## 2. Hiện trạng đã rà (28/10)

| Hạng mục | Có sẵn | Thiếu |
|---|---|---|
| Xác thực | `app/auth.py`: JWT HS256, `iss=spring-boot`, `sub`, `roles`; `main.py` áp cho mọi router; `validate_settings` chặn secret yếu ngoài development | Không có kiểm tra role ở đâu |
| Chat | `chat_sessions.user_id`, `check_owner()` | `check_owner` bỏ qua khi một phía `None`; không có danh sách phiên; `expert-review` nhận `reviewer_id` từ body |
| Thông tin doanh nghiệp | `ErpReader.company_context()` đọc `company_info` qua `ai_reader` (đã có quyền SELECT trong `002_ai_inputs.sql`) | — |
| Job | Redis Stream + worker; handler thật: `document_ingestion`, `system_probe` | `tax_scan`, `forecast` trả `HANDLER_NOT_IMPLEMENTED`; `ai_jobs` không có người tạo |
| Callback | `notify_backend`: `{job_id,status,result,trace_id}`, JWT `iss=ai-service`, `aud=spring-boot`, 3 lần thử trong ~3 giây | Không có `event_id`; hết lượt thử thì chỉ ghi `CALLBACK_FAILED` |
| Lỗi HTTP | `application_error_handler` trả `{"detail"}` | Không có `code` máy đọc |
| UI test | Ký JWT `sub="ai-test-ui"` | — |

## 3. Danh tính và phân quyền

### 3.1 JWT Java ký cho mỗi request proxy

| Claim | Giá trị |
|---|---|
| `iss` | `spring-boot` |
| `sub` | `users.id` của người đăng nhập (chuỗi số) |
| `roles` | Mã role Java, ví dụ `["ACCOUNTANT"]` |
| `iat`, `exp` | Hạn 5 phút, ký mới mỗi request; không chuyển tiếp access token của FE |

HS256 với `INTERNAL_JWT_SECRET` (≥ 32 byte, qua biến môi trường hai bên).

### 3.2 Chủ thể

- **Người dùng**: `sub` là số. Chỉ loại này được tạo/đọc chat của mình và thao tác ghi.
- **Tài khoản dịch vụ**: `sub` không phải số (ví dụ `ai-test-ui`). Chỉ được chấp nhận khi `ALLOW_SERVICE_PRINCIPALS=true` (mặc định `true` khi `APP_ENV=development`, `false` ở môi trường khác); không có quyền ghi kho luật, không duyệt chat.

### 3.3 Sở hữu phiên chat (thay `check_owner`)

| Người gọi \ Chủ phiên | Người dùng A | Tài khoản dịch vụ |
|---|---|---|
| Người dùng A | Được | 403 |
| Người dùng B | 403 (trừ ngoại lệ dưới) | 403 |
| Tài khoản dịch vụ | 403 | Được |

Ngoại lệ: `TAX_REVIEWER`/`OWNER` được đọc phiên có ít nhất một tin nhắn `needs_expert` hoặc `review_status ∈ {pending, approved, rejected}` (để duyệt và xem lại kết quả duyệt). Phiên cũ có `user_id = NULL` được coi là của tài khoản dịch vụ.

### 3.4 Ma trận role

Cấu hình bằng `AI_ROLE_POLICY` (JSON, nhóm → danh sách role), giá trị mặc định dưới đây. Code dùng `require_policy("<nhóm>")`; test bảo đảm mọi route gắn đúng một nhóm.

| Nhóm | Endpoint | Role mặc định |
|---|---|---|
| `chat` | `POST /ai/chat`, `GET /ai/chat/sessions`, `GET /ai/chat/{id}`, feedback, `GET /ai/chat/products` | Mọi người dùng (`*`) |
| `chat_review` | `GET /ai/chat/review-queue`, `POST /ai/chat/{id}/expert-review` | `TAX_REVIEWER`, `OWNER` |
| `legal_read` | Đọc kho luật | `*` |
| `legal_write` | Ghi kho luật | `TAX_REVIEWER`, `OWNER` |
| `tax` | `/ai/tax/**`, `/ai/alerts/**` | `ACCOUNTANT`, `OWNER` |
| `forecast` | `/ai/forecast/**`, `/ai/suggestions/**` | `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER` |
| `jobs` | `GET /ai/jobs/{id}`, `GET /ai/jobs` | `*`, kèm điều kiện: chỉ job do mình tạo, trừ `OWNER` thấy tất cả |
| `admin_usage` | `GET /ai/admin/usage` | `OWNER` |

`*` nghĩa là mọi chủ thể đã xác thực (người dùng, hoặc tài khoản dịch vụ khi được phép). Spec kho luật dùng `LEGAL_ADMIN_ROLES`; hai cấu hình được hợp nhất vào `AI_ROLE_POLICY` (nhóm `legal_write`) khi triển khai.

## 4. Hợp đồng chat

### 4.1 `POST /ai/chat`

Request (giữ schema `ChatRequest`):

| Trường | Ghi chú |
|---|---|
| `session_id` | FE tạo UUID cho cuộc chat mới; AI tạo phiên ở tin nhắn đầu, chủ sở hữu theo JWT |
| `question` | 1–8.000 ký tự |
| `product_ids` | ≤ 3, gửi sau khi người dùng chọn ở picker |
| `as_of_date` | Tùy chọn |
| `company_context` | Không cần gửi; AI đọc `company_info` từ ERP. Giữ cho tương thích |

Header `Idempotency-Key` (UUID mỗi lần bấm gửi; bắt buộc với người dùng, thiếu → 422 `invalid_input`; tài khoản dịch vụ được miễn):
- Lưu khóa theo `(chủ thể, key)` cùng `message_id` kết quả, giữ 24 giờ.
- Trùng key đã xong → trả lại response đã lưu, không gọi pipeline.
- Trùng key đang chạy → 409 `request_in_progress`.
- Cùng key nhưng nội dung request khác → 422 `idempotency_key_reused`.

Khóa phiên: một phiên chỉ xử lý một câu tại một thời điểm; câu khác đến khi đang chạy → 409 `session_busy`. Khóa có thời hạn (deadline chat + biên an toàn) để không kẹt khi tiến trình chết.

Timeout phía Java: connect 5 giây, read 65 giây, không tự retry. Hết giờ chờ thì FE báo đang xử lý lâu và tải lại lịch sử sau; AI vẫn lưu kết quả nếu chạy xong trong deadline 55 giây.

### 4.2 Response và cách FE xử lý

| `status` | Hiển thị |
|---|---|
| `answered` | `answer` với nhãn `[C#]`, `citations` (số hiệu, Điều/Khoản, `quote`), `caveats` |
| `needs_clarification` | `clarification`; nếu `product_resolution.status="ambiguous"` hiện picker từ `candidates`, câu sau gửi `product_ids` |
| `insufficient_evidence`, `out_of_scope` | `answer` như thông báo |
| `error` | Thông báo theo `error_code`, nút thử lại với `Idempotency-Key` mới |

- `needs_expert=true` → huy hiệu "Đang chờ chuyên gia xác nhận".
- `message_id` dùng cho feedback/duyệt; `trace_id` chỉ để tra lỗi.
- `confidence`, `citation_check` là trường nội bộ, FE không hiển thị.
- Lỗi nghiệp vụ trong pipeline giữ HTTP 200 với `status="error"` vì đã được lưu vào lịch sử.

### 4.3 Endpoint khác

| Endpoint | Nội dung |
|---|---|
| `GET /ai/chat/sessions?page=&size=` (mới) | Phiên của người gọi: `id`, `title`, `status`, `updated_at`, `last_message_excerpt` (≤ 200 ký tự); mới nhất trước; `size` ≤ 50 |
| `GET /ai/chat/{session_id}` | Lịch sử như hiện tại, áp quy tắc 3.3 |
| `POST /ai/chat/{sid}/messages/{mid}/feedback` | Như hiện tại |
| `GET /ai/chat/products` | Như hiện tại |

### 4.4 Chuyên gia duyệt

| Endpoint | Nội dung |
|---|---|
| `GET /ai/chat/review-queue?status=pending&page=&size=` (mới) | Tin nhắn `needs_expert` hoặc `review_status=pending`, cũ nhất trước; kèm câu hỏi, câu trả lời, citations, caveats, `session_id`, `asked_by` |
| `POST /ai/chat/{sid}/expert-review` | Body bỏ `reviewer_id`; người duyệt lấy từ `sub` của JWT. Giữ kiểm tra citation còn hiệu lực và quote thuộc chunk (`check_legal_basis`) |

## 5. Lỗi HTTP chung

Body: `{"code": "<mã máy đọc>", "detail": "<mô tả>"}`. `application_error_handler` thêm `code` theo loại lỗi; `HTTPException` của xác thực cũng trả `code`.

| HTTP | `code` ví dụ |
|---|---|
| 401 | `missing_token`, `invalid_token`, `token_expired` |
| 403 | `role_forbidden`, `not_session_owner`, `service_principal_forbidden` |
| 404 | `not_found` |
| 409 | `session_busy`, `request_in_progress`, `invalid_state`, `conflict` |
| 422 | `invalid_input`, `idempotency_key_reused` |
| 503 | `not_ready` |

## 6. Job nền và callback

### 6.1 Tạo và theo dõi job

- Migration thêm `ai_jobs.created_by bigint null` (từ `sub` số của JWT; tài khoản dịch vụ để `NULL`), `ai_jobs.updated_at timestamptz` (bảng hiện chỉ có `created_at/started_at/finished_at`; cập nhật mỗi lần đổi trạng thái, bản ghi cũ điền `coalesce(finished_at, started_at, created_at)`) và index `(status, updated_at)`.
- API tạo job (`document_ingestion` từ kho luật, `tax_scan`, `forecast`) trả `{job_id, status: "queued"}`.
- `GET /ai/jobs/{id}` (có) và `GET /ai/jobs?status=&job_type=&updated_after=&page=` (mới) để Java đối soát.

### 6.2 Callback

`POST {SPRING_BOOT_CALLBACK_URL}`, JWT `iss=ai-service`, `sub=ai-worker`, `aud=spring-boot`, hạn 5 phút, ký bằng `CALLBACK_JWT_SECRET` nếu đặt, ngược lại `INTERNAL_JWT_SECRET`.

```json
{
  "event_id": "uuid",
  "event_type": "job.finished",
  "job_id": "uuid",
  "job_type": "document_ingestion",
  "status": "done | partial_failed | failed",
  "result": {},
  "errors": [{"code": "...", "message": "..."}],
  "created_by": 12,
  "trace_id": "...",
  "occurred_at": "2026-10-28T10:00:00Z"
}
```

- Giữ các trường cũ (`job_id`, `status`, `result`, `trace_id`); chỉ thêm trường.
- Giao ít nhất một lần; cùng sự kiện gửi lại giữ nguyên `event_id`. Java bỏ qua `event_id` đã xử lý và trả 2xx trong 10 giây.
- Retry tối đa 6 lần, backoff 1, 2, 4, 8… giây (trần 5 phút, tổng khoảng 10 phút), chạy nền không chặn worker. Hết lượt → `CALLBACK_FAILED` trong `errors`; Java bắt qua polling 6.1.
- Sự kiện kho luật `legal.corpus_changed` (spec kho luật mục 6.2 bước 6) đi cùng kênh, `payload` gồm `document_id`, `version_id`, `action`, `related_document_ids`, `tax_types`; không có `job_id`.

### 6.3 Yêu cầu phía Java

`POST /internal/ai/callback`: không qua bộ lọc JWT người dùng; chỉ chấp nhận JWT callback (kiểm chữ ký, `iss`, `aud`, `exp`); chỉ mở trong mạng nội bộ docker.

## 7. Hạ tầng

### 7.1 Compose overlay

File `AI_service/deploy/docker-compose.platform.yml`, chạy cùng compose platform:

```
docker compose -f docker-compose.yml -f AI_service/deploy/docker-compose.platform.yml up
```

| Service | Cấu hình |
|---|---|
| `ai-postgres` | `pgvector/pgvector:pg16`, chỉ DB `ai`; không mở cổng host (dev có thể map 5434) |
| `ai-service` | Build từ `AI_service/Dockerfile`; cổng 8000 chỉ trong network (dev có thể map ra host); volume cache model |
| `ai-worker` | Cùng image, `python -m app.workers.consumer` |

- Dùng chung `redis` của platform (stream có tiền tố `ai:` qua `JOBS_STREAM`, `EVENTS_STREAM`) và `minio` của platform (bucket `legal-docs`).
- DB `erp` thật là của platform: `ERP_READ_DATABASE_URL` trỏ tới service `postgres` của platform, user `ai_reader`.
- Lý do giữ Postgres riêng: kho hiện có (280 văn bản, 14.704 chunk) nằm trên pg16; platform dùng pg15; gộp cần dump/restore hạ phiên bản.
- Chuyển dữ liệu DB `ai` hiện có sang `ai-postgres` mới bằng dump/restore là bước vận hành riêng, chỉ làm khi người dùng cho phép; không re-chunk, không re-embed.

### 7.2 Biến môi trường (chỉ tên)

| Biến | Java | AI |
|---|---|---|
| `INTERNAL_JWT_SECRET` | Ký JWT gửi AI; kiểm JWT callback khi không có secret riêng | Kiểm JWT; ký callback khi không có secret riêng |
| `CALLBACK_JWT_SECRET` (tùy chọn) | Kiểm JWT callback | Ký JWT callback |
| `AI_BASE_URL` (`http://ai-service:8000`) | Có | — |
| `SPRING_BOOT_CALLBACK_URL` (`http://backend:8080/internal/ai/callback`) | — | Có |
| `ERP_READ_DATABASE_URL` | — | Có |
| `ALLOW_SERVICE_PRINCIPALS` | — | `false` ngoài development |
| `AI_ROLE_POLICY` | — | Tùy chọn, mặc định mục 3.4 |

## 8. Tài liệu bàn giao và OpenAPI

- `AI_service/docs/integration/PLATFORM_INTEGRATION.md`: ký JWT (mẫu Java jjwt), bảng endpoint/role/timeout/retry, proxy multipart, xử lý `status`/`error_code`/`Idempotency-Key`, callback và chống trùng, polling đối soát, lệnh compose, checklist cho platform:
  1. `AiClient` + `AiProxyController` cho `/api/ai/**`;
  2. `POST /internal/ai/callback`;
  3. thêm dòng chức năng AI vào `docs/authorization-matrix.md`;
  4. gán `TAX_REVIEWER` cho tài khoản trưởng luật qua `/admin/users`;
  5. xác nhận DB erp đã chạy `002_ai_inputs.sql` (role `TAX_REVIEWER`, quyền `ai_reader`).
- `scripts/export_openapi.py` xuất `AI_service/docs/integration/openapi.json`; test so file với `app.openapi()` để không lệch. Nhóm platform tự chép sang `api-specs/`.

## 9. Thành phần code

| File | Thay đổi |
|---|---|
| `app/auth.py` | `require_policy`, phân loại chủ thể, `ALLOW_SERVICE_PRINCIPALS`, `code` trong lỗi xác thực |
| `app/config.py`, `.env.example` | `AI_ROLE_POLICY`, `ALLOW_SERVICE_PRINCIPALS`, `CALLBACK_JWT_SECRET` |
| `app/main.py`, các `api.py` | Gắn policy cho từng router/route |
| `app/modules/tax_qa/domain/chat.py` | `check_owner` theo 3.3 |
| `app/modules/tax_qa/api.py`, `application/service.py`, `chat_repository.py` | `sessions`, `review-queue`, idempotency, khóa phiên, bỏ `reviewer_id` khỏi body |
| `app/entrypoints/schemas.py` | DTO mới; `ExpertReviewRequest` bỏ `reviewer_id` |
| `app/entrypoints/errors.py`, `app/shared/errors.py` | Trường `code` |
| `app/entrypoints/jobs.py`, `app/infrastructure/messaging/jobs.py` | `created_by`, danh sách job, policy theo người tạo |
| `app/workers/callbacks.py`, `consumer.py` | Envelope mới, retry nền, secret riêng |
| `migrations/versions/0008_platform_integration.py` | `ai_jobs.created_by`, `ai_jobs.updated_at`, bảng `chat_idempotency_keys` (`principal`, `key`, `request_hash`, `message_id`, `status`, `created_at`, `expires_at`) |
| `deploy/docker-compose.platform.yml` | Mục 7.1 |
| `scripts/export_openapi.py`, `scripts/simulate_platform.py` | Mục 8, 10 |
| `docs/integration/` | Tài liệu bàn giao, `openapi.json` |

Đánh số migration: kho luật dùng `0007`, spec này `0008`; nếu triển khai theo thứ tự khác thì đổi số theo thứ tự thực tế.

## 10. Kiểm thử

Không gọi model trả phí.

Unit:
- Duyệt `app.routes`: mọi route `/ai/**` có đúng một policy; thiếu JWT → 401; bảng role 3.4 đúng (ví dụ `ACCOUNTANT` vào `forecast`, `ADMIN`/`ACCOUNTANT` vào `admin_usage` → 403).
- `check_owner`: đủ 9 ô bảng 3.3, cộng ngoại lệ người duyệt; phiên `user_id=NULL`.
- `ALLOW_SERVICE_PRINCIPALS=false` → tài khoản dịch vụ 403.
- Idempotency: trùng key xong → response cũ, pipeline không được gọi; đang chạy → 409; khác nội dung → 422. `session_busy`; khóa hết hạn được giải phóng.
- `expert-review` bỏ qua `reviewer_id` trong body, dùng `sub`.
- Body lỗi luôn có `code`.
- Callback: envelope đủ trường; `event_id` giữ nguyên khi gửi lại; lịch backoff; JWT đúng `iss`/`aud`, dùng `CALLBACK_JWT_SECRET` khi đặt.

Integration (`ai_test`, không chạy song song):
- Lưu và hết hạn idempotency key.
- `GET /ai/chat/sessions` chỉ trả phiên của người gọi.
- Hàng đợi duyệt → duyệt → người hỏi thấy tin nhắn `expert` trong lịch sử.
- `ai_jobs.created_by`, `GET /ai/jobs` lọc `updated_after`, người dùng không thấy job người khác.
- Migration 0008 upgrade/downgrade.

Giả lập Java: `scripts/simulate_platform.py` ký JWT cho `ketoan01` (`ACCOUNTANT`), một người dùng `TAX_REVIEWER`, `nhankien` (`OWNER`); chạy chat (pipeline mock/replay), duyệt, upload kho luật với server callback giả, kiểm `event_id` và polling.

Contract: test `openapi.json` khớp `app.openapi()`.

Hồi quy: lệnh trong handoff + `ruff check .`.

## 11. Tương thích và rủi ro

- UI test (`ai-test-ui`) chạy ở development nhờ `ALLOW_SERVICE_PRINCIPALS`; phải gửi `Idempotency-Key` khi là người dùng, tài khoản dịch vụ được miễn.
- Phiên cũ `user_id=NULL` chỉ còn tài khoản dịch vụ đọc được.
- `ExpertReviewRequest` bỏ `reviewer_id` là thay đổi phá vỡ với bên gọi cũ; chưa có bên gọi production nên chấp nhận, ghi trong tài liệu bàn giao.
- Callback không có outbox: nếu AI tắt giữa lúc đang retry, sự kiện có thể mất; polling đối soát là lưới an toàn.
- Mọi hành vi phía Java chỉ được xác minh bằng script giả lập cho tới khi nhóm platform tích hợp thật.
