# Contract API của AI service cho nhóm platform (Java)

- **Ngày:** 30/10/2026
- **Phiên bản contract:** 1.0 (thay cho phần API rải rác trong `PLATFORM_INTEGRATION.md`; tài liệu đó vẫn giữ phần compose/vận hành)
- **Nguồn:** code AI service ở commit HEAD `536de25` cộng **working tree chưa commit** (30/10/2026). Đối chiếu từng trường với `app/entrypoints/schemas.py`, `app/modules/*/api.py`, `app/entrypoints/{jobs,admin,errors}.py`, `app/auth.py`, `app/shared/errors.py`, `app/workers/{callbacks,corpus_events,consumer}.py`, `app/modules/tax_qa/application/{service,idempotency}.py`, `app/main.py`. `docs/integration/openapi.json` (OpenAPI 0.2.0) được dùng làm khung; **chỗ openapi khác code thì theo code**, có ghi chú "openapi ≠ code" tại chỗ và tổng hợp ở mục Z.
- **Người đọc:** nhóm Java (Spring Boot) làm proxy `/api/ai/**`, ký JWT nội bộ và nhận callback. Tài liệu không hướng dẫn FE.
- **Quy ước:** tên trường, endpoint, mã lỗi giữ nguyên tiếng Anh. Secret luôn viết là `<INTERNAL_JWT_SECRET>`, `<CALLBACK_JWT_SECRET>`. Trường dài trong ví dụ rút gọn bằng "…". Ví dụ chat lấy từ response thật trong `docs/verification/SUPERMARKET_FULL50_20261030/` và `docs/verification/CLARIFY_AB_20261030/V18_after/`; ví dụ ở các mục khác được dựng theo đúng schema (ghi "ví dụ dựng theo schema").

## Mục lục

