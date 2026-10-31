# Spec: Quản trị kho luật cho người duyệt (Legal Corpus Admin)

Ngày: 28/10/2026 · Trạng thái: chờ duyệt bản viết · Phạm vi code: chỉ `AI_service`

## 1. Mục tiêu

Người có quyền cao nhất về luật trong doanh nghiệp (role `TAX_REVIEWER`, cùng `OWNER`) kiểm soát được bộ luật trong DB `ai`: xem, upload văn bản mới, thay file, sửa metadata, khai quan hệ thay thế/sửa đổi/bãi bỏ, công bố, từ chối, ngừng dùng và rollback. Văn bản mới chỉ vào chat sau khi được công bố. Mọi thao tác ghi đều có nhật ký.

Đây là hệ con 1 trong 2. Hệ con 2 (calculator khung chung, bắt đầu từ TNDN) có spec riêng, sẽ nghe sự kiện `legal_corpus_changed` do spec này phát ra.

### Tiêu chí đạt

1. Văn bản mới upload không được chat truy hồi cho đến khi công bố; sau khi công bố thì truy hồi được.
2. Thay file của văn bản đang dùng: chat dùng bản cũ cho đến khi công bố bản mới.
3. Upload văn bản B khai `replaces` A: khi công bố, A tự đóng hiệu lực; tra cứu tại ngày trước hiệu lực của B vẫn ra A.
4. Citation trong lịch sử chat cũ luôn mở được, kèm trạng thái và văn bản thay thế (nếu có).
5. Gọi không có JWT nội bộ hợp lệ nhận 401; JWT không mang role ghi nhận 403.

### Ngoài phạm vi

- Giao diện: người dùng đang làm design system; FE chỉ bắt đầu khi được giao. Spec này chỉ chốt API contract.
- Xác thực cho API chat (hiện chưa có), sửa Java BE/FE/SQL platform.
- Sửa tay nội dung từng chunk; tự trích tham số luật bằng LLM.
- Thay đổi câu truy vấn RAG, nạp lại corpus hiện có.

## 2. Hiện trạng dùng lại

| Thành phần | Hiện có |
|---|---|
| `legal_documents.status` | `pending / active / superseded / expired / failed` |
| `legal_chunks.status` | `active / superseded` |
| `legal_document_versions` | Ảnh chụp bất biến mỗi lần nạp (`content_hash`, `minio_key`, `metadata_snapshot`) |
| `legal_document_relations` | `replaces / amends / repeals`, `affected_paths`, `effective_from` |
| Truy hồi (`chunk_repository.py:69-70`) | Chỉ lấy chunk `active` của văn bản `active`; các đường phụ (memory, referenced, parents, preamble, companion, `form_repository`) đều dùng `validity_filters`/`build_filters` (đã rà 28/10) |
| `IngestionPipeline.run()` | Trong một transaction: `replace_chunks` → `activate` → `supersede` |
| API | `POST /ai/documents`, `POST /ai/documents/upload`, `GET /{id}/status`, `GET /{id}/validity`; chưa có xác thực |
| Nạp corpus theo catalog (CLI) | Gọi pipeline trực tiếp, tự suy quan hệ từ nội dung |

## 3. Phân quyền

### 3.1 Xác thực: dùng JWT nội bộ sẵn có

Sửa 28/10 sau khi rà lại code: AI_service đã có contract xác thực, không thêm cơ chế mới.

- `app/auth.py`: Java ký JWT HS256 bằng `INTERNAL_JWT_SECRET`, claim `iss=spring-boot`, `sub=users.id`, `roles=[mã role Java]`, `exp`. `require_internal_jwt` trả `Principal(user_id, roles)`; thiếu/sai/hết hạn → 401.
- `main.py` đã áp `require_internal_jwt` cho mọi router `/ai/**`; `validate_settings` từ chối secret mặc định/ngắn ngoài môi trường development.
- Bổ sung duy nhất: `require_roles(*roles)` trong `app/auth.py`, đọc `Principal.roles`; không có role khớp → 403. Token không có `sub` dạng số (service token như `ai-service`) không được thao tác ghi kho luật vì nhật ký cần `users.id`.
- Cấu hình mới: `LEGAL_ADMIN_ROLES` (mặc định `TAX_REVIEWER,OWNER`). Khi spec tích hợp platform được triển khai, cấu hình này gộp vào `AI_ROLE_POLICY` nhóm `legal_write` (spec tích hợp mục 3.4).
- Không đọc role từ header tự khai; role chỉ lấy từ JWT đã kiểm chữ ký.

