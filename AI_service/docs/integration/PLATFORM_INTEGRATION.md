# Tài liệu bàn giao: ghép platform (Java, FE) với AI service

Ngày: 28/10/2026 · Nguồn: spec `docs/specs/2026-10-28-platform-integration-design.md` và code thực tế. Chỗ nào code khác spec thì tài liệu này theo code và ghi chú rõ.

Nhóm platform tự sửa Java/SQL/FE. Phía AI đã làm xong: phân quyền theo role, sở hữu phiên chat, idempotency, API sidebar/hàng đợi duyệt/đối soát job, callback, compose overlay và OpenAPI.

## 0. Thay đổi phá vỡ và điều kiện trước khi chạy

1. **Migration `0007_platform_integration` phải được áp vào DB AI trước khi chạy code này** (`alembic upgrade head`). Số migration là `0007` (spec ghi `0008`; code theo `0007`, down_revision `0006`). Migration thêm `ai_jobs.created_by`, `ai_jobs.updated_at`, index `(status, updated_at)` và bảng `chat_idempotency_keys`.
2. `POST /ai/chat/{session_id}/expert-review` **bỏ qua `reviewer_id` trong body**; người duyệt luôn là `sub` của JWT. Schema `ExpertReviewRequest` không còn trường này.
3. Người dùng (`sub` là số) **bắt buộc gửi `Idempotency-Key`** trên `POST /ai/chat`; thiếu thì 422 `invalid_input`.
4. **Tài khoản dịch vụ** (`sub` không phải số) bị tắt ngoài development (`ALLOW_SERVICE_PRINCIPALS=false`, compose overlay đặt sẵn). Không dùng chúng ở production, kể cả cho polling.
5. Phiên chat cũ có `user_id = NULL` chỉ còn tài khoản dịch vụ đọc được.
6. **Migration `0008_legal_corpus_admin`** phải áp sau `0007`. `POST /ai/documents` và `/upload` giờ tạo **bản nháp**: văn bản chỉ vào chat sau `POST /ai/documents/{id}/versions/{version_id}/publish`. `replaces` của `POST /ai/documents` bắt buộc có `effective_from`. Response có thêm `version_id`.

## 1. Kiến trúc

```
FE  ->  Java  /api/ai/**           (xác thực người dùng, ký JWT nội bộ)
Java -> AI    http://ai-service:8000/ai/**
AI   -> Java  http://backend:8080/internal/ai/callback   (job nền kết thúc)
```

FE không bao giờ gọi AI trực tiếp. Cổng 8000 của AI chỉ nằm trong network docker.

## 2. Ký JWT phía Java

Mỗi request proxy Java ký một JWT mới, HS256 bằng `INTERNAL_JWT_SECRET` (từ 32 byte), `iss=spring-boot`, hạn 5 phút. Không chuyển tiếp access token của FE. `roles` là **mảng** mã role, không phải chuỗi.

```java
String token = Jwts.builder()
    .issuer("spring-boot")
    .subject(String.valueOf(user.getId()))
    .claim("roles", user.getRoles().stream().map(Role::getCode).toList())
    .issuedAt(Date.from(now))
    .expiration(Date.from(now.plusSeconds(300)))
    .signWith(Keys.hmacShaKeyFor(internalJwtSecret.getBytes(StandardCharsets.UTF_8)), Jwts.SIG.HS256)
    .compact();
```

Gửi qua header `Authorization: Bearer <token>`.

## 3. Bảng endpoint

Nhóm policy và role mặc định lấy từ `DEFAULT_ROLE_POLICY` (`app/auth.py`), khớp `EXPECTED` trong `tests/unit/test_route_policies.py`. Có thể ghi đè bằng biến `AI_ROLE_POLICY` (JSON, nhóm -> danh sách role). `*` là mọi người dùng đã xác thực. `chat_review` và `legal_write` chỉ dành cho người dùng (sub số), tài khoản dịch vụ luôn 403 `service_principal_forbidden`.