- [Checklist triển khai cho nhóm Java](#checklist-triển-khai-cho-nhóm-java)
- [P0 — Nền tảng](#p0--nền-tảng)
  - P0.1 Kiến trúc proxy · P0.2 JWT nội bộ · P0.3 Header · P0.4 Timeout/retry · P0.5 Policy role · P0.6 Service principal · P0.7 Body lỗi và bảng mã lỗi · P0.8 `/health`, `/ready`
- [P1 — Chat](#p1--chat-luồng-demo-chính)
- [P2 — Job bất đồng bộ và callback](#p2--job-bất-đồng-bộ-và-callback-java-phải-tự-làm)
- [P3 — Cảnh báo thuế](#p3--cảnh-báo-thuế)
- [P4 — Kho luật (TAX_REVIEWER/OWNER)](#p4--kho-luật-cho-tax_reviewerowner)
- [P5 — Duyệt chuyên gia](#p5--duyệt-chuyên-gia)
- [P6 — Dự báo và gợi ý](#p6--dự-báo-và-gợi-ý)
- [P7 — Không bắt buộc](#p7--không-bắt-buộc)
- [Z. Chỗ openapi.json khác code và điểm chưa chắc](#z-chỗ-openapijson-khác-code-và-điểm-chưa-chắc)
- [Thay đổi phá vỡ so với bản trước](#thay-đổi-phá-vỡ-so-với-bản-trước)
- [Điều kiện môi trường](#điều-kiện-môi-trường)

## Checklist triển khai cho nhóm Java

Làm theo thứ tự từ trên xuống. Một dòng xong khi đạt cột "Tiêu chí xong".

| # | Ưu tiên | Việc | Endpoint | Tiêu chí xong |
|---|---|---|---|---|
| 1 | P0 | `AiClient` ký JWT HS256 mới cho mỗi request (`iss=spring-boot`, `sub`=users.id dạng chuỗi số, `roles`=mảng mã role, `exp`, `iat` lùi 30 s, **không** `aud`) | mọi `/ai/**` | Gọi `GET /ai/jobs` bằng token hợp lệ được 200; bỏ header được 401 `missing_token`; token hết hạn được 401 `token_expired` |
| 2 | P0 | `AiProxyController` `/api/ai/**` → `/ai/**`, chuyển body/query nguyên vẹn, trả nguyên status + body JSON của AI | mọi `/ai/**` | Một lỗi 409/422 của AI tới FE với đúng `code`, `detail` (và các khoá thêm như `candidates`) |
| 3 | P0 | Timeout theo bảng P0.4 (chat read > 60 s), không tự retry POST | mọi `/ai/**` | Chat chạy 50 s vẫn nhận được response; Java không gửi lại POST khi timeout |
| 4 | P0 | Ánh xạ body lỗi theo bảng P0.7; mã lạ xử lý theo nhóm HTTP | mọi `/ai/**` | Có test cho 401/403/404/409/422/503 |
| 5 | P0 | Health check trỏ `/health` (liveness) và `/ready` (readiness) | `GET /health`, `GET /ready` | Không gửi JWT; `/ready` 503 thì chưa định tuyến chat |
| 6 | P1 | Proxy chat: chuyển `Idempotency-Key` từ FE, lưu `message_id`/`trace_id`/`status` vào log | `POST /ai/chat` | Gửi lại cùng key nhận lại đúng response cũ; key thiếu được 422 `invalid_input` |
| 7 | P1 | Proxy sidebar, lịch sử, feedback, danh mục sản phẩm | `GET /ai/chat/sessions`, `GET /ai/chat/{session_id}`, `POST /ai/chat/{session_id}/messages/{message_id}/feedback`, `GET /ai/chat/products` | Người dùng A đọc phiên của B được 403 `not_session_owner` |
| 8 | P2 | Implement `POST /internal/ai/callback`: kiểm JWT callback, bảng `event_id` unique, trả 2xx trong 10 s | callback | Gửi cùng `event_id` hai lần chỉ xử lý một lần, cả hai lần trả 2xx |
| 9 | P2 | Poller đối soát `GET /ai/jobs?updated_after=` ký bằng `sub` của một tài khoản `OWNER` | `GET /ai/jobs`, `GET /ai/jobs/{job_id}` | Tắt callback, poller vẫn thấy job kết thúc và job có `errors[].code="CALLBACK_FAILED"` |
| 10 | P3 | Proxy cảnh báo thuế (hiện là khung) | `POST /ai/tax/check`, `POST /ai/tax/scan`, `GET /ai/alerts`, `POST /ai/alerts/{alert_id}/feedback` | Role `ACCOUNTANT`/`OWNER` được 200; role khác 403 `role_forbidden` |
| 11 | P4 | Proxy kho luật: multipart nguyên vẹn, `tax_types`/`relations` là chuỗi JSON; các lệnh ghi chỉ cho người dùng thật | 18 endpoint mục P4: `POST /ai/documents/upload`, `POST /ai/documents`, `GET …/{document_id}/status`, `GET /ai/documents`, `GET /ai/documents/{document_id}`, `GET …/versions/{version_id}/preview`, `GET …/chunks`, `GET …/validity`, `POST …/versions`, `POST …/versions/{version_id}/publish`, `…/reject`, `…/restore`, `POST …/withdraw`, `POST …/reinstate`, `PATCH /ai/documents/{document_id}`, `PUT …/relations`, `DELETE /ai/documents/{document_id}`, `GET /ai/admin/audit` | Upload → callback `job.finished` → preview → publish chạy hết vòng; publish với `expected_active_version_id` cũ được 409 `stale_active_version` |
| 12 | P4 | Nhận `legal.corpus_changed` để làm mới cache danh sách văn bản | callback | Publish một văn bản thì Java nhận event với `payload.action="publish"` |
| 13 | P5 | Proxy hàng đợi duyệt và quyết định duyệt | `GET /ai/chat/review-queue`, `POST /ai/chat/{session_id}/expert-review` | `TAX_REVIEWER` duyệt được; người dùng thường 403 `role_forbidden` |
| 14 | P6 | Proxy dự báo/gợi ý (hiện là khung) | `POST /ai/forecast/run`, `GET /ai/forecast/{product_id}`, `GET /ai/suggestions/restock`, `GET /ai/suggestions/pricing` | Role `WAREHOUSE_STAFF`/`ACCOUNTANT`/`OWNER` được 200 |
| 15 | P7 | (Tuỳ chọn) trang thống kê token cho `OWNER` | `GET /ai/admin/usage` | `OWNER` được 200, role khác 403 |
| — | P7 | Calculator rules: **không cần proxy, không có màn hình** | `/ai/calculators/rules*` | Không làm |

---

## P0 — Nền tảng

> **Vì sao ưu tiên:** mọi endpoint khác đều cần JWT, header, timeout và cách đọc lỗi này; làm sai ở đây thì không gọi được gì.

### P0.1 Kiến trúc proxy

```
FE  ──HTTPS──>  Java  /api/ai/**                (xác thực người dùng của platform, kiểm quyền thô)
Java ──HTTP──>  AI    http://ai-service:8000/ai/**   (JWT nội bộ HS256, ký mới cho từng request)
AI  ──HTTP──>   Java  http://backend:8080/internal/ai/callback   (job.finished, legal.corpus_changed)
```

- FE không bao giờ gọi AI trực tiếp; cổng 8000 của AI chỉ mở trong network docker. Java đặt base URL AI bằng biến `AI_BASE_URL` (tên trong compose overlay).
- Quy tắc ánh xạ: `<METHOD> /api/ai/<phần còn lại>` → `<METHOD> /ai/<phần còn lại>`, giữ nguyên query string và body. Ví dụ `GET /api/ai/chat/sessions?page=2` → `GET /ai/chat/sessions?page=2`. Riêng `GET /api/ai/admin/audit` → `GET /ai/admin/audit`.
- `/health` và `/ready` không nằm dưới `/ai`, không cần JWT; chỉ dùng cho probe nội bộ, không cần proxy cho FE.
- Java **không** chuyển tiếp access token của FE sang AI. Java tự xác thực người dùng rồi ký JWT nội bộ (P0.2).
- AI trả JSON (`application/json; charset=utf-8`) cho mọi response trừ `DELETE /ai/documents/{document_id}` (204 không body) và lỗi 500 không phân loại (xem P0.7).
- **Định dạng datetime:** route có `response_model` (ví dụ `/ai/chat/sessions`, `/ai/documents*`, `/ai/admin/audit`, review queue) trả UTC dạng `…Z`; route trả dict thô (`/ai/jobs*`, `GET /ai/chat/{session_id}`) trả `…+00:00`; callback dùng `…Z` không có phần lẻ giây. Java parse bằng ISO-8601 có offset (`OffsetDateTime.parse`), không so chuỗi.

### P0.2 JWT nội bộ (Java → AI)

Nguồn: `app/auth.py` (`decode_internal_token`, `require_internal_jwt`), `app/config.py`.

| Claim | Bắt buộc | Kiểu | Quy tắc phía AI |
|---|---|---|---|
| `iss` | có | string | Phải bằng `INTERNAL_JWT_ISSUER` của AI (mặc định `spring-boot`). Sai: 401 `invalid_token` |
| `sub` | có | **string JSON** | `users.id` của platform dạng **chuỗi số** (ví dụ `"12"`, không phải số `12`: PyJWT 2.14 trả 401 `invalid_token` khi `sub` không phải string). Chuỗi số → **người dùng**; chuỗi khác (ví dụ `"ai-service"`) → **service principal** (P0.6) |
| `roles` | không (mặc định `[]`) | **mảng** string | Mã role của Java, ví dụ `["OWNER"]`. Không phải chuỗi phân cách dấu phẩy: gửi chuỗi hoặc mảng có phần tử không phải string → 401 `invalid_token` |
| `exp` | có | số giây epoch | Hết hạn → 401 `token_expired`. Leeway = 0 |
| `iat` | không | số giây epoch | **Có kiểm nếu gửi**: phải là số nguyên và **không được ở tương lai** so với giờ máy AI (leeway = 0); sai → 401 `invalid_token` |
| `nbf` | không | số giây epoch | Nếu gửi: chưa tới thời điểm → 401 `invalid_token` (leeway = 0) |
| `aud` | **không được gửi** | — | AI gọi `jwt.decode` không truyền audience, nên token **có** `aud` bị PyJWT từ chối → 401 `invalid_token` |
| `jti` | không | string | Nếu gửi phải là string, ngược lại 401 `invalid_token` |

- Thuật toán: chỉ `HS256`, khoá `<INTERNAL_JWT_SECRET>` (UTF-8, ≥ 32 byte; ngoài development AI từ chối khởi động nếu secret ngắn hơn 32 byte hoặc bằng `change-me`).
- **Lệch giờ (clock skew):** AI không có leeway cho `exp`/`iat`/`nbf`. Máy Java chạy nhanh hơn AI dù 1 s mà gửi `iat = now` sẽ bị 401 `invalid_token`. Java nên **lùi `iat` 30 s** (hoặc bỏ `iat`), không gửi `nbf`, và đồng bộ NTP cho cả hai container.
- Khuyến nghị hạn 5 phút, ký mới mỗi request (không cache token theo người dùng quá hạn đó).
- Header: `Authorization: Bearer <token>`. Thiếu header hoặc scheme khác `Bearer` → 401 `missing_token`.

Ví dụ payload (người dùng có id 12, role kế toán):

```json
{
  "iss": "spring-boot",
  "sub": "12",
  "roles": ["ACCOUNTANT"],
  "iat": 1793340000,
  "exp": 1793340300
}
```

Đoạn Java ký (jjwt 0.12):

```java
Instant now = Instant.now();
String token = Jwts.builder()
    .issuer("spring-boot")
    .subject(String.valueOf(user.getId()))                       // "12": chuỗi số
    .claim("roles", user.getRoles().stream().map(Role::getCode).toList())  // mảng
    .issuedAt(Date.from(now.minusSeconds(30)))                    // lùi 30 s: AI từ chối iat ở tương lai
    .expiration(Date.from(now.plusSeconds(300)))
    .signWith(Keys.hmacShaKeyFor(internalJwtSecret.getBytes(StandardCharsets.UTF_8)), Jwts.SIG.HS256)
    .compact();
request.header(HttpHeaders.AUTHORIZATION, "Bearer " + token);
```

### P0.3 Header

| Header | Chiều | Bắt buộc | Ghi chú |
|---|---|---|---|
| `Authorization: Bearer <jwt>` | Java → AI | có (mọi `/ai/**`) | P0.2 |
| `Content-Type` | Java → AI | có khi có body | `application/json` cho mọi body JSON; `multipart/form-data; boundary=…` cho `POST /ai/documents/upload` và `POST /ai/documents/{document_id}/versions` |
| `Idempotency-Key` | Java → AI | **bắt buộc** với người dùng trên `POST /ai/chat`; endpoint khác bỏ qua | Tối đa 100 ký tự. FE sinh (UUID mới mỗi lần bấm gửi), Java chuyển nguyên. Xem P1 |
| `Server-Timing` | AI → Java | chỉ `POST /ai/chat` | Dạng `chat;dur=9876.258` (ms). Dùng để log, không bắt buộc |
| `Authorization`, `X-Trace-Id`, `X-Event-Id` | AI → Java | trên callback | Xem P2 |

- **Trace id:** AI **không đọc** header trace nào từ Java (không có `X-Trace-Id`/`traceparent` ở chiều vào). Mã tra lỗi là trường `trace_id` trong body response chat và job; Java nên log trường này cùng `message_id`/`job_id`.

### P0.4 Timeout và retry khuyến nghị

Nguồn: `chat_deadline_seconds = 55` (`app/config.py`), khoá phiên = 55 + `chat_session_lock_margin_seconds` (15) = 70 s (`app/bootstrap.py`), timeout gọi callback 10 s (`app/workers/callbacks.py`).

| Nhóm | Connect | Read | Retry tự động |
|---|---|---|---|
| `POST /ai/chat` | 5 s | **65 s** (phải > 60 s vì pipeline có hạn 55 s, cộng lưu DB) | **Không.** Hết giờ thì FE báo "đang xử lý lâu" và tải lại `GET /ai/chat/{session_id}` sau. Gửi lại cùng `Idempotency-Key` là an toàn (nhận response đã lưu hoặc 409 `request_in_progress`) nhưng không để thư viện HTTP tự làm |
| Upload multipart (`/ai/documents/upload`, `/ai/documents/{id}/versions`) | 5 s | 60 s | Không (có thể tạo nháp trùng → 409 `duplicate_file`) |
| Mọi GET khác | 5 s | 15 s | Được retry 1 lần khi lỗi kết nối hoặc 503 |
| Mọi POST/PUT/PATCH/DELETE khác | 5 s | 15 s | Không |

### P0.5 Policy role → nhóm endpoint

Nguồn: `DEFAULT_ROLE_POLICY`, `USER_ONLY_GROUPS` trong `app/auth.py`; khớp `EXPECTED` trong `tests/unit/test_route_policies.py`. `*` = mọi principal đã xác thực (kể cả `roles: []`). AI có thể ghi đè bằng biến `AI_ROLE_POLICY` (JSON nhóm → danh sách role); bảng dưới là mặc định.

| Nhóm policy | Role Java được phép | User-only | Endpoint |
|---|---|---|---|
| `chat` | `*` | không | `POST /ai/chat`, `GET /ai/chat/sessions`, `GET /ai/chat/products`, `GET /ai/chat/{session_id}`, `POST /ai/chat/{session_id}/messages/{message_id}/feedback` |
| `chat_review` | `TAX_REVIEWER`, `OWNER` | **có** | `GET /ai/chat/review-queue`, `POST /ai/chat/{session_id}/expert-review` |
| `legal_read` | `*` | không | `GET /ai/documents`, `GET /ai/documents/{document_id}`, `…/status`, `…/validity`, `…/chunks`, `…/versions/{version_id}/preview`, `GET /ai/admin/audit`, `GET /ai/calculators/rules`, `GET /ai/calculators/rules/{rule_id}` |
| `legal_write` | `TAX_REVIEWER`, `OWNER` | **có** | `POST /ai/documents`, `POST /ai/documents/upload`, `POST …/versions`, `PATCH`/`DELETE /ai/documents/{document_id}`, `PUT …/relations`, `POST …/publish`, `…/reject`, `…/restore`, `…/withdraw`, `…/reinstate`, các `POST /ai/calculators/rules*` |
| `tax` | `ACCOUNTANT`, `OWNER` | không | `POST /ai/tax/check`, `POST /ai/tax/scan`, `GET /ai/alerts`, `POST /ai/alerts/{alert_id}/feedback` |
| `forecast` | `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER` | không | `POST /ai/forecast/run`, `GET /ai/forecast/{product_id}`, `GET /ai/suggestions/restock`, `GET /ai/suggestions/pricing` |
| `jobs` | `*` | không | `GET /ai/jobs`, `GET /ai/jobs/{job_id}` (chỉ thấy job mình tạo) |
| `jobs_all` | `OWNER` | không | Không phải route riêng: `OWNER` thấy mọi job trong `GET /ai/jobs*` |
| `admin_usage` | `OWNER` | không | `GET /ai/admin/usage` |

- Thứ tự kiểm: (1) JWT hợp lệ → (2) service principal bị tắt? → (3) nhóm user-only mà `sub` không phải số → 403 `service_principal_forbidden` → (4) role không thuộc nhóm → 403 `role_forbidden` → (5) mới đến kiểm body/query (422). Vì vậy token sai ra 401 trước lỗi schema 422. Ngoại lệ (FastAPI 0.141 `routing.py` đọc body **trước** khi chạy dependency): body JSON không parse được → 422 `invalid_input` (`detail[0].type="json_invalid"`) và multipart hỏng → 400 `invalid_input`, cả hai trả **trước** khi kiểm JWT.
- Java nên chặn sớm theo cùng bảng để FE ẩn nút, nhưng AI vẫn là nơi quyết định.

### P0.6 Service principal

- `sub` không phải chuỗi số (ví dụ `"ai-service"`) là service principal; `user_ref` của nó là `null`.
- Chỉ được dùng khi `ALLOW_SERVICE_PRINCIPALS=true`, hoặc khi biến này không đặt và `APP_ENV` thuộc `development`, `dev`, `test`, `local` (`service_principals_allowed` trong `app/config.py`). Compose overlay của platform đặt `ALLOW_SERVICE_PRINCIPALS=false`.
- Khi bị tắt: **mọi** `/ai/**` trả 403 `service_principal_forbidden`. Khi được bật: vẫn bị 403 `service_principal_forbidden` ở nhóm `chat_review`, `legal_write`.
- Hệ quả cho Java: poller đối soát job phải ký bằng `sub` của một người dùng `OWNER`, không dùng tài khoản dịch vụ.

### P0.7 Body lỗi và bảng mã lỗi

Nguồn: `app/entrypoints/errors.py`, `app/shared/errors.py`.

**Dạng chung:**

```json
{"code": "stale_active_version", "detail": "The active version is 5b7e…, not 0c1d…"}
```

- `code`: mã máy đọc, Java/FE rẽ nhánh theo trường này.
- `detail`: mô tả cho người (tiếng Anh hoặc tiếng Việt tuỳ chỗ), **không** dùng để rẽ nhánh. Với 422 do kiểm schema, `detail` là **mảng** lỗi FastAPI (`[{"type","loc","msg","input",…}]`), không phải chuỗi.
- **Khoá thêm (`extra`)**: một số lỗi có thêm khoá ở **cùng cấp** với `code`/`detail` (không lồng trong `extra`): `duplicate_file` có `document_id`, `version_id`; `ambiguous_relation_target` có `candidates`. Java chuyển nguyên body sang FE.

Ví dụ 422 schema:

```json
{
  "code": "invalid_input",
  "detail": [
    {"type": "string_too_short", "loc": ["body", "question"], "msg": "String should have at least 1 character", "input": "", "ctx": {"min_length": 1}}
  ]
}
```

Ví dụ có khoá thêm:

```json
{"code": "duplicate_file", "detail": "This file is already stored", "document_id": "6a0c…", "version_id": "93e1…"}
```

```json
{
  "code": "ambiguous_relation_target",
  "detail": "Document number 219/2013/TT-BTC matches 2 documents; send target_document_id",
  "candidates": [
    {"document_id": "1f2e…", "document_number": "219/2013/TT-BTC", "title": "Thông tư hướng dẫn …", "status": "active"},
    {"document_id": "7c9a…", "document_number": "219/2013/TT-BTC", "title": "Thông tư hướng dẫn … (bản hợp nhất)", "status": "withdrawn"}
  ]
}
```

**Bảng đầy đủ mã lỗi HTTP** (mỗi dòng có nguồn trong code):

| HTTP | `code` | Khi nào | Nguồn |
|---|---|---|---|
| 400 | `invalid_input` | `HTTPException(400, "There was an error parsing the body")` của FastAPI khi body (ví dụ multipart) không parse được; trả trước bước JWT | `errors.py` `HTTP_CODES[400]`, `fastapi/routing.py` |
| 401 | `missing_token` | Thiếu `Authorization` hoặc không phải `Bearer` | `auth.py` `require_internal_jwt` |
| 401 | `invalid_token` | Sai chữ ký/thuật toán, sai `iss`, thiếu `exp`/`iss`/`sub`, `sub` không phải string, có `aud`, `iat`/`nbf` ở tương lai, `roles` không phải mảng string | `auth.py` `decode_internal_token` (PyJWT 2.14) |
| 401 | `token_expired` | `exp` đã qua | `auth.py` `decode_internal_token` |
| 403 | `service_principal_forbidden` | Service principal bị tắt (mọi route) hoặc gọi nhóm user-only | `auth.py` |
| 403 | `role_forbidden` | Role không thuộc nhóm policy | `auth.py` `require_policy` |
| 403 | `not_session_owner` | Đọc/gửi/feedback phiên chat của người khác | `tax_qa/domain/chat.py` `check_owner` |
| 403 | `forbidden` | Mã dự phòng của `AccessDenied`/`HTTPException(403)` không có mã riêng (hiện không chỗ nào phát) | `shared/errors.py`, `errors.py` |
| 404 | `not_found` | Không có tài nguyên (phiên, tin nhắn, job, văn bản, phiên bản, dòng calculator) hoặc route không tồn tại | `NotFound`, `HTTP_CODES[404]` |
| 405 | `method_not_allowed` | Sai method trên route có thật | `HTTP_CODES[405]` |
| 409 | `conflict` | Mã mặc định của `Conflict`: duyệt một câu trả lời đã duyệt; citation của bản sửa không còn hiệu lực | `tax_qa/application/service.py`, `tax_qa/domain/chat.py` |
| 409 | `session_busy` | Phiên chat đang xử lý câu khác (khoá 70 s) | `tax_qa/application/service.py` |
| 409 | `request_in_progress` | Cùng `Idempotency-Key` đang chạy | `tax_qa/application/idempotency.py` |
| 409 | `invalid_state` | Chuyển trạng thái không hợp lệ (kho luật, calculator rule đã `retired`) | `ingestion/domain/lifecycle.py`, `ingestion/admin_service.py`, `calculators/application/rules_admin.py` |
| 409 | `version_not_ready` | Publish/reject phiên bản còn `ingesting` | `lifecycle.py` `next_version_status` |
| 409 | `duplicate_file` | SHA-256 file trùng một phiên bản đang dùng/chờ; body có `document_id`, `version_id` | `admin_service.py`, `legal_admin_uow.py` |
| 409 | `pending_version_exists` | Văn bản đã có phiên bản `ingesting`/`in_review` | `admin_service.py`, `legal_admin_uow.py` |
| 409 | `stale_active_version` | `expected_active_version_id` khác `active_version_id` hiện tại | `admin_service.py` `_expect` |
| 409 | `document_published` | Xoá văn bản đã từng công bố | `admin_service.py` `delete_draft` |
| 409 | `stale_rule` | Calculator: `expected_updated_at` lệch | `rules_admin.py` |
| 409 | `rule_overlap` | Calculator: chồng kỳ với dòng `active` cùng `rule_key` | `rules_admin.py` |
| 409 | `quote_ambiguous` | Calculator: `source_quote` khớp nhiều chunk | `rules_admin.py` |
| 409 | `quote_not_found` | Calculator `confirm`: không chunk `active` nào khớp `source_quote` | `rules_admin.py` `_match_quote` |
| 422 | `invalid_input` | Body/query/path sai schema (detail là mảng); thiếu `Idempotency-Key`; `product_ids` không hợp lệ; loại file không hỗ trợ; mã thuế lạ; PATCH rỗng; lý do từ chối duyệt thiếu; citation không thuộc chunk; `tax_types`/`relations` không phải mảng JSON | nhiều nơi, `validation_error_handler` |
| 422 | `idempotency_key_reused` | Cùng key nhưng body khác | `idempotency.py` |
| 422 | `invalid_dates` | `effective_to <= effective_from` | `lifecycle.py` `check_dates` |
| 422 | `invalid_relation` | Quan hệ sai (tự trỏ, trùng đích, đích không tồn tại/không active, thiếu `effective_from`, `amends` thiếu/sai path, vòng `replaces`, số hiệu không khớp văn bản nào) | `ingestion/domain/relations.py`, `admin_service.py` |
| 422 | `ambiguous_relation_target` | `target_document_number` khớp nhiều văn bản; body có `candidates` | `relations.py` `pick_target` |
| 422 | `reason_required` | `reason` rỗng sau khi bỏ khoảng trắng ở các thao tác cần lý do | `lifecycle.py` `require_reason` |
| 422 | `file_too_large` | File > `LEGAL_UPLOAD_MAX_BYTES` (mặc định 20 MiB) | `admin_service.py` `check_upload` |
| 422 | `empty_file` | File rỗng | `admin_service.py` `check_upload` |
| 422 | `quote_not_found` | Calculator `create`: quote không có trong chunk `active` tại `structure_path` | `rules_admin.py` |
| 500 | `application_error` | `ApplicationError` không thuộc lớp nào ở trên (hiện không chỗ nào phát) | `errors.py` `status_for` |
| 500 | (không có JSON) | Ngoại lệ không lường trước (ví dụ DB AI lỗi, bug): Starlette trả `text/plain` "Internal Server Error". Có thể xảy ra cả ở `POST /ai/chat` (xem P1) | hành vi mặc định FastAPI |
| 503 | `not_ready` | ERP chưa cấu hình/không đọc được (chat có `product_ids`; chat có câu hỏi kích hoạt tìm sản phẩm khi ERP đã cấu hình nhưng DB lỗi; `GET /ai/chat/products`); hàng đợi Redis không ghi được (mọi endpoint tạo job) | `ServiceUnavailable`: `erp/reader.py`, `messaging/jobs.py`, `tax_qa/application/service.py` |
| khác | `http_error` | `HTTPException` có status khác các dòng trên | `errors.py` |

Quy tắc cho Java: rẽ nhánh theo `code`; mã không có trong bảng thì xử lý theo nhóm HTTP (4xx: báo người dùng, 5xx: báo lỗi hệ thống); body không phải JSON (500 thô) thì tự tạo `{"code":"ai_unavailable"}` cho FE.

**Không phải lỗi HTTP:** chat có lỗi nghiệp vụ trong pipeline vẫn trả **HTTP 200** với `status="error"` và `error_code` (xem P1). Job thất bại vẫn trả 200 ở `GET /ai/jobs/{job_id}` với `status="failed"` và `errors[]` (xem P2).

### P0.8 `GET /health`, `GET /ready`

#### GET /health — liveness

- Java proxy: không proxy cho FE. Probe gọi thẳng `GET http://ai-service:8000/health`.
- Quyền: công khai, không JWT.
- Request: không header, không tham số.
- Response 200:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `status` | string | Luôn `"ok"` |
| `environment` | string | Giá trị `APP_ENV` (ví dụ `production`) |

```json
{"status": "ok", "environment": "production"}
```

- Lỗi: không có (process chết thì không kết nối được).
- Ghi chú: chỉ cho biết process sống.

#### GET /ready — readiness

- Java proxy: không proxy cho FE. Probe gọi `GET http://ai-service:8000/ready`.
- Quyền: công khai.
- Request: không tham số.
- Response 200 (sẵn sàng) hoặc **503** (chưa sẵn sàng), cùng body:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `status` | `"ready"` \| `"not_ready"` | |
| `scope` | string | Luôn `"embedding"`: chỉ kiểm model embedding cục bộ đã nạp |
| `local_model_warmed` | boolean | Model embedding cục bộ đã warmup |
| `warmup_ms` | number \| null | Thời gian warmup |

```json
{"status": "ready", "scope": "embedding", "local_model_warmed": true, "warmup_ms": 8423.5}
```

- Lỗi: 503 với body trên và `status="not_ready"` (body này **không** có dạng `{"code","detail"}`).
- Ghi chú: không kiểm DB, Redis, ERP hay credit LLM. Khi `EMBEDDING_PROVIDER` khác `local`, luôn 200.
- openapi ≠ code: openapi chỉ khai 200 với schema rỗng; code trả cả 503.

---

## P1 — Chat (luồng demo chính)

> **Vì sao ưu tiên:** đây là luồng demo chính và là nơi có nhiều quy tắc nhất (idempotency, khoá phiên, timeout dài).

### Các khái niệm chung của chat

**Vòng đời một câu hỏi:**
1. FE tạo `session_id` (UUID) cho cuộc chat mới; AI tạo phiên ở tin nhắn đầu, chủ sở hữu là `sub` của JWT, `title` = 255 ký tự đầu câu hỏi đầu.
2. Mỗi lần bấm gửi, FE sinh `Idempotency-Key` mới; Java chuyển nguyên.
3. AI giữ khoá phiên tối đa 70 s; pipeline có hạn 55 s; quá hạn trả 200 `status="error"`, `error_code="deadline_exceeded"`.
4. Câu hỏi và câu trả lời (kể cả câu trả lời lỗi) được lưu vào lịch sử trước khi trả response.

**Idempotency-Key** (`app/modules/tax_qa/application/idempotency.py`, `idempotency_store.py`):

| Tình huống | Kết quả |
|---|---|
| Người dùng (sub số) không gửi key | 422 `invalid_input` ("Idempotency-Key header is required") |
| Key dài > 100 ký tự | 422 `invalid_input` (detail là mảng) |
| Key mới | Chạy pipeline, lưu response theo (sub, key) trong `CHAT_IDEMPOTENCY_TTL_HOURS` (mặc định 24 giờ) |
| Cùng key, cùng body, đã xong | **200 với đúng response đã lưu**; pipeline không chạy lại, không tốn phí. Response `status="error"` cũng được lưu: muốn thử lại phải dùng key mới |
| Cùng key, cùng body, đang chạy | 409 `request_in_progress` |
| Cùng key, cùng body, lần chạy trước treo quá 70 s | Lần sau tiếp quản và chạy lại |
| Cùng key, body khác (so băm SHA-256 của toàn bộ `ChatRequest` sau khi điền mặc định), **kể cả khi lần đầu còn đang chạy** | 422 `idempotency_key_reused` (kiểm trước trạng thái chạy) |
| Request lỗi HTTP sau khi đã giữ key: 403 `not_session_owner`, 409 `session_busy`, 422 sản phẩm không hợp lệ, 503, 500 | Key được nhả (không lưu gì), gửi lại cùng key sẽ chạy lại |

Phạm vi key là theo `sub`: hai người dùng khác nhau dùng trùng key không ảnh hưởng nhau. Service principal (chỉ ở development) có thể không gửi key; khi đó không có bảo vệ chống gửi trùng.

**Khoá phiên:** một phiên chỉ xử lý một câu tại một thời điểm. Câu thứ hai gửi vào cùng `session_id` khi câu đầu chưa xong → 409 `session_busy`. Khoá tự hết sau 70 s nếu tiến trình chết.

**`status` của `ChatResponse`** (Literal trong `schemas.py`):

| `status` | Ý nghĩa | Trường cần đọc | Java lưu/log |
|---|---|---|---|
| `answered` | Đã trả lời có căn cứ | `answer` (có nhãn `[C1]`…), `citations`, `caveats`, `confidence` | `message_id`, `trace_id`, `status` |
| `needs_clarification` | AI cần hỏi lại một dữ kiện | `clarification` (câu hỏi), `clarification_options` (nút chọn, có thể `null`), `answer` (có thể kèm lý do và trích dẫn), `citations`, `product_resolution` | như trên |
| `insufficient_evidence` | Không tìm đủ căn cứ trong kho luật | `answer` là thông báo; `citations` thường rỗng; có thể kèm `clarification` (câu hỏi gợi ý bổ sung dữ kiện) | như trên |
| `out_of_scope` | Câu hỏi ngoài phạm vi thuế/kế toán | `answer` là thông báo; `confidence=1.0` | như trên |
| `error` | Lỗi nghiệp vụ trong pipeline (đã lưu lịch sử) | `error_code`, `answer` (thông báo tiếng Việt), `caveats` | như trên + `error_code` (để thống kê) |

**`error_code` khi `status="error"`** (liệt kê đủ theo code `app/modules/tax_qa/workflows/**`):

| `error_code` | Nguyên nhân |
|---|---|
| `deadline_exceeded` | Pipeline vượt 55 s |
| `jev_unavailable` | Lớp quyết định JEV không khả dụng |
| `router_unavailable` | Bước phân loại ý định lỗi |
| `context_resolution_unavailable` | Bước hiểu ngữ cảnh câu hỏi lỗi |
| `conversation_unavailable` | Bước trả lời hội thoại thông thường lỗi |
| `retrieval_unavailable` | Truy hồi kho luật lỗi |
| `answer_unavailable` | Sinh câu trả lời lỗi |
| `answer_contract_invalid` | Câu trả lời sinh ra sai cấu trúc bắt buộc |
| `verification_unavailable` | Bước kiểm trích dẫn lỗi |
| `erp_unavailable` | Không đọc được dữ liệu sản phẩm ERP giữa pipeline |

**Các trường khác:**
- `citations[]`: `{chunk_id, document_number, structure_path, quote, label}`. `label` là `C1`, `C2`… khớp nhãn trong `answer`; nhiều phần tử có thể cùng `label`/`chunk_id` với `quote` khác nhau. `chunk_id` mở được bằng `GET /ai/documents/{document_id}/chunks?chunk_id=` (cần `document_id`, xem ghi chú P4).
- `clarification_options[]`: `{choice: string, rate: string|null, label: string}` (dựng ở `workflows/nodes/decision.py` `written_clarification`). Người dùng bấm nút thì FE gửi `choice` như một câu hỏi mới (cùng `session_id`, key mới). openapi chỉ khai `array of object`. Chỉ có giá trị khi AI dùng prompt trả lời v18/v19 (cần `TAX_QA_CASE_RESOLUTION_ENABLED`, `TAX_QA_LATENCY_OPTIMIZATION_ENABLED` và `TAX_QA_CONTEXTUAL_CLARIFICATION_ENABLED` hoặc `TAX_QA_PER_PART_DECISION_ENABLED`, `workflows/nodes/__init__.py`); các trường hợp khác là `null` kể cả khi `status="needs_clarification"`.
- `needs_expert`: `true` thì phiên chuyển `pending_expert` và câu trả lời vào hàng đợi duyệt (P5).
- `confidence`: số 0..1, chỉ để log/thống kê, FE không hiển thị.
- `citation_check`: object chẩn đoán nội bộ (ví dụ `quotes_checked`, `quotes_failed`, `support_checked`, `support_failed`, `retried`, …; khoá thay đổi theo phiên bản pipeline) hoặc `null`. Java không cần đọc; có thể lưu nguyên để tra lỗi.
- `intent`: chuỗi; giá trị thực tế `tax_question`, `accounting_question`, `system_action`, `out_of_scope`, `conversation` (`workflows/schemas.py` `Intent`). Schema không ràng buộc enum.
- `product_resolution`: `null` hoặc object `{status: "matched"|"ambiguous", matched_by: "sku"|"name"|"partial"|"selection"|"follow_up", products: [{id, name, skus[]}], candidates: [{id, name, skus[]}], more_candidates?: boolean}` (`tax_qa/domain/product_resolution.py`; `selection` khi gửi `product_ids`, `follow_up` khi câu tiếp theo nhắc lại sản phẩm đã chọn, `workflows/nodes/task_context.py`). `skus` tối đa 4; `candidates` tối đa 10, `more_candidates` chỉ có khi `ambiguous`. `status="ambiguous"` thì FE hiện picker từ `candidates`, câu tiếp theo gửi `product_ids`.
- `trace_id`: mã tra lỗi phía AI (khớp bảng `ai_traces`).

---

### POST /ai/chat — gửi câu hỏi

- Java proxy: `POST /api/ai/chat` → AI `POST /ai/chat`
- Quyền: nhóm `chat` → mọi role (`*`). Cho phép service principal (chỉ khi được bật, P0.6).
- Request:
  - Headers: `Authorization` (bắt buộc), `Content-Type: application/json`, `Idempotency-Key` (bắt buộc với người dùng, ≤ 100 ký tự).
  - Path/query: không.
  - Body `ChatRequest`:

| Trường | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `session_id` | string | có | 1..100 ký tự | Id phiên do FE tạo (khuyến nghị UUID) |
| `question` | string | có | 1..8000 ký tự | Câu hỏi |
| `company_context` | object | không | mặc định `{}` | Ngữ cảnh doanh nghiệp. Object có ít nhất một trường khác `null` thì **thay** ngữ cảnh đã lưu của phiên; `{}` (hoặc toàn `null`) thì AI dùng ngữ cảnh đã lưu |
| `company_context.business_type` | string \| null | không | | Ví dụ `"Doanh nghiệp"`, `"Hộ kinh doanh"` |
| `company_context.tax_method` | string \| null | không | | Ví dụ phương pháp khấu trừ |
| `company_context.industry` | string \| null | không | | Ngành nghề |
| `product_ids` | integer[] | không | ≤ 3 phần tử, mỗi phần tử số nguyên **strict** > 0 (không nhận `"5"`) | Sản phẩm người dùng chọn từ picker |
| `as_of_date` | date (`YYYY-MM-DD`) \| null | không | | Ngày áp dụng quy định; mặc định hôm nay |

```json
{
  "session_id": "multiturn-12cbdfb2-0102-439b-81a9-a8889f6843be",
  "question": "Hệ thống POS mất kết nối internet trong vài giờ. Siêu thị cần xử lý hóa đơn trong thời gian gián đoạn ra sao?",
  "company_context": {
    "business_type": "Doanh nghiệp",
    "industry": "Siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa"
  },
  "product_ids": [],
  "as_of_date": "2026-10-26"
}
```

- Response thành công: **200**, body `ChatResponse`; header `Server-Timing: chat;dur=<ms>`.

| Trường | Kiểu | Luôn có | Mô tả |
|---|---|---|---|
| `session_id` | string | có | |
| `message_id` | string (UUID) | có | Id tin nhắn trả lời; dùng cho feedback và duyệt |
| `answer` | string | có | Nội dung hiển thị |
| `citations` | Citation[] | có (có thể rỗng) | `{chunk_id: string, document_number: string\|null, structure_path: string\|null, quote: string, label: string\|null}` |
| `confidence` | number | có | 0..1 |
| `needs_expert` | boolean | có | |
| `clarification` | string \| null | có | Câu hỏi lại |
| `clarification_options` | object[] \| null | có | `{choice, rate, label}` |
| `caveats` | string[] | có | Lưu ý hiển thị kèm câu trả lời |
| `status` | enum | có | `answered`, `needs_clarification`, `insufficient_evidence`, `out_of_scope`, `error` |
| `error_code` | string \| null | có | Chỉ khác `null` khi `status="error"` |
| `citation_check` | object \| null | có | Chẩn đoán nội bộ |
| `intent` | string | có | |
| `trace_id` | string | có | |
| `product_resolution` | object \| null | có | |

Ví dụ `answered` (thật, `SUPERMARKET_FULL50_20261030/retail_003.json`, rút gọn):

```json
{
  "session_id": "multiturn-b7725c87-4ffe-481e-bebb-38675e8a7d9d",
  "message_id": "e1c0b9ca-b083-4016-94f0-0238ef7fe73d",
  "answer": "Thuế GTGT đầu vào dùng đồng thời cho hoạt động chịu thuế và không chịu thuế chỉ được khấu trừ phần dùng cho hoạt động chịu thuế; [C2]\n\n…",
  "citations": [
    {
      "chunk_id": "9aa20520-4568-49e7-9115-03eb5ace575b",
      "document_number": "18/VBHN-BTC",
      "structure_path": "Điều 23",
      "quote": "2. Thuế giá trị gia tăng đầu vào của hàng hóa (bao gồm cả tài sản cố định), dịch vụ sử dụng đồng thời cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế và không chịu thuế thì chỉ được khấu trừ …",
      "label": "C2"
    },
    {
      "chunk_id": "9aa20520-4568-49e7-9115-03eb5ace575b",
      "document_number": "18/VBHN-BTC",
      "structure_path": "Điều 23",
      "quote": "Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ;",
      "label": "C2"
    }
  ],
  "confidence": 0.97,
  "needs_expert": false,
  "clarification": null,
  "clarification_options": null,
  "caveats": [],
  "status": "answered",
  "error_code": null,
  "citation_check": {"quotes_checked": 7, "quotes_failed": 0, "support_checked": true, "support_failed": 0, "retried": false, "claims_checked": 5, "claims_failed": 0, "…": "…"},
  "intent": "tax_question",
  "trace_id": "aaf11741-c38e-4d58-a2b0-700b00413d6b",
  "product_resolution": null
}
```

Ví dụ `needs_clarification` có `clarification_options` (thật, `CLARIFY_AB_20261030/V18_after/retail_019.json`, rút gọn):

```json
{
  "session_id": "multiturn-12cbdfb2-0102-439b-81a9-a8889f6843be",
  "message_id": "f895635a-4a5a-444e-9d5c-0d695091810a",
  "answer": "Vì quy định khác nhau theo loại hóa đơn bên bán cung cấp.\n- Hóa đơn có mã: «Trường hợp người bán hàng hóa, … hỗ trợ xử lý sự cố.» [C1]\n- Hóa đơn không có mã: «Trong thời gian này … đến cơ quan thuế.» [C1]",
  "citations": [
    {"chunk_id": "787e4b23-b4b4-4f62-8dd9-6e56d598b038", "document_number": "254/2026/NĐ-CP", "structure_path": "Điều 14", "quote": "Trường hợp người bán hàng hóa, … hỗ trợ xử lý sự cố.", "label": "C1"},
    {"chunk_id": "787e4b23-b4b4-4f62-8dd9-6e56d598b038", "document_number": "254/2026/NĐ-CP", "structure_path": "Điều 14", "quote": "Trong thời gian này … đến cơ quan thuế.", "label": "C1"}
  ],
  "confidence": 0.3,
  "needs_expert": false,
  "clarification": "Anh/chị cho biết siêu thị đang sử dụng hóa đơn điện tử có mã hay không có mã của cơ quan thuế?",
  "clarification_options": [
    {"choice": "Hóa đơn có mã", "rate": null, "label": "C1"},
    {"choice": "Hóa đơn không có mã", "rate": null, "label": "C1"}
  ],
  "caveats": [],
  "status": "needs_clarification",
  "error_code": null,
  "citation_check": {"quotes_checked": 0, "quotes_failed": 0, "support_checked": false, "support_failed": 0, "retried": false},
  "intent": "tax_question",
  "trace_id": "b060470d-9469-43a7-8cd5-83d5258b306a",
  "product_resolution": null
}
```

Ví dụ `error` (thật, `SUPERMARKET_FULL50_20261030/retail_001.json`):

```json
{
  "session_id": "multiturn-e2de0497-2fe5-4033-8c62-d079f103a28a",
  "message_id": "2fa61ae9-89a6-4d6a-b335-a94527bddc09",
  "answer": "Hiện chưa thể xác định đầy đủ ngữ cảnh câu hỏi. Anh/chị vui lòng thử lại sau.",
  "citations": [],
  "confidence": 0.0,
  "needs_expert": false,
  "clarification": null,
  "clarification_options": null,
  "caveats": [],
  "status": "error",
  "error_code": "context_resolution_unavailable",
  "citation_check": null,
  "intent": "tax_question",
  "trace_id": "dbe07844-2b14-4aef-9b1e-9084e487adb6",
  "product_resolution": null
}
```

Ví dụ picker sản phẩm (dựng theo code `service.py` khi tên sản phẩm khớp nhiều bản ghi ERP; id/tên là minh hoạ):

```json
{
  "session_id": "b1f0c6a2-5d3e-4a8e-9f21-0c7d5e4a9b10",
  "message_id": "4c2d9e1a-7b3f-4e6a-8d5c-2f1e0a9b8c7d",
  "answer": "Em tìm thấy các sản phẩm có thể phù hợp. Anh/chị chọn đúng sản phẩm bên dưới hoặc ghi rõ tên/SKU để em tiếp tục câu hỏi đang hỏi.",
  "citations": [],
  "confidence": 0.0,
  "needs_expert": false,
  "clarification": "…",
  "clarification_options": null,
  "caveats": [],
  "status": "needs_clarification",
  "error_code": null,
  "citation_check": null,
  "intent": "tax_question",
  "trace_id": "0d6f3c1e-2a4b-4c8d-9e7f-1a2b3c4d5e6f",
  "product_resolution": {
    "status": "ambiguous",
    "matched_by": "name",
    "products": [],
    "candidates": [
      {"id": 101, "name": "Sữa tươi tiệt trùng 1L", "skus": ["SUA-1L"]},
      {"id": 102, "name": "Sữa tươi tiệt trùng 180ml", "skus": ["SUA-180"]}
    ],
    "more_candidates": false
  }
}
```

- Lỗi có thể trả:

| HTTP | `code` | Khi nào |
|---|---|---|
| 401 | `missing_token`, `invalid_token`, `token_expired` | JWT |
| 403 | `service_principal_forbidden` | Service principal bị tắt |
| 403 | `not_session_owner` | `session_id` đã thuộc người dùng khác |
| 409 | `session_busy` | Phiên đang xử lý câu khác |
| 409 | `request_in_progress` | Cùng key đang chạy |
| 422 | `invalid_input` | Thiếu `Idempotency-Key`; body sai schema (detail mảng); `product_ids` > 3 hoặc không hợp lệ; sản phẩm đã chọn không tồn tại/ngừng dùng (detail tiếng Việt) |
| 422 | `idempotency_key_reused` | Cùng key, body khác |
| 503 | `not_ready` | Có `product_ids` nhưng AI chưa cấu hình/không đọc được ERP; **hoặc** ERP đã cấu hình nhưng DB ERP lỗi và câu hỏi chứa từ kích hoạt tìm sản phẩm (`thuế`, `VAT`, `GTGT`, `sản phẩm`, `SKU`, … `product_resolution.should_search`, tức gần như mọi câu hỏi thuế) |
| 500 | (text/plain) | Ngoại lệ ngoài các lớp pipeline tự bắt (graph chỉ bắt `JevUnavailableError`, `TimeoutError`; các node bắt `LLMError`, `RetrievalError`, `OSError`…): ví dụ DB AI lỗi khi khoá phiên/lưu lịch sử, bug. Key và khoá phiên được nhả; không lưu tin nhắn |

- Ghi chú cho Java:
  - Timeout read 65 s, không tự retry (P0.4).
  - Chuyển nguyên body response cho FE; không lọc trường.
  - Log tối thiểu: `session_id`, `message_id`, `status`, `error_code`, `trace_id`, `Server-Timing`, user id.
  - Không cache.

### GET /ai/chat/sessions — danh sách phiên (sidebar)

- Java proxy: `GET /api/ai/chat/sessions` → AI `GET /ai/chat/sessions`
- Quyền: `chat` → `*`. Service principal (khi bật) chỉ thấy phiên có `user_id NULL`.
- Request:
  - Headers: `Authorization`.
  - Query:

| Tham số | Kiểu | Mặc định | Giới hạn |
|---|---|---|---|
| `page` | integer | 1 | ≥ 1 |
| `size` | integer | 20 | 1..50 |

- Response 200 `ChatSessionPage`, sắp `updated_at` giảm dần (mới nhất trước) rồi `id` tăng dần, phân trang offset, chỉ phiên của người gọi. `updated_at` được cập nhật mỗi khi một câu hỏi kết thúc (nhả khoá phiên):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[]` | ChatSessionSummary[] | |
| `items[].id` | string | `session_id` |
| `items[].title` | string \| null | ≤ 255 ký tự đầu câu hỏi đầu |
| `items[].status` | string | `active`, `pending_expert` (DB còn cho `closed`, hiện code không đặt giá trị này) |
| `items[].updated_at` | datetime ISO 8601 | |
| `items[].last_message_excerpt` | string \| null | ≤ 200 ký tự của tin nhắn mới nhất |
| `page`, `size` | integer | Lặp lại tham số |

```json
{
  "items": [
    {
      "id": "multiturn-12cbdfb2-0102-439b-81a9-a8889f6843be",
      "title": "Hệ thống POS mất kết nối internet trong vài giờ. Siêu thị cần xử lý hóa đơn trong thời gian gián đoạn ra sao?",
      "status": "active",
      "updated_at": "2026-10-30T03:12:45.120394Z",
      "last_message_excerpt": "Vì quy định khác nhau theo loại hóa đơn bên bán cung cấp. - Hóa đơn có mã: «Trường hợp người bán …"
    }
  ],
  "page": 1,
  "size": 20
}
```

- Lỗi: 401 (JWT), 403 `service_principal_forbidden`, 422 `invalid_input` (page/size ngoài giới hạn).
- Ghi chú: không có `total`; FE dừng tải thêm khi `items.length < size`.

### GET /ai/chat/{session_id} — lịch sử một phiên

- Java proxy: `GET /api/ai/chat/{session_id}` → AI `GET /ai/chat/{session_id}`
- Quyền: `chat` → `*`. Chủ phiên đọc được. Ngoại lệ: người có quyền `chat_review` (`TAX_REVIEWER`/`OWNER`, người dùng thật) đọc được phiên của người khác **nếu** phiên có tin nhắn cần duyệt hoặc đã duyệt.
- Request: header `Authorization`; path `session_id` (string). Không query, không body.
- Response 200 (openapi ≠ code: openapi chỉ khai `object`; trường lấy từ `service.history` và `chat_repository.messages_with_citations`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `session_id` | string | |
| `title` | string \| null | |
| `status` | string | `active`, `pending_expert` |
| `messages[]` | object[] | Sắp theo `created_at` tăng dần; **không phân trang** (trả toàn bộ tin nhắn của phiên) |
| `messages[].message_id` | string | |
| `messages[].role` | string | `user`, `assistant`, `expert` (câu trả lời do chuyên gia sửa) |
| `messages[].content` | string | Câu hỏi hoặc câu trả lời |
| `messages[].intent` | string \| null | |
| `messages[].confidence` | number \| null | |
| `messages[].needs_expert` | boolean \| null | |
| `messages[].clarification` | string \| null | |
| `messages[].caveats` | string[] | |
| `messages[].reviewed_by` | integer \| null | users.id người duyệt |
| `messages[].reviewed_at` | datetime \| null | |
| `messages[].review_status` | string \| null | `unreviewed`, `pending`, `approved`, `rejected` |
| `messages[].review_reason` | string \| null | |
| `messages[].reply_to_message_id` | string \| null | Với `expert`: id câu trả lời gốc |
| `messages[].is_correct` | boolean \| null | Feedback của người dùng |
| `messages[].feedback_note` | string \| null | |
| `messages[].citations` | Citation[] | |
| `messages[].created_at` | datetime | |
| `messages[].product_resolution` | object | **Chỉ có** khi tin nhắn đó lưu kết quả chọn sản phẩm |

Lưu ý: lịch sử **không** trả `status`, `error_code`, `clarification_options`, `trace_id` của từng câu trả lời (chỉ response `POST /ai/chat` có). Java muốn hiển thị lại các trường này thì tự lưu khi chuyển tiếp response chat.

Ví dụ (dựng theo schema từ phiên `retail_019`):

```json
{
  "session_id": "multiturn-12cbdfb2-0102-439b-81a9-a8889f6843be",
  "title": "Hệ thống POS mất kết nối internet trong vài giờ. Siêu thị cần xử lý hóa đơn trong thời gian gián đoạn ra sao?",
  "status": "active",
  "messages": [
    {
      "message_id": "9b8a7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d",
      "role": "user",
      "content": "Hệ thống POS mất kết nối internet trong vài giờ. …",
      "intent": null, "confidence": null, "needs_expert": false, "clarification": null, "caveats": [],
      "reviewed_by": null, "reviewed_at": null, "review_status": "unreviewed", "review_reason": null,
      "reply_to_message_id": null, "is_correct": null, "feedback_note": null, "citations": [],
      "created_at": "2026-10-30T03:12:32.004812+00:00"
    },
    {
      "message_id": "f895635a-4a5a-444e-9d5c-0d695091810a",
      "role": "assistant",
      "content": "Vì quy định khác nhau theo loại hóa đơn bên bán cung cấp.\n- …",
      "intent": "tax_question", "confidence": 0.3, "needs_expert": false,
      "clarification": "Anh/chị cho biết siêu thị đang sử dụng hóa đơn điện tử có mã hay không có mã của cơ quan thuế?",
      "caveats": [], "reviewed_by": null, "reviewed_at": null, "review_status": "unreviewed", "review_reason": null,
      "reply_to_message_id": null, "is_correct": null, "feedback_note": null,
      "citations": [
        {"chunk_id": "787e4b23-b4b4-4f62-8dd9-6e56d598b038", "document_number": "254/2026/NĐ-CP", "structure_path": "Điều 14", "quote": "…", "label": "C1"}
      ],
      "created_at": "2026-10-30T03:12:45.098211+00:00"
    }
  ]
}
```

- Lỗi:

| HTTP | `code` | Khi nào |
|---|---|---|
| 401/403 | chung | JWT, service principal |
| 403 | `not_session_owner` | Phiên của người khác (và người gọi không thuộc ngoại lệ duyệt) |
| 404 | `not_found` | Không có phiên |

- Ghi chú: tin nhắn `user` luôn có `needs_expert=false`, `review_status="unreviewed"`, `intent`/`confidence` = `null` (mặc định cột trong `models.py` `ChatMessage`); tin nhắn `expert` có `review_status="approved"`. Chỉ có ý nghĩa trên tin nhắn `assistant`/`expert`. Datetime ở endpoint này có dạng `…+00:00` (P0.1).

### POST /ai/chat/{session_id}/messages/{message_id}/feedback — đúng/sai

- Java proxy: `POST /api/ai/chat/{session_id}/messages/{message_id}/feedback` → AI cùng đường dẫn dưới `/ai`
- Quyền: `chat` → `*`; chỉ chủ phiên (không có ngoại lệ người duyệt).
- Request:
  - Path: `session_id` (string), `message_id` (UUID; sai định dạng → 422).
  - Body `ChatFeedbackRequest`:

| Trường | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `is_correct` | boolean | có | | `false` đẩy câu trả lời vào hàng đợi duyệt |
| `note` | string \| null | không | ≤ 4000 | Ghi chú |

```json
{"is_correct": false, "note": "Thiếu trường hợp hàng hóa nhập khẩu"}
```

- Response 200 (openapi ≠ code: openapi chỉ khai `object`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `message_id` | string | |
| `is_correct` | boolean | |
| `status` | string | Trạng thái phiên sau feedback: `pending_expert` nếu vừa bị đánh dấu cần duyệt, ngược lại giữ trạng thái cũ |

```json
{"message_id": "e1c0b9ca-b083-4016-94f0-0238ef7fe73d", "is_correct": false, "status": "pending_expert"}
```

- Lỗi: 401/403 chung; 403 `not_session_owner`; 404 `not_found` (không có phiên, hoặc tin nhắn không thuộc phiên/không phải `assistant`/`expert`); 422 `invalid_input`.
- Ghi chú: gửi lại ghi đè feedback cũ (không idempotency key). Feedback sai trên tin nhắn `expert` đẩy câu trả lời gốc vào hàng đợi.

### GET /ai/chat/products — danh mục sản phẩm cho picker

- Java proxy: `GET /api/ai/chat/products` → AI `GET /ai/chat/products`
- Quyền: `chat` → `*`.
- Request: header `Authorization`. Không query (không tìm kiếm, không phân trang), không body.
- Response 200 (openapi ≠ code: openapi chỉ khai `object`). Tối đa 100 sản phẩm chưa xoá (`NOT products.is_deleted`), sắp `products.id` tăng dần, đọc từ DB ERP qua role `ai_reader` (`infrastructure/erp/reader.py` `ERPDataTool.products`; `JOIN tax_categories` nên sản phẩm không có loại thuế bị loại). Mỗi phần tử là `product_snapshot` (`tax_qa/domain/products.py` `FIELDS`), giá trị không phải kiểu JSON được chuyển bằng `str()`. Kiểu dưới đây theo schema ERP `db/init.sql` + `db/migrations/002_ai_inputs.sql`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[]` | object[] | |
| `items[].id` | integer | `products.id` |
| `items[].name` | string | Cắt ≤ 1200 ký tự |
| `items[].description` | string \| null | Cắt ≤ 1200 ký tự |
| `items[].category_id` | integer \| null | |
| `items[].category` | string \| null | `categories.name` |
| `items[].tax_category_id` | integer | |
| `items[].tax_code` | string | `tax_categories.code` |
| `items[].rate` | **string** | `DECIMAL(5,2)` theo **phần trăm** (0..100), ví dụ `"5.00"` = 5% |
| `items[].tax_type` | string | Mặc định `VAT` |
| `items[].treatment` | string | `UNCLASSIFIED`, `TAXABLE`, `ZERO_RATED`, `EXEMPT`, `NOT_DECLARABLE` |
| `items[].effective_from` | string `YYYY-MM-DD` | Hiệu lực của loại thuế ERP |
| `items[].effective_to` | string `YYYY-MM-DD` \| null | |
| `items[].updated_at` | string | `str()` của `TIMESTAMP` không múi giờ: dạng `"2026-10-20 08:00:00.123456"` (dấu cách, **không** phải ISO-8601 chuẩn) |
| `items[].variants` | object[] | ≤ 20 biến thể chưa xoá, sắp `id`: `{id: integer, sku: string, variant_name: string}` |

Các trường `tax_*`, `rate`, `treatment` là khai báo thuế ERP, **không** phải căn cứ pháp lý.

```json
{
  "items": [
    {
      "id": 101, "name": "Sữa tươi tiệt trùng 1L", "description": null, "category_id": 3, "category": "Sữa",
      "tax_category_id": 2, "updated_at": "2026-10-20 08:00:00.512301", "tax_code": "VAT5", "rate": "5.00",
      "tax_type": "VAT", "treatment": "TAXABLE", "effective_from": "2025-07-01", "effective_to": null,
      "variants": [{"id": 501, "sku": "SUA-1L", "variant_name": "Hộp 1L"}]
    }
  ]
}
```

(Ví dụ dựng theo câu SQL của ERP reader; id/tên là minh hoạ.)

- Lỗi: 401/403 chung; 503 `not_ready` (chưa cấu hình `ERP_READ_DATABASE_URL` hoặc không đọc được ERP).
- Ghi chú: có thể cache 1–5 phút phía Java.

---

## P2 — Job bất đồng bộ và callback Java phải tự làm

> **Vì sao ưu tiên:** upload kho luật (P4) và các luồng nền (P3, P6) đều trả `job_id`; không có callback + polling thì Java không biết job xong.

### Mô hình job

- Job được tạo bởi: `POST /ai/documents`, `POST /ai/documents/upload`, `POST /ai/documents/{id}/versions` (`document_ingestion`), `POST /ai/tax/scan` (`tax_scan`), `POST /ai/forecast/run` (`forecast`). `system_probe` chỉ dùng nội bộ.
- `status`: `queued` → `running` → một trong `done`, `partial_failed`, `failed`. Hiện code chưa đặt `partial_failed` ở đâu (chỉ có trong ràng buộc DB).
- `progress`: 0..100 (đặt 100 khi kết thúc).
- `tax_scan` và `forecast` **chưa có handler**: job luôn kết thúc `failed` với `errors[0].code="HANDLER_NOT_IMPLEMENTED"`.
- Mã trong `errors[].code` (`workers/consumer.py`, `messaging/jobs.py`): `HANDLER_NOT_IMPLEMENTED`, `LLM_UNAVAILABLE`, `PROVIDER_ERROR`, `JOB_FAILED`, `QUEUE_UNAVAILABLE`, `CALLBACK_FAILED` (thêm sau khi giao callback thất bại hết lượt), và mã nạp văn bản viết hoa: `DOCUMENT_NOT_FOUND`, `EMPTY_DOCUMENT`, `SCANNED_PDF`, `UNSUPPORTED_FORMAT`, `VERSION_NOT_FOUND`, `VERSION_REQUIRED`.
- `result_summary` của `document_ingestion` thành công: `{document_id, version_id, mode: "stage", articles, appendices, clauses, forms, chunks, tax_types[], warnings[]}`; job chạy lại khi phiên bản đã xử lý: `{document_id, version_id, skipped: "<review_status>"}`.

### POST /internal/ai/callback — Java implement

- Hướng: **AI → Java**, `POST` tới `SPRING_BOOT_CALLBACK_URL` (mặc định `http://localhost:8080/internal/ai/callback`; compose: `http://backend:8080/internal/ai/callback`).
- Quyền: không đi qua bộ lọc JWT người dùng của Java; chỉ mở trong network docker; xác thực bằng JWT callback dưới đây.
- Request AI gửi:
  - Headers:

| Header | Giá trị |
|---|---|
| `Authorization` | `Bearer <jwt callback>` |
| `Content-Type` | `application/json` |
| `X-Event-Id` | Bằng `event_id` trong body |
| `X-Trace-Id` | `trace_id` của event, hoặc chuỗi rỗng khi `null` |

  - JWT callback (`app/workers/callbacks.py` `callback_token`): HS256, khoá `<CALLBACK_JWT_SECRET>` nếu AI có đặt biến này, ngược lại `<INTERNAL_JWT_SECRET>`. Claim:

| Claim | Giá trị | Java kiểm |
|---|---|---|
| `iss` | `ai-service` | có |
| `sub` | `ai-worker` | nên |
| `aud` | `CALLBACK_JWT_AUDIENCE` của AI (mặc định `spring-boot`) | có |
| `iat` | thời điểm ký | |
| `exp` | `iat` + 5 phút | có |

  Mỗi lần thử (kể cả retry) AI ký token mới.

  Đoạn Java kiểm (jjwt 0.12):

  ```java
  Claims claims = Jwts.parser()
      .verifyWith(Keys.hmacShaKeyFor(callbackSecret.getBytes(StandardCharsets.UTF_8)))
      .requireIssuer("ai-service")
      .requireAudience("spring-boot")
      .build()
      .parseSignedClaims(bearerToken)
      .getPayload();   // ném JwtException khi sai chữ ký/hết hạn
  ```

  - Body: **envelope phẳng**, trường loại sự kiện tên là **`event_type`** (không phải `type`). Có đúng hai loại:

**`event_type = "job.finished"`** (sau khi worker kết thúc một job, `workers/consumer.py` `schedule_callback`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `event_id` | string (UUID) | Khoá idempotency; giữ nguyên qua mọi lần retry |
| `event_type` | `"job.finished"` | |
| `job_id` | string (UUID) | |
| `job_type` | string | `document_ingestion`, `tax_scan`, `forecast`, `system_probe` |
| `status` | string | `done`, `partial_failed`, `failed` |
| `result` | object | = `result_summary` của job (`{}` khi không có) |
| `errors` | object[] | `{code, message}`; `[]` khi không có |
| `created_by` | integer \| null | users.id người tạo job; `null` với job của service principal |
| `trace_id` | string \| null | |
| `occurred_at` | string | UTC, dạng `2026-10-30T03:20:11Z` |

```json
{
  "event_id": "3f0b9a52-6c1d-4e8f-a7b2-9d4c5e6f7a81",
  "event_type": "job.finished",
  "job_id": "c8a1d2e3-f4b5-4c6d-8e7f-9a0b1c2d3e4f",
  "job_type": "document_ingestion",
  "status": "done",
  "result": {
    "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
    "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
    "mode": "stage",
    "articles": 24, "appendices": 1, "clauses": 87, "forms": 0, "chunks": 112,
    "tax_types": ["VAT"],
    "warnings": []
  },
  "errors": [],
  "created_by": 12,
  "trace_id": "5d6e7f80-9a1b-4c2d-8e3f-4a5b6c7d8e9f",
  "occurred_at": "2026-10-30T03:20:11Z"
}
```

**`event_type = "legal.corpus_changed"`** (sau khi nội dung chat đọc được thay đổi, `workers/corpus_events.py`): dữ liệu nằm trong **`payload`** (khác `job.finished`), không có `job_id`.

| Trường | Kiểu | Mô tả |
|---|---|---|
| `event_id` | string (UUID) | |
| `event_type` | `"legal.corpus_changed"` | |
| `payload.document_id` | string | |
| `payload.version_id` | string \| null | Phiên bản đang/vừa active |
| `payload.action` | string | `publish`, `restore_version`, `withdraw`, `reinstate`, `update_metadata` (chỉ khi văn bản đã công bố và đổi `effective_from`/`effective_to`/`tax_types`), `update_relations` (chỉ khi áp ngay, không có nháp) |
| `payload.related_document_ids` | string[] | Văn bản bị ảnh hưởng bởi quan hệ vừa áp |
| `payload.tax_types` | string[] | |
| `trace_id` | null | Hiện luôn `null` |
| `occurred_at` | string | UTC |

```json
{
  "event_id": "a7b8c9d0-e1f2-4a3b-9c4d-5e6f7a8b9c0d",
  "event_type": "legal.corpus_changed",
  "payload": {
    "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
    "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
    "action": "publish",
    "related_document_ids": ["1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b"],
    "tax_types": ["VAT"]
  },
  "trace_id": null,
  "occurred_at": "2026-10-30T03:25:40Z"
}
```

Upload, reject, delete **không** phát `legal.corpus_changed`. Event này cũng được ghi lên Redis stream `ai:events` cho thành phần nội bộ AI; Java chỉ cần callback.

- Response Java phải trả: **bất kỳ 2xx** (khuyến nghị `204` hoặc `200 {"ok":true}`), trong **10 s** (timeout HTTP phía AI). AI không đọc body.
- Lịch retry (`CALLBACK_RETRY_DELAYS`, mặc định `[10, 20, 40, 80, 160, 300]` giây, mỗi khoảng tối đa 300 s): lần gọi đầu, rồi thử lại sau 10, 20, 40, 80, 160, 300 s → tối đa 7 lần trong khoảng 10 phút. **Mọi** phản hồi không 2xx (kể cả 400/401/404) và lỗi mạng/timeout đều bị retry theo đủ lịch; không có mã "đừng thử lại".
- Hết lượt:
  - `job.finished`: AI thêm `{"code":"CALLBACK_FAILED","message":"Spring Boot callback failed after retries"}` vào `errors` của job và cập nhật `updated_at` → poller thấy.
  - `legal.corpus_changed`: chỉ log; Java phải tự đọc lại `GET /ai/documents`.
- Không có outbox: worker AI khởi động lại giữa lúc retry thì các lần còn lại mất. Polling là lưới an toàn bắt buộc.
- Java phải:
  1. Kiểm JWT callback như trên; sai → 401 (AI sẽ retry, nên sửa cấu hình sớm).
  2. Lưu `event_id` vào bảng có ràng buộc unique; event trùng → **trả 2xx**, không xử lý lại.
  3. Xử lý nhẹ hoặc đẩy vào hàng đợi nội bộ rồi trả 2xx ngay (không vượt 10 s).
  4. Rẽ nhánh theo `event_type`; loại lạ → lưu và trả 2xx.

### GET /ai/jobs — danh sách job (đối soát)

- Java proxy: `GET /api/ai/jobs` → AI `GET /ai/jobs` (FE có thể dùng cho trang "tác vụ của tôi"; poller nền gọi thẳng).
- Quyền: `jobs` → `*`. Người dùng thấy job do mình tạo; `OWNER` (`jobs_all`) thấy mọi job. Service principal (khi bật) chỉ thấy job `created_by NULL`.
- Request: header `Authorization`; query:

| Tham số | Kiểu | Mặc định | Giới hạn / ý nghĩa |
|---|---|---|---|
| `status` | enum | không lọc | `queued`, `running`, `done`, `partial_failed`, `failed` |
| `job_type` | string | không lọc | So khớp đúng (`document_ingestion`, `tax_scan`, `forecast`, `system_probe`) |
| `updated_after` | datetime ISO 8601 | không lọc | So sánh **lớn hơn nghiêm ngặt** (`updated_at > updated_after`) |
| `page` | integer | 1 | ≥ 1 |
| `size` | integer | 50 | 1..100 |

- Response 200 (openapi ≠ code: openapi chỉ khai `object`). Sắp `updated_at` tăng dần rồi `job_id`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[]` | Job[] | Xem bảng `GET /ai/jobs/{job_id}` |
| `page`, `size` | integer | |

```json
{
  "items": [
    {
      "job_id": "c8a1d2e3-f4b5-4c6d-8e7f-9a0b1c2d3e4f",
      "job_type": "document_ingestion",
      "status": "done",
      "progress": 100,
      "result_summary": {"document_id": "6a0c…", "version_id": "93e1…", "mode": "stage", "articles": 24, "appendices": 1, "clauses": 87, "forms": 0, "chunks": 112, "tax_types": ["VAT"], "warnings": []},
      "errors": [],
      "trace_id": "5d6e7f80-9a1b-4c2d-8e3f-4a5b6c7d8e9f",
      "created_by": 12,
      "updated_at": "2026-10-30T03:20:10.981223+00:00",
      "created_at": "2026-10-30T03:19:02.114005+00:00",
      "started_at": "2026-10-30T03:19:02.540117+00:00",
      "finished_at": "2026-10-30T03:20:10.981223+00:00"
    }
  ],
  "page": 1,
  "size": 50
}
```

- Lỗi: 401/403 chung; 422 `invalid_input` (`status` lạ, `updated_after` sai định dạng, page/size ngoài giới hạn).
- Ghi chú (poller đối soát):
  - Ký bằng `sub` của một tài khoản `OWNER`; chu kỳ 1–5 phút.
  - Tiếp tục từ `updated_at` lớn nhất đã thấy **trừ 1–2 phút chồng lấp**, duyệt hết các trang (dừng khi `items.length < size`), khử trùng theo `job_id + updated_at`. Lý do: so sánh `>` nghiêm ngặt và phân trang offset có thể sót/trùng khi job đổi trạng thái giữa hai trang.
  - Job có `errors[].code = "CALLBACK_FAILED"` → xử lý như event chưa nhận.
  - Không có `total`.

### GET /ai/jobs/{job_id} — chi tiết job

- Java proxy: `GET /api/ai/jobs/{job_id}` → AI `GET /ai/jobs/{job_id}`
- Quyền: `jobs` → `*`; job của người khác (khi không phải `OWNER`) trả **404** để không lộ sự tồn tại.
- Request: path `job_id` (UUID; sai định dạng → 422).
- Response 200 (openapi ≠ code: openapi chỉ khai `object`; trường từ `messaging/jobs.py` `job_payload`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `job_id` | string | |
| `job_type` | string | `document_ingestion`, `tax_scan`, `forecast`, `system_probe` |
| `status` | string | `queued`, `running`, `done`, `partial_failed`, `failed` |
| `progress` | integer | 0..100 |
| `result_summary` | object | `{}` khi chưa có |
| `errors` | object[] | `{code, message}` |
| `trace_id` | string | |
| `created_by` | integer \| null | |
| `updated_at`, `created_at` | datetime | |
| `started_at`, `finished_at` | datetime \| null | |

Ví dụ job khung chưa có handler:

```json
{
  "job_id": "e2f3a4b5-c6d7-4e8f-9a0b-1c2d3e4f5a6b",
  "job_type": "tax_scan",
  "status": "failed",
  "progress": 100,
  "result_summary": {},
  "errors": [{"code": "HANDLER_NOT_IMPLEMENTED", "message": "No handler registered for tax_scan"}],
  "trace_id": "7a8b9c0d-1e2f-4a3b-8c4d-5e6f7a8b9c0d",
  "created_by": 12,
  "updated_at": "2026-10-30T04:00:01.210331+00:00",
  "created_at": "2026-10-30T04:00:00.902114+00:00",
  "started_at": "2026-10-30T04:00:01.002871+00:00",
  "finished_at": "2026-10-30T04:00:01.210331+00:00"
}
```

- Lỗi: 401/403 chung; 404 `not_found`; 422 `invalid_input`.
- Ghi chú: polling cho một job cụ thể (sau upload) nên cách 2–5 s, dừng khi `status` thuộc `done`/`partial_failed`/`failed`.

---

## P3 — Cảnh báo thuế

> **Vì sao ưu tiên:** là luồng 2 của AI, có route và quyền cố định nên Java proxy trước được, dù logic còn là khung.

Hiện trạng: `tax/check` luôn trả `verdict="pending"`; `tax/scan` tạo job luôn `failed` (`HANDLER_NOT_IMPLEMENTED`); `alerts` trả danh sách rỗng; feedback chỉ phản hồi lại. Contract dưới đây là hình dạng hiện tại của code.

### POST /ai/tax/check — kiểm tra thuế một sản phẩm

- Java proxy: `POST /api/ai/tax/check` → AI `POST /ai/tax/check`
- Quyền: `tax` → `ACCOUNTANT`, `OWNER`. Cho phép service principal (khi bật).
- Request: headers `Authorization`, `Content-Type: application/json`; body `TaxCheckRequest`:

| Trường | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `product` | object | có | |
| `product.id` | integer \| null | không | products.id |
| `product.name` | string | có | |
| `product.description` | string \| null | không | |
| `product.category` | string \| null | không | |
| `product.hs_code` | string \| null | không | |
| `product.tax_category_id` | integer \| null | không | |

```json
{
  "product": {
    "id": 101,
    "name": "Sữa tươi tiệt trùng 1L",
    "description": "Sữa bò tươi nguyên chất",
    "category": "Sữa",
    "hs_code": "0401",
    "tax_category_id": 2
  }
}
```

- Response 200 `TaxCheckResponse`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `verdict` | enum | `ok`, `mismatch`, `pending` (hiện luôn `pending`) |
| `rule_code` | string \| null | |
| `suggested_rate` | number \| null | |
| `legal_basis` | object[] | |
| `job_id` | string \| null | Hiện luôn `null` |

```json
{"verdict": "pending", "rule_code": null, "suggested_rate": null, "legal_basis": [], "job_id": null}
```

- Lỗi: 401/403 chung (`role_forbidden` khi không phải `ACCOUNTANT`/`OWNER`); 422 `invalid_input`.
- Ghi chú: đồng bộ, nhanh; không lưu gì phía AI.

### POST /ai/tax/scan — quét thuế bất đồng bộ

- Java proxy: `POST /api/ai/tax/scan` → AI `POST /ai/tax/scan`
- Quyền: `tax` → `ACCOUNTANT`, `OWNER`.
- Request: body là **object JSON tuỳ ý** (`dict[str, object]`), lưu nguyên vào `scope` của job. Chưa có trường nào được đọc. Phải là object (không phải mảng, không rỗng body).

```json
{"product_ids": [101, 102], "reason": "Rà soát định kỳ tháng 10"}
```

- Response 200 `JobCreated`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `job_id` | string | |
| `status` | `"queued"` | |

```json
{"job_id": "e2f3a4b5-c6d7-4e8f-9a0b-1c2d3e4f5a6b", "status": "queued"}
```

- Lỗi: 401/403 chung; 422 `invalid_input` (body không phải object); 503 `not_ready` (không ghi được hàng đợi Redis; job được tạo rồi đánh `failed` với `QUEUE_UNAVAILABLE`).
- Ghi chú: trả 200 (không phải 202). Kết quả qua callback `job.finished`/`GET /ai/jobs/{job_id}`; hiện luôn `failed` `HANDLER_NOT_IMPLEMENTED`. Không retry tự động (tạo job trùng).

### GET /ai/alerts — danh sách cảnh báo

- Java proxy: `GET /api/ai/alerts` → AI `GET /ai/alerts`
- Quyền: `tax` → `ACCOUNTANT`, `OWNER`.
- Request: không query, không body.
- Response 200:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items` | array | Hiện luôn `[]`; hình dạng phần tử chưa định nghĩa |

```json
{"items": []}
```

- Lỗi: 401/403 chung.
- Ghi chú: chưa có phân trang/lọc.

### POST /ai/alerts/{alert_id}/feedback — phản hồi cảnh báo

- Java proxy: `POST /api/ai/alerts/{alert_id}/feedback` → AI cùng đường dẫn dưới `/ai`
- Quyền: `tax` → `ACCOUNTANT`, `OWNER`.
- Request: path `alert_id` (string tuỳ ý); body object JSON tuỳ ý.

```json
{"is_correct": false, "note": "Mặt hàng này đã áp đúng 5%"}
```

- Response 200:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `alert_id` | string | Lặp lại path |
| `status` | `"recorded"` | |
| `feedback` | object | Lặp lại body |

```json
{"alert_id": "a-001", "status": "recorded", "feedback": {"is_correct": false, "note": "Mặt hàng này đã áp đúng 5%"}}
```

- Lỗi: 401/403 chung; 422 `invalid_input`.
- Ghi chú: **hiện không lưu** feedback ở đâu cả.

---

## P4 — Kho luật cho TAX_REVIEWER/OWNER

> **Vì sao ưu tiên:** người duyệt luật cần đưa văn bản mới vào chat; đây là nhóm route lớn nhất và có quy tắc trạng thái chặt.

### Vòng đời nháp → công bố

Trạng thái lưu của **văn bản** (`DocumentStatus`): `pending`, `in_review`, `active`, `superseded`, `expired`, `failed`, `rejected`, `withdrawn`. Trạng thái **phiên bản** (`VersionStatus`): `ingesting`, `in_review`, `published`, `rejected`, `failed`. Trạng thái **chunk**: `staged`, `active`, `superseded`, `archived`.

```
Văn bản mới:
  upload ──> [pending]  (version: ingesting)
                │ job xong                         │ job lỗi / kẹt > 30 phút khi reject/delete
                v                                  v
           [in_review] (version: in_review)     [failed]
             │ publish            │ reject
             v                    v
          [active] <────────── [rejected]   ──(upload version)──> [pending]
             │ withdraw  ^ reinstate
             v           │
         [withdrawn] ────┘

Văn bản đang active, tải phiên bản mới:
  [active] + version ingesting → in_review → publish (active giữ nguyên, chunk cũ → superseded)
                                           → reject  (active giữ nguyên, nháp bị xoá chunk)
  restore: đưa một phiên bản published cũ trở lại active.
```

Quy tắc chuyển trạng thái (`ingestion/domain/lifecycle.py` `DOCUMENT_TRANSITIONS`; ngoài bảng → 409 `invalid_state`):

| Sự kiện | Trạng thái văn bản hiện tại → sau |
|---|---|
| upload phiên bản mới | `active`→`active`, `rejected`→`pending`, `failed`→`pending` (không cho `withdrawn`, `pending`, `in_review`) |
| publish | `in_review`→`active`, `active`→`active` (phiên bản phải `in_review`) |
| reject | `in_review`→`rejected`, `active`→`active`, `withdrawn`→`withdrawn` (phiên bản phải `in_review`) |
| restore | `active`→`active` (phiên bản phải `published`, khác phiên bản đang active) |
| withdraw | `active`→`withdrawn` |
| reinstate | `withdrawn`→`active` |
| delete | chỉ khi chưa từng công bố và trạng thái thuộc `in_review`, `failed`, `rejected` |

- Mỗi văn bản tối đa **một** phiên bản chờ (`ingesting`/`in_review`), vượt → 409 `pending_version_exists`.
- Văn bản bị thay/bãi bỏ vẫn có `status="active"` (lưu) kèm `effective_to`; trạng thái tính `effective_status` mới cho `superseded`/`expired`/`not_yet_effective`. Java/FE hiển thị theo `effective_status`.
- Mọi thao tác ghi có dòng trong `GET /ai/admin/audit`.
- Mã thuế hợp lệ cho `tax_types` (`app/tax_codes.py` `ALL_CODES`): `VAT`, `CIT`, `PIT`, `SCT`, `FEE`, `INVOICE`, `TAX_ADMIN`, `PENALTY`, `HKD`, `ACCOUNTING`, `OTHER`. Mã khác → 422 `invalid_input`.
- Loại file hỗ trợ (`ingestion/extract.py` `SUPPORTED`): `.pdf`, `.docx`, `.html`, `.htm` (theo đuôi tên file hoặc `minio_key`). Khác → 422 `invalid_input`.
- **Khoá MinIO `legal/<uuid>/<tên file>` thuộc AI**: AI tự lưu file upload dưới tiền tố này và **xoá** object khớp mẫu đó khi xoá nháp hoặc upload lỗi. Java không ghi và không đăng ký (`POST /ai/documents`) object dưới `legal/<uuid>/`; dùng tiền tố riêng (ví dụ `java-legal/…`).

**`RelationIn`** (dùng trong `relations` của upload và `PUT …/relations`):

| Trường | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `relation_type` | enum | có | `replaces`, `amends`, `repeals` | Văn bản này thay / sửa / bãi bỏ văn bản đích |
| `target_document_id` | UUID \| null | đúng một trong hai | | |
| `target_document_number` | string \| null | đúng một trong hai | 1..100; phải khớp đúng một văn bản | Khớp nhiều → 422 `ambiguous_relation_target` |
| `effective_from` | date \| null | bắt buộc với `replaces`, `repeals` | Phải sau `effective_from` của đích | `amends` thiếu thì lấy `effective_from` của văn bản nguồn |
| `affected_paths` | string[] | bắt buộc (≥ 1) với `amends` mới | ≤ 200 phần tử, mỗi phần tử 1..512 ký tự; phải có trong văn bản đích | Ví dụ `["Điều 3"]` |
| `note` | string \| null | không | ≤ 2000 | |

Đích phải `active` (trừ quan hệ đã có từ trước), không trỏ chính mình, không trùng đích, không tạo vòng `replaces` → 422 `invalid_relation`.

**`DocumentJobCreated`** (response chung của 3 endpoint tạo nháp):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id` | string | |
| `job_id` | string | Job `document_ingestion` |
| `version_id` | string \| null | Phiên bản nháp (trạng thái `ingesting`); dùng cho preview/publish |
| `status` | `"queued"` | |

**`VersionActionResult`** (response chung của publish/reject/restore/withdraw/reinstate):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id` | string | |
| `version_id` | string \| null | Phiên bản bị tác động (withdraw/reinstate: phiên bản active) |
| `status` | DocumentStatus | Trạng thái lưu của văn bản sau thao tác |
| `active_version_id` | string \| null | |
| `related_document_ids` | string[] | Văn bản đích bị ảnh hưởng (chỉ publish có thể khác rỗng) |

### POST /ai/documents/upload — tải văn bản mới (multipart)

- Java proxy: `POST /api/ai/documents/upload` → AI `POST /ai/documents/upload`
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; **chỉ người dùng thật**.
- Request:
  - Headers: `Authorization`, `Content-Type: multipart/form-data; boundary=…`.
  - Form fields (`multipart/form-data`):

| Field | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `file` | file | có | ≤ `LEGAL_UPLOAD_MAX_BYTES` (20 MiB), không rỗng, đuôi `.pdf/.docx/.html/.htm` | |
| `document_number` | string | có | 1..100 | Số hiệu, ví dụ `219/2013/TT-BTC` |
| `title` | string | có | ≥ 1 | |
| `document_type` | string | không | ≤ 50, mặc định `thong_tu` | |
| `issuer` | string | không | ≤ 255 | |
| `issued_date` | date `YYYY-MM-DD` | không | | |
| `effective_from` | date | không | | |
| `effective_to` | date | không | > `effective_from` (ngày kết thúc loại trừ) | |
| `source_type` | string | không | mặc định `legal`; chỉ `user_guide` được giữ, mọi giá trị khác thành `legal` | |
| `tax_types` | **chuỗi JSON** | không | Mảng mã thuế, ví dụ `["VAT"]`; rỗng/không gửi → AI tự gắn | |
| `relations` | **chuỗi JSON** | không | Mảng `RelationIn` | Lưu trên nháp, áp khi publish |

Ví dụ thân multipart (rút gọn):

```
--BOUNDARY
Content-Disposition: form-data; name="file"; filename="TT_219_2013.pdf"
Content-Type: application/pdf

<bytes…>
--BOUNDARY
Content-Disposition: form-data; name="document_number"

219/2013/TT-BTC
--BOUNDARY
Content-Disposition: form-data; name="title"

Thông tư hướng dẫn thi hành Luật Thuế giá trị gia tăng
--BOUNDARY
Content-Disposition: form-data; name="effective_from"

2014-01-01
--BOUNDARY
Content-Disposition: form-data; name="tax_types"

["VAT"]
--BOUNDARY
Content-Disposition: form-data; name="relations"

[{"relation_type":"replaces","target_document_number":"06/2012/TT-BTC","effective_from":"2014-01-01"}]
--BOUNDARY--
```

Cách Java proxy multipart: cách đơn giản nhất là **chuyển nguyên luồng body** cùng header `Content-Type` gốc (có boundary), không parse lại. Nếu Spring đã parse (`MultipartFile`), dựng lại với đúng tên field, `tax_types`/`relations` là **part dạng text** chứa chuỗi JSON:

```java
MultipartBodyBuilder parts = new MultipartBodyBuilder();
parts.part("file", file.getResource()).filename(file.getOriginalFilename())
     .contentType(MediaType.parseMediaType(file.getContentType()));
parts.part("document_number", documentNumber);
parts.part("title", title);
if (effectiveFrom != null) parts.part("effective_from", effectiveFrom.toString());   // YYYY-MM-DD
if (taxTypesJson != null) parts.part("tax_types", taxTypesJson);                     // ví dụ "[\"VAT\"]"
if (relationsJson != null) parts.part("relations", relationsJson);                   // mảng RelationIn dạng chuỗi
webClient.post().uri(aiBaseUrl + "/ai/documents/upload")
    .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
    .contentType(MediaType.MULTIPART_FORM_DATA)
    .body(BodyInserters.fromMultipartData(parts.build()))
    .retrieve().toEntity(String.class);
```

Field không có giá trị thì bỏ hẳn, không gửi chuỗi rỗng; ngày luôn ở dạng `YYYY-MM-DD` (sai dạng → 422 `invalid_input`).

- Response 200 `DocumentJobCreated`:

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "job_id": "c8a1d2e3-f4b5-4c6d-8e7f-9a0b1c2d3e4f",
  "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
  "status": "queued"
}
```

- Lỗi:

| HTTP | `code` | Khi nào |
|---|---|---|
| 401/403 | chung | JWT; `service_principal_forbidden`; `role_forbidden` |
| 400 | `invalid_input` | Multipart hỏng |
| 409 | `duplicate_file` | Cùng nội dung file (SHA-256) đã có; body có `document_id`, `version_id` |
| 422 | `invalid_input` | Thiếu field bắt buộc; loại file không hỗ trợ; mã thuế lạ; `tax_types`/`relations` không phải mảng JSON hợp lệ |
| 422 | `empty_file`, `file_too_large`, `invalid_dates` | |
| 422 | `invalid_relation`, `ambiguous_relation_target` | Quan hệ sai |
| 503 | `not_ready` | Không ghi được hàng đợi (nháp được đánh `failed` với `queue_unavailable`) |

- Ghi chú: Java/ingress nên chặn `Content-Length` > 20 MiB trước (AI chỉ kiểm sau khi đọc). Timeout 60 s, không retry. Văn bản **chưa vào chat** cho tới khi publish. Theo dõi bằng callback `job.finished` hoặc `GET /ai/jobs/{job_id}`, rồi `GET /ai/documents/{document_id}`.

### POST /ai/documents — đăng ký file Java đã lưu MinIO

- Java proxy: `POST /api/ai/documents` → AI `POST /ai/documents` (Java tự lưu file vào bucket MinIO dùng chung, rồi gọi endpoint này).
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: headers `Authorization`, `Content-Type: application/json`; body `DocumentIngestRequest`:

| Trường | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `document_id` | UUID \| null | không | không nằm trong `replaces` | Có và đã tồn tại: thêm phiên bản mới cho văn bản đó (audit `upload_version`). Có nhưng **chưa tồn tại**: **không** trả 404, tạo văn bản mới mang đúng id này (`status="pending"`, audit `upload`; `admin_service.register_stored` gọi `_draft(..., must_exist=False)`, khác `POST …/versions` dùng `must_exist=True`). Không gửi: tạo văn bản mới với id ngẫu nhiên |
| `minio_key` | string | có | 1..512; đuôi `.pdf/.docx/.html/.htm`; **không** dùng tiền tố `legal/<uuid>/` | Khoá object trong bucket `MINIO_BUCKET` (mặc định `legal-docs`) |
| `document_number` | string | có | 1..100 | |
| `title` | string | có | ≥ 1 | |
| `document_type` | string | không | ≤ 50, mặc định `thong_tu` | |
| `issuer` | string \| null | không | | |
| `issued_date` | date \| null | không | | |
| `effective_from` | date \| null | **bắt buộc khi có `replaces`** | | Phải gửi trong chính request này (kể cả khi văn bản đã có `effective_from`); thiếu → 422 `invalid_relation` |
| `effective_to` | date \| null | không | > `effective_from` | |
| `source_type` | enum | không | `legal` (mặc định), `user_guide` | |
| `replaces` | UUID[] | không | ≤ 50 | Mỗi id thành một quan hệ `replaces` với `effective_from` của văn bản |
| `uploaded_by` | integer \| null | không | > 0 | **Bị bỏ qua**: người tải là `sub` của JWT |

```json
{
  "document_id": null,
  "minio_key": "java-legal/2026/10/TT_80_2021.pdf",
  "document_number": "80/2021/TT-BTC",
  "title": "Thông tư hướng dẫn Luật Quản lý thuế",
  "document_type": "thong_tu",
  "issuer": "Bộ Tài chính",
  "issued_date": "2021-09-29",
  "effective_from": "2022-01-01",
  "effective_to": null,
  "source_type": "legal",
  "replaces": ["1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b"]
}
```

- Response 200 `DocumentJobCreated` (như upload).

```json
{"document_id": "0b1c2d3e-4f5a-4b6c-8d7e-9f0a1b2c3d4e", "job_id": "d1e2f3a4-b5c6-4d7e-8f9a-0b1c2d3e4f5a", "version_id": "2a3b4c5d-6e7f-4a8b-9c0d-1e2f3a4b5c6d", "status": "queued"}
```

- Lỗi: 401/403 chung; 409 `pending_version_exists`, `invalid_state` (văn bản `withdrawn`/`pending`/`in_review`); 422 `invalid_input` (schema, loại file, `document_id` nằm trong `replaces`, `effective_to <= effective_from` từ validator schema), `invalid_dates`, `invalid_relation` (ví dụ `replaces` thiếu `effective_from`); 503 `not_ready`.
- Ghi chú: AI không băm nội dung file ở đường này nên không phát hiện `duplicate_file`. Trường để trống không xoá metadata đã có của văn bản. File phải tồn tại khi worker chạy; thiếu file → job `failed`. AI không xoá object Java đăng ký.

### GET /ai/documents/{document_id}/status — trạng thái lưu (rút gọn)

- Java proxy: `GET /api/ai/documents/{document_id}/status` → AI cùng đường dẫn
- Quyền: `legal_read` → `*`.
- Request: path `document_id` (UUID).
- Response 200 (openapi ≠ code: openapi chỉ khai `object`; trường từ `document_registry.py` `status`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id` | string | |
| `status` | DocumentStatus | Trạng thái **lưu** |
| `chunk_count` | integer | |
| `tax_types` | string[] | |
| `error` | string \| null | Mã lỗi nạp gần nhất |

```json
{"document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d", "status": "in_review", "chunk_count": 0, "tax_types": ["VAT"], "error": null}
```

- Lỗi: 401/403 chung; 404 `not_found`; 422 `invalid_input`.
- Ghi chú: endpoint cũ, giữ để tương thích; màn hình mới dùng `GET /ai/documents/{document_id}`.

### GET /ai/documents — danh sách văn bản

- Java proxy: `GET /api/ai/documents` → AI `GET /ai/documents`
- Quyền: `legal_read` → `*`.
- Request: query:

| Tham số | Kiểu | Mặc định | Giới hạn / ý nghĩa |
|---|---|---|---|
| `q` | string | — | ≤ 200; tìm theo số hiệu hoặc tiêu đề, không phân biệt hoa thường |
| `tax_type` | string | — | ≤ 20; một mã thuế |
| `status` | enum | — | Lọc theo **trạng thái tính** hôm nay: `pending`, `in_review`, `active`, `superseded`, `expired`, `failed`, `rejected`, `withdrawn`, `not_yet_effective` |
| `document_type` | string | — | ≤ 50 |
| `as_of_date` | date | — | Chỉ văn bản có hiệu lực ngày đó |
| `page` | integer | 1 | ≥ 1 |
| `size` | integer | 20 | 1..100 |

- Response 200 `LegalDocumentPage`, sắp `document_number` tăng dần rồi `id` (`legal_catalog_queries.py` `list_documents`), phân trang offset, `total` = số văn bản khớp bộ lọc:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[]` | LegalDocumentSummary[] | |
| `items[].document_id` | string | |
| `items[].document_number` | string | |
| `items[].title` | string | |
| `items[].document_type` | string | |
| `items[].issuer` | string \| null | |
| `items[].issued_date`, `items[].effective_from`, `items[].effective_to` | date \| null | `effective_to` loại trừ |
| `items[].status` | DocumentStatus | Trạng thái lưu |
| `items[].effective_status` | string | Trạng thái tính hôm nay: DocumentStatus hoặc `not_yet_effective` |
| `items[].tax_types` | string[] | |
| `items[].chunk_count` | integer | |
| `items[].active_version_id` | string \| null | |
| `items[].pending_version` | object \| null | `{version_id, version_no, review_status}` của nháp đang chờ |
| `items[].updated_at` | datetime | |
| `page`, `size`, `total` | integer | |

```json
{
  "items": [
    {
      "document_id": "1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b",
      "document_number": "219/2013/TT-BTC",
      "title": "Thông tư hướng dẫn thi hành Luật Thuế giá trị gia tăng …",
      "document_type": "thong_tu",
      "issuer": "Bộ Tài chính",
      "issued_date": "2013-12-31",
      "effective_from": "2014-01-01",
      "effective_to": "2025-07-01",
      "status": "active",
      "effective_status": "superseded",
      "tax_types": ["VAT"],
      "chunk_count": 412,
      "active_version_id": "4d5e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f7a",
      "pending_version": null,
      "updated_at": "2026-10-29T09:41:07.551820Z"
    }
  ],
  "page": 1,
  "size": 20,
  "total": 1
}
```

- Lỗi: 401/403 chung; 422 `invalid_input`.
- Ghi chú: cache theo trang được; làm mới khi nhận `legal.corpus_changed` hoặc sau thao tác ghi.

### GET /ai/documents/{document_id} — chi tiết văn bản

- Java proxy: `GET /api/ai/documents/{document_id}` → AI cùng đường dẫn
- Quyền: `legal_read` → `*`.
- Request: path `document_id` (UUID).
- Response 200 `LegalDocumentDetail` = mọi trường của `LegalDocumentSummary` cộng:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `error` | string \| null | |
| `uploaded_by` | integer \| null | |
| `created_at` | datetime | |
| `versions[]` | LegalVersionView[] | Sắp `version_no` giảm dần (mới nhất trước) |
| `versions[].version_id` | string | |
| `versions[].version_no` | integer | |
| `versions[].review_status` | VersionStatus | `ingesting`, `in_review`, `published`, `rejected`, `failed` |
| `versions[].file_hash` | string \| null | SHA-256 (null với file Java đăng ký) |
| `versions[].minio_key` | string | |
| `versions[].uploaded_by` | integer \| null | |
| `versions[].created_at` | datetime | |
| `versions[].published_at` | datetime \| null | |
| `versions[].published_by` | integer \| null | |
| `versions[].ingest_report` | object | `{articles, appendices, clauses, forms, chunks, tax_types[], warnings[]}` sau khi nạp (`warnings` có thể chứa `no_article_structure`, `split_oversized_units:<n>`) |
| `versions[].pending_relations` | object[] | `{target_document_id, relation_type, effective_from, affected_paths[], note}` chờ áp khi publish |
| `relations.outgoing[]`, `relations.incoming[]` | LegalRelationView[] | `{relation_id, relation_type, document_id (văn bản phía bên kia), document_number, title, status, effective_from, affected_paths[], note}` |
| `chunk_counts` | object | Số chunk theo trạng thái; **luôn đủ 4 khoá** `staged`, `active`, `superseded`, `archived` (0 khi không có) |

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "document_number": "181/2025/NĐ-CP",
  "title": "Nghị định quy định chi tiết Luật Thuế giá trị gia tăng",
  "document_type": "nghi_dinh",
  "issuer": "Chính phủ",
  "issued_date": "2025-07-01",
  "effective_from": "2025-07-01",
  "effective_to": null,
  "status": "in_review",
  "effective_status": "in_review",
  "tax_types": ["VAT"],
  "chunk_count": 0,
  "active_version_id": null,
  "pending_version": {"version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "version_no": 1, "review_status": "in_review"},
  "updated_at": "2026-10-30T03:20:10.950000Z",
  "error": null,
  "uploaded_by": 12,
  "created_at": "2026-10-30T03:19:02.100000Z",
  "versions": [
    {
      "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
      "version_no": 1,
      "review_status": "in_review",
      "file_hash": "b5d4…",
      "minio_key": "legal/0f1e2d3c-4b5a-4968-8778-695a4b3c2d1e/ND_181_2025.pdf",
      "uploaded_by": 12,
      "created_at": "2026-10-30T03:19:02.100000Z",
      "published_at": null,
      "published_by": null,
      "ingest_report": {"articles": 24, "appendices": 1, "clauses": 87, "forms": 0, "chunks": 112, "tax_types": ["VAT"], "warnings": []},
      "pending_relations": [
        {"target_document_id": "1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b", "relation_type": "replaces", "effective_from": "2025-07-01", "affected_paths": [], "note": null}
      ]
    }
  ],
  "relations": {"outgoing": [], "incoming": []},
  "chunk_counts": {"staged": 112, "active": 0, "superseded": 0, "archived": 0}
}
```

- Lỗi: 401/403 chung; 404 `not_found`; 422 `invalid_input`.
- Ghi chú: FE cần giữ `active_version_id` của lần đọc này để gửi `expected_active_version_id` khi publish/restore.

### GET /ai/documents/{document_id}/versions/{version_id}/preview — xem trước phiên bản

- Java proxy: `GET /api/ai/documents/{document_id}/versions/{version_id}/preview` → AI cùng đường dẫn
- Quyền: `legal_read` → `*`.
- Request: path `document_id`, `version_id` (UUID); query `page` (mặc định 1, ≥ 1), `size` (mặc định 50, 1..100) phân trang `structure`.
- Response 200 `LegalVersionPreview`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id`, `version_id` | string | |
| `version_no` | integer | |
| `review_status` | VersionStatus | |
| `ingest_report` | object | Như trên |
| `pending_relations` | object[] | |
| `against_version_id` | string \| null | Phiên bản active đem ra so (null nếu chưa từng công bố) |
| `diff.added`, `diff.removed`, `diff.changed` | string[] | `structure_path` thêm/bớt/đổi nội dung so với phiên bản active |
| `structure` | LegalChunkPage | Chunk của phiên bản này (xem endpoint chunks) |

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
  "version_no": 2,
  "review_status": "in_review",
  "ingest_report": {"articles": 24, "appendices": 1, "clauses": 87, "forms": 0, "chunks": 112, "tax_types": ["VAT"], "warnings": []},
  "pending_relations": [],
  "against_version_id": "4d5e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f7a",
  "diff": {"added": ["Điều 25"], "removed": [], "changed": ["Điều 3 > Khoản 2"]},
  "structure": {
    "items": [
      {
        "chunk_id": "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d",
        "document_version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
        "structure_path": "Điều 1 > Khoản 1",
        "level": "khoan",
        "order_no": 1,
        "status": "staged",
        "effective_from": "2025-07-01",
        "effective_to": null,
        "tax_types": ["VAT"],
        "token_count": 186,
        "content": "1. Nghị định này quy định chi tiết …",
        "replaced_by": null
      }
    ],
    "page": 1,
    "size": 50,
    "total": 112
  }
}
```

- Lỗi: 401/403 chung; 404 `not_found` ("Version not found"); 422 `invalid_input`.

### GET /ai/documents/{document_id}/chunks — chunk của văn bản

- Java proxy: `GET /api/ai/documents/{document_id}/chunks` → AI cùng đường dẫn
- Quyền: `legal_read` → `*`.
- Request: path `document_id` (UUID); query:

| Tham số | Kiểu | Mặc định | Ý nghĩa |
|---|---|---|---|
| `structure_path` | string | — | ≤ 512; ví dụ `Điều 3` (gồm cả các khoản) |
| `status` | enum | — | `staged`, `active`, `superseded`, `archived` |
| `version_id` | UUID | — | |
| `chunk_id` | UUID | — | Mở đúng một chunk đã được trích dẫn (kể cả khi phiên bản đã đổi) |
| `page` | integer | 1 | ≥ 1 |
| `size` | integer | 50 | 1..100 |

- Response 200 `LegalChunkPage`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[].chunk_id` | string | |
| `items[].document_version_id` | string \| null | |
| `items[].structure_path` | string | |
| `items[].level` | string | Ví dụ `dieu`, `khoan`, `bieu_mau` |
| `items[].order_no` | integer | |
| `items[].status` | ChunkStatus | |
| `items[].effective_from`, `items[].effective_to` | date \| null | |
| `items[].tax_types` | string[] | |
| `items[].token_count` | integer | |
| `items[].content` | string | |
| `items[].replaced_by` | object \| null | `{version_id: string\|null (phiên bản active mới hơn), documents: LegalRelationView[] (văn bản thay/bãi bỏ, hoặc sửa đổi đúng path này)}` |
| `page`, `size`, `total` | integer | |

```json
{
  "items": [
    {
      "chunk_id": "787e4b23-b4b4-4f62-8dd9-6e56d598b038",
      "document_version_id": "5e6f7a8b-9c0d-4e1f-8a2b-3c4d5e6f7a8b",
      "structure_path": "Điều 14",
      "level": "dieu",
      "order_no": 14,
      "status": "active",
      "effective_from": "2026-07-01",
      "effective_to": null,
      "tax_types": ["INVOICE"],
      "token_count": 642,
      "content": "Điều 14. … Trường hợp người bán hàng hóa, cung cấp dịch vụ sử dụng hóa đơn điện tử có mã …",
      "replaced_by": null
    }
  ],
  "page": 1,
  "size": 50,
  "total": 1
}
```

- Lỗi: 401/403 chung; 404 `not_found` (không có văn bản); 422 `invalid_input`.
- Ghi chú: citation của chat chỉ có `chunk_id` và `document_number`, không có `document_id`. Để mở nguồn từ citation, Java/FE tra `document_id` bằng `GET /ai/documents?q=<document_number>` rồi gọi endpoint này với `chunk_id` (xem Z).

### GET /ai/documents/{document_id}/validity — hiệu lực hôm nay

- Java proxy: `GET /api/ai/documents/{document_id}/validity` → AI cùng đường dẫn
- Quyền: `legal_read` → `*`.
- Request: path `document_id` (UUID).
- Response 200 (openapi ≠ code: openapi chỉ khai `object`; trường từ `document_registry.py` `validity`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id` | string | |
| `document_number` | string | |
| `status` | string | Trạng thái **tính** hôm nay: `active`, `superseded`, `expired`, `not_yet_effective`, hoặc trạng thái lưu với văn bản không vào chat (`pending`, `in_review`, `failed`, `rejected`, `withdrawn`) |
| `effective_from`, `effective_to` | date \| null | |
| `superseded_by` | string[] | Id các văn bản có quan hệ `replaces` tới văn bản này |

```json
{
  "document_id": "1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b",
  "document_number": "219/2013/TT-BTC",
  "status": "superseded",
  "effective_from": "2014-01-01",
  "effective_to": "2025-07-01",
  "superseded_by": ["6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d"]
}
```

- Lỗi: 401/403 chung; 404 `not_found`; 422 `invalid_input`.
- Ghi chú: không coi mọi giá trị khác `active` là "hết hiệu lực" (`not_yet_effective`, `in_review`…).

### POST /ai/documents/{document_id}/versions — tải phiên bản thay thế (multipart)

- Java proxy: `POST /api/ai/documents/{document_id}/versions` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: path `document_id` (UUID); multipart như upload nhưng **mọi field trừ `file` đều tuỳ chọn** và **không có `source_type`**:

| Field | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `file` | file | có | như upload | |
| `document_number` | string | không | 1..100 | Chỉ field được gửi mới đổi metadata trên nháp |
| `title` | string | không | ≥ 1 | |
| `document_type` | string | không | ≤ 50 | |
| `issuer` | string | không | ≤ 255 | |
| `issued_date`, `effective_from`, `effective_to` | date | không | | |
| `tax_types` | chuỗi JSON | không | mảng mã thuế | |
| `relations` | chuỗi JSON | không | mảng `RelationIn` | Áp khi publish |

- Response 200 `DocumentJobCreated`:

```json
{"document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d", "job_id": "f0e1d2c3-b4a5-4968-8776-5a4b3c2d1e0f", "version_id": "8c9d0e1f-2a3b-4c4d-9e5f-6a7b8c9d0e1f", "status": "queued"}
```

- Lỗi: như upload, cộng 404 `not_found` (không có văn bản), 409 `pending_version_exists`, 409 `invalid_state` (văn bản `withdrawn`, `pending`, `in_review`: phải `reinstate` hoặc xử lý nháp trước).
- Ghi chú: chat vẫn dùng phiên bản active cũ cho tới khi publish phiên bản này.

### POST /ai/documents/{document_id}/versions/{version_id}/publish — công bố

- Java proxy: `POST /api/ai/documents/{document_id}/versions/{version_id}/publish` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: path `document_id`, `version_id` (UUID); body `PublishRequest`:

| Trường | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `expected_active_version_id` | UUID \| null | **có** (khoá phải có mặt, giá trị được `null`) | `active_version_id` người duyệt đang thấy; `null` với văn bản chưa từng công bố |

```json
{"expected_active_version_id": "4d5e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f7a"}
```

- Response 200 `VersionActionResult`:

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
  "status": "active",
  "active_version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
  "related_document_ids": ["1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b"]
}
```

- Lỗi:

| HTTP | `code` | Khi nào |
|---|---|---|
| 401/403 | chung | |
| 404 | `not_found` | Không có văn bản hoặc phiên bản |
| 409 | `version_not_ready` | Phiên bản còn `ingesting` |
| 409 | `invalid_state` | Phiên bản không `in_review`; văn bản không `in_review`/`active` (ví dụ `withdrawn`); phiên bản không còn chunk nháp |
| 409 | `stale_active_version` | `expected_active_version_id` lệch: tải lại chi tiết rồi quyết định lại |
| 422 | `invalid_input` | Thiếu khoá `expected_active_version_id`, sai UUID |
| 422 | `invalid_relation` | Quan hệ chờ áp không còn hợp lệ (đích bị withdraw, vòng…) |

- Ghi chú: một transaction; sau commit phát `legal.corpus_changed` (`action="publish"`). Không retry tự động; khi timeout đọc lại chi tiết để biết đã công bố chưa.

### POST /ai/documents/{document_id}/versions/{version_id}/reject — từ chối nháp

- Java proxy: `POST /api/ai/documents/{document_id}/versions/{version_id}/reject` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: body `ReasonRequest`:

| Trường | Kiểu | Bắt buộc | Ràng buộc |
|---|---|---|---|
| `reason` | string | có | 1..4000, không chỉ khoảng trắng |

```json
{"reason": "File quét thiếu trang 3–5, cần tải lại bản đầy đủ"}
```

- Response 200 `VersionActionResult`:

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
  "status": "rejected",
  "active_version_id": null,
  "related_document_ids": []
}
```

- Lỗi: 401/403 chung; 404 `not_found`; 409 `version_not_ready` (còn `ingesting`, chưa quá hạn kẹt), 409 `invalid_state`; 422 `invalid_input`, `reason_required`.
- Ghi chú: nháp `ingesting` quá `LEGAL_INGEST_STALE_MINUTES` (mặc định 30) thì được đánh `failed` (`ingest_timeout`) thay vì 409, response `status` theo đó (văn bản `pending` → `failed`). Không phát `legal.corpus_changed`. File MinIO giữ lại.

### POST /ai/documents/{document_id}/versions/{version_id}/restore — quay về phiên bản cũ

- Java proxy: `POST /api/ai/documents/{document_id}/versions/{version_id}/restore` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: body `RestoreRequest`:

| Trường | Kiểu | Bắt buộc | Ràng buộc |
|---|---|---|---|
| `expected_active_version_id` | UUID \| null | có (khoá phải có) | |
| `reason` | string | có | 1..4000 |

```json
{"expected_active_version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "reason": "Phiên bản 2 tách sai Điều 3, quay lại phiên bản 1"}
```

- Response 200 `VersionActionResult`:

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "version_id": "4d5e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f7a",
  "status": "active",
  "active_version_id": "4d5e6f7a-8b9c-4d0e-9f1a-2b3c4d5e6f7a",
  "related_document_ids": []
}
```

- Lỗi: 401/403 chung; 404 `not_found`; 409 `invalid_state` (phiên bản không `published`, đã là active, phiên bản legacy migrate, không còn chunk để khôi phục, văn bản không `active`), 409 `stale_active_version`; 422 `invalid_input`, `reason_required`.
- Ghi chú: không đảo các quan hệ đã áp. Phát `legal.corpus_changed` (`action="restore_version"`).

### POST /ai/documents/{document_id}/withdraw — ngừng dùng văn bản

- Java proxy: `POST /api/ai/documents/{document_id}/withdraw` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: body `ReasonRequest` `{"reason": "…"}` (1..4000).

```json
{"reason": "Văn bản bị tòa án tuyên vô hiệu, tạm ẩn khỏi chat"}
```

- Response 200 `VersionActionResult`:

```json
{"document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d", "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "status": "withdrawn", "active_version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "related_document_ids": []}
```

- Lỗi: 401/403 chung; 404 `not_found`; 409 `invalid_state` (văn bản không `active`); 422 `invalid_input`, `reason_required`.
- Ghi chú: chỉ đổi trạng thái văn bản; chunk và quan hệ giữ nguyên. Rủi ro: withdraw văn bản B đã thay văn bản A thì A vẫn giữ `effective_to` do B đặt → chủ đề đó không còn nguồn trong chat. FE nên cảnh báo khi văn bản có quan hệ đi. Phát `legal.corpus_changed` (`action="withdraw"`).

### POST /ai/documents/{document_id}/reinstate — dùng lại văn bản

- Java proxy: `POST /api/ai/documents/{document_id}/reinstate` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: body `ReasonRequest`.

```json
{"reason": "Đã xác minh văn bản vẫn còn hiệu lực"}
```

- Response 200 `VersionActionResult`:

```json
{"document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d", "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "status": "active", "active_version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "related_document_ids": []}
```

- Lỗi: 401/403 chung; 404 `not_found`; 409 `invalid_state` (văn bản không `withdrawn`); 422 `invalid_input`, `reason_required`.
- Ghi chú: phát `legal.corpus_changed` (`action="reinstate"`).

### PATCH /ai/documents/{document_id} — sửa metadata

- Java proxy: `PATCH /api/ai/documents/{document_id}` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: body `DocumentMetadataPatch`; **chỉ gửi trường muốn đổi** (trường có mặt mới được áp):

| Trường | Kiểu | Bắt buộc | Ràng buộc |
|---|---|---|---|
| `document_number` | string | không | 1..100; không được gửi `null` |
| `title` | string | không | ≥ 1; không được `null` |
| `document_type` | string | không | 1..50; không được `null` |
| `issuer` | string \| null | không | ≤ 255; `null` để xoá |
| `issued_date` | date \| null | không | |
| `effective_from` | date \| null | không | |
| `effective_to` | date \| null | không | > `effective_from` sau khi gộp |
| `tax_types` | string[] \| null | không | ≤ 20; mã hợp lệ |
| `reason` | string | **có** | 1..4000 |

```json
{"effective_to": "2026-07-01", "tax_types": ["VAT", "INVOICE"], "reason": "Bổ sung ngày hết hiệu lực theo Nghị định 254/2026/NĐ-CP"}
```

- Response 200 `MetadataUpdated`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id` | string | |
| `updated` | string[] | Tên trường đã đổi, sắp chữ cái |

```json
{"document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d", "updated": ["effective_to", "tax_types"]}
```

- Lỗi: 401/403 chung; 404 `not_found`; 422 `invalid_input` (không có trường nào để đổi, `null` cho trường bắt buộc, mã thuế lạ), `invalid_dates`, `reason_required`.
- Ghi chú: áp ngay lên văn bản, chunk đang active và nháp đang chờ. Phát `legal.corpus_changed` (`action="update_metadata"`) chỉ khi văn bản có phiên bản active và đổi `effective_from`/`effective_to`/`tax_types`.

### PUT /ai/documents/{document_id}/relations — thay toàn bộ quan hệ đi

- Java proxy: `PUT /api/ai/documents/{document_id}/relations` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: body `RelationsUpdate`:

| Trường | Kiểu | Bắt buộc | Ràng buộc |
|---|---|---|---|
| `relations` | RelationIn[] | không (mặc định `[]` = xoá hết) | ≤ 50 |
| `reason` | string \| null | không | ≤ 4000 |

```json
{
  "relations": [
    {"relation_type": "amends", "target_document_id": "1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b", "effective_from": "2026-07-01", "affected_paths": ["Điều 3"], "note": "Sửa thuế suất mục 3"}
  ],
  "reason": "Khai bổ sung phạm vi sửa đổi"
}
```

- Response 200 `RelationsUpdated`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `document_id` | string | |
| `applied` | boolean | `true`: áp ngay (không có nháp); `false`: lưu vào nháp, áp khi publish |
| `relations[]` | RelationOut[] | `{target_document_id, relation_type, effective_from, affected_paths[], note}` |

```json
{
  "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
  "applied": true,
  "relations": [
    {"target_document_id": "1f2e3d4c-5b6a-4987-8a6b-5c4d3e2f1a0b", "relation_type": "amends", "effective_from": "2026-07-01", "affected_paths": ["Điều 3"], "note": "Sửa thuế suất mục 3"}
  ]
}
```

- Lỗi: 401/403 chung; 404 `not_found`; 409 `invalid_state` (văn bản không `active` và không có nháp); 422 `invalid_input`, `invalid_relation`, `ambiguous_relation_target`.
- Ghi chú: quan hệ bị bỏ khỏi danh sách bị xoá nhưng **không** đảo tác động đã áp lên văn bản đích. Khi `applied=true` phát `legal.corpus_changed` (`action="update_relations"`). `amends` cũ không có path được lưu lại nguyên trạng.

### DELETE /ai/documents/{document_id} — xoá bản nháp

- Java proxy: `DELETE /api/ai/documents/{document_id}` → AI cùng đường dẫn
- Quyền: `legal_write` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật.
- Request: path `document_id` (UUID). Không body.
- Response **204** không body.
- Lỗi: 401/403 chung; 404 `not_found`; 409 `document_published` (đã từng công bố: dùng withdraw); 409 `invalid_state` (trạng thái không thuộc `in_review`, `failed`, `rejected`, ví dụ `pending` đang nạp); 422 `invalid_input`.
- Ghi chú: văn bản `pending` có nháp kẹt quá 30 phút được đánh `failed` rồi xoá. AI xoá object MinIO dưới `legal/<uuid>/` sau commit; object Java đăng ký thì không xoá. Không phát `legal.corpus_changed`. openapi ≠ code: openapi chỉ khai 204/422.

### GET /ai/admin/audit — nhật ký kho luật

- Java proxy: `GET /api/ai/admin/audit` → AI `GET /ai/admin/audit`
- Quyền: `legal_read` → `*` (dù nằm dưới `/ai/admin`, không phải `admin_usage`).
- Request: query:

| Tham số | Kiểu | Mặc định | Ràng buộc |
|---|---|---|---|
| `document_id` | UUID | — | |
| `actor_id` | integer | — | > 0 |
| `action` | enum | — | `upload`, `upload_version`, `update_metadata`, `update_relations`, `publish`, `reject`, `restore_version`, `withdraw`, `reinstate`, `delete_draft` |
| `date_from` | date | — | |
| `date_to` | date | — | Bao gồm ngày đó (UTC) |
| `page` | integer | 1 | ≥ 1 |
| `size` | integer | 50 | 1..100 |

- Response 200 `AuditPage`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[].id` | string | |
| `items[].actor_id` | integer | users.id |
| `items[].actor_roles` | string[] | Role trong JWT lúc thao tác |
| `items[].action` | AuditAction | |
| `items[].document_id` | string | |
| `items[].version_id` | string \| null | |
| `items[].before`, `items[].after` | object \| null | Ảnh chụp trước/sau |
| `items[].reason` | string \| null | |
| `items[].created_at` | datetime | |
| `page`, `size`, `total` | integer | |

```json
{
  "items": [
    {
      "id": "b0c1d2e3-f4a5-4b6c-8d7e-9f0a1b2c3d4e",
      "actor_id": 7,
      "actor_roles": ["TAX_REVIEWER"],
      "action": "publish",
      "document_id": "6a0c1b2d-3e4f-4a5b-8c6d-7e8f9a0b1c2d",
      "version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a",
      "before": {"status": "in_review", "active_version_id": null, "metadata": {"…": "…"}},
      "after": {"status": "active", "active_version_id": "93e1f2a3-b4c5-4d6e-8f7a-8b9c0d1e2f3a", "metadata": {"…": "…"}, "relations": []},
      "reason": null,
      "created_at": "2026-10-30T03:25:40.012345Z"
    }
  ],
  "page": 1,
  "size": 50,
  "total": 1
}
```

- Lỗi: 401/403 chung; 422 `invalid_input`.
- Ghi chú: sắp **mới nhất trước** (`created_at` giảm dần rồi `id` giảm dần, `legal_audit_repository.py` `list_audit`), phân trang offset; `date_from`/`date_to` là ngày UTC bao gồm hai đầu.

---

## P5 — Duyệt chuyên gia

> **Vì sao ưu tiên:** đóng vòng chất lượng cho câu trả lời `needs_expert`/bị báo sai; cần sau chat và kho luật vì dùng chung role `TAX_REVIEWER`.

### GET /ai/chat/review-queue — hàng đợi duyệt

- Java proxy: `GET /api/ai/chat/review-queue` → AI `GET /ai/chat/review-queue`
- Quyền: `chat_review` → `TAX_REVIEWER`, `OWNER`; **chỉ người dùng thật**.
- Request: query:

| Tham số | Kiểu | Mặc định | Giới hạn |
|---|---|---|---|
| `status` | enum | `pending` | `pending`, `approved`, `rejected` |
| `page` | integer | 1 | ≥ 1 |
| `size` | integer | 20 | 1..50 |

`pending` = tin nhắn `assistant` có `needs_expert=true` **hoặc** `review_status="pending"`. Sắp cũ nhất trước.

- Response 200 `ReviewQueuePage`:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `items[].message_id` | string | |
| `items[].session_id` | string | |
| `items[].asked_by` | integer \| null | users.id người hỏi |
| `items[].question` | string \| null | Câu hỏi ngay trước câu trả lời |
| `items[].answer` | string | |
| `items[].citations` | Citation[] | |
| `items[].caveats` | string[] | |
| `items[].review_status` | string | `unreviewed`, `pending`, `approved`, `rejected` |
| `items[].needs_expert` | boolean | |
| `items[].created_at` | datetime | |
| `page`, `size` | integer | |

```json
{
  "items": [
    {
      "message_id": "e1c0b9ca-b083-4016-94f0-0238ef7fe73d",
      "session_id": "multiturn-b7725c87-4ffe-481e-bebb-38675e8a7d9d",
      "asked_by": 12,
      "question": "Siêu thị có hóa đơn ghi thuế GTGT đầu vào nhưng hàng được dùng một phần cho hoạt động không chịu thuế. …",
      "answer": "Thuế GTGT đầu vào dùng đồng thời cho hoạt động chịu thuế và không chịu thuế … [C2]",
      "citations": [{"chunk_id": "9aa20520-4568-49e7-9115-03eb5ace575b", "document_number": "18/VBHN-BTC", "structure_path": "Điều 23", "quote": "…", "label": "C2"}],
      "caveats": [],
      "review_status": "pending",
      "needs_expert": true,
      "created_at": "2026-10-30T02:58:13.400215Z"
    }
  ],
  "page": 1,
  "size": 20
}
```

- Lỗi: 401; 403 `service_principal_forbidden`, `role_forbidden`; 422 `invalid_input`.
- Ghi chú: người duyệt mở toàn bộ phiên bằng `GET /ai/chat/{session_id}` (ngoại lệ đọc phiên của người khác).

### POST /ai/chat/{session_id}/expert-review — quyết định duyệt

- Java proxy: `POST /api/ai/chat/{session_id}/expert-review` → AI cùng đường dẫn
- Quyền: `chat_review` → `TAX_REVIEWER`, `OWNER`; chỉ người dùng thật. Người duyệt là `sub` của JWT.
- Request: path `session_id` (string); body `ExpertReviewRequest`:

| Trường | Kiểu | Bắt buộc | Ràng buộc | Mô tả |
|---|---|---|---|---|
| `message_id` | UUID | có | Tin nhắn `assistant` thuộc phiên | |
| `reviewed_answer` | string | không | mặc định `""` | Khác nội dung gốc (sau khi bỏ khoảng trắng) và `approved=true` → tạo tin nhắn `expert` mới |
| `approved` | boolean | không | mặc định `true` | |
| `reason` | string \| null | bắt buộc khi `approved=false` | ≤ 4000 | |
| `citations` | Citation[] | bắt buộc khi sửa câu trả lời mà bản gốc có citation | Mỗi `quote` phải nằm trong chunk `chunk_id` còn hiệu lực hôm nay | Căn cứ của bản sửa |

Không có `reviewer_id` (bị bỏ qua nếu gửi).

```json
{
  "message_id": "e1c0b9ca-b083-4016-94f0-0238ef7fe73d",
  "reviewed_answer": "Thuế GTGT đầu vào dùng chung chỉ được khấu trừ phần tương ứng doanh thu chịu thuế … [C1]",
  "approved": true,
  "reason": null,
  "citations": [
    {"chunk_id": "9aa20520-4568-49e7-9115-03eb5ace575b", "document_number": "18/VBHN-BTC", "structure_path": "Điều 23", "quote": "Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ;", "label": "C1"}
  ]
}
```

- Response 200 (openapi ≠ code: openapi chỉ khai `object`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `session_id` | string | |
| `message_id` | string | Tin nhắn vừa duyệt |
| `status` | string | Trạng thái phiên sau duyệt: `pending_expert` nếu còn tin chờ, ngược lại `active` |
| `approved` | boolean | |

```json
{"session_id": "multiturn-b7725c87-4ffe-481e-bebb-38675e8a7d9d", "message_id": "e1c0b9ca-b083-4016-94f0-0238ef7fe73d", "status": "active", "approved": true}
```

- Lỗi:

| HTTP | `code` | Khi nào |
|---|---|---|
| 401/403 | chung | `service_principal_forbidden`, `role_forbidden` |
| 404 | `not_found` | Không có phiên/tin nhắn, tin nhắn không thuộc phiên hoặc không phải `assistant` |
| 409 | `conflict` | Câu trả lời đã được duyệt (`approved`/`rejected`); hoặc citation không còn hiệu lực |
| 422 | `invalid_input` | Từ chối thiếu `reason`; sửa câu trả lời có căn cứ mà không gửi `citations`; `quote` không thuộc chunk; schema sai |

- Ghi chú: mỗi câu trả lời chỉ duyệt một lần; không retry tự động.

---

## P6 — Dự báo và gợi ý

> **Vì sao ưu tiên:** luồng 3 của AI mới là khung; Java chỉ cần proxy đúng quyền để FE có chỗ gắn sau.

Hiện trạng: `forecast/run` tạo job luôn `failed` (`HANDLER_NOT_IMPLEMENTED`); các GET trả dữ liệu rỗng.

### POST /ai/forecast/run — chạy dự báo

- Java proxy: `POST /api/ai/forecast/run` → AI `POST /ai/forecast/run`
- Quyền: `forecast` → `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER`.
- Request: body object JSON tuỳ ý, lưu vào `scope` job (chưa có trường nào được đọc).

```json
{"product_ids": [101, 102], "horizon_days": 30}
```

- Response 200 `JobCreated`:

```json
{"job_id": "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d", "status": "queued"}
```

- Lỗi: 401/403 chung; 422 `invalid_input`; 503 `not_ready`.
- Ghi chú: theo dõi qua callback/`GET /ai/jobs/{job_id}`; không retry tự động.

### GET /ai/forecast/{product_id} — dự báo mới nhất của sản phẩm

- Java proxy: `GET /api/ai/forecast/{product_id}` → AI cùng đường dẫn
- Quyền: `forecast` → `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER`.
- Request: path `product_id` (integer; không phải số → 422).
- Response 200:

| Trường | Kiểu | Mô tả |
|---|---|---|
| `product_id` | integer | |
| `forecast` | null | Hiện luôn `null` |

```json
{"product_id": 101, "forecast": null}
```

- Lỗi: 401/403 chung; 422 `invalid_input`.

### GET /ai/suggestions/restock — gợi ý nhập hàng

- Java proxy: `GET /api/ai/suggestions/restock` → AI cùng đường dẫn
- Quyền: `forecast` → `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER`.
- Request: không tham số.
- Response 200: `{"items": []}` (`items` là mảng, hình dạng phần tử chưa định nghĩa).

```json
{"items": []}
```

- Lỗi: 401/403 chung.

### GET /ai/suggestions/pricing — gợi ý giá

- Java proxy: `GET /api/ai/suggestions/pricing` → AI cùng đường dẫn
- Quyền: `forecast` → `WAREHOUSE_STAFF`, `ACCOUNTANT`, `OWNER`.
- Request: không tham số.
- Response 200:

```json
{"items": []}
```

- Lỗi: 401/403 chung.

---

## P7 — Không bắt buộc

> **Vì sao ưu tiên thấp:** không nằm trong luồng demo; usage chỉ phục vụ chủ cửa hàng xem chi phí, calculator rules do người phụ trách AI vận hành trực tiếp.

### GET /ai/admin/usage — thống kê token và chi phí

- Java proxy: `GET /api/ai/admin/usage` → AI `GET /ai/admin/usage`
- Quyền: `admin_usage` → `OWNER`.
- Request: query:

| Tham số | Kiểu | Mặc định | Ý nghĩa |
|---|---|---|---|
| `date_from` | date | `date_to` − 30 ngày | Từ đầu ngày (UTC) |
| `date_to` | date | hôm nay | Tới cuối ngày (UTC) |

- Response 200 (openapi ≠ code: openapi chỉ khai `object`):

| Trường | Kiểu | Mô tả |
|---|---|---|
| `from`, `to` | date | Khoảng thực tế |
| `by_flow[]`, `by_model[]` | object[] | Nhóm theo luồng (`tax_qa`, …) hoặc theo model; chỉ tính bản ghi có model |
| `…[].key` | string | Tên luồng hoặc model |
| `…[].calls` | integer | Số lần gọi |
| `…[].input_tokens`, `…[].output_tokens` | integer | |
| `…[].estimated_cost` | number | USD ước tính |
| `…[].fallbacks` | integer | Số lần dùng model dự phòng |

```json
{
  "from": "2026-09-30",
  "to": "2026-10-30",
  "by_flow": [{"key": "tax_qa", "calls": 812, "input_tokens": 6123400, "output_tokens": 401230, "estimated_cost": 3.412, "fallbacks": 4}],
  "by_model": [
    {"key": "google/gemini-2.5-flash", "calls": 640, "input_tokens": 5400100, "output_tokens": 350200, "estimated_cost": 2.98, "fallbacks": 0},
    {"key": "typesafe/jev-1.14-20261014", "calls": 172, "input_tokens": 723300, "output_tokens": 51030, "estimated_cost": 0.432, "fallbacks": 4}
  ]
}
```

- Lỗi: 401/403 chung (`role_forbidden` khi không phải `OWNER`); 422 `invalid_input`.
- Ghi chú: truy vấn tổng hợp trên `ai_traces`; cache 5–15 phút được.

### Calculator rules — không cần proxy

Người dùng đã quyết: **không có màn hình, nhóm platform không cần proxy**. Người phụ trách AI vận hành bằng seed/script gọi thẳng AI. Liệt kê để đầy đủ; chi tiết ở `docs/integration/PLATFORM_INTEGRATION.md` mục 13 và `docs/integration/CALCULATOR_CONTRACT.md`.

| Method | Path | Policy | Ghi chú |
|---|---|---|---|
| GET | `/ai/calculators/rules` | `legal_read` (`*`) | Không cần proxy |
| GET | `/ai/calculators/rules/{rule_id}` | `legal_read` (`*`) | Không cần proxy |
| POST | `/ai/calculators/rules` | `legal_write` (`TAX_REVIEWER`, `OWNER`, user-only), trả 201 | Không cần proxy |
| POST | `/ai/calculators/rules/{rule_id}/confirm` | `legal_write` | Không cần proxy |
| POST | `/ai/calculators/rules/{rule_id}/retire` | `legal_write` | Không cần proxy |
| POST | `/ai/calculators/rules/{rule_id}/flag` | `legal_write` | Không cần proxy |

Nếu Java chỉ proxy theo danh sách cho phép (allowlist), loại `/ai/calculators/**` khỏi danh sách. Nếu proxy theo tiền tố `/api/ai/**`, các route này vẫn được AI bảo vệ bằng policy trên.

---

## Z. Chỗ openapi.json khác code và điểm chưa chắc

### openapi ≠ code (đã theo code trong tài liệu này)

1. **Mã HTTP:** openapi chỉ khai `200` (hoặc `201`/`204`) và `422`. Code còn trả 401, 403, 404, 409, 503, có thể 400/405/500. openapi không có `securitySchemes`/`security`, nên không thể hiện rằng mọi `/ai/**` cần Bearer JWT.
2. **Body 422:** openapi khai `HTTPValidationError` = `{"detail": [...]}`. Code trả `{"code": "invalid_input", "detail": [...]}` (`validation_error_handler`); 422 do code nghiệp vụ có `detail` là chuỗi.
3. **`Idempotency-Key`** của `POST /ai/chat`: openapi `required: false`; code bắt buộc với người dùng (`sub` số), thiếu → 422 `invalid_input`.
4. **Response không có schema** (openapi chỉ ghi `object`), tài liệu lấy trường từ code: `GET /ai/chat/{session_id}`, `GET /ai/chat/products`, `POST /ai/chat/{session_id}/expert-review`, `POST /ai/chat/{session_id}/messages/{message_id}/feedback`, `GET /ai/jobs`, `GET /ai/jobs/{job_id}`, `GET /ai/documents/{document_id}/status`, `GET /ai/documents/{document_id}/validity`, `GET /ai/admin/usage`, `GET /ai/alerts`, `POST /ai/alerts/{alert_id}/feedback`, `GET /ai/forecast/{product_id}`, `GET /ai/suggestions/*`.
5. **`/ready`**: openapi chỉ khai 200 với schema rỗng; code trả 200 hoặc 503 với `{status, scope, local_model_warmed, warmup_ms}`.
6. **Trường kiểu `dict` không mô tả trong openapi:** `ChatResponse.clarification_options` (thực tế `{choice, rate, label}`), `ChatResponse.citation_check`, `ChatResponse.product_resolution`, `LegalVersionView.ingest_report`, `pending_relations`, `ChunkReplacement.documents`, `AuditEntry.before/after`, `TaxCheckResponse.legal_basis`.
7. **`ChatResponse.intent`**: openapi là `string` tự do; code thực tế chỉ ra 5 giá trị (P1).
8. **`DocumentIngestRequest.uploaded_by`**: có trong openapi nhưng code bỏ qua (người tải = `sub`).
9. **`source_type` của `/ai/documents/upload`**: openapi là string tự do mặc định `legal`; code chỉ giữ `user_guide`, mọi giá trị khác thành `legal` (không 422).
10. **Body của `POST /ai/tax/scan`, `POST /ai/forecast/run`, `POST /ai/alerts/{alert_id}/feedback`**: openapi là object tuỳ ý, đúng với code, nhưng chưa có trường nào được định nghĩa.
11. **Phạm vi thứ tự kiểm:** openapi không thể hiện rằng lỗi JWT/quyền (401/403) được trả trước lỗi schema (422).
12. **Brief nội bộ ghi trường loại sự kiện callback là `type`**; code dùng **`event_type`**. Chỉ có hai loại `job.finished` và `legal.corpus_changed` (callback không thuộc openapi vì do Java implement).

Đối chiếu tự động: mọi schema component trong openapi.json khớp `app/entrypoints/schemas.py` (so `model_json_schema()` từng model, chỉ lệch hình thức như `default: null`, `2000` vs `2000.0`). Tập route và tham số query/path/header trong openapi khớp router.

### Điểm đã giải quyết bằng code (bản kiểm 30/10)

- **`GET /ai/chat/products`**: khoá và kiểu lấy từ câu SQL `ERPDataTool.products` và schema ERP (`db/init.sql`, `002_ai_inputs.sql`): `rate` là chuỗi phần trăm (`"5.00"`), `updated_at` là `str()` của `TIMESTAMP` không múi giờ, `variants[]` = `{id, sku, variant_name}`, `treatment` viết hoa. Đã ghi ở P1.
- **Tin nhắn `user` trong lịch sử**: `needs_expert=false`, `review_status="unreviewed"` theo mặc định cột `ChatMessage`.
- **Thứ tự sắp**: `GET /ai/documents` theo `document_number` tăng dần rồi `id`; `GET /ai/admin/audit` mới nhất trước (`created_at`, `id` giảm dần); `GET /ai/chat/sessions` theo `updated_at` giảm dần rồi `id`; `GET /ai/jobs` theo `updated_at` tăng dần rồi `id`; review queue cũ nhất trước.
- **Lỗi 500 trong chat**: **có** thể xảy ra. Graph chỉ bắt `JevUnavailableError` và `TimeoutError`; các node bắt `LLMError`/`RetrievalError`/`OSError`/`ServiceUnavailable` cụ thể. Ngoại lệ khác (DB AI lỗi khi khoá phiên hoặc lưu lịch sử, bug) ra 500 `text/plain`; key idempotency và khoá phiên được nhả. ERP lỗi ở bước tìm sản phẩm trước pipeline ra 503 `not_ready`.
- **400 với body hỏng**: FastAPI 0.141 (`fastapi/routing.py`) đọc body trước dependency; lỗi parse body (không phải JSON) → `HTTPException(400)` → `{"code":"invalid_input"}`; JSON hỏng → 422 `json_invalid`. Cả hai đến trước kiểm JWT.
- **`POST /ai/documents` với `document_id` chưa tồn tại**: code cố ý gọi `_draft(..., must_exist=False)` nên tạo văn bản mới mang id đó (không 404); `POST …/versions` thì `must_exist=True` (404).

### Điểm chưa chắc

1. **`citation_check`**: khoá thay đổi theo phiên bản pipeline (ví dụ thật có thêm `case_checks`, `request_checks`, `jev_*`); không nên phụ thuộc.
2. **`partial_failed`**: có trong enum và ràng buộc DB nhưng hiện không có code nào đặt.
3. **Mở nguồn từ citation**: citation không có `document_id`; cách tra `GET /ai/documents?q=<document_number>` có thể ra nhiều văn bản cùng số hiệu (bản hợp nhất). Chưa có endpoint tra theo `chunk_id` không cần `document_id`.
4. **Kiểu cột ERP** ở `GET /ai/chat/products` lấy theo `db/init.sql` + `002_ai_inputs.sql` trong repo; nếu nhóm platform đổi schema ERP thì kiểu JSON đổi theo (AI chuyển giá trị bằng `str()`).

---

## Thay đổi phá vỡ so với bản trước

So với hợp đồng ở commit `536de25` (`PLATFORM_INTEGRATION.md`, `openapi.json` ngày 29/10):

- **Không có thay đổi phá vỡ mới.** Không route nào bị xoá hay đổi đường dẫn; không trường bắt buộc mới ở request.
- Bổ sung (tương thích ngược): `ChatResponse.clarification_options` (có thể `null`); 6 route `/ai/calculators/rules*` (không cần proxy).
- Tài liệu này sửa lại cách mô tả (không phải đổi code): trường loại sự kiện callback là `event_type`; lịch sử chat không chứa `status`/`error_code`/`clarification_options` của câu trả lời.

Nhắc lại các thay đổi phá vỡ từ các bản trước (Java làm theo bản cũ hơn 28/10 phải sửa):
1. Người dùng **bắt buộc** gửi `Idempotency-Key` trên `POST /ai/chat`.
2. `ExpertReviewRequest` không còn `reviewer_id`; người duyệt = `sub`.
3. Service principal bị tắt ngoài development; poller phải ký bằng `sub` của `OWNER`.
4. `POST /ai/documents` và `/upload` chỉ tạo **bản nháp**; cần `publish` mới vào chat; response có thêm `version_id`; `replaces` bắt buộc `effective_from`.
5. Phiên chat cũ có `user_id = NULL` chỉ service principal đọc được.

## Điều kiện môi trường

- **Migration DB AI:** đã ở `0009_cit_calculator` (chuỗi `0006_conversation_state` → `0007_platform_integration` → `0008_legal_corpus_admin` → `0009_cit_calculator`). DB AI mới phải chạy `alembic upgrade head` trước khi bật code này.
- **DB platform (erp):** chạy `db/migrations/002_ai_inputs.sql` (thêm role `TAX_REVIEWER` vào bảng `roles`, quyền `SELECT` cho role `ai_reader`; tạo role `ai_reader` trước). Gán `TAX_REVIEWER` cho tài khoản trưởng luật.
- **Biến môi trường phía AI liên quan tích hợp** (chỉ tên, không giá trị):
  - `APP_ENV`, `INTERNAL_JWT_SECRET`, `INTERNAL_JWT_ISSUER`, `INTERNAL_JWT_TTL_SECONDS` (chỉ cho token AI tự ký)
  - `CALLBACK_JWT_SECRET`, `CALLBACK_JWT_AUDIENCE`, `CALLBACK_RETRY_DELAYS`, `SPRING_BOOT_CALLBACK_URL`
  - `ALLOW_SERVICE_PRINCIPALS`, `AI_ROLE_POLICY`
  - `CHAT_DEADLINE_SECONDS`, `CHAT_SESSION_LOCK_MARGIN_SECONDS`, `CHAT_IDEMPOTENCY_TTL_HOURS`, `HISTORY_MAX_TURNS`
  - `LEGAL_UPLOAD_MAX_BYTES`, `LEGAL_INGEST_STALE_MINUTES`
  - `ERP_READ_DATABASE_URL`, `DATABASE_URL`, `REDIS_URL`, `JOBS_STREAM`, `EVENTS_STREAM`, `JOB_CLAIM_IDLE_MS`
  - `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_BUCKET`, `MINIO_SECURE`
  - `EMBEDDING_PROVIDER` (ảnh hưởng `/ready`)
- **Biến phía Java (compose overlay):** `AI_BASE_URL`, `INTERNAL_JWT_SECRET` (phải trùng giá trị của AI), `CALLBACK_JWT_SECRET` (nếu AI đặt; không đặt thì kiểm callback bằng `INTERNAL_JWT_SECRET`). Biến compose cấp gốc: `AI_INTERNAL_JWT_SECRET`, `AI_CALLBACK_JWT_SECRET`, `AI_APP_ENV` (xem `PLATFORM_INTEGRATION.md` mục 9).
- **Mạng:** AI cổng 8000 chỉ trong network docker; Java nhận callback ở `http://backend:8080/internal/ai/callback` (không qua bộ lọc JWT người dùng).
- **Redis/MinIO dùng chung** với platform: stream `ai:jobs`, `ai:events`; bucket mặc định `legal-docs`; tiền tố object `legal/<uuid>/` thuộc AI.