### 3.2 Ánh xạ role Java

| Thao tác | Role |
|---|---|
| Đọc danh sách, chi tiết, preview, chunk, nhật ký | Mọi actor đã xác thực |
| Mọi thao tác ghi (upload, sửa, quan hệ, công bố, từ chối, rollback, ngừng/dùng lại, xóa bản nháp) | `TAX_REVIEWER`, `OWNER` (`LEGAL_ADMIN_ROLES`) |

- Một người duyệt được tự upload và tự công bố; nhật ký ghi rõ người thực hiện từng bước.
- `ADMIN` không có quyền ghi (ma trận phân quyền platform: ADMIN không thao tác nghiệp vụ). `ACCOUNTANT` chỉ đọc.
- Gán `TAX_REVIEWER` cho người dùng: ADMIN/OWNER làm qua `/admin/users` sẵn có (`AdminUserService.checkRoles` cho phép mọi role tồn tại trong DB). HR_STAFF không gán được role này. Điều kiện: DB erp đã chạy `db/migrations/002_ai_inputs.sql` (cần xác nhận trước khi demo).

## 4. Mô hình dữ liệu (migration `0007`)

### 4.1 Trạng thái

- `legal_documents.status` thêm `in_review`, `rejected`, `withdrawn`.
- `legal_chunks.status` thêm `staged`.
- Cập nhật check constraint tương ứng (nếu chưa có constraint thì tạo mới).

### 4.2 `legal_document_versions` thêm cột

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `review_status` | `varchar(20)` not null | `ingesting / in_review / published / rejected / failed`; bản ghi cũ gán `published` |
| `pending_relations` | `jsonb` default `[]` | Quan hệ khai kèm phiên bản, chỉ áp khi công bố |
| `ingest_report` | `jsonb` default `{}` | Số Điều/Khoản/biểu mẫu, số chunk, cảnh báo OCR/tách cấu trúc, mã lỗi |
| `uploaded_by` | `bigint` null | `users.id` bên Java |
| `published_at`, `published_by` | `timestamptz`, `bigint` null | Lần công bố gần nhất |

Ràng buộc: unique index một phần `(document_id) WHERE review_status IN ('ingesting','in_review')`: mỗi văn bản tối đa một phiên bản đang chờ.

`legal_documents` thêm `active_version_id` (FK, null cho văn bản chưa công bố) để kiểm tra tranh chấp khi công bố. Migration điền giá trị bằng phiên bản có `version_no` lớn nhất của mỗi văn bản đang có chunk active.

### 4.3 Bảng mới `legal_admin_audit`

`id uuid`, `actor_id bigint`, `actor_roles text[]`, `action varchar(30)`, `document_id uuid`, `version_id uuid null`, `before jsonb`, `after jsonb`, `reason text null`, `created_at timestamptz`.

`action` ∈ `upload, upload_version, update_metadata, update_relations, publish, reject, restore_version, withdraw, reinstate, delete_draft`. Repository chỉ có hàm thêm và đọc.

### 4.4 Vòng đời

```
Văn bản mới:
upload → pending ─(worker xong)→ in_review ─(publish)→ active
                 └(lỗi)→ failed          └(reject)→ rejected
active ─(bị văn bản khác replaces khi công bố)→ superseded
active ─(bị repeals)→ expired
active ─(withdraw)→ withdrawn ─(reinstate)→ active

Phiên bản: ingesting → in_review → published | rejected ; ingesting → failed
Chunk:     staged → active (khi công bố) ; active → superseded (bản khác được công bố)
           superseded → active (rollback) ; staged → (xóa) khi bản nháp bị từ chối/xóa
```