| Method | Path | Nhóm | Role mặc định | Timeout Java |
|---|---|---|---|---|
| POST | `/ai/chat` | chat | `*` | connect 5 s, read 65 s, không tự retry |
| GET | `/ai/chat/sessions` | chat | `*` | read 15 s |
| GET | `/ai/chat/products` | chat | `*` | read 15 s |
| GET | `/ai/chat/{session_id}` | chat | `*` | read 15 s |
| POST | `/ai/chat/{session_id}/messages/{message_id}/feedback` | chat | `*` | read 15 s |
| GET | `/ai/chat/review-queue` | chat_review | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/chat/{session_id}/expert-review` | chat_review | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/upload` | legal_write | `TAX_REVIEWER`, `OWNER` | read 30 s (xem mục 5) |
| GET | `/ai/documents/{document_id}/status` | legal_read | `*` | read 15 s |
| GET | `/ai/documents/{document_id}/validity` | legal_read | `*` | read 15 s |
| GET | `/ai/documents` | legal_read | `*` | read 15 s |
| GET | `/ai/documents/{document_id}` | legal_read | `*` | read 15 s |
| PATCH | `/ai/documents/{document_id}` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| DELETE | `/ai/documents/{document_id}` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/{document_id}/versions` | legal_write | `TAX_REVIEWER`, `OWNER` | read 30 s (multipart, mục 5) |
| PUT | `/ai/documents/{document_id}/relations` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/{document_id}/versions/{version_id}/publish` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/{document_id}/versions/{version_id}/reject` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/{document_id}/versions/{version_id}/restore` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/{document_id}/withdraw` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| POST | `/ai/documents/{document_id}/reinstate` | legal_write | `TAX_REVIEWER`, `OWNER` | read 15 s |
| GET | `/ai/documents/{document_id}/versions/{version_id}/preview` | legal_read | `*` | read 15 s |
| GET | `/ai/documents/{document_id}/chunks` | legal_read | `*` | read 15 s |
| GET | `/ai/admin/audit` | legal_read | `*` | read 15 s |
| POST | `/ai/tax/check` | tax | `ACCOUNTANT`, `OWNER` | read 15 s |
| POST | `/ai/tax/scan` | tax | `ACCOUNTANT`, `OWNER` | read 15 s |
| GET | `/ai/alerts` | tax | `ACCOUNTANT`, `OWNER` | read 15 s |
| POST | `/ai/alerts/{alert_id}/feedback` | tax | `ACCOUNTANT`, `OWNER` | read 15 s |
| POST | `/ai/forecast/run` | forecast | `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER` | read 15 s |
| GET | `/ai/forecast/{product_id}` | forecast | `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER` | read 15 s |
| GET | `/ai/suggestions/restock` | forecast | `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER` | read 15 s |
| GET | `/ai/suggestions/pricing` | forecast | `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER` | read 15 s |
| GET | `/ai/jobs` | jobs | `*`; chỉ job mình tạo, `OWNER` thấy tất cả | read 15 s |
| GET | `/ai/jobs/{job_id}` | jobs | `*`; chỉ job mình tạo, `OWNER` thấy tất cả (job người khác trả 404) | read 15 s |
| GET | `/ai/admin/usage` | admin_usage | `OWNER` | read 15 s |

`/health` và `/ready` không cần JWT. Mọi route `/ai/**` khác thiếu JWT trả 401 `missing_token`.

Văn bản bị thay hoặc bãi bỏ vẫn có `status="active"` (trạng thái lưu); FE đọc `effective_status` (`superseded`/`expired`) và `effective_to`. Bộ lọc `status=` của `GET /ai/documents` lọc theo trạng thái tính này trên ngày hôm nay, nhận `pending`, `in_review`, `active`, `superseded`, `expired`, `failed`, `rejected`, `withdrawn` và `not_yet_effective` (văn bản `active` có `effective_from` trong tương lai).

`GET /ai/documents/{id}/validity` trả `status` cũng là trạng thái tính (không phải trạng thái lưu): `active`, `superseded` (văn bản catalog bị thay, trước đây trả `expired`), `expired`, `not_yet_effective`, và với văn bản không vào chat: `pending`, `in_review`, `failed`, `rejected`, `withdrawn`. Java không nên coi mọi giá trị khác `active` là "hết hiệu lực".

**Khóa MinIO `legal/<uuid>/...` thuộc AI**: AI lưu file tải lên qua `/upload` và `/versions` dưới tiền tố này và xóa chúng khi xóa bản nháp. Java **không được** đăng ký (`POST /ai/documents`) hay ghi object dưới tiền tố `legal/<uuid>/`; dùng tiền tố riêng của Java.

Lưu ý hiện trạng: `tax_scan` và `forecast` mới là khung, handler trả `HANDLER_NOT_IMPLEMENTED`; `document_ingestion` là job thật.

## 4. Chat

### 4.1 Gửi tin nhắn

- FE sinh `Idempotency-Key` (UUID mới mỗi lần bấm gửi); Java chuyển nguyên header sang AI. Tối đa 100 ký tự.
- `session_id`: FE tạo UUID cho cuộc chat mới; AI tạo phiên ở tin nhắn đầu, chủ sở hữu theo `sub`.
- Khóa lưu 24 giờ theo (chủ thể, key). Gửi lại cùng key đã xong thì nhận lại response đã lưu, pipeline không chạy lại và không tính phí lần hai.
- Hết giờ chờ phía Java (read 65 s) thì FE báo đang xử lý lâu và tải lại lịch sử sau; AI vẫn lưu kết quả nếu chạy xong trong deadline 55 giây. Không tự retry.
- Lỗi nghiệp vụ trong pipeline giữ HTTP 200 với `status="error"` vì đã được lưu vào lịch sử; nút thử lại dùng `Idempotency-Key` mới.

| HTTP | `code` | Ý nghĩa |
|---|---|---|
| 409 | `session_busy` | Phiên đang xử lý câu khác (một phiên một câu mỗi lần; khóa có hạn nên không kẹt khi tiến trình chết) |
| 409 | `request_in_progress` | Cùng `Idempotency-Key` đang chạy |
| 422 | `idempotency_key_reused` | Cùng key nhưng nội dung request khác |
| 422 | `invalid_input` | Thiếu `Idempotency-Key` (người dùng), hoặc body sai |

### 4.2 `status` -> hiển thị

| `status` | Hiển thị |
|---|---|
| `answered` | `answer` với nhãn `[C#]`, `citations` (số hiệu, Điều/Khoản, `quote`), `caveats` |
| `needs_clarification` | `clarification` là câu hỏi; `answer` có thể kèm dòng "Vì …" và các lựa chọn (mỗi dòng là nguyên văn nguồn kèm `[C#]`, `citations` chứa các nguồn đó). `clarification_options` (có thể `null`) là danh sách `{choice, rate, label}` để hiện dạng nút: người dùng chọn thì gửi `choice` như câu trả lời thường. Nếu `product_resolution.status="ambiguous"` hiện picker từ `candidates`, câu sau gửi `product_ids` |
| `insufficient_evidence`, `out_of_scope` | `answer` như thông báo |
| `error` | Thông báo theo `error_code`, nút thử lại với `Idempotency-Key` mới |

- `needs_expert=true`: huy hiệu "Đang chờ chuyên gia xác nhận".
- `message_id` dùng cho feedback và duyệt; `trace_id` chỉ để tra lỗi. `confidence`, `citation_check` là trường nội bộ, FE không hiển thị.
- Picker sản phẩm: khi `product_resolution.status="ambiguous"`, FE hiện `candidates`, người dùng chọn rồi gửi câu kế tiếp kèm `product_ids` (tối đa 3). `GET /ai/chat/products` hỗ trợ tìm sản phẩm.

### 4.3 Sidebar và lịch sử

- `GET /ai/chat/sessions?page=&size=`: phiên của người gọi, mới nhất trước, `size` mặc định 20, tối đa 50. Mỗi phần tử có `id`, `title`, `status`, `updated_at`, `last_message_excerpt` (tối đa 200 ký tự).
- `GET /ai/chat/{session_id}`: lịch sử. Người dùng chỉ đọc phiên của mình. Ngoại lệ: `TAX_REVIEWER`/`OWNER` đọc được phiên có tin nhắn `needs_expert` hoặc `review_status` thuộc {pending, approved, rejected}. Vi phạm: 403 `not_session_owner`.

### 4.4 Chuyên gia duyệt

- `GET /ai/chat/review-queue?status=pending|approved|rejected&page=&size=` (mặc định `pending`, size mặc định 20, tối đa 50), cũ nhất trước, kèm câu hỏi, câu trả lời, citations, caveats, `session_id`, `asked_by`.
- `POST /ai/chat/{session_id}/expert-review`: body gồm `message_id`, `reviewed_answer`, `approved`, `reason` (bắt buộc khi từ chối), `citations`. **Không có `reviewer_id`**: người duyệt là `sub` của JWT, giá trị `reviewer_id` nếu bên gọi cũ vẫn gửi sẽ bị bỏ qua. Citation phải còn hiệu lực và quote phải thuộc chunk (`check_legal_basis`).
- Gán role `TAX_REVIEWER` cho tài khoản trưởng luật qua `/admin/users`.

## 5. Proxy multipart: `POST /ai/documents/upload`

Java chuyển nguyên `multipart/form-data` (cùng `Content-Type` có boundary) sang AI, không đọc lại hay đóng gói lại nội dung. Giới hạn kích thước phía AI: `LEGAL_UPLOAD_MAX_BYTES` (mặc định 20 MiB) → 422 `file_too_large`; file rỗng → 422 `empty_file`. AI chỉ kiểm sau khi đã parse multipart, nên **Java/ingress nên chặn `Content-Length` quá lớn từ trước**. Trường `tax_types` và `relations` là **chuỗi JSON** (mảng; mỗi phần tử của `relations` có `relation_type`, một trong `target_document_id`/`target_document_number`, `effective_from`, `affected_paths`, `note`). Cùng quy tắc cho `POST /ai/documents/{id}/versions`. Các trường form khác: `file`, `document_number`, `title`, `document_type`, `issuer`, `issued_date`, `effective_from`, `effective_to` (và `source_type` ở `/upload`). Trả về `{document_id, job_id, version_id, status: "queued"}` (bản nháp ở trạng thái `ingesting`); trạng thái xử lý lấy qua callback hoặc `GET /ai/jobs/{job_id}`. Chỉ `TAX_REVIEWER`/`OWNER` (người dùng thật).

## 6. Body lỗi

Mọi lỗi có dạng `{"code": "<mã máy đọc>", "detail": "<mô tả>"}`.

| HTTP | `code` |
|---|---|
| 401 | `missing_token`, `invalid_token`, `token_expired` |
| 403 | `role_forbidden`, `not_session_owner`, `service_principal_forbidden` |
| 404 | `not_found` |
| 409 | `session_busy`, `request_in_progress`, `invalid_state`, `conflict`, `version_not_ready`, `duplicate_file`, `pending_version_exists`, `stale_active_version`, `document_published` |
| 422 | `invalid_input`, `idempotency_key_reused`, `invalid_dates`, `invalid_relation`, `ambiguous_relation_target`, `reason_required`, `file_too_large`, `empty_file` |
| 503 | `not_ready` |

Mã của quản trị kho luật:
- 409 `version_not_ready`: công bố/từ chối phiên bản còn `ingesting`. `duplicate_file`: SHA-256 file trùng một phiên bản chưa `rejected`/`failed`; body có thêm `document_id`, `version_id` của bản trùng; cũng xảy ra khi hai upload cùng file chạy đồng thời (chỉ một cái qua). `pending_version_exists`: văn bản đã có phiên bản `ingesting`/`in_review`. `stale_active_version`: `expected_active_version_id` khác `active_version_id` hiện tại. `document_published`: xóa văn bản đã từng công bố (dùng `withdraw`).
- 422 `invalid_dates` (`effective_to <= effective_from`), `invalid_relation` (tự trỏ, vòng `replaces`, thiếu ngày, `amends` thiếu/sai path, đích không active, trùng đích), `ambiguous_relation_target` (số hiệu khớp nhiều văn bản; body có thêm `candidates`), `reason_required`, `file_too_large`, `empty_file`.
- `reject` hoặc `DELETE` bản nháp kẹt `ingesting` quá `LEGAL_INGEST_STALE_MINUTES` (mặc định 30) đánh dấu nó `failed` (`ingest_timeout`) thay vì trả 409 `version_not_ready`.
- 409 `invalid_state` khi: `POST /ai/documents/{id}/versions` lên văn bản `withdrawn` (phải `reinstate` trước); công bố phiên bản không còn chunk nháp nào; các chuyển trạng thái khác không có trong bảng. `reject` bản nháp của văn bản đã `withdrawn` được phép (văn bản vẫn `withdrawn`, chunk nháp bị xóa).
- `amends` cũ không có `affected_paths` (catalog CLI lưu như vậy) được giữ và `PUT .../relations` lưu lại được nguyên trạng, nhưng không bao giờ áp ngày kết thúc lên chunk nào. `amends` mới vẫn bắt buộc ít nhất một path.

Mã dự phòng ngoài spec mục 5 (có trong code `app/entrypoints/errors.py`): `forbidden` (403, `HTTPException` trơn không có mã riêng), `invalid_input` (HTTP 400), `method_not_allowed` (405), `http_error` (mọi `HTTPException` khác không có mã riêng), `application_error` (500, lỗi ứng dụng không phân loại). Với 422 do kiểm tra schema, `detail` là danh sách lỗi của FastAPI chứ không phải chuỗi. Java nên xử lý theo `code`, và coi mã lạ như lỗi chung theo nhóm HTTP status.

## 7. Callback `POST /internal/ai/callback`

AI gọi `SPRING_BOOT_CALLBACK_URL` (`http://backend:8080/internal/ai/callback`) khi job nền kết thúc.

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

Header đi kèm: `Authorization: Bearer <jwt>`, `X-Trace-Id`, `X-Event-Id`. `created_by` là `null` với job của tài khoản dịch vụ.

**Java phải:**
- Kiểm chữ ký HS256 (bằng `CALLBACK_JWT_SECRET` nếu đặt, ngược lại `INTERNAL_JWT_SECRET`), `iss=ai-service`, `aud=spring-boot`, `exp`. `sub=ai-worker`. Mỗi lần thử AI ký token mới (hạn 5 phút).
- Không đi qua bộ lọc JWT người dùng; endpoint chỉ mở trong mạng docker.
- Lưu `event_id` đã xử lý (bảng có unique), bỏ qua event trùng và **trả 2xx cho `event_id` đã xử lý** (không trả lỗi), trong 10 giây (timeout phía AI là 10 s).

**Giao hàng và retry:**
- Giao ít nhất một lần; mọi lần gửi lại giữ nguyên `event_id`.
- Lịch retry sau lần đầu thất bại: 10, 20, 40, 80, 160, 300 giây (tổng khoảng 10 phút, tối đa 7 lần gọi). Spec ghi 1, 2, 4, 8 giây; **code dùng lịch 10/20/40/80/160/300** (`callback_retry_delays`).
- **Mọi phản hồi không phải 2xx đều bị retry theo đủ lịch**, kể cả 4xx vĩnh viễn (ví dụ 400, 401). Không có cách báo "đừng thử lại"; trả 2xx cho event đã xử lý, và sửa lỗi cấu hình (secret, `aud`) trước khi chạy.
- Hết lượt: ghi `CALLBACK_FAILED` vào `errors` của job; Java phát hiện qua polling (mục 8).
- **Không có outbox**: nếu worker AI khởi động lại giữa lúc đang retry thì các lần thử còn lại bị mất. Polling đối soát là lưới an toàn bắt buộc.
- Sự kiện `legal.corpus_changed` được phát khi nội dung chat đọc được thay đổi (công bố, rollback, ngừng dùng/dùng lại, áp quan hệ, sửa ngày/sắc thuế văn bản đã công bố). Envelope:

```json
{
  "event_id": "uuid",
  "event_type": "legal.corpus_changed",
  "payload": {
    "document_id": "uuid",
    "version_id": "uuid | null",
    "action": "publish | restore_version | withdraw | reinstate | update_relations | update_metadata",
    "related_document_ids": ["uuid"],
    "tax_types": ["VAT"]
  },
  "trace_id": null,
  "occurred_at": "2026-10-29T10:00:00Z"
}
```

  Không có `job_id`. Cùng chữ ký, header, retry như `job.finished`. Cũng được ghi vào Redis stream `ai:events` (`type=legal.corpus_changed`). Java dùng để làm mới cache danh sách văn bản; mất sự kiện thì đọc lại `GET /ai/documents`. Phát sau commit, best-effort, không có outbox. Việc nạp tài liệu vẫn ghi thêm `legal_document.updated` lên Redis stream, không qua callback.

## 8. Đối soát bằng polling

`GET /ai/jobs?status=&job_type=&updated_after=<ISO 8601>&page=&size=` (size mặc định 50, tối đa 100), sắp theo `updated_at` tăng dần. Chu kỳ khuyến nghị 1 đến 5 phút. Response `{"items": [...], "page", "size"}`; mỗi item có `job_id`, `job_type`, `status`, `progress`, `result_summary`, `errors`, `trace_id`, `created_by`, `updated_at`, `created_at`, `started_at`, `finished_at`.

- **Ký bằng `sub` của một tài khoản `OWNER`** (thấy mọi job), hoặc của người tạo job. Tài khoản dịch vụ bị tắt ngoài development nên không dùng được.
- `updated_after` là so sánh **lớn hơn nghiêm ngặt (`>`)** và phân trang theo offset. Hệ quả: job cùng `updated_at` đúng bằng mốc sẽ bị bỏ sót, và nếu job đổi trạng thái giữa hai lần lấy trang thì có thể trùng hoặc sót. Khuyến nghị: poller tiếp tục từ `updated_at` lớn nhất đã thấy **trừ một khoảng chồng lấp nhỏ** (ví dụ 1 đến 2 phút), duyệt hết các trang, và khử trùng theo cặp `job_id + updated_at`.
- Job có `errors[].code == "CALLBACK_FAILED"` nghĩa là Java chưa nhận được callback; xử lý như event chưa nhận.

## 9. Compose

Chạy từ gốc repository:

```
docker compose -f docker-compose.yml -f AI_service/deploy/docker-compose.platform.yml up
```

Overlay thêm `ai-postgres` (`pgvector/pgvector:pg16`, DB `ai`, không mở cổng host), `ai-service` (cổng 8000 chỉ trong network), `ai-worker` (`python -m app.workers.consumer`), và thêm biến vào `backend`. Dùng chung `redis` và `minio` (bucket `legal-docs`) của platform, stream tiền tố `ai:` (`ai:jobs`, `ai:events`).

**Biến bắt buộc** (thiếu thì compose từ chối chạy): `AI_INTERNAL_JWT_SECRET`, `AI_POSTGRES_PASSWORD`, `AI_READER_PASSWORD`. Ngoài ra cần `POSTGRES_DB` (tên DB erp, dùng trong `ERP_READ_DATABASE_URL`) và `MINIO_ROOT_USER`/`MINIO_ROOT_PASSWORD` của platform. Tùy chọn: `AI_CALLBACK_JWT_SECRET`, `AI_APP_ENV` (mặc định `production`), `OPENROUTER_API_KEY`. Overlay đặt `ALLOW_SERVICE_PRINCIPALS=false`.

**Role `ai_reader` trong DB platform:**
- `db/migrations/002_ai_inputs.sql` **không tạo** role `ai_reader` và không tạo mật khẩu. Nó chỉ cấp quyền nếu role đã tồn tại: `CONNECT` trên DB hiện tại, `USAGE` trên schema `public`, `SELECT` trên `company_info, products, product_variants, categories, tax_categories, suppliers, warehouses, invoices, invoice_items, stock_movements, purchase_orders, purchase_order_items`.
- Script này cũng thêm role `TAX_REVIEWER` vào bảng `roles`, thêm cột/ràng buộc/index đầu vào cho AI (an toàn chạy lại).
- Vì vậy: tạo role `ai_reader` (LOGIN, mật khẩu riêng) trong DB platform **trước**, rồi chạy `002_ai_inputs.sql` (hoặc chạy lại nếu đã chạy trước khi có role). `AI_READER_PASSWORD` phải đúng bằng mật khẩu của role đó.

**Khởi tạo schema AI** (DB `ai-postgres` mới, trống; đây cũng là lúc áp migration 0007):

```
docker compose -f docker-compose.yml -f AI_service/deploy/docker-compose.platform.yml run --rm ai-service alembic upgrade head
```

**Model embedding**: `LOCAL_EMBEDDING_FILES_ONLY=true` nên service không tự tải model. Phải tải sẵn model vào volume `ai_models` (mount `/models`, `HF_HOME=/models`) trước khi chạy chat.

**Dữ liệu `ai` hiện có** (280 văn bản, 14.704 chunk trên pg16) chuyển sang `ai-postgres` bằng dump/restore là bước vận hành riêng, chỉ làm khi người phụ trách AI đồng ý; không re-chunk, không re-embed.

## 10. Checklist cho nhóm platform

| # | Việc | Người làm | Xác minh bằng |
|---|---|---|---|
| 1 | `AiClient` + `AiProxyController` cho `/api/ai/**`: ký JWT mới mỗi request, chuyển `Idempotency-Key` và multipart nguyên vẹn, timeout chat 5/65 s không retry | Platform BE | Gọi từng route trong bảng mục 3 với các role mẫu; thiếu role thì nhận 403 `role_forbidden` |
| 2 | `POST /internal/ai/callback`: kiểm JWT callback, bảng `event_id` unique, trả 2xx trong 10 s kể cả event trùng; poller đối soát `GET /ai/jobs` | Platform BE | Gửi cùng `event_id` hai lần, chỉ xử lý một lần; tắt callback rồi kiểm poller bắt được job `CALLBACK_FAILED` |
| 3 | Thêm các dòng chức năng AI vào `docs/authorization-matrix.md` theo mục 3 | Platform BE/Tài liệu | Rà từng dòng với `EXPECTED` trong `tests/unit/test_route_policies.py` |
| 4 | Gán `TAX_REVIEWER` cho tài khoản trưởng luật qua `/admin/users` | Platform BE/Vận hành | Tài khoản đó gọi được `GET /ai/chat/review-queue`; tài khoản thường nhận 403 |
| 5 | Xác nhận DB erp đã chạy `002_ai_inputs.sql` (role `TAX_REVIEWER`, quyền `ai_reader`); tạo role `ai_reader` trước | Vận hành DB | `SELECT 1 FROM roles WHERE code='TAX_REVIEWER'`; đăng nhập bằng `ai_reader` và `SELECT` được `company_info`; `GET /ready` của AI trả 200 |

Hành vi phía Java chỉ được kiểm bằng script giả lập cho tới khi nhóm platform tích hợp thật.

## 11. OpenAPI

Hợp đồng máy đọc nằm ở `docs/integration/openapi.json`. Sinh lại bằng `python scripts/export_openapi.py` (kiểm bằng `--check`, trả 1 khi lệch). Test `tests/unit/test_openapi_contract.py` so file với `app.openapi()`, nên đổi route thì phải chạy lại script. Nhóm platform tự chép file sang `api-specs/`.

## 12. Quy trình kho luật cho FE

Mọi thao tác ghi cần role `TAX_REVIEWER`/`OWNER` (người dùng thật). Văn bản thay/bãi bỏ vẫn `status="active"`; xem `effective_status` (`superseded`/`expired`) và `effective_to`.

| Bước | Gọi | Ghi chú |
|---|---|---|
| 1. Tải lên | `POST /ai/documents/upload` (văn bản mới) hoặc `POST /ai/documents/{id}/versions` (bản thay thế) | Trả `job_id`, `version_id`; bản nháp chưa vào chat. Mỗi văn bản một nháp chờ (409 `pending_version_exists`) |
| 2. Theo dõi | Callback `job.finished` hoặc `GET /ai/jobs/{job_id}`; chi tiết `GET /ai/documents/{id}` | Phiên bản `ingesting` chuyển `in_review` (hoặc `failed`, xem `ingest_report`) |
| 3. Xem trước | `GET /ai/documents/{id}/versions/{version_id}/preview` | Chunk nháp, cảnh báo |
| 4. Quyết định | `POST .../versions/{version_id}/publish` với `expected_active_version_id` = `active_version_id` FE đang thấy (null nếu chưa từng công bố), hoặc `POST .../reject` kèm `reason` | 409 `stale_active_version`: tải lại chi tiết rồi quyết định lại |
| 5. Hoàn tác | `POST .../versions/{version_id}/restore` (kèm `expected_active_version_id`, `reason`) | Quay về phiên bản cũ; không tự đảo quan hệ đã áp |
| 6. Ngừng dùng | `POST /ai/documents/{id}/withdraw` / `reinstate` (kèm `reason`) | Nháp của văn bản `withdrawn` phải `reinstate` trước khi công bố (hoặc `reject` nó); không tải phiên bản mới lên văn bản `withdrawn` (409 `invalid_state`) |
| 7. Sửa | `PATCH /ai/documents/{id}` (kèm `reason`), `PUT .../relations` | Văn bản đã công bố có hiệu lực ngay và phát `legal.corpus_changed` |
| 8. Xóa | `DELETE /ai/documents/{id}` | Chỉ văn bản chưa từng công bố |
| 9. Citation cũ | `GET /ai/documents/{id}/chunks?chunk_id=` | Mở chunk đã được trích dẫn dù phiên bản đã đổi |
| 10. Lịch sử | `GET /ai/admin/audit` | Lọc theo văn bản, người thao tác, hành động, ngày |

### Rủi ro đã biết

- **Ngừng dùng văn bản thay thế để lại khoảng trống**: `withdraw` văn bản B (đã `replaces`/`repeals` A) chỉ ẩn B khỏi chat; A vẫn giữ `effective_to` mà B đã đặt (rollback/withdraw không tự đảo quan hệ). Từ ngày đó chat không còn văn bản nào cho chủ đề này cho tới khi người duyệt `reinstate` B hoặc sửa `effective_to` của A (`PATCH`). FE nên cảnh báo khi withdraw văn bản có quan hệ đi.
- **`amends` không có path** (10/11 quan hệ `amends` của catalog hiện tại) được giữ để hiển thị/tra cứu chuỗi sửa đổi nhưng không kết thúc chunk nào của văn bản gốc; muốn áp ngày kết thúc theo Điều thì người duyệt khai lại quan hệ kèm `affected_paths`.

## 13. Calculator rules API (29/10/2026)

Calculator thuế TNDN bằng code đọc mức thuế và ngưỡng từ bảng `calculator_rules`. Người duyệt (`TAX_REVIEWER`/`OWNER`) quản lý các dòng luật qua `/ai/calculators/rules`. Không có trang FE cho dòng luật: chỉ khoảng 6 dòng, hiếm khi đổi, nên người phụ trách AI vận hành bằng seed/script và gọi API trực tiếp; nhóm platform không cần proxy hay làm màn hình cho các route này. Hợp đồng cho luồng chat: `docs/integration/CALCULATOR_CONTRACT.md`. Spec: `docs/specs/2026-10-29-cit-calculator-design.md`.

**Điều kiện trước khi chạy:** migration `0009_cit_calculator` (hai bảng `calculator_rules`, `calculator_rule_audit`) phải được áp sau `0008` trước khi triển khai code này, nếu không các route `/ai/calculators/rules` trả lỗi DB. Migration chỉ thêm bảng, không đụng dữ liệu cũ. Chưa áp lên DB `ai` thật (cần người dùng cho phép); sau khi áp phải chạy seed (xem `PROJECT_SYNC.md`).

| Method và đường dẫn | Policy | Ghi chú |
|---|---|---|
| `GET /ai/calculators/rules` | `legal_read` | Lọc `status` (`active`, `needs_reverification`, `retired`), `period` (năm tính thuế); không phân trang |
| `GET /ai/calculators/rules/{id}` | `legal_read` | Thêm `chunk_content` (nội dung chunk căn cứ hiện tại) và `audit` |
| `POST /ai/calculators/rules` | `legal_write` | 201. Bắt buộc `reason`, `legal_document_id`, `structure_path`, `source_quote`; `supersedes_rule_id` tùy chọn |
| `POST /ai/calculators/rules/{id}/confirm` | `legal_write` | Body `expected_updated_at`, `reason` tùy chọn |
| `POST /ai/calculators/rules/{id}/retire` | `legal_write` | Body `reason` bắt buộc |
| `POST /ai/calculators/rules/{id}/flag` | `legal_write` | Đánh dấu `needs_reverification`, `reason` bắt buộc |

Ghi chỉ dành cho **người dùng thật** (`legal_write` loại tài khoản dịch vụ); mọi ghi đều có dòng trong `calculator_rule_audit` cùng transaction. Không có DELETE.

**`validity`:** mỗi dòng trả `validity: {"ok": bool, "problems": [mã...]}`, tính trực tiếp từ DB lúc gọi (không cần sự kiện), cho năm của bộ lọc `period`, hoặc cho năm hiện tại khi không lọc. Mã: `rule_needs_reverification`, `source_version_changed`, `source_not_effective`, `source_relation_added`. Dòng `ok=false` thì calculator không ra số cho kỳ đó cho tới khi xác nhận lại.

**`confirm` và `expected_updated_at`:** Bên gọi phải gửi lại **nguyên văn** `updated_at` của lần phản hồi gần nhất (đủ micro giây và offset, ví dụ `2026-10-29T08:15:03.123456+00:00`). Giá trị bị cắt (mất micro giây) hoặc không có offset (naive) luôn cho 409 `stale_rule`. Gặp 409 `stale_rule` thì tải lại dòng rồi xác nhận lại.

**Mã lỗi** (thân `{"code","detail"}`):

| HTTP | `code` | Khi nào |
|---|---|---|
| 422 | `quote_not_found` | Tạo dòng: `source_quote` không có trong chunk `active` của phiên bản đang dùng tại `structure_path` |
| 422 | `invalid_input` | `conditions` sai schema, kỳ không hợp lệ, giá trị sai. Từ vòng sửa cuối 29/10 thêm: khóa `cit.rate.*` phải có `unit="rate"`, `0 < value < 1` và mức đó viết trong `source_quote` (`0.20` cần "20%"); các khóa CIT khác phải có `unit="none"` và `value` rỗng; `revenue_max`/`revenue_min_exclusive` của bậc phải là số tiền có trong `source_quote` của chính dòng đó. Kiểm sau bước khớp quote, nên quote không có trong văn bản vẫn là `quote_not_found` |
| 404 | `not_found` | Không có dòng |
| 409 | `quote_not_found` | Xác nhận: không chunk `active` nào khớp `source_quote` |
| 409 | `quote_ambiguous` | Xác nhận: nhiều chunk khớp |
| 409 | `rule_overlap` | Chồng kỳ với dòng `active` cùng `rule_key` (trừ khi có `supersedes_rule_id`) |
| 409 | `stale_rule` | `expected_updated_at` lệch |
| 409 | `invalid_state` | Mọi thao tác ghi (`confirm`, `retire`, `flag`) trên dòng đã `retired` |
| 401/403 | `missing_token`, `invalid_token`, `role_forbidden`... | Như các route khác |

Luật đổi mức: tạo dòng mới cho kỳ mới (có thể kèm `supersedes_rule_id` để tự đóng kỳ cũ), hỏi kỳ cũ vẫn ra mức cũ. `openapi.json` đã cập nhật.

Calculator trả `no_rule_for_period` (không ra số) khi các bậc 15%/17% của kỳ không nối liền nhau (mỗi `revenue_min_exclusive` phải bằng `revenue_max` của bậc trước, bậc đầu không có cận dưới), ví dụ khi `retire` bậc 15% mà chưa có dòng thay. Dòng 20% (`cit.rate.standard`) có cận dưới tường minh `conditions = {"revenue_min_exclusive": <VND>}` (seed: 50 tỷ), và cận đó phải bằng `revenue_max` của bậc cao nhất: `retire` hay hạ ngưỡng bậc 17% mà không đổi dòng 20% cũng cho `no_rule_for_period`. Khi tạo dòng 20%, cận dưới không kiểm theo quote của chính nó (điều khoản 20% không nêu 50 tỷ) mà đối chiếu với bậc cao nhất lúc tính; `conditions` của dòng 20% sai dạng là 422 `invalid_input`. `rule_ids` trong kết quả calculator là `id` các dòng này. Hồi quy 29/10: `tests/unit` = 2004 passed; `tests/integration` chạy từng file một (38 file, ai_test): 37 file đạt, 204 test passed, 1 file lỗi là `test_erp_schema.py` (2 failed, đã biết từ trước, ngoài AI_service); `ruff check .` sạch; `export_openapi.py --check` exit 0; bộ đánh giá offline 34/34 ca.