Văn bản `active` đang có phiên bản nháp vẫn giữ `active`; chunk của nháp ở `staged` nên chat không thấy.

## 5. API

Tất cả dưới `/ai/documents` (giữ prefix hiện có) trừ nhật ký. Body/response dùng Pydantic trong `app/entrypoints/schemas.py`.

### 5.1 Đọc

| Endpoint | Nội dung |
|---|---|
| `GET /ai/documents` | Lọc `q` (số hiệu/tiêu đề, ILIKE), `tax_type`, `status`, `document_type`, `as_of_date` (còn hiệu lực tại ngày); `page`, `size` (≤ 100) |
| `GET /ai/documents/{id}` | Metadata, `active_version_id`, danh sách phiên bản (review_status, người/ngày), quan hệ hai chiều, số chunk theo trạng thái |
| `GET /ai/documents/{id}/versions/{vid}/preview` | Cây Điều/Khoản/biểu mẫu (phân trang), `ingest_report`, `pending_relations`, diff với phiên bản active theo `structure_path` + hash nội dung: `added / removed / changed` |
| `GET /ai/documents/{id}/chunks` | Lọc `structure_path`, `status`, `version_id`; trả nội dung, hiệu lực, trạng thái, `replaced_by` (nếu chunk/văn bản đã bị thay) |
| `GET /ai/documents/{id}/status`, `/validity` | Giữ nguyên |
| `GET /ai/admin/audit` | Lọc `document_id`, `actor_id`, `action`, khoảng ngày; phân trang |

### 5.2 Ghi (`require_roles(*LEGAL_ADMIN_ROLES)`)

| Endpoint | Hành vi |
|---|---|
| `POST /ai/documents/upload` | Multipart: file + metadata hiện có + `tax_types` (tùy chọn) + `relations` (JSON). Tạo văn bản `pending`, phiên bản `ingesting`, đẩy job nạp. Trùng `content_hash` với phiên bản đã có → 409 |
| `POST /ai/documents/{id}/versions` | Multipart: file thay thế + metadata thay đổi (tùy chọn) + `relations`. Đã có phiên bản chờ → 409 |
| `PATCH /ai/documents/{id}` | Sửa `document_number, title, issuer, issued_date, effective_from, effective_to, tax_types, document_type`; bắt buộc `reason` |
| `PUT /ai/documents/{id}/relations` | Thay danh sách quan hệ. Có phiên bản đang chờ → ghi vào `pending_relations`; không có → áp ngay trên văn bản đã công bố (cùng logic công bố, mục 6.2 bước 4) |
| `POST /ai/documents/{id}/versions/{vid}/publish` | Body `expected_active_version_id` (null cho văn bản mới) |
| `POST /ai/documents/{id}/versions/{vid}/reject` | Bắt buộc `reason` |
| `POST /ai/documents/{id}/versions/{vid}/restore` | Công bố lại phiên bản `published` trước đây; body `expected_active_version_id`, `reason` |
| `POST /ai/documents/{id}/withdraw`, `/reinstate` | Bắt buộc `reason` |
| `DELETE /ai/documents/{id}` | Chỉ khi chưa từng có phiên bản `published`; xóa chunk staged, phiên bản, văn bản, file MinIO. Ngược lại → 409 |

`POST /ai/documents` (JSON, `minio_key`) giữ hành vi nhưng yêu cầu quyền ghi và đi qua luồng nháp.

### 5.3 Mã lỗi

| Mã | Khi nào |
|---|---|
| 401 | Thiếu/sai/hết hạn JWT nội bộ |
| 403 | Không có role ghi |
| 404 | Không tìm thấy văn bản/phiên bản |
| 409 | Chuyển trạng thái không hợp lệ, trùng file, đã có bản chờ, `expected_active_version_id` lệch, xóa văn bản đã công bố, công bố khi chưa nạp xong |
| 422 | Metadata sai (ngày đảo ngược…), quan hệ không hợp lệ (mục 6.4) |

## 6. Luồng xử lý

### 6.1 Upload và nạp nháp

1. Kiểm tra loại file (`SUPPORTED`), dung lượng (`LEGAL_UPLOAD_MAX_BYTES`, cấu hình mới), tính `content_hash` SHA-256.
2. Đưa file lên MinIO (`legal/{uuid}/{filename}` như hiện tại), tạo văn bản/phiên bản, ghi audit, đẩy job. Ghi DB lỗi → xóa object MinIO vừa đưa lên.
3. Worker: `IngestionPipeline.run(mode="stage", version_id=...)`:
   - đọc → chunk → embed BGE local → gắn sắc thuế (bỏ qua nếu đã có `tax_types`);
   - `replace_chunks` ghi chunk với `status='staged'`, `document_version_id=version_id`; không xóa chunk của phiên bản khác;
   - lưu `ingest_report`; phiên bản → `in_review`; văn bản mới → `in_review`.
4. Lỗi: phiên bản → `failed` kèm mã lỗi trong `ingest_report`; văn bản mới → `failed`; văn bản đang active không đổi.
5. `mode="publish"` (mặc định cho CLI catalog) giữ đúng hành vi hiện tại: nạp xong là công bố, phiên bản ghi `published`.

### 6.2 Công bố (một transaction)

1. `SELECT ... FOR UPDATE` dòng văn bản; kiểm tra phiên bản `in_review` và `expected_active_version_id == active_version_id`.
2. Chunk `active` của văn bản → `superseded`; chunk `staged` của phiên bản → `active`.
3. Văn bản: áp metadata từ ảnh chụp phiên bản, `chunk_count`, `active_version_id`, `status='active'`; phiên bản `published`, `published_at/by`.
4. Áp `pending_relations` qua logic `supersede()` hiện có, mở rộng theo loại:
   - `replaces`: văn bản đích `superseded`, `effective_to` theo `effective_from` của văn bản mới (cùng quy tắc `_derive_end_dates` của catalog);
   - `amends` + `affected_paths`: đóng `effective_to` của các chunk đích khớp path; không đổi trạng thái văn bản đích;
   - `repeals`: văn bản đích `expired`.
5. Ghi audit (before/after), commit.
6. Sau commit: phát sự kiện `legal_corpus_changed {document_id, version_id, action, related_document_ids, tax_types}` qua `EventPublisher` hiện có; hiện chỉ ghi log.

Transaction nguyên tử nên một lượt chat đọc trọn bản cũ hoặc trọn bản mới.

### 6.3 Thao tác khác

- **Từ chối**: phiên bản `rejected`; xóa chunk staged của phiên bản (chưa từng được trích dẫn); giữ file MinIO; văn bản mới → `rejected`.
- **Rollback**: như 6.2 với phiên bản đích từng `published`; chunk `superseded` của nó → `active`; không gọi embedder. Quan hệ không tự đảo; người duyệt sửa quan hệ riêng nếu cần.
- **Ngừng dùng / dùng lại**: chỉ đổi `legal_documents.status`; chunk và quan hệ giữ nguyên.
- **Sửa ngày hiệu lực**: áp xuống chunk của phiên bản active đang mang đúng ngày cũ của văn bản; chunk có ngày riêng (do `amends`) giữ nguyên.
- **Citation cũ**: chunk đã công bố không bao giờ bị xóa; API chunk trả trạng thái và `replaced_by`.

### 6.4 Kiểm tra quan hệ

- Đích tìm theo id; hoặc theo số hiệu khi khớp đúng một văn bản. Nhiều kết quả → 422 kèm danh sách ứng viên.
- Không tự trỏ; không tạo vòng `replaces`.
- `replaces` và `repeals` bắt buộc `effective_from`; `amends` bắt buộc ít nhất một `affected_paths`.

## 7. Thành phần code

| File | Thay đổi |
|---|---|
| `migrations/versions/0007_legal_corpus_admin.py` | Mục 4 |
| `app/infrastructure/persistence/models.py` | Cột/bảng mới |
| `app/auth.py` | Thêm `require_roles` (đọc `Principal.roles`) |
| `app/config.py`, `.env.example` | `LEGAL_ADMIN_ROLES`, `LEGAL_UPLOAD_MAX_BYTES` |
| `app/modules/ingestion/domain/lifecycle.py` (mới) | Bảng chuyển trạng thái, kiểm tra quan hệ, diff phiên bản; thuần, không I/O |
| `app/modules/ingestion/admin_service.py` (mới) | Use case CRUD/công bố/rollback, gọi registry + storage + audit |
| `app/modules/ingestion/pipeline.py` | Tham số `mode`, `version_id` |
| `app/infrastructure/persistence/legal_repository.py` (+ repository audit) | Truy vấn danh sách/chi tiết/preview, transaction công bố |
| `app/modules/ingestion/api.py` | Endpoint mới, gắn dependency |
| `app/entrypoints/schemas.py` | DTO |
| `SCHEMA.md` | Cập nhật revision 0007 |

## 8. Kiểm thử

Unit (không DB):
- Xác thực: thiếu/sai/hết hạn JWT → 401; JWT role `ACCOUNTANT`/`ADMIN` ghi → 403; service token không có `sub` số ghi → 403; `TAX_REVIEWER`, `OWNER` qua.
- Toàn bộ bảng chuyển trạng thái: hợp lệ qua, không hợp lệ → lỗi 409.
- Kiểm tra quan hệ: tự trỏ, vòng `replaces`, thiếu `effective_from`, `amends` thiếu path, số hiệu nhiều kết quả.
- Sửa ngày hiệu lực chỉ áp chunk mang ngày cũ. Diff phiên bản đúng added/removed/changed.
- Bất biến truy hồi: mọi truy vấn `LegalChunk` phục vụ chat trong `chunk_repository.py`/`form_repository.py` đều áp `validity_filters` (test tĩnh trên mã nguồn), để chunk `staged` không lọt qua đường phụ mới thêm sau này.

Integration (`ai_test`, không chạy song song, embedder giả, không gọi model trả phí):
1. Văn bản mới: trước công bố không truy hồi được; sau công bố truy hồi được.
2. Thay file văn bản active: nháp staged không ảnh hưởng chat; sau công bố chunk cũ `superseded`, citation cũ vẫn đọc được.
3. B `replaces` A: sau công bố A `superseded`, `effective_to` đúng; truy hồi tại ngày trước hiệu lực B ra A.
4. Từ chối xóa chunk staged, giữ file; rollback khôi phục chunk cũ, embedder không được gọi.
5. Hai lệnh công bố đồng thời: một thành công, một 409; unique index chặn hai bản chờ.
6. Mọi thao tác ghi có audit before/after.
7. Migration 0007 upgrade/downgrade; bản ghi cũ `published`, `active_version_id` được điền.
8. CLI catalog (`mode="publish"`) giữ hành vi cũ.

Hồi quy: lệnh hồi quy trong handoff + `ruff check .`. Không cần lượt live trả phí. Chạy migration 0007 trên DB `ai` thật chỉ sau khi người dùng cho phép.

## 9. Rủi ro và việc còn mở

- Java chưa gọi AI service: role thật chỉ có khi nhóm platform ký JWT nội bộ kèm claim `roles` (mục 3.1; chi tiết trong spec tích hợp). Trước đó UI test tự ký JWT như hiện tại.
- Chưa xác nhận DB erp local đã có role `TAX_REVIEWER` (migration 002) và chưa có tài khoản nào mang role này.
- Rollback không tự đảo quan hệ đã áp; người duyệt xử lý thủ công, có nhật ký.
- Đổi trạng thái chunk/văn bản làm thay đổi kết quả truy hồi; các số đo đánh giá phải ghi rõ snapshot corpus khi đo.
