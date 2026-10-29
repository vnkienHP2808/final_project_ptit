# Plan triển khai: Quản trị kho luật cho người duyệt (Legal Corpus Admin)

> **Cho agent thực thi:** BẮT BUỘC dùng skill superpowers:subagent-driven-development (khuyến nghị) hoặc superpowers:executing-plans để làm từng task. Mỗi bước có checkbox (`- [ ]`) để theo dõi.

**Mục tiêu:** Người có role `TAX_REVIEWER`/`OWNER` quản lý được kho luật trong DB `ai`: xem, upload văn bản và phiên bản mới, sửa metadata, khai quan hệ, công bố, từ chối, ngừng dùng, dùng lại, rollback và xóa bản nháp. Văn bản chỉ vào chat sau khi công bố. Mọi thao tác ghi có nhật ký before/after. Công bố phát sự kiện `legal.corpus_changed`.

**Kiến trúc:**
- Upload qua API tạo phiên bản `ingesting`, worker nạp ở chế độ `stage`: chunk ghi `status='staged'`, nên `validity_filters` (chỉ đọc chunk `active`) không bao giờ đưa nháp vào chat.
- Công bố là một transaction: khóa tư vấn toàn kho + khóa văn bản + `SELECT … FOR UPDATE`, kiểm `expected_active_version_id`, đổi chunk `active→superseded` và `staged→active`, áp quan hệ, áp lại ngày kết thúc do văn bản khác khai, ghi audit; sau commit mới phát sự kiện.
- Văn bản bị `replaces`/`repeals` **giữ `status='active'`** và chunk `active`, chỉ nhận `effective_to` (cùng quy ước CLI catalog đang dùng cho 280 văn bản). `superseded`/`expired` được **tính** khi đọc (`effective_status`) từ quan hệ đến đã tới ngày hoặc `effective_to` đã qua. Câu truy vấn RAG (`validity_filters`/`build_filters`) không đổi.
- Luật chuyển trạng thái, kiểm tra quan hệ, diff phiên bản, quy tắc ngày hiệu lực là hàm thuần trong `app/modules/ingestion/domain/`. `LegalAdminService` (không I/O) điều phối; SQL nằm trong `app/infrastructure/persistence/`.
- Chế độ `publish` (CLI catalog, job cũ không có `mode`) giữ hành vi cũ, chỉ ghi thêm `review_status='published'` và `active_version_id`.

**Tech stack:** FastAPI, SQLAlchemy async + asyncpg, Alembic, PostgreSQL 16 + pgvector, Redis Streams (fakeredis trong test), python-docx (fixture), pytest + pytest-asyncio.

**Spec:** `docs/specs/2026-10-28-legal-corpus-admin-design.md` (bắt buộc). Hợp đồng phải khớp: `docs/specs/2026-10-28-platform-integration-design.md` (mục 3.4 policy, 5 mã lỗi, 6.2 callback). Người thực thi đọc cả hai spec lẫn plan.

## Global Constraints

- Chỉ sửa trong `AI_service`. Không sửa `../backend`, `../frontend`, `../db` (kể cả `../db/ai_schema.sql` mà CLAUDE.md yêu cầu sinh lại: ghi thành việc bàn giao, Task 15).
- **Không tự tạo nhánh, không commit, không push.** Mỗi task kết thúc bằng "Checkpoint: không commit; ghi file vào danh sách bàn giao". Cuối feature đưa danh sách file và gợi ý commit để người dùng commit tay. Commit message không có `Co-Authored-By` và không có dòng "Generated with Claude Code".
- Không đưa `.env`, connection URL có mật khẩu, API key hoặc private key vào code, log, tài liệu hay commit.
- Test không gọi model trả phí: embedder giả (`FakeEmbeddingService`), LLM giả (`FakeLLMGateway`), MinIO giả (`FakeObjectStorage`), Redis giả (fakeredis).
- **Không re-chunk, không re-ingest corpus hiện có** (280 văn bản, 14.704 chunk). Không chạy `scripts/ingest_corpus.py` không có `--dry-run`.
- **Migration `0008` chỉ áp lên DB `ai` thật sau khi người dùng cho phép**, và sau khi chạy script kiểm tra tiền điều kiện chỉ đọc (Task 15).
- **Test không phụ thuộc đồng hồ:** ngày trong test mới tính tương đối từ `date.today()` (hằng `START`, `BEFORE_SWITCH`, `AMEND`, `SWITCH`, `REPEAL` trong `tests/integration/legal_admin_helpers.py`), hoặc truyền `on_date` tường minh. Test migration chỉ chạy trên `ai_test`, `ai_migration_test`, `ai_migration_0008_test`.
- Pytest integration **chạy đúng một tiến trình tại một thời điểm** (fixture `engine` drop/create toàn bộ bảng của `ai_test`).
- Một phiên làm việc song song sở hữu các file sau; plan này **không được sửa**: `app/modules/tax_qa/workflows/**`, `app/modules/tax_qa/domain/{clarification,conversation_memory,task_context}.py`, `app/infrastructure/llm/gateway.py`, `tests/unit/{test_owed_requests,test_cancel_requests,test_cit_amount_fields,test_llm_gateway,test_task_context,test_request_units,test_conversation_memory,test_latency_optimization}.py`. Thay đổi phía truy hồi chỉ nằm trong repository persistence (`chunk_repository.py`, `legal_repository.py`).
- FE ngoài phạm vi: chỉ chốt API contract (OpenAPI + `PLATFORM_INTEGRATION.md`).
- Lệnh test trên Windows: `.\.venv\Scripts\python.exe -m pytest ...`. Lint: `.\.venv\Scripts\python.exe -m ruff check .` (line-length 120, rule `E,F,I,UP,B`). Một số dòng code trong plan có thể dài hơn 120 ký tự hoặc thứ tự import chưa đúng isort: khi ruff báo `E501`/`I001` thì ngắt dòng/sắp import, không đổi logic. Chạy ruff trên file vừa sửa ở cuối mỗi task.
- Body lỗi luôn `{"code","detail"}` (spec tích hợp mục 5); hai mã có thêm trường: `duplicate_file` (thêm `document_id`, `version_id`), `ambiguous_relation_target` (thêm `candidates`).

**Mã lỗi mới của feature:**

| HTTP | `code` | Khi nào |
|---|---|---|
| 404 | `not_found` | Không có văn bản/phiên bản (hoặc phiên bản thuộc văn bản khác) |
| 409 | `invalid_state` | Chuyển trạng thái không có trong bảng (`lifecycle.py`), rollback về chính phiên bản đang active, xóa khi đang nạp |
| 409 | `version_not_ready` | Công bố/từ chối phiên bản còn `ingesting` |
| 409 | `duplicate_file` | SHA-256 file trùng một phiên bản chưa bị `rejected`/`failed` (kiểm trước + unique index một phần chặn tranh chấp) |
| 409 | `pending_version_exists` | Văn bản đã có phiên bản `ingesting`/`in_review` |
| 409 | `stale_active_version` | `expected_active_version_id` khác `active_version_id` hiện tại |
| 409 | `document_published` | Xóa văn bản đã từng có phiên bản `published` |
| 422 | `invalid_dates` | `effective_to <= effective_from` (văn bản hoặc chunk sau khi áp ngày mới) |
| 422 | `invalid_relation` | Vi phạm mục 6.4 (tự trỏ, vòng `replaces`, thiếu ngày, `amends` thiếu/sai path, đích không active, trùng đích) |
| 422 | `ambiguous_relation_target` | Số hiệu khớp nhiều văn bản; body có `candidates` |
| 422 | `reason_required` | Thiếu `reason` ở thao tác bắt buộc lý do |
| 422 | `file_too_large`, `empty_file` | Vượt `LEGAL_UPLOAD_MAX_BYTES` / file rỗng |
| 422 | `invalid_input` | Loại file, mã sắc thuế lạ, JSON form sai, schema |

**Chỗ plan đi khác spec (đã ghi lý do, người duyệt plan xác nhận):**
1. **Phân quyền:** dùng `require_policy("legal_write")` / `require_policy("legal_read")` sẵn có (`app/auth.py`), **không** thêm `require_roles` hay `LEGAL_ADMIN_ROLES`. Spec 3.1 tự ghi cấu hình này gộp vào `AI_ROLE_POLICY` nhóm `legal_write` khi spec tích hợp xong; spec tích hợp đã triển khai. `legal_write` đã là nhóm chỉ-người-dùng (sub không phải số → 403 `service_principal_forbidden`).
2. **Số migration `0008`** (spec ghi `0007`): `0007_platform_integration` đã áp lên DB thật; `down_revision="0007"`.
3. **Thêm cột `legal_document_versions.file_hash`** (ngoài bảng 4.2): cột `content_hash` hiện là fingerprint metadata + chunk mà `replace_chunks` dùng để bỏ qua lần nạp trùng; ghi SHA-256 file vào đó sẽ phá tính idempotent của CLI. Trùng file chặn bằng kiểm trước + unique index một phần `uq_legal_versions_file_hash` (`WHERE file_hash IS NOT NULL AND review_status NOT IN ('rejected','failed')`), nên hai upload đồng thời cùng file cũng chỉ một cái qua.
4. **`superseded`/`expired` của đích được tính, không lưu** (thay cho spec 6.2 bước 4 "văn bản đích `superseded`/`expired`" là trạng thái lưu): khi công bố, `replaces`/`repeals` chỉ đặt `effective_to` của đích (`replaces`: theo quy tắc `_derive_end_dates` — ngày hiệu lực của văn bản thay thế, chỉ rút ngắn; `repeals`: `effective_from` của quan hệ) và giữ đích `active` cùng chunk `active`. Lý do: spec mục 1 cấm đổi câu truy vấn RAG, và tiêu chí đạt 3 (tra cứu trước ngày hiệu lực của B vẫn ra A) chỉ thỏa được với truy vấn hiện tại nếu A còn `active`; đây cũng là quy ước corpus đang dùng (docstring `corpus.py`; DB hiện có 280 văn bản đều `active`, 16 văn bản bị thay mang `effective_to`). Trạng thái hiển thị (`effective_status` ở danh sách/chi tiết, `/validity`, bộ lọc `status=superseded|expired`, `replaced_by` của chunk) tính từ quan hệ đến có ngày đã qua và/hoặc `effective_to`.
5. **Ghi chunk nháp bằng hàm mới `legal_repository.stage_chunks`** thay vì thêm cờ vào `replace_chunks`: `replace_chunks` tạo phiên bản và archive chunk active, cả hai đều sai ở chế độ nháp.
6. **Kiểm tra quan hệ ở `domain/relations.py`** (tách khỏi `lifecycle.py` cho một trách nhiệm một file).
7. **`ApplicationError` thêm `extra`** để 409/422 mang `document_id`/`candidates` (spec 6.4 "kèm danh sách ứng viên").
8. **Sự kiện `legal.corpus_changed` đi cả hai kênh:** Redis stream `ai:events` (giữ hành vi `EventPublisher` hiện có, cho hệ con calculator trong AI service) và callback ký JWT tới Java qua `build_event("legal.corpus_changed", {"payload": {...}})` + `deliver_event` (spec tích hợp 6.2). Phát khi công bố (spec bắt buộc) và cả khi rollback, ngừng dùng, dùng lại, áp quan hệ ngay, sửa ngày/sắc thuế của văn bản đã công bố — vì trường `action` của payload ngụ ý nhiều loại thay đổi và calculator cần biết mọi thay đổi chat nhìn thấy. Cả hai kênh best-effort sau commit, không có outbox. **Tên sự kiện** là `legal.corpus_changed` (có dấu chấm, cùng kiểu `job.finished` của envelope tích hợp); spec mục 1 viết `legal_corpus_changed` — spec calculator phải dùng tên có dấu chấm.
9. **`GET /ai/admin/audit` nằm ở `audit_router` của module ingestion**, vì router `/ai/admin` hiện gắn policy `admin_usage` ở mức router (mỗi route phải có đúng một policy).
10. **`DELETE` chỉ xóa object MinIO do AI tự lưu** (`legal/<uuid>/<tên file>`); object Java đăng ký qua `POST /ai/documents` thuộc Java. Lỗi kho object sau commit chỉ ghi log.
11. **CLI catalog để yên văn bản người duyệt đã thao tác** (Task 10): không reindex/sửa metadata văn bản có audit ghi của người duyệt hoặc bị kết thúc bởi quan hệ từ văn bản ngoài catalog, và không xóa quan hệ mà nguồn không thuộc catalog. Không có thì lần chạy `ingest_corpus.py` kế tiếp sẽ âm thầm đảo quyết định của người duyệt.
12. **`POST /ai/documents`** đi qua luồng nháp (spec 5.2): job nạp ở chế độ `stage`, văn bản chỉ `active` sau `publish`. `replaces` trở thành quan hệ `replaces` với `effective_from` của văn bản nên **bắt buộc có `effective_from`** (6.4). Response thêm `version_id`. `DocumentService.register/upload` và `DocumentRegistry.register` bị gỡ (một đường ghi duy nhất). `replaces` trong DTO có kiểu `list[UUID]` (giá trị sai → 422, không 500).
13. **Duyệt chuỗi sửa đổi bỏ qua quan hệ có văn bản nguồn ở `pending/in_review/failed/rejected/withdrawn`** (sửa `chunk_repository.legal_companions`, ngoài spec). Lý do: khi một văn bản sửa đổi bị ngừng dùng, chunk của nó bị lọc nhưng cạnh `amends` vẫn được duyệt, `_companion_passages` trả rỗng và mọi câu hỏi về văn bản gốc rơi vào `IncompleteLegalContext` (chat hỏng). Với corpus mà mọi văn bản đều `active` (DB hiện tại) bộ lọc là no-op; Task 4 có test chứng minh.
14. **Bản nháp kẹt ở `ingesting`** (spec không nói): phiên bản `ingesting` có `created_at` cũ hơn `LEGAL_INGEST_STALE_MINUTES` (mặc định 30) được coi là hỏng — `reject` đánh dấu nó `failed` (mã `ingest_timeout`) thay vì 409 `version_not_ready`, và `DELETE` văn bản chưa công bố chỉ còn bản nháp kẹt thì được phép. Chỉ dùng ngưỡng thời gian (không đọc trạng thái job) vì job lỗi đã tự đánh dấu phiên bản `failed`; cái còn lại là worker chết/không nhận job.

**Chỗ spec mơ hồ, plan chốt như sau:**
- Bảng chuyển trạng thái đầy đủ ở Task 2 (`DOCUMENT_TRANSITIONS`, `VERSION_TRANSITIONS`); upload phiên bản mới chỉ từ `active`/`rejected`/`failed`; nháp của văn bản `withdrawn` phải `reinstate` trước khi công bố.
- Kiểm trùng file bỏ qua phiên bản `rejected`/`failed` (cho phép nạp lại sau lỗi tạm thời).
- Công bố kiểm lại quan hệ chờ (đích có thể đã đổi trạng thái từ lúc upload).
- `PUT relations` trên văn bản đã công bố: quan hệ bị bỏ khỏi danh sách chỉ xóa dòng quan hệ, không đảo ngày/trạng thái đã áp lên đích (cùng nguyên tắc "rollback không tự đảo quan hệ").
- `PATCH` văn bản có phiên bản chờ (đã hoặc chưa từng công bố): sửa cả ảnh chụp metadata của phiên bản chờ, để công bố không ghi đè lại giá trị cũ.
- `PUT relations` lưu lại danh sách cũ được dù đích đã ngừng dùng: bỏ kiểm "đích phải active" với đích mà nguồn đã có quan hệ.
- `POST /ai/documents` trên văn bản đã có: trường `null` không ghi đè metadata đang lưu.
- Công bố/rollback một phiên bản: ngày kết thúc do văn bản khác khai (`amends` theo path, `replaces`/`repeals`) được áp lại lên chunk của phiên bản vừa active.
- `replaced_by` của chunk: `{"version_id": <phiên bản active mới hơn> | null, "documents": [quan hệ đến loại replaces/repeals, hoặc amends có path khớp]}`; `null` khi không bị thay.
- Multipart: `tax_types` và `relations` là chuỗi JSON (mảng).
- `ingest_report`: `articles`, `appendices`, `clauses`, `forms`, `chunks`, `tax_types`, `warnings`, và `error_code` khi lỗi.

## Review Focus

1. **Công bố phiên bản còn đang nạp (`ingesting`)** — người duyệt bấm "Công bố" ngay sau upload. Kỳ vọng: 409 `version_not_ready`, không đổi gì, worker vẫn hoàn tất bình thường. Test ở Task 8.
2. **Văn bản sửa đổi (`amends`) bị ngừng dùng/từ chối nhưng quan hệ còn đó** — mọi câu hỏi về văn bản gốc rơi vào nhánh `IncompleteLegalContext("Required amendment passages missing…")` vì `_companion_passages` của văn bản nguồn trả rỗng. Kỳ vọng: quan hệ của văn bản không hiển thị cho chat (`pending/in_review/failed/rejected/withdrawn`) bị bỏ qua khi duyệt chuỗi sửa đổi. Test ở Task 4.
3. **Rollback sau khi phiên bản mới đã áp `replaces`** — B v2 thay A, người duyệt restore B v1. Kỳ vọng: B v1 active; A giữ `effective_to` cũ (vẫn hiển thị `superseded`); dòng quan hệ giữ nguyên; restore chính phiên bản đang active → 409 `invalid_state`. Test ở Task 8.
4. **Xóa bản nháp khi object MinIO đã mất hoặc kho object lỗi** — Kỳ vọng: 204, xóa dòng DB và chunk staged, có audit `delete_draft`; lỗi kho object chỉ ghi log; object do Java đăng ký không bị xóa. Test ở Task 9.
5. **Chạy lại CLI catalog sau khi người duyệt đã thay thế/sửa một văn bản của catalog** — Kỳ vọng: CLI báo `reviewer-managed`, không reindex, không đổi metadata/ngày, không xóa quan hệ do văn bản ngoài catalog khai. Test ở Task 10.

Ngoài 5 mục trên, các ca dễ gặp khác đã có test trong task: hai lệnh công bố đồng thời (Task 8, Task 14), hai upload đồng thời cùng file (Task 7), job worker bị giao lại sau khi phiên bản đã rời `ingesting` (Task 5), Redis hỏng lúc xếp job (Task 7), DB lỗi sau khi đã lưu object (Task 7), bản nháp kẹt `ingesting` (Task 9), phiên bản mới của văn bản đã bị sửa đổi/thay thế (Task 8).

## Bản đồ file

| File | Trách nhiệm |
|---|---|
| `migrations/versions/0008_legal_corpus_admin.py` | Check constraint trạng thái, cột phiên bản, unique index một phần, `active_version_id` + backfill, bảng `legal_admin_audit` |
| `app/infrastructure/persistence/models.py` | Cột/bảng/ràng buộc tương ứng |
| `app/modules/ingestion/domain/lifecycle.py` (mới) | Hằng trạng thái, bảng chuyển trạng thái, quy tắc ngày, ảnh chụp metadata, diff phiên bản (thuần) |
| `app/modules/ingestion/domain/relations.py` (mới) | Kiểu quan hệ, chọn đích theo số hiệu, kiểm tra mục 6.4 (thuần) |
| `app/shared/errors.py`, `app/entrypoints/errors.py` | `extra` trong lỗi ứng dụng |
| `app/infrastructure/persistence/chunk_repository.py` | Bỏ quan hệ của văn bản ẩn khi duyệt sửa đổi (`validity_filters` không đổi) |
| `app/infrastructure/persistence/legal_repository.py` | `document_snapshot`, ghi chép phiên bản ở `replace_chunks`, `stage_chunks`, `finish_staging`, `mark_version_failed`, `delete_staged_chunks`, `activate_version`, `apply_relations`, `reapply_incoming_relations`, `ended_by`, `validity_status` |
| `tests/integration/conftest.py` | `drop_all` chịu được FK `use_alter` mới |
| `app/modules/ingestion/ports.py` | `VersionRecord`, `Actor`, `DocumentState`, `VersionState`, `LegalAdminUnitOfWork`, `CorpusEventPublisher`, `ObjectStorage.delete` |
| `app/modules/ingestion/pipeline.py` | `run(..., mode, version_id)`, `ingest_report` |
| `app/infrastructure/persistence/ingestion_uow.py` | Phương thức staging cho pipeline |
| `app/workers/consumer.py` | Job `document_ingestion` có `mode="stage"` |
| `app/workers/corpus_events.py` (mới) | `CorpusChangedNotifier`: Redis stream + callback |
| `app/modules/ingestion/admin_service.py` (mới) | Use case quản trị kho luật |
| `app/infrastructure/persistence/legal_admin_uow.py` (mới) | Unit of work + SQL ghi cho use case quản trị |
| `app/infrastructure/persistence/legal_audit_repository.py` (mới) | Thêm và đọc audit |
| `app/infrastructure/persistence/legal_catalog_queries.py` (mới) | Truy vấn đọc: danh sách, chi tiết, preview + diff, chunk |
| `app/infrastructure/storage/minio.py` | `MinioObjectStorage.delete` |
| `app/modules/ingestion/corpus.py` | Văn bản do người duyệt quản lý; quan hệ thuộc nguồn catalog |
| `app/modules/ingestion/{api,service}.py`, `app/infrastructure/persistence/document_registry.py` | Endpoint mới; gỡ đường ghi cũ |
| `app/entrypoints/schemas.py` | DTO quản trị kho luật |
| `app/bootstrap.py`, `app/main.py`, `app/config.py`, `.env.example` | `get_legal_admin_service`, `audit_router`, `LEGAL_UPLOAD_MAX_BYTES`, `LEGAL_INGEST_STALE_MINUTES` |
| `SCHEMA.md`, `docs/integration/{PLATFORM_INTEGRATION.md,openapi.json}` | Tài liệu schema và contract |
| `scripts/check_legal_admin_upgrade.py` (mới) | Kiểm tra tiền điều kiện migration, chỉ đọc |
| `tests/...` | Xem từng task |

---

### Task 1: Migration 0008 và model

**Files:**
- Modify: `app/infrastructure/persistence/models.py:52-172` (`LegalDocument`, `LegalDocumentVersion`, `LegalChunk`; thêm `LegalAdminAudit` ngay sau `LegalChunk`)
- Create: `migrations/versions/0008_legal_corpus_admin.py`
- Create: `tests/integration/test_legal_admin_migration.py`
- Modify: `tests/unit/test_models.py` (thêm một test)
- Modify: `SCHEMA.md`
- Modify: `tests/integration/conftest.py:38-41` (fixture `engine`: gỡ FK `use_alter` trước `drop_all`)
- Test có sẵn: `tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database`

**Interfaces:**
- Produces:
  - `LegalDocument.active_version_id: str | None` (FK ghép `(active_version_id, id)` → `legal_document_versions(id, document_id)`)
  - `LegalDocumentVersion.review_status: str` (mặc định `"published"`), `.pending_relations: list[dict]`, `.ingest_report: dict`, `.file_hash: str | None`, `.uploaded_by: int | None`, `.published_at: datetime | None`, `.published_by: int | None`
  - Index `uq_legal_versions_one_pending` (unique, `WHERE review_status IN ('ingesting','in_review')`)
  - Index `uq_legal_versions_file_hash` (unique, `WHERE file_hash IS NOT NULL AND review_status NOT IN ('rejected','failed')`)
  - `LegalAdminAudit(id, actor_id, actor_roles, action, document_id, version_id, before, after, reason, created_at)`
  - Check constraint: `ck_legal_documents_status`, `ck_legal_chunks_status`, `ck_legal_versions_review_status`, `ck_legal_admin_audit_action`

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_models.py`, thêm ở cuối file:

```python
def test_legal_admin_columns_and_audit_table_are_declared() -> None:
    tables = Base.metadata.tables
    assert "legal_admin_audit" in tables
    versions = set(tables["legal_document_versions"].c.keys())
    assert {"review_status", "pending_relations", "ingest_report", "file_hash", "uploaded_by",
            "published_at", "published_by"} <= versions
    assert "active_version_id" in tables["legal_documents"].c
    pending = {index.name: index for index in tables["legal_document_versions"].indexes}["uq_legal_versions_one_pending"]
    assert pending.unique and "ingesting" in str(pending.dialect_options["postgresql"]["where"])
    files = {index.name: index for index in tables["legal_document_versions"].indexes}["uq_legal_versions_file_hash"]
    assert files.unique and "rejected" in str(files.dialect_options["postgresql"]["where"])
    for table, column in [("legal_admin_audit", "actor_id"), ("legal_document_versions", "published_by")]:
        assert isinstance(tables[table].c[column].type, BigInteger)
```

`tests/integration/test_legal_admin_migration.py`:

```python
"""Migration 0008 on a throw-away database: legacy rows become published, active_version_id is backfilled."""

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config

from tests.integration.conftest import TEST_DATABASE_URL

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[2]
DB = "ai_migration_0008_test"
DOC = (
    "INSERT INTO legal_documents (id, document_number, title, document_type, status, source_type, minio_key,"
    " tax_types, chunk_count, created_at, updated_at)"
    " VALUES ($1, $2, 'Văn bản', 'thong_tu', $3, 'legal', 'legal/x.docx', ARRAY['VAT'], 0, now(), now())"
)
VERSION = "INSERT INTO legal_document_versions (id, document_id, version_no, minio_key) VALUES ($1, $2, $3, 'legal/x.docx')"
CHUNK = (
    "INSERT INTO legal_chunks (id, document_id, document_version_id, structure_path, level, order_no, content,"
    " token_count, tax_types, status, created_at)"
    " VALUES ($1, $2, $3, 'Điều 1', 'khoan', 0, 'Nội dung', 3, ARRAY['VAT'], $4, now())"
)


def raw(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def test_0008_marks_legacy_versions_published_and_backfills_the_active_version() -> None:
    base = TEST_DATABASE_URL.rsplit("/", 1)[0]
    try:
        admin = await asyncpg.connect(raw(base) + "/postgres", timeout=3)
    except (OSError, asyncpg.PostgresError, TimeoutError) as exc:
        pytest.skip(f"integration database unavailable: {exc}")
    await admin.execute(f"DROP DATABASE IF EXISTS {DB}")
    await admin.execute(f"CREATE DATABASE {DB}")
    await admin.close()

    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    os.environ["DATABASE_URL"] = f"{base}/{DB}"
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        await asyncio.to_thread(command.upgrade, config, "0007")
        active_doc, draft_doc = uuid4(), uuid4()
        v1, v2, draft_v1 = uuid4(), uuid4(), uuid4()
        conn = await asyncpg.connect(raw(base) + f"/{DB}")
        await conn.execute(DOC, active_doc, "1/2026/TT", "active")
        await conn.execute(DOC, draft_doc, "2/2026/TT", "pending")
        await conn.execute(VERSION, v1, active_doc, 1)
        await conn.execute(VERSION, v2, active_doc, 2)
        await conn.execute(VERSION, draft_v1, draft_doc, 1)
        await conn.execute(CHUNK, uuid4(), active_doc, v1, "archived")
        await conn.execute(CHUNK, uuid4(), active_doc, v2, "active")
        await conn.close()

        await asyncio.to_thread(command.upgrade, config, "0008")
        conn = await asyncpg.connect(raw(base) + f"/{DB}")
        statuses = {row["review_status"] for row in await conn.fetch("SELECT review_status FROM legal_document_versions")}
        assert statuses == {"published"}
        active = {row["id"]: row["active_version_id"] for row in await conn.fetch(
            "SELECT id, active_version_id FROM legal_documents")}
        assert active == {active_doc: v2, draft_doc: None}
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("UPDATE legal_documents SET status = 'bogus' WHERE id = $1", active_doc)
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("UPDATE legal_chunks SET status = 'bogus'")
        await conn.execute(
            "INSERT INTO legal_document_versions (id, document_id, version_no, minio_key, review_status)"
            " VALUES ($1, $2, 2, 'legal/y.docx', 'in_review')", uuid4(), draft_doc)
        with pytest.raises(asyncpg.UniqueViolationError):
            await conn.execute(
                "INSERT INTO legal_document_versions (id, document_id, version_no, minio_key, review_status)"
                " VALUES ($1, $2, 3, 'legal/z.docx', 'ingesting')", uuid4(), draft_doc)
        await conn.execute("UPDATE legal_document_versions SET file_hash = 'h' WHERE id = $1", v1)
        with pytest.raises(asyncpg.UniqueViolationError):  # the same file twice, neither rejected nor failed
            await conn.execute("UPDATE legal_document_versions SET file_hash = 'h' WHERE id = $1", v2)
        await conn.close()

        await asyncio.to_thread(command.downgrade, config, "0007")
        conn = await asyncpg.connect(raw(base) + f"/{DB}")
        columns = {row["column_name"] for row in await conn.fetch(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'legal_document_versions'")}
        assert "review_status" not in columns and "file_hash" not in columns
        assert await conn.fetchval("SELECT to_regclass('legal_admin_audit')") is None
        await conn.close()
    finally:
        os.environ.pop("DATABASE_URL", None)
        get_settings.cache_clear()
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_models.py -q`
Expected: FAIL, `AssertionError` (`legal_admin_audit` chưa có).

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_migration.py -q`
Expected: FAIL, `alembic.util.exc.CommandError: Can't locate revision identified by '0008'`.

- [ ] **Step 3: Sửa model**

`app/infrastructure/persistence/models.py`, `LegalDocument`: thay `__table_args__` và thêm cột `active_version_id` ngay sau `uploaded_by`:

```python
    __table_args__ = (
        CheckConstraint(
            "effective_to IS NULL OR effective_from IS NULL OR effective_to > effective_from",
            name="ck_legal_documents_dates",
        ),
        CheckConstraint("chunk_count >= 0", name="ck_legal_documents_chunk_count"),
        CheckConstraint("source_type IN ('legal', 'user_guide')", name="ck_legal_documents_source"),
        CheckConstraint(
            "status IN ('pending', 'in_review', 'active', 'superseded', 'expired', 'failed', 'rejected', 'withdrawn')",
            name="ck_legal_documents_status",
        ),
        # The published version whose chunks are active. Paired with id so a document can never point at another
        # document's version; NULL until the first publish (MATCH SIMPLE skips the check).
        ForeignKeyConstraint(
            ["active_version_id", "id"],
            ["legal_document_versions.id", "legal_document_versions.document_id"],
            name="fk_legal_documents_active_version",
            use_alter=True,
        ),
    )
```

Sửa chú thích cột `status` thành `# pending, in_review, active, superseded, expired, failed, rejected, withdrawn`. Thêm sau dòng `uploaded_by`:

```python
    active_version_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False), index=True)
```

`LegalDocumentVersion`: thay `__table_args__` và thêm cột sau `created_at`:

```python
    __table_args__ = (
        UniqueConstraint("document_id", "version_no", name="uq_legal_versions_number"),
        UniqueConstraint("id", "document_id", name="uq_legal_versions_id_document"),
        CheckConstraint("version_no > 0", name="ck_legal_versions_number"),
        CheckConstraint(
            "review_status IN ('ingesting', 'in_review', 'published', 'rejected', 'failed')",
            name="ck_legal_versions_review_status",
        ),
        # Spec 4.2: at most one draft per document.
        Index(
            "uq_legal_versions_one_pending",
            "document_id",
            unique=True,
            postgresql_where=text("review_status IN ('ingesting', 'in_review')"),
        ),
        # One live copy of a file: refuses the same upload twice even under concurrency (rejected/failed may retry).
        Index(
            "uq_legal_versions_file_hash",
            "file_hash",
            unique=True,
            postgresql_where=text("file_hash IS NOT NULL AND review_status NOT IN ('rejected', 'failed')"),
        ),
    )
```

```python
    review_status: Mapped[str] = mapped_column(String(20), default="published", server_default="published")
    pending_relations: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default=text("'[]'::jsonb"))
    ingest_report: Mapped[dict] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
    file_hash: Mapped[str | None] = mapped_column(String(64))  # SHA-256 of the uploaded file
    uploaded_by: Mapped[int | None] = mapped_column(BigInteger)  # users.id in the Spring Boot database
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by: Mapped[int | None] = mapped_column(BigInteger)
```

`LegalChunk`: chú thích cột `status` đổi thành `# staged | active | superseded | archived`. Trong `__table_args__`, thêm sau `CheckConstraint(... name="ck_legal_chunks_dates")`:

```python
        CheckConstraint("status IN ('staged', 'active', 'superseded', 'archived')", name="ck_legal_chunks_status"),
```

Thêm class ngay sau `LegalChunk`:

```python
class LegalAdminAudit(Base):
    """Append-only log of every reviewer write on the legal corpus (spec 4.3).

    document_id/version_id are logical references, not foreign keys: the history must survive deleting a draft.
    """

    __tablename__ = "legal_admin_audit"
    __table_args__ = (
        CheckConstraint(
            "action IN ('upload', 'upload_version', 'update_metadata', 'update_relations', 'publish', 'reject',"
            " 'restore_version', 'withdraw', 'reinstate', 'delete_draft')",
            name="ck_legal_admin_audit_action",
        ),
        Index("ix_legal_admin_audit_document_created", "document_id", "created_at"),
        Index("ix_legal_admin_audit_actor_created", "actor_id", "created_at"),
        Index("ix_legal_admin_audit_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=new_id)
    actor_id: Mapped[int] = mapped_column(BigInteger)  # users.id from the JWT sub
    actor_roles: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    action: Mapped[str] = mapped_column(String(30))
    document_id: Mapped[str] = mapped_column(UUID(as_uuid=False))
    version_id: Mapped[str | None] = mapped_column(UUID(as_uuid=False))
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
```

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_models.py tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database -q`
Expected: unit PASS; test so khớp FAIL với `diff` khác rỗng (thiếu cột, index, bảng).

- [ ] **Step 4: Viết migration**

`migrations/versions/0008_legal_corpus_admin.py`:

```python
"""Legal corpus admin: review states, draft versions, active version pointer and the reviewer audit log.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

DOCUMENT_STATUSES = "'pending', 'in_review', 'active', 'superseded', 'expired', 'failed', 'rejected', 'withdrawn'"
AUDIT_ACTIONS = (
    "'upload', 'upload_version', 'update_metadata', 'update_relations', 'publish', 'reject',"
    " 'restore_version', 'withdraw', 'reinstate', 'delete_draft'"
)
VERSION_COLUMNS = ("published_by", "published_at", "uploaded_by", "file_hash", "ingest_report", "pending_relations",
                   "review_status")


def upgrade():
    op.create_check_constraint("ck_legal_documents_status", "legal_documents", f"status IN ({DOCUMENT_STATUSES})")
    op.create_check_constraint(
        "ck_legal_chunks_status", "legal_chunks", "status IN ('staged', 'active', 'superseded', 'archived')"
    )

    op.add_column(
        "legal_document_versions",
        sa.Column("review_status", sa.String(20), nullable=False, server_default="published"),
    )
    op.add_column(
        "legal_document_versions",
        sa.Column("pending_relations", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column(
        "legal_document_versions",
        sa.Column("ingest_report", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column("legal_document_versions", sa.Column("file_hash", sa.String(64), nullable=True))
    op.add_column("legal_document_versions", sa.Column("uploaded_by", sa.BigInteger(), nullable=True))
    op.add_column("legal_document_versions", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("legal_document_versions", sa.Column("published_by", sa.BigInteger(), nullable=True))
    op.create_index(
        "uq_legal_versions_file_hash",
        "legal_document_versions",
        ["file_hash"],
        unique=True,
        postgresql_where=sa.text("file_hash IS NOT NULL AND review_status NOT IN ('rejected', 'failed')"),
    )
    op.create_check_constraint(
        "ck_legal_versions_review_status",
        "legal_document_versions",
        "review_status IN ('ingesting', 'in_review', 'published', 'rejected', 'failed')",
    )
    op.create_index(
        "uq_legal_versions_one_pending",
        "legal_document_versions",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("review_status IN ('ingesting', 'in_review')"),
    )

    op.add_column("legal_documents", sa.Column("active_version_id", UUID(as_uuid=False), nullable=True))
    op.create_index(op.f("ix_legal_documents_active_version_id"), "legal_documents", ["active_version_id"])
    op.create_foreign_key(
        "fk_legal_documents_active_version",
        "legal_documents",
        "legal_document_versions",
        ["active_version_id", "id"],
        ["id", "document_id"],
    )
    # Spec 4.2: the highest version of every document that still has active chunks is what chat reads today.
    op.execute(
        """
        UPDATE legal_documents AS d SET active_version_id = latest.id
        FROM (
            SELECT DISTINCT ON (document_id) id, document_id
            FROM legal_document_versions
            ORDER BY document_id, version_no DESC
        ) AS latest
        WHERE latest.document_id = d.id
          AND EXISTS (SELECT 1 FROM legal_chunks AS c WHERE c.document_id = d.id AND c.status = 'active')
        """
    )

    op.create_table(
        "legal_admin_audit",
        sa.Column("id", UUID(as_uuid=False), primary_key=True),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_roles", ARRAY(sa.Text()), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("document_id", UUID(as_uuid=False), nullable=False),
        sa.Column("version_id", UUID(as_uuid=False), nullable=True),
        sa.Column("before", JSONB(), nullable=True),
        sa.Column("after", JSONB(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"action IN ({AUDIT_ACTIONS})", name="ck_legal_admin_audit_action"),
    )
    op.create_index("ix_legal_admin_audit_document_created", "legal_admin_audit", ["document_id", "created_at"])
    op.create_index("ix_legal_admin_audit_actor_created", "legal_admin_audit", ["actor_id", "created_at"])
    op.create_index("ix_legal_admin_audit_created", "legal_admin_audit", ["created_at"])


def downgrade():
    op.drop_index("ix_legal_admin_audit_created", table_name="legal_admin_audit")
    op.drop_index("ix_legal_admin_audit_actor_created", table_name="legal_admin_audit")
    op.drop_index("ix_legal_admin_audit_document_created", table_name="legal_admin_audit")
    op.drop_table("legal_admin_audit")
    op.drop_constraint("fk_legal_documents_active_version", "legal_documents", type_="foreignkey")
    op.drop_index(op.f("ix_legal_documents_active_version_id"), table_name="legal_documents")
    op.drop_column("legal_documents", "active_version_id")
    op.drop_index("uq_legal_versions_one_pending", table_name="legal_document_versions")
    op.drop_constraint("ck_legal_versions_review_status", "legal_document_versions", type_="check")
    op.drop_index("uq_legal_versions_file_hash", table_name="legal_document_versions")
    for column in VERSION_COLUMNS:
        op.drop_column("legal_document_versions", column)
    op.drop_constraint("ck_legal_chunks_status", "legal_chunks", type_="check")
    op.drop_constraint("ck_legal_documents_status", "legal_documents", type_="check")
```

- [ ] **Step 5: Cập nhật `SCHEMA.md`**

- Dòng 3 đổi thành: `The AI database has 21 application tables at Alembic revision \`0008\`.`
- Trong bảng "Area", dòng Legal corpus: thêm `legal_admin_audit` vào cột Tables và "reviewer audit log" vào cột Purpose.
- Câu `` `status` is `active`/`superseded`/`archived` `` đổi thành `` `status` is `staged` (draft, never read by chat)/`active`/`superseded`/`archived` ``.
- Thêm mục mới ngay trước `## Review and tax workflows`:

```markdown
## Legal corpus administration (revision 0008)

`legal_documents.status` is one of `pending, in_review, active, superseded, expired, failed, rejected, withdrawn`
(CHECK `ck_legal_documents_status`). `active_version_id` points at the published version whose chunks are
`active`; the composite foreign key `(active_version_id, id)` keeps it inside the same document. The migration
fills it with the highest version of every document that has active chunks.

`legal_document_versions.review_status` is `ingesting → in_review → published | rejected`, or `ingesting →
failed`; legacy rows are `published`. A partial unique index allows one `ingesting`/`in_review` version per
document. `pending_relations` holds relations declared with a draft and applied only on publish;
`ingest_report` holds structure counts, warnings and the failure code; `file_hash` is the SHA-256 of the uploaded
file, unique among versions that are not `rejected`/`failed` (`uq_legal_versions_file_hash`), distinct from
`content_hash` (metadata + chunk fingerprint used for idempotent re-ingestion). `uploaded_by`, `published_by` are
Spring Boot `users.id`.

Draft chunks are `staged`; retrieval reads only `active` chunks of `active` documents (unchanged). A document
replaced or repealed through the admin keeps `status='active'` and gets an exclusive `effective_to`, like the
corpus catalog does, so it still answers questions dated before its end; "superseded"/"expired" shown to
reviewers is computed from incoming relations whose date has passed and from `effective_to`. Publishing swaps
the document's `active` chunks to `superseded` and the version's `staged` chunks to `active` in one transaction;
rollback re-activates an older version's `superseded`/`archived` chunks without re-embedding. Published chunks are
never deleted; only `staged` chunks of a rejected or deleted draft are.

`legal_admin_audit` is append-only (`actor_id`, `actor_roles`, `action`, `document_id`, `version_id`, `before`,
`after`, `reason`, `created_at`). Document/version ids are logical references so the log survives deleting a
draft. Downgrading 0008 drops the log and the review columns; restore a backup instead on a populated database.
```

- [ ] **Step 6: Cho fixture `engine` chịu được FK `use_alter`**

`ai_test` là DB dùng lại giữa các lần chạy. Với `ForeignKeyConstraint(use_alter=True)` mới, `Base.metadata.drop_all` phát `ALTER TABLE legal_documents DROP CONSTRAINT fk_legal_documents_active_version` không có `IF EXISTS` (SQLAlchemy không kiểm constraint có tồn tại), nên lần chạy đầu tiên sau khi đổi model (bảng cũ chưa có constraint) hỏng với `UndefinedObjectError`. Gỡ constraint bằng `DROP CONSTRAINT IF EXISTS` rồi gọi `drop_all` vẫn hỏng (nó lại phát lệnh drop). Cách đúng: xóa bảng `legal_documents` trước bằng `CASCADE` (gỡ luôn FK của các bảng trỏ vào nó); `drop_all` (mặc định `checkfirst=True`) bỏ qua bảng không còn tồn tại và các FK `use_alter` của bảng đó. Trong `tests/integration/conftest.py`, fixture `engine`, thay khối `async with engine.begin() as conn:` bằng:

```python
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        # drop_all drops use_alter foreign keys without IF EXISTS, and a reused ai_test may predate the constraint:
        # remove the table that owns it first (CASCADE also drops the foreign keys pointing at it).
        await conn.execute(text("DROP TABLE IF EXISTS legal_documents CASCADE"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
```

- [ ] **Step 7: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_models.py -q`
Expected: PASS

Run (lần lượt từng lệnh, không song song): `.\.venv\Scripts\python.exe -m pytest tests/integration/test_review_fixes.py::test_migration_upgrade_matches_models_on_a_fresh_database -q`, rồi `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_migration.py -q`, rồi `.\.venv\Scripts\python.exe -m pytest tests/integration/test_ingestion_retrieval.py -q` (kiểm fixture `engine` drop/create được hai lần liên tiếp)
Expected: PASS cả ba. Không đụng DB `ai` thật.

- [ ] **Step 8: Checkpoint.** Không commit. Ghi `models.py`, migration `0008`, `SCHEMA.md`, `tests/integration/conftest.py`, `tests/unit/test_models.py`, `tests/integration/test_legal_admin_migration.py` vào danh sách bàn giao. **Không** chạy `alembic upgrade` lên DB `ai` thật.

---

### Task 2: Bảng chuyển trạng thái, quy tắc ngày, diff phiên bản (`lifecycle.py`)

**Files:**
- Create: `app/modules/ingestion/domain/lifecycle.py`
- Create: `tests/unit/test_legal_lifecycle.py`

**Interfaces:**
- Produces (đều thuần, không I/O):
  - Hằng: `DOCUMENT_STATUSES`, `VERSION_STATUSES`, `CHUNK_STATUSES`, `PENDING_VERSION_STATUSES`, `SEARCHABLE_DOCUMENT_STATUSES`, `HIDDEN_DOCUMENT_STATUSES`, `DELETABLE_DOCUMENT_STATUSES`, `RELATION_TYPES`, `AUDIT_ACTIONS`, `SNAPSHOT_FIELDS`, `DATE_FIELDS`, `EDITABLE_FIELDS`, `DOCUMENT_TRANSITIONS`, `VERSION_TRANSITIONS`
  - `next_document_status(current: str, event: str) -> str` (Conflict `invalid_state`)
  - `next_version_status(current: str, event: str) -> str` (Conflict `version_not_ready` khi `ingesting`, còn lại `invalid_state`)
  - `document_status_after_ingestion(current: str, succeeded: bool) -> str`
  - `as_date(value: date | str | None) -> date | None`, `json_ready(values: dict) -> dict`
  - `check_dates(effective_from: date | None, effective_to: date | None) -> None` (InvalidInput `invalid_dates`)
  - `require_reason(reason: str | None) -> str` (InvalidInput `reason_required`)
  - `version_snapshot(metadata: dict, tax_types: list[str] | None = None) -> dict`
  - `follow_document_dates(chunks: list[tuple[str, date | None, date | None]], old_from, old_to, new_from, new_to) -> dict[str, tuple[date | None, date | None]]`
  - `content_hash(text: str) -> str`, `diff_versions(active: list[tuple[str, str]], draft: list[tuple[str, str]]) -> dict[str, list[str]]`
  - `effective_status(status: str, effective_from: date | None, effective_to: date | None, on: date, ended_by: str | None = None) -> str` — trạng thái hiển thị; `ended_by` là `"replaces"`/`"repeals"` của quan hệ đến đã có hiệu lực tại `on`

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_legal_lifecycle.py`:

```python
"""Spec 4.4/6.3: every lifecycle transition, the effective-date rule and the version diff."""

from datetime import date

import pytest

from app.modules.ingestion.domain.lifecycle import (
    DOCUMENT_STATUSES,
    DOCUMENT_TRANSITIONS,
    VERSION_STATUSES,
    VERSION_TRANSITIONS,
    check_dates,
    diff_versions,
    document_status_after_ingestion,
    effective_status,
    follow_document_dates,
    next_document_status,
    next_version_status,
    require_reason,
    version_snapshot,
)
from app.shared.errors import Conflict, InvalidInput

ON = date(2026, 10, 29)

VALID_DOCUMENT = [
    ("upload_version", "active", "active"),
    ("upload_version", "rejected", "pending"),
    ("upload_version", "failed", "pending"),
    ("publish", "in_review", "active"),
    ("publish", "active", "active"),
    ("reject", "in_review", "rejected"),
    ("reject", "active", "active"),
    ("restore", "active", "active"),
    ("withdraw", "active", "withdrawn"),
    ("reinstate", "withdrawn", "active"),
]
VALID_VERSION = [
    ("publish", "in_review", "published"),
    ("reject", "in_review", "rejected"),
    ("restore", "published", "published"),
]


@pytest.mark.parametrize(("event", "current", "expected"), VALID_DOCUMENT)
def test_valid_document_transitions(event, current, expected):
    assert next_document_status(current, event) == expected


def test_every_other_document_transition_is_a_409():
    valid = {(event, current) for event, current, _ in VALID_DOCUMENT}
    assert valid == {(event, current) for event, table in DOCUMENT_TRANSITIONS.items() for current in table}
    for event in DOCUMENT_TRANSITIONS:
        for current in DOCUMENT_STATUSES:
            if (event, current) in valid:
                continue
            with pytest.raises(Conflict) as exc:
                next_document_status(current, event)
            assert exc.value.code == "invalid_state", (event, current)


@pytest.mark.parametrize(("event", "current", "expected"), VALID_VERSION)
def test_valid_version_transitions(event, current, expected):
    assert next_version_status(current, event) == expected


def test_every_other_version_transition_is_a_409_and_ingesting_is_not_ready():
    valid = {(event, current) for event, current, _ in VALID_VERSION}
    assert valid == {(event, current) for event, table in VERSION_TRANSITIONS.items() for current in table}
    for event in VERSION_TRANSITIONS:
        for current in VERSION_STATUSES:
            if (event, current) in valid:
                continue
            with pytest.raises(Conflict) as exc:
                next_version_status(current, event)
            assert exc.value.code == ("version_not_ready" if current == "ingesting" else "invalid_state")


@pytest.mark.parametrize(
    ("current", "succeeded", "expected"),
    [("pending", True, "in_review"), ("pending", False, "failed"), ("active", True, "active"),
     ("active", False, "active"), ("withdrawn", True, "withdrawn")],
)
def test_only_a_never_published_document_follows_its_draft(current, succeeded, expected):
    assert document_status_after_ingestion(current, succeeded) == expected


def test_dates_must_be_increasing_and_open_ends_are_fine():
    check_dates(None, None)
    check_dates(date(2026, 1, 1), None)
    check_dates(date(2026, 1, 1), date(2026, 1, 2))
    with pytest.raises(InvalidInput) as exc:
        check_dates(date(2026, 1, 1), date(2026, 1, 1))
    assert exc.value.code == "invalid_dates"


def test_reason_is_required_and_trimmed():
    assert require_reason("  sai số hiệu  ") == "sai số hiệu"
    with pytest.raises(InvalidInput) as exc:
        require_reason("   ")
    assert exc.value.code == "reason_required"


def test_version_snapshot_keeps_metadata_fields_only_and_serializes_dates():
    snapshot = version_snapshot({"title": "T", "effective_from": date(2026, 1, 1), "uploaded_by": 7}, ["VAT"])
    assert snapshot == {"title": "T", "effective_from": "2026-01-01", "tax_types": ["VAT"]}
    assert version_snapshot({"title": "T"}) == {"title": "T"}


def test_new_document_dates_reach_only_chunks_that_carried_the_old_dates():
    chunks = [
        ("a", date(2026, 1, 1), None),
        ("b", date(2026, 1, 1), date(2026, 6, 1)),  # closed early by an amendment: keeps its own end
        ("c", date(2026, 3, 1), None),  # starts later than the document: keeps its own start
    ]
    updates = follow_document_dates(chunks, date(2026, 1, 1), None, date(2026, 2, 1), date(2027, 1, 1))
    assert updates == {
        "a": (date(2026, 2, 1), date(2027, 1, 1)),
        "b": (date(2026, 2, 1), date(2026, 6, 1)),
        "c": (date(2026, 3, 1), date(2027, 1, 1)),
    }
    assert follow_document_dates(chunks, date(2026, 1, 1), None, date(2026, 1, 1), None) == {}


def test_a_date_change_that_would_invert_a_chunk_window_is_refused():
    with pytest.raises(InvalidInput) as exc:
        follow_document_dates([("b", date(2026, 1, 1), date(2026, 6, 1))], date(2026, 1, 1), None,
                              date(2026, 7, 1), None)
    assert exc.value.code == "invalid_dates"


def test_diff_reports_added_removed_and_changed_paths():
    active = [("Điều 1", "x"), ("Điều 2 > Khoản 1", "y"), ("Điều 3", "z")]
    draft = [("Điều 1", "x"), ("Điều 2 > Khoản 1", "y2"), ("Điều 4", "w")]
    assert diff_versions(active, draft) == {"added": ["Điều 4"], "removed": ["Điều 3"], "changed": ["Điều 2 > Khoản 1"]}


@pytest.mark.parametrize(
    ("status", "starts", "ends", "ended_by", "expected"),
    [
        ("active", date(2026, 1, 1), None, None, "active"),
        ("active", date(2026, 1, 1), date(2026, 7, 1), "replaces", "superseded"),  # replaced, end date passed
        ("active", date(2026, 1, 1), date(2026, 7, 1), "repeals", "expired"),
        ("active", date(2026, 1, 1), date(2026, 7, 1), None, "expired"),  # ended by its own effective_to
        ("active", date(2026, 1, 1), date(2027, 1, 1), None, "active"),  # replaced later: still in force today
        ("active", date(2027, 1, 1), None, None, "not_yet_effective"),
        ("withdrawn", date(2026, 1, 1), None, "replaces", "withdrawn"),
        ("superseded", None, None, None, "superseded"),  # legacy stored status is kept
        ("in_review", None, None, None, "in_review"),
    ],
)
def test_effective_status_is_computed_from_dates_and_incoming_relations(status, starts, ends, ended_by, expected):
    assert effective_status(status, starts, ends, ON, ended_by) == expected


def test_diff_ignores_the_order_of_repeated_paths():
    assert diff_versions([("P", "a"), ("P", "b")], [("P", "b"), ("P", "a")]) == {"added": [], "removed": [],
                                                                               "changed": []}
    assert diff_versions([], [("P", "a")])["added"] == ["P"]
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_lifecycle.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'app.modules.ingestion.domain.lifecycle'`

- [ ] **Step 3: Cài đặt**

`app/modules/ingestion/domain/lifecycle.py`:

```python
"""Legal corpus lifecycle (spec 4.4, 6.3): status tables, metadata/date rules and the version diff.

Pure: no I/O. Persistence and the admin use cases import these names so every status string is written once.
"""

import hashlib
from collections import defaultdict
from datetime import date

from app.shared.errors import Conflict, InvalidInput

DOCUMENT_STATUSES = ("pending", "in_review", "active", "superseded", "expired", "failed", "rejected", "withdrawn")
VERSION_STATUSES = ("ingesting", "in_review", "published", "rejected", "failed")
CHUNK_STATUSES = ("staged", "active", "superseded", "archived")
PENDING_VERSION_STATUSES = ("ingesting", "in_review")
# Chat reads chunks of these documents inside their effectivity window (see chunk_repository.validity_filters).
SEARCHABLE_DOCUMENT_STATUSES = ("active", "superseded", "expired")
# These documents never answer chat; their relations are ignored by the amendment traversal.
HIDDEN_DOCUMENT_STATUSES = ("pending", "in_review", "failed", "rejected", "withdrawn")
# Never published and not being ingested.
DELETABLE_DOCUMENT_STATUSES = ("in_review", "failed", "rejected")
RELATION_TYPES = ("replaces", "amends", "repeals")
AUDIT_ACTIONS = (
    "upload",
    "upload_version",
    "update_metadata",
    "update_relations",
    "publish",
    "reject",
    "restore_version",
    "withdraw",
    "reinstate",
    "delete_draft",
)
SNAPSHOT_FIELDS = (
    "document_number",
    "title",
    "document_type",
    "issuer",
    "issued_date",
    "effective_from",
    "effective_to",
    "source_type",
)
DATE_FIELDS = frozenset({"issued_date", "effective_from", "effective_to"})
EDITABLE_FIELDS = (
    "document_number",
    "title",
    "issuer",
    "issued_date",
    "effective_from",
    "effective_to",
    "tax_types",
    "document_type",
)

# event -> {current status: next status}; anything missing is a 409 invalid_state.
DOCUMENT_TRANSITIONS: dict[str, dict[str, str]] = {
    "upload_version": {"active": "active", "rejected": "pending", "failed": "pending"},
    "publish": {"in_review": "active", "active": "active"},
    "reject": {"in_review": "rejected", "active": "active"},
    "restore": {"active": "active"},
    "withdraw": {"active": "withdrawn"},
    "reinstate": {"withdrawn": "active"},
}
VERSION_TRANSITIONS: dict[str, dict[str, str]] = {
    "publish": {"in_review": "published"},
    "reject": {"in_review": "rejected"},
    "restore": {"published": "published"},
}


def next_document_status(current: str, event: str) -> str:
    allowed = DOCUMENT_TRANSITIONS[event]
    if current not in allowed:
        raise Conflict(f"Cannot {event} a document in status {current}", code="invalid_state")
    return allowed[current]


def next_version_status(current: str, event: str) -> str:
    allowed = VERSION_TRANSITIONS[event]
    if current not in allowed:
        if current == "ingesting":
            raise Conflict("The version is still being ingested; try again when it is in review",
                           code="version_not_ready")
        raise Conflict(f"Cannot {event} a version in status {current}", code="invalid_state")
    return allowed[current]


def document_status_after_ingestion(current: str, succeeded: bool) -> str:
    """Worker outcome. Only a never-published document (`pending`) follows its draft; others keep their status."""
    if current != "pending":
        return current
    return "in_review" if succeeded else "failed"


def as_date(value: date | str | None) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(value)


def json_ready(values: dict) -> dict:
    return {key: value.isoformat() if isinstance(value, date) else value for key, value in values.items()}


def check_dates(effective_from: date | None, effective_to: date | None) -> None:
    if effective_from and effective_to and effective_to <= effective_from:
        raise InvalidInput("effective_to must be after effective_from (exclusive end date)", code="invalid_dates")


def require_reason(reason: str | None) -> str:
    text = (reason or "").strip()
    if not text:
        raise InvalidInput("A reason is required for this action", code="reason_required")
    return text


def version_snapshot(metadata: dict, tax_types: list[str] | None = None) -> dict:
    """JSON metadata stored with a version and applied to the document when the version is published."""
    snapshot = json_ready({name: metadata[name] for name in SNAPSHOT_FIELDS if name in metadata})
    if tax_types:
        snapshot["tax_types"] = list(tax_types)
    return snapshot


def follow_document_dates(
    chunks: list[tuple[str, date | None, date | None]],
    old_from: date | None,
    old_to: date | None,
    new_from: date | None,
    new_to: date | None,
) -> dict[str, tuple[date | None, date | None]]:
    """Spec 6.3: a chunk follows each document bound it carries; bounds of its own (from `amends`) stay."""
    updates: dict[str, tuple[date | None, date | None]] = {}
    for chunk_id, starts, ends in chunks:
        new_start = new_from if starts == old_from else starts
        new_end = new_to if ends == old_to else ends
        if (new_start, new_end) == (starts, ends):
            continue
        if new_start is not None and new_end is not None and new_end <= new_start:
            raise InvalidInput(f"Chunk {chunk_id} would end on or before it starts", code="invalid_dates")
        updates[chunk_id] = (new_start, new_end)
    return updates


def effective_status(
    status: str, effective_from: date | None, effective_to: date | None, on: date, ended_by: str | None = None
) -> str:
    """Status shown to reviewers on day `on` (plan deviation 4).

    A replaced or repealed document stays `active` in storage with an exclusive effective_to, so retrieval keeps
    answering questions dated before its end; `ended_by` is the type of an incoming replaces/repeals relation that
    is in force on `on`.
    """
    if status != "active":
        return status
    if effective_from and on < effective_from:
        return "not_yet_effective"
    if ended_by == "replaces":
        return "superseded"
    if ended_by == "repeals" or (effective_to and on >= effective_to):
        return "expired"
    return "active"


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def diff_versions(active: list[tuple[str, str]], draft: list[tuple[str, str]]) -> dict[str, list[str]]:
    """(structure_path, content) of two versions -> paths added, removed and changed (by content hash)."""

    def index(rows: list[tuple[str, str]]) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = defaultdict(list)
        for path, content in rows:
            grouped[path].append(content_hash(content))
        return {path: sorted(hashes) for path, hashes in grouped.items()}

    old, new = index(active), index(draft)
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": sorted(path for path in old.keys() & new.keys() if old[path] != new[path]),
    }
```

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_lifecycle.py tests/unit/test_architecture.py -q`
Expected: PASS (module `domain` không import I/O).

- [ ] **Step 5: Checkpoint.** Không commit. Ghi `lifecycle.py` và `tests/unit/test_legal_lifecycle.py` vào danh sách bàn giao.

---

### Task 3: Kiểm tra quan hệ (`relations.py`) và lỗi có trường bổ sung

**Files:**
- Create: `app/modules/ingestion/domain/relations.py`
- Modify: `app/shared/errors.py:4-11` (`ApplicationError`)
- Modify: `app/entrypoints/errors.py:56-57` (`application_error_handler`)
- Create: `tests/unit/test_legal_relations.py`

**Interfaces:**
- Consumes: `RELATION_TYPES`, `as_date` (Task 2).
- Produces:
  - `ApplicationError(message: str = "", *, code: str | None = None, extra: dict | None = None)` với `.extra: dict`; body lỗi = `{**extra, "code", "detail"}`
  - `RelationRequest(relation_type: str, target_document_id: str | None = None, target_document_number: str | None = None, effective_from: date | None = None, affected_paths: tuple[str, ...] = (), note: str | None = None)`
  - `RelationSpec(target_document_id: str, relation_type: str, effective_from: date | None = None, affected_paths: tuple[str, ...] = (), note: str | None = None)` với `.to_json() -> dict`, `RelationSpec.from_json(raw: dict) -> RelationSpec`
  - `RelationTarget(id: str, document_number: str, title: str, status: str, effective_from: date | None)`
  - `pick_target(number: str, candidates: list[RelationTarget], source_id: str) -> str`
  - `validate_relations(source_id: str, source_effective_from: date | None, relations: list[RelationSpec], targets: dict[str, RelationTarget], replaces_edges: set[tuple[str, str]], existing_targets: set[str] | frozenset[str] = frozenset()) -> None` — `existing_targets`: đích mà nguồn đã có quan hệ (được miễn kiểm "đích phải active" để lưu lại danh sách cũ)

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_legal_relations.py`:

```python
"""Spec 6.4: relation targets and checks; ambiguous numbers list their candidates in the error body."""

from datetime import date

import httpx
import pytest
from fastapi import FastAPI

from app.entrypoints.errors import install_error_handlers
from app.modules.ingestion.domain.relations import RelationSpec, RelationTarget, pick_target, validate_relations
from app.shared.errors import InvalidInput

SOURCE = "source"
D = date(2026, 7, 1)


def target(id_: str, status: str = "active", starts: date | None = date(2020, 1, 1), number: str | None = None):
    return RelationTarget(id_, number or f"{id_}/2020", f"Văn bản {id_}", status, starts)


TARGETS = {t.id: t for t in (target("a"), target("b"), target("draft", status="in_review"))}


def check(*relations, edges=frozenset(), source_from=D, existing=frozenset()):
    validate_relations(SOURCE, source_from, list(relations), TARGETS, set(edges), existing)


def test_valid_relations_pass():
    check(RelationSpec("a", "replaces", D), RelationSpec("b", "amends", None, ("Điều 3",)))
    check()


@pytest.mark.parametrize(
    ("relation", "message"),
    [
        (RelationSpec(SOURCE, "replaces", D), "itself"),
        (RelationSpec("a", "replaces", None), "effective_from"),
        (RelationSpec("a", "repeals", None), "effective_from"),
        (RelationSpec("a", "amends", D, ()), "affected path"),
        (RelationSpec("a", "amends", D, ("  ",)), "affected path"),
        (RelationSpec("missing", "replaces", D), "does not exist"),
        (RelationSpec("draft", "replaces", D), "active target"),
        (RelationSpec("a", "replaces", date(2019, 1, 1)), "after"),
        (RelationSpec("a", "amends", date(2019, 1, 1), ("Điều 1",)), "after"),
        (RelationSpec("a", "merges", D), "Unknown relation type"),
    ],
)
def test_invalid_relations_are_422(relation, message):
    with pytest.raises(InvalidInput, match=message) as exc:
        check(relation)
    assert exc.value.code == "invalid_relation"


def test_two_relations_to_one_target_are_refused():
    with pytest.raises(InvalidInput, match="More than one relation"):
        check(RelationSpec("a", "replaces", D), RelationSpec("a", "amends", D, ("Điều 1",)))


def test_amends_needs_a_date_on_the_relation_or_the_document():
    check(RelationSpec("a", "amends", None, ("Điều 1",)))  # the document's own effective_from is used
    with pytest.raises(InvalidInput, match="effective_from"):
        check(RelationSpec("a", "amends", None, ("Điều 1",)), source_from=None)


def test_an_existing_relation_to_a_no_longer_active_target_can_be_saved_again():
    check(RelationSpec("draft", "replaces", D), existing={"draft"})
    with pytest.raises(InvalidInput, match="active target"):
        check(RelationSpec("draft", "replaces", D))


def test_a_replaces_cycle_is_refused():
    with pytest.raises(InvalidInput, match="cycle") as exc:
        check(RelationSpec("a", "replaces", D), edges={("a", "b"), ("b", SOURCE)})
    assert exc.value.code == "invalid_relation"
    check(RelationSpec("a", "replaces", D), edges={("a", "b")})


def test_relation_spec_round_trips_through_json():
    spec = RelationSpec("a", "amends", D, ("Điều 3",), "sửa khoản 2")
    assert spec.to_json() == {"target_document_id": "a", "relation_type": "amends", "effective_from": "2026-07-01",
                              "affected_paths": ["Điều 3"], "note": "sửa khoản 2"}
    assert RelationSpec.from_json(spec.to_json()) == spec


def test_pick_target_by_number_needs_exactly_one_match_other_than_the_source():
    one = [target("a", number="68/2026/NĐ-CP"), target(SOURCE, number="68/2026/NĐ-CP")]
    assert pick_target("68/2026/NĐ-CP", one, SOURCE) == "a"
    with pytest.raises(InvalidInput) as missing:
        pick_target("1/2026/TT", [], SOURCE)
    assert missing.value.code == "invalid_relation"
    two = [target("a", number="68/2026/NĐ-CP"), target("b", number="68/2026/NĐ-CP")]
    with pytest.raises(InvalidInput) as ambiguous:
        pick_target("68/2026/NĐ-CP", two, SOURCE)
    assert ambiguous.value.code == "ambiguous_relation_target"
    assert [c["document_id"] for c in ambiguous.value.extra["candidates"]] == ["a", "b"]


async def test_error_body_carries_extra_fields_but_never_overrides_code_or_detail():
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/boom")
    async def boom():
        raise InvalidInput("ambiguous", code="ambiguous_relation_target",
                           extra={"candidates": [{"document_id": "a"}], "code": "spoofed"})

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        response = await client.get("/boom")
    assert response.status_code == 422
    assert response.json() == {"code": "ambiguous_relation_target", "detail": "ambiguous",
                               "candidates": [{"document_id": "a"}]}
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_relations.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'app.modules.ingestion.domain.relations'`

- [ ] **Step 3: Thêm `extra` vào lỗi ứng dụng**

`app/shared/errors.py`, thay class `ApplicationError`:

```python
class ApplicationError(Exception):
    """An expected failure that an entrypoint can translate for its transport."""

    default_code = "application_error"

    def __init__(self, message: str = "", *, code: str | None = None, extra: dict | None = None) -> None:
        super().__init__(message)
        self.code = code or self.default_code
        self.extra = dict(extra or {})  # machine-readable context added to the error body
```

`app/entrypoints/errors.py`, thay `application_error_handler`:

```python
async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
    body = {**jsonable_encoder(exc.extra), "code": exc.code, "detail": str(exc)}
    return JSONResponse(status_code=status_for(exc), content=body)
```

- [ ] **Step 4: Cài đặt `relations.py`**

`app/modules/ingestion/domain/relations.py`:

```python
"""Relation declarations and their checks (spec 6.4). Pure: targets and existing edges are passed in."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from app.modules.ingestion.domain.lifecycle import RELATION_TYPES, as_date
from app.shared.errors import InvalidInput


@dataclass(frozen=True)
class RelationRequest:
    """As sent by the reviewer: the target is an id, or a document number that must match exactly one document."""

    relation_type: str
    target_document_id: str | None = None
    target_document_number: str | None = None
    effective_from: date | None = None
    affected_paths: tuple[str, ...] = ()
    note: str | None = None


@dataclass(frozen=True)
class RelationSpec:
    """A resolved relation, stored in legal_document_versions.pending_relations until publish."""

    target_document_id: str
    relation_type: str
    effective_from: date | None = None
    affected_paths: tuple[str, ...] = ()
    note: str | None = None

    def to_json(self) -> dict:
        return {
            "target_document_id": self.target_document_id,
            "relation_type": self.relation_type,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "affected_paths": list(self.affected_paths),
            "note": self.note,
        }

    @classmethod
    def from_json(cls, raw: dict) -> "RelationSpec":
        return cls(
            raw["target_document_id"],
            raw["relation_type"],
            as_date(raw.get("effective_from")),
            tuple(raw.get("affected_paths") or ()),
            raw.get("note"),
        )


@dataclass(frozen=True)
class RelationTarget:
    id: str
    document_number: str
    title: str
    status: str
    effective_from: date | None


def _invalid(message: str) -> InvalidInput:
    return InvalidInput(message, code="invalid_relation")


def pick_target(number: str, candidates: list[RelationTarget], source_id: str) -> str:
    matches = [candidate for candidate in candidates if candidate.id != source_id]
    if not matches:
        raise _invalid(f"No document has number {number}")
    if len(matches) > 1:
        raise InvalidInput(
            f"Document number {number} matches {len(matches)} documents; send target_document_id",
            code="ambiguous_relation_target",
            extra={
                "candidates": [
                    {"document_id": c.id, "document_number": c.document_number, "title": c.title, "status": c.status}
                    for c in matches
                ]
            },
        )
    return matches[0].id


def validate_relations(
    source_id: str,
    source_effective_from: date | None,
    relations: list[RelationSpec],
    targets: dict[str, RelationTarget],
    replaces_edges: set[tuple[str, str]],
    existing_targets: set[str] | frozenset[str] = frozenset(),
) -> None:
    """Raise 422 invalid_relation for the first violation of spec 6.4.

    `existing_targets` already carry a relation from this source: re-saving it must not fail because the target
    was withdrawn since.
    """
    seen: set[str] = set()
    for relation in relations:
        if relation.relation_type not in RELATION_TYPES:
            raise _invalid(f"Unknown relation type {relation.relation_type}")
        target_id = relation.target_document_id
        if target_id == source_id:
            raise _invalid("A document cannot relate to itself")
        if target_id in seen:
            raise _invalid(f"More than one relation to document {target_id}")
        seen.add(target_id)
        target = targets.get(target_id)
        if target is None:
            raise _invalid(f"Document {target_id} does not exist")
        if target.status != "active" and target_id not in existing_targets:
            raise _invalid(f"Document {target.document_number} is {target.status}; relations need an active target")
        if relation.relation_type in ("replaces", "repeals"):
            starts = relation.effective_from
            if starts is None:
                raise _invalid(f"{relation.relation_type} needs effective_from")
        else:
            if not relation.affected_paths or not all(path.strip() for path in relation.affected_paths):
                raise _invalid("amends needs at least one affected path")
            starts = relation.effective_from or source_effective_from
            if starts is None:
                raise _invalid("amends needs effective_from (on the relation or on the document)")
        if target.effective_from and starts <= target.effective_from:
            raise _invalid(
                f"{relation.relation_type} must take effect after {target.document_number} ({target.effective_from})"
            )
    new_edges = {(source_id, r.target_document_id) for r in relations if r.relation_type == "replaces"}
    edges = {edge for edge in replaces_edges if edge[0] != source_id} | new_edges
    if _reaches(edges, {target for _, target in new_edges}, source_id):
        raise _invalid("The replaces relations would form a cycle")


def _reaches(edges: set[tuple[str, str]], starts: set[str], goal: str) -> bool:
    following: dict[str, set[str]] = defaultdict(set)
    for source, target in edges:
        following[source].add(target)
    stack, seen = list(starts), set()
    while stack:
        node = stack.pop()
        if node == goal:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(following[node])
    return False
```

- [ ] **Step 5: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_relations.py tests/unit/test_error_codes.py tests/unit/test_application_http_errors.py tests/unit/test_architecture.py -q`
Expected: PASS (body lỗi cũ không có `extra` vẫn đúng `{"code","detail"}`).

- [ ] **Step 6: Checkpoint.** Không commit. Ghi `relations.py`, `app/shared/errors.py`, `app/entrypoints/errors.py`, `tests/unit/test_legal_relations.py` vào danh sách bàn giao.

---

### Task 4: Bất biến truy hồi: nháp không lọt, văn bản có ngày kết thúc vẫn trả lời quá khứ, quan hệ của văn bản ẩn bị bỏ qua

**Files:**
- Modify: `app/infrastructure/persistence/chunk_repository.py` (import; hai truy vấn quan hệ trong `legal_companions`, khoảng dòng `:368-381` và `:414-427`). **`validity_filters` và `build_filters` không đổi** (spec mục 1: không đổi câu truy vấn RAG).
- Create: `tests/unit/test_retrieval_invariants.py`
- Create: `tests/integration/test_legal_retrieval_invariants.py`

**Interfaces:**
- Consumes: `HIDDEN_DOCUMENT_STATUSES` (Task 2).
- Produces: `legal_companions` bỏ cạnh quan hệ có văn bản nguồn ở `HIDDEN_DOCUMENT_STATUSES` (chỗ lệch #13). Tên `HIDDEN_DOCUMENT_STATUSES` được import vào namespace `chunk_repository` (test thay nó để chứng minh no-op).

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_retrieval_invariants.py`:

```python
"""Spec 8: every chat query on LegalChunk applies validity_filters, so `staged` drafts can never leak through a
secondary path added later."""

import ast
from pathlib import Path

PERSISTENCE = Path(__file__).parents[2] / "app" / "infrastructure" / "persistence"
CHAT_QUERY_FILES = ("chunk_repository.py", "form_repository.py")
VALIDITY = {"validity_filters", "build_filters"}


def _mentions_legal_chunk(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == "LegalChunk") or (
        isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "LegalChunk"
    )


def _calls(node: ast.AST, names: set[str]) -> bool:
    return any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in names for n in ast.walk(node)
    )


def chat_queries() -> dict[str, ast.AST]:
    found = {}
    for name in CHAT_QUERY_FILES:
        tree = ast.parse((PERSISTENCE / name).read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if any(
                isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "select"
                and any(_mentions_legal_chunk(arg) for arg in n.args)
                for n in ast.walk(function)
            ):
                found[f"{name}:{function.name}"] = function
    return found


def test_every_chat_query_on_legal_chunk_applies_validity_filters():
    checked = chat_queries()
    assert len(checked) >= 9, sorted(checked)  # must not pass by finding nothing after a refactor
    missing = sorted(name for name, function in checked.items() if not _calls(function, VALIDITY))
    assert not missing, f"LegalChunk queries without validity_filters/build_filters: {missing}"


def test_validity_filters_still_read_only_active_chunks_of_active_documents():
    source = (PERSISTENCE / "chunk_repository.py").read_text(encoding="utf-8")
    body = source.split("def validity_filters", 1)[1].split("\ndef ", 1)[0]
    assert 'LegalChunk.status == "active"' in body and 'LegalDocument.status == "active"' in body
```

`tests/integration/test_legal_retrieval_invariants.py`:

```python
"""Retrieval on PostgreSQL: a document ended by date still answers the past, hidden documents never answer, and a
withdrawn amending document cannot make questions about the law it amended fail closed."""

from datetime import date

import pytest
from sqlalchemy import select, update

import app.infrastructure.persistence.chunk_repository as chunk_repository
from app.config import Settings
from app.infrastructure.persistence.chunk_repository import PgVectorChunkRepository, as_passage
from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentRelation
from app.services.retrieval import RetrievalService
from app.shared.errors import IncompleteLegalContext
from tests.conftest import FakeEmbeddingService
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def search(session_factory, on_date):
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    return await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=on_date)


async def set_document(session_factory, document_id: str, **fields) -> None:
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        for name, value in fields.items():
            setattr(document, name, value)
        await session.commit()


async def amended_pair(session_factory, tmp_path) -> tuple[str, str]:
    base_id = await add_document(session_factory)
    amending_id = await add_document(session_factory, document_number="88/2026/TT-TEST",
                                     effective_from=date(2026, 3, 1))
    runner = pipeline(session_factory, tmp_path)
    await runner.run(base_id)
    await runner.run(amending_id)
    async with session_factory() as session:
        session.add(LegalDocumentRelation(document_id=amending_id, related_document_id=base_id,
                                          relation_type="amends", effective_from=date(2026, 3, 1),
                                          affected_paths=["Điều 3"]))
        await session.commit()
    return base_id, amending_id


async def companions(session_factory, base_id: str):
    """Sorted chunk ids, or the IncompleteLegalContext message: both outcomes are comparable."""
    async with session_factory() as session:
        chunk = await session.scalar(
            select(LegalChunk).where(LegalChunk.document_id == base_id, LegalChunk.level == "khoan",
                                     LegalChunk.structure_path.startswith("Điều 3")).limit(1)
        )
        document = await session.get(LegalDocument, base_id)
    try:
        found = await PgVectorChunkRepository(session_factory).legal_companions(
            [as_passage(chunk, document)], date(2026, 10, 1)
        )
    except IncompleteLegalContext as exc:
        return f"IncompleteLegalContext: {exc}"
    return sorted((p.document_id, p.chunk_id) for p in found)


async def test_a_document_ended_by_date_still_answers_dates_before_its_end(session_factory, tmp_path):
    """The convention the admin uses for replaces/repeals (plan deviation 4): active, with an effective_to."""
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    await set_document(session_factory, document_id, effective_to=date(2026, 7, 1))
    before = await search(session_factory, date(2026, 3, 1))
    assert before and {c.document_id for c in before} == {document_id}
    assert await search(session_factory, date(2026, 8, 1)) == []


@pytest.mark.parametrize("status", ["superseded", "expired", "withdrawn", "in_review", "rejected", "pending", "failed"])
async def test_documents_that_are_not_active_never_answer(session_factory, tmp_path, status):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    await set_document(session_factory, document_id, status=status)
    assert await search(session_factory, date(2026, 3, 1)) == []


async def test_staged_chunks_of_an_active_document_never_answer(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        await session.execute(update(LegalChunk).where(LegalChunk.document_id == document_id).values(status="staged"))
        await session.commit()
    assert await search(session_factory, date(2026, 3, 1)) == []


async def test_a_withdrawn_amending_document_is_ignored_by_the_amendment_traversal(session_factory, tmp_path):
    base_id, amending_id = await amended_pair(session_factory, tmp_path)
    await set_document(session_factory, amending_id, status="withdrawn")
    result = await companions(session_factory, base_id)
    assert not isinstance(result, str), result  # before the fix: IncompleteLegalContext, chat fails closed
    assert all(document_id != amending_id for document_id, _ in result)


async def test_the_hidden_status_filter_is_a_no_op_when_every_document_is_active(session_factory, tmp_path,
                                                                                 monkeypatch):
    base_id, _ = await amended_pair(session_factory, tmp_path)
    with_filter = await companions(session_factory, base_id)
    monkeypatch.setattr(chunk_repository, "HIDDEN_DOCUMENT_STATUSES", ())
    without_filter = await companions(session_factory, base_id)
    assert with_filter == without_filter
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_retrieval_invariants.py -q`
Expected: PASS (bất biến đã đúng hôm nay; test là lưới giữ cho các đường phụ thêm sau này).

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_retrieval_invariants.py -q`
Expected: `test_a_withdrawn_amending_document_is_ignored_by_the_amendment_traversal` FAIL (`IncompleteLegalContext: Required amendment passages missing or too large`); `test_the_hidden_status_filter_is_a_no_op_when_every_document_is_active` ERROR (`AttributeError: ... has no attribute 'HIDDEN_DOCUMENT_STATUSES'`). Các test còn lại PASS (lưới giữ hồi quy, xác nhận quy ước "active + effective_to" của chỗ lệch #4 trả lời đúng quá khứ với truy vấn hiện tại).

- [ ] **Step 3: Cài đặt**

`app/infrastructure/persistence/chunk_repository.py`:
- Thêm import sau dòng import `models`: `from app.modules.ingestion.domain.lifecycle import HIDDEN_DOCUMENT_STATUSES`.
- Trong `legal_companions`, truy vấn `outgoing` (khối `select(LegalDocumentRelation, LegalDocument)` có `LegalDocumentRelation.document_id.in_(frontier)`): thêm điều kiện đầu tiên trong `.where(`:

```python
                        # Withdrawn/unpublished documents never answer, so their relations must not either.
                        LegalDocument.status.not_in(HIDDEN_DOCUMENT_STATUSES),
```

- Trong vòng `for _ in range(8):`, truy vấn có `LegalDocumentRelation.related_document_id.in_(frontier)`: thêm cùng điều kiện đó làm điều kiện đầu tiên trong `.where(`.
- Không sửa `validity_filters`, `build_filters`.

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_retrieval_invariants.py tests/unit/test_retrieval.py tests/unit/test_legal_context.py -q`
Expected: PASS

Run (lần lượt): `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_retrieval_invariants.py -q`, rồi `tests/integration/test_ingestion_retrieval.py`, rồi `tests/integration/test_amendment_context.py`, rồi `tests/integration/test_review_fixes.py`
Expected: PASS cả bốn file.

- [ ] **Step 5: Checkpoint.** Không commit. Ghi `chunk_repository.py`, `tests/unit/test_retrieval_invariants.py`, `tests/integration/test_legal_retrieval_invariants.py` vào danh sách bàn giao.

---

### Task 5: Pipeline chế độ `stage`, worker và ghi chép phiên bản ở chế độ `publish`

**Files:**
- Modify: `app/modules/ingestion/ports.py` (thêm `VersionRecord`; 4 phương thức vào `IngestionUnitOfWork`)
- Modify: `app/modules/ingestion/pipeline.py:109-166` (`run`, thêm `_stage`, `_mark_version_failed`, hàm `ingest_report`)
- Modify: `app/infrastructure/persistence/ingestion_uow.py:46-67` (tách `_rows`, thêm 4 phương thức)
- Modify: `app/infrastructure/persistence/legal_repository.py` (import; `document_snapshot`; `replace_chunks:73-138`; thêm `delete_staged_chunks`, `stage_chunks`, `finish_staging`, `mark_version_failed`)
- Modify: `app/workers/consumer.py:27-42` (`document_ingestion`)
- Modify: `tests/unit/test_ingestion_pipeline.py` (thêm test)
- Create: `tests/unit/test_worker_stage_mode.py`
- Create: `tests/integration/test_legal_staging.py`

**Interfaces:**
- Consumes: `SNAPSHOT_FIELDS`, `as_date`, `document_status_after_ingestion` (Task 2).
- Produces:
  - `VersionRecord(id: str, document_id: str, minio_key: str, review_status: str, metadata: dict)`
  - `IngestionUnitOfWork.get_version(version_id: str) -> VersionRecord | None`, `.stage_chunks(version_id, document_id, drafts, tax_types, vectors, embedding_model) -> None`, `.finish_staging(version_id: str, report: dict) -> None`, `.mark_version_failed(version_id: str, code: str) -> None`
  - `IngestionPipeline.run(document_id, replaces=None, trace=None, metadata=None, tax_types=None, *, mode: str = "publish", version_id: str | None = None) -> dict`; chế độ `stage` trả `{"document_id", "version_id", "mode": "stage", **ingest_report}` hoặc `{"document_id", "version_id", "skipped": <review_status>}`
  - `ingest_report(prepared: PreparedDocument, tax_types: list[str]) -> dict` với khóa `articles, appendices, clauses, forms, chunks, tax_types, warnings`
  - `legal_repository.document_snapshot(document) -> dict`, `delete_staged_chunks(session, version_id) -> int`, `stage_chunks(session, version_id, chunks) -> None`, `finish_staging(session, version_id, report) -> None`, `mark_version_failed(session, version_id, code) -> None`
  - `replace_chunks` (chế độ publish): phiên bản mới `review_status="published"`, `published_at`, `uploaded_by`; `document.active_version_id = version.id`; so fingerprint với phiên bản **published** mới nhất.
  - Job scope mới: `{"document_id", "version_id", "mode": "stage"}`

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_ingestion_pipeline.py`: thêm dòng import `from app.modules.ingestion.pipeline import ingest_report` ngay dưới dòng `from app.services.ingestion.pipeline import ...` (shim `app.services.ingestion.pipeline` không re-export tên mới), rồi thêm ở cuối file (dùng `SAMPLE` và `prepare_chunks` đã có trong file):

```python
def test_ingest_report_counts_structure_and_flags_missing_articles() -> None:
    prepared = prepare_chunks(SAMPLE, 500, 1000)
    report = ingest_report(prepared, ["VAT"])
    assert report["articles"] == 5 and report["appendices"] == 0 and report["forms"] == 0
    assert report["chunks"] == sum(c.level == "khoan" for c in prepared.chunks)
    assert report["tax_types"] == ["VAT"] and report["warnings"] == []
    plain = ingest_report(prepare_chunks("Văn bản không có điều khoản nào cả.", 500, 1000), [])
    assert plain["articles"] == 0 and "no_article_structure" in plain["warnings"]
```

`tests/unit/test_worker_stage_mode.py`:

```python
"""The document_ingestion job runs drafts in stage mode; jobs queued before the change keep publish mode."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import app.bootstrap as bootstrap
from app.workers.consumer import document_ingestion


def fake_pipeline(monkeypatch):
    fake = SimpleNamespace(run=AsyncMock(return_value={"ok": True}))
    monkeypatch.setattr(bootstrap, "get_ingestion_pipeline", lambda: fake)
    return fake


async def test_stage_jobs_run_the_pipeline_in_stage_mode(monkeypatch):
    fake = fake_pipeline(monkeypatch)
    job = SimpleNamespace(id="j", trace_id="t", scope={"document_id": "d", "version_id": "v", "mode": "stage"})
    assert await document_ingestion(job) == {"ok": True}
    args, kwargs = fake.run.await_args
    assert args[0] == "d" and kwargs["mode"] == "stage" and kwargs["version_id"] == "v"


async def test_jobs_without_a_mode_keep_the_publish_behaviour(monkeypatch):
    fake = fake_pipeline(monkeypatch)
    job = SimpleNamespace(id="j", trace_id="t", scope={"document_id": "d", "replaces": ["x"], "metadata": {"title": "T"}})
    await document_ingestion(job)
    args, kwargs = fake.run.await_args
    assert args[:2] == ("d", ["x"]) and kwargs == {"metadata": {"title": "T"}}
```

`tests/integration/test_legal_staging.py`:

```python
"""Draft (stage) ingestion on PostgreSQL: staged chunks stay out of chat until publish (spec 6.1)."""

from datetime import date

import pytest
from sqlalchemy import func, select

from app.config import Settings
from app.models.ai_tables import LegalChunk, LegalDocument, LegalDocumentVersion
from app.services.ingestion.extract import IngestionError
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration

SNAPSHOT = {
    "document_number": "99/2099/TT-TEST",
    "title": "Thông tư mẫu hướng dẫn thuế giá trị gia tăng",
    "document_type": "thong_tu",
    "effective_from": "2026-01-01",
}


async def add_version(session_factory, document_id: str, minio_key: str = "legal/v.docx",
                      review_status: str = "ingesting") -> str:
    async with session_factory() as session:
        last = await session.scalar(
            select(func.max(LegalDocumentVersion.version_no)).where(LegalDocumentVersion.document_id == document_id)
        )
        version = LegalDocumentVersion(document_id=document_id, version_no=(last or 0) + 1, minio_key=minio_key,
                                       metadata_snapshot=SNAPSHOT, review_status=review_status)
        session.add(version)
        await session.commit()
        return version.id


async def search(session_factory):
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    return await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"])


async def chunk_ids(session_factory, document_id: str, status: str) -> set[str]:
    async with session_factory() as session:
        return set(await session.scalars(
            select(LegalChunk.id).where(LegalChunk.document_id == document_id, LegalChunk.status == status)
        ))


async def test_stage_mode_writes_staged_chunks_that_chat_cannot_find(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    version_id = await add_version(session_factory, document_id)
    summary = await pipeline(session_factory, tmp_path).run(document_id, mode="stage", version_id=version_id)
    assert summary["mode"] == "stage" and summary["articles"] == 5 and summary["tax_types"] == ["VAT"]
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, version_id)
        document = await session.get(LegalDocument, document_id)
        chunks = list(await session.scalars(select(LegalChunk).where(LegalChunk.document_id == document_id)))
    assert version.review_status == "in_review" and version.ingest_report["chunks"] == summary["chunks"]
    assert document.status == "in_review" and document.active_version_id is None
    assert chunks and {c.status for c in chunks} == {"staged"}
    assert {c.document_version_id for c in chunks} == {version_id}
    assert all(c.effective_from == date(2026, 1, 1) for c in chunks)
    assert await search(session_factory) == []


async def test_publish_mode_records_its_version_as_published_and_active(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
        version = await session.get(LegalDocumentVersion, document.active_version_id)
    assert version.review_status == "published" and version.published_at is not None
    assert version.published_by is None


async def test_staging_a_new_version_leaves_the_active_document_untouched(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id)
    async with session_factory() as session:
        v1 = (await session.get(LegalDocument, document_id)).active_version_id
    active_before = await chunk_ids(session_factory, document_id, "active")
    v2 = await add_version(session_factory, document_id, "legal/v2.docx")
    await runner.run(document_id, mode="stage", version_id=v2)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
    assert document.status == "active" and document.active_version_id == v1
    assert document.minio_key == "legal/99-2099-tt-test.docx"
    assert await chunk_ids(session_factory, document_id, "active") == active_before
    assert await chunk_ids(session_factory, document_id, "staged")
    found = await search(session_factory)
    assert found and {c.chunk_id for c in found} <= active_before


async def test_stage_failure_marks_the_version_failed_and_keeps_the_active_document(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id)
    version_id = await add_version(session_factory, document_id, "legal/broken.xlsx")
    with pytest.raises(IngestionError):
        await runner.run(document_id, mode="stage", version_id=version_id)
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, version_id)
        document = await session.get(LegalDocument, document_id)
    assert version.review_status == "failed" and version.ingest_report["error_code"] == "unsupported_format"
    assert document.status == "active" and await search(session_factory)


async def test_stage_failure_of_a_new_document_marks_it_failed(session_factory, tmp_path):
    document_id = await add_document(session_factory, minio_key="legal/broken.xlsx")
    version_id = await add_version(session_factory, document_id, "legal/broken.xlsx")
    with pytest.raises(IngestionError):
        await pipeline(session_factory, tmp_path).run(document_id, mode="stage", version_id=version_id)
    async with session_factory() as session:
        document = await session.get(LegalDocument, document_id)
    assert document.status == "failed" and document.error == "unsupported_format"


async def test_a_redelivered_stage_job_does_not_redo_or_revive_the_version(session_factory, tmp_path):
    document_id = await add_document(session_factory)
    version_id = await add_version(session_factory, document_id)
    runner = pipeline(session_factory, tmp_path)
    await runner.run(document_id, mode="stage", version_id=version_id)
    staged = await chunk_ids(session_factory, document_id, "staged")
    again = await runner.run(document_id, mode="stage", version_id=version_id)
    assert again["skipped"] == "in_review" and await chunk_ids(session_factory, document_id, "staged") == staged
    async with session_factory() as session:
        (await session.get(LegalDocumentVersion, version_id)).review_status = "rejected"
        await session.commit()
    assert (await runner.run(document_id, mode="stage", version_id=version_id))["skipped"] == "rejected"
    async with session_factory() as session:
        assert (await session.get(LegalDocumentVersion, version_id)).review_status == "rejected"


async def test_stage_mode_requires_a_version_of_that_document(session_factory, tmp_path):
    a = await add_document(session_factory)
    b = await add_document(session_factory, document_number="B/2026")
    version_id = await add_version(session_factory, b)
    runner = pipeline(session_factory, tmp_path)
    with pytest.raises(IngestionError, match="version"):
        await runner.run(a, mode="stage", version_id=version_id)
    with pytest.raises(IngestionError, match="version_id"):
        await runner.run(a, mode="stage")
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_ingestion_pipeline.py tests/unit/test_worker_stage_mode.py -q`
Expected: FAIL, `ImportError: cannot import name 'ingest_report'`; test worker FAIL vì `kwargs` không có `mode`.

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_staging.py -q`
Expected: FAIL, `TypeError: IngestionPipeline.run() got an unexpected keyword argument 'mode'`; test publish-mode FAIL vì `active_version_id is None`.

- [ ] **Step 3: Cài đặt port**

`app/modules/ingestion/ports.py`, thêm sau `DocumentRecord`:

```python
@dataclass(frozen=True)
class VersionRecord:
    id: str
    document_id: str
    minio_key: str
    review_status: str
    metadata: dict  # legal_document_versions.metadata_snapshot
```

Trong `IngestionUnitOfWork`, thêm sau `mark_failed`:

```python
    async def get_version(self, version_id: str) -> VersionRecord | None: ...
    async def stage_chunks(
        self,
        version_id: str,
        document_id: str,
        drafts: list[ChunkDraft],
        tax_types: list[str],
        vectors: dict[str, list[float]],
        embedding_model: str,
    ) -> None: ...
    async def finish_staging(self, version_id: str, report: dict) -> None: ...
    async def mark_version_failed(self, version_id: str, code: str) -> None: ...
```

- [ ] **Step 4: Cài đặt repository**

`app/infrastructure/persistence/legal_repository.py`:
- Dòng `from sqlalchemy import func, select, update` đổi thành `from sqlalchemy import delete, func, select, update`.
- Import model thêm `utcnow`: `from app.infrastructure.persistence.models import (ChatCitation, ..., TaxRule, utcnow)` (giữ các tên cũ).
- Thêm: `from app.modules.ingestion.domain.lifecycle import SNAPSHOT_FIELDS, as_date, document_status_after_ingestion`.
- Thêm hàm trước `replace_chunks`:

```python
def document_snapshot(document: LegalDocument) -> dict:
    """Source metadata as stored with a version (dates as ISO strings); also part of the ingestion fingerprint."""
    return {
        name: value.isoformat() if isinstance(value, date) else value
        for name in SNAPSHOT_FIELDS
        for value in (getattr(document, name),)
    }
```

- Thay toàn bộ `replace_chunks`:

```python
async def replace_chunks(session: AsyncSession, document_id: str, chunks: list[LegalChunk]) -> None:
    """Publish-mode ingestion (CLI catalog, legacy jobs): immutable versions; cited chunks are never deleted."""
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(document_id))))
    document = await session.get(LegalDocument, document_id)
    if document is None:
        raise ValueError("Document does not exist")
    snapshot = document_snapshot(document)
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "metadata": snapshot,
                "file": document.minio_key,
                "chunks": [
                    (c.structure_path, c.level, c.order_no, c.content, c.embedding_model, c.tax_types) for c in chunks
                ],
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()
    # Compare with the last published version only: a reviewer's draft (no content_hash) is not what chat reads.
    previous = await session.scalar(
        select(LegalDocumentVersion)
        .where(LegalDocumentVersion.document_id == document_id, LegalDocumentVersion.review_status == "published")
        .order_by(LegalDocumentVersion.version_no.desc())
        .limit(1)
    )
    if previous is not None and previous.content_hash == fingerprint:
        return
    last_number = await session.scalar(
        select(func.max(LegalDocumentVersion.version_no)).where(LegalDocumentVersion.document_id == document_id)
    )
    old_ids = list(
        await session.scalars(
            select(LegalChunk.id).where(LegalChunk.document_id == document_id, LegalChunk.status == "active")
        )
    )
    await invalidate_citations(session, old_ids)
    await session.execute(
        update(LegalChunk)
        .where(LegalChunk.document_id == document_id, LegalChunk.status == "active")
        .values(status="archived")
    )
    if previous is not None:
        await session.execute(update(TaxRule).where(TaxRule.legal_version_id == previous.id).values(is_active=False))
    version = LegalDocumentVersion(
        document_id=document_id,
        version_no=(last_number or 0) + 1,
        content_hash=fingerprint,
        minio_key=document.minio_key,
        metadata_snapshot=snapshot,
        review_status="published",
        published_at=utcnow(),
        uploaded_by=document.uploaded_by,
    )
    session.add(version)
    await session.flush()
    document.active_version_id = version.id
    for chunk in chunks:
        chunk.document_version_id = version.id
        chunk.effective_from = document.effective_from
        chunk.effective_to = document.effective_to
    parents = [c for c in chunks if c.parent_chunk_id is None]
    children = [c for c in chunks if c.parent_chunk_id is not None]
    session.add_all(parents)
    await session.flush()
    session.add_all(children)
    await session.flush()
```

- Thêm ngay sau `replace_chunks`:

```python
async def delete_staged_chunks(session: AsyncSession, version_id: str) -> int:
    """Staged chunks were never published, so never cited: they can be removed (children before parents)."""
    staged = (LegalChunk.document_version_id == version_id, LegalChunk.status == "staged")
    children = await session.execute(delete(LegalChunk).where(*staged, LegalChunk.parent_chunk_id.is_not(None)))
    parents = await session.execute(delete(LegalChunk).where(*staged))
    return children.rowcount + parents.rowcount


async def stage_chunks(session: AsyncSession, version_id: str, chunks: list[LegalChunk]) -> None:
    """Spec 6.1 step 3: a draft's chunks are `staged` (chat reads only `active`); other versions are untouched."""
    version = await session.get(LegalDocumentVersion, version_id)
    if version is None:
        raise ValueError("Version does not exist")
    await delete_staged_chunks(session, version_id)  # a redelivered job replaces its own rows
    snapshot = version.metadata_snapshot or {}
    for chunk in chunks:
        chunk.document_version_id = version_id
        chunk.status = "staged"
        chunk.effective_from = as_date(snapshot.get("effective_from"))
        chunk.effective_to = as_date(snapshot.get("effective_to"))
    parents = [c for c in chunks if c.parent_chunk_id is None]
    children = [c for c in chunks if c.parent_chunk_id is not None]
    session.add_all(parents)
    await session.flush()
    session.add_all(children)
    await session.flush()


async def finish_staging(session: AsyncSession, version_id: str, report: dict) -> None:
    version = await session.get(LegalDocumentVersion, version_id)
    version.review_status = "in_review"
    version.ingest_report = report
    document = await session.get(LegalDocument, version.document_id)
    document.status = document_status_after_ingestion(document.status, True)
    document.error = None


async def mark_version_failed(session: AsyncSession, version_id: str, code: str) -> None:
    """Spec 6.1 step 4: the version fails; a new document fails with it; an active document is unchanged."""
    version = await session.get(LegalDocumentVersion, version_id)
    if version is None or version.review_status != "ingesting":
        return
    version.review_status = "failed"
    version.ingest_report = {**(version.ingest_report or {}), "error_code": code}
    document = await session.get(LegalDocument, version.document_id)
    if document is not None:
        document.status = document_status_after_ingestion(document.status, False)
        document.error = code
```

- [ ] **Step 5: Cài đặt unit of work**

`app/infrastructure/persistence/ingestion_uow.py`:
- Import đổi thành `from app.infrastructure.persistence.models import LegalChunk, LegalDocumentVersion` và `from app.modules.ingestion.ports import DocumentRecord, VersionRecord`.
- Thay `replace_chunks` bằng `_rows` + `replace_chunks`, và thêm 4 phương thức sau `mark_failed`:

```python
    @staticmethod
    def _rows(document_id, drafts, tax_types, vectors, embedding_model) -> list[LegalChunk]:
        return [
            LegalChunk(
                id=draft.key,
                document_id=document_id,
                parent_chunk_id=draft.parent_key,
                structure_path=draft.structure_path,
                level=draft.level,
                order_no=draft.order_no,
                content=draft.content,
                token_count=draft.token_count,
                tax_types=tax_types,
                embedding=vectors.get(draft.key),
                embedding_model=embedding_model if draft.key in vectors else None,
                status="active",
            )
            for draft in drafts
        ]

    async def replace_chunks(self, document_id, drafts, tax_types, vectors, embedding_model) -> None:
        rows = self._rows(document_id, drafts, tax_types, vectors, embedding_model)
        await legal_repo.replace_chunks(self.session, document_id, rows)
```

```python
    async def get_version(self, version_id) -> VersionRecord | None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        if version is None:
            return None
        return VersionRecord(version.id, version.document_id, version.minio_key, version.review_status,
                             dict(version.metadata_snapshot or {}))

    async def stage_chunks(self, version_id, document_id, drafts, tax_types, vectors, embedding_model) -> None:
        rows = self._rows(document_id, drafts, tax_types, vectors, embedding_model)
        await legal_repo.stage_chunks(self.session, version_id, rows)

    async def finish_staging(self, version_id, report) -> None:
        await legal_repo.finish_staging(self.session, version_id, report)

    async def mark_version_failed(self, version_id, code) -> None:
        await legal_repo.mark_version_failed(self.session, version_id, code)
```

- [ ] **Step 6: Cài đặt pipeline**

`app/modules/ingestion/pipeline.py`:
- Thêm hàm sau `prepare_chunks`:

```python
def ingest_report(prepared: PreparedDocument, tax_types: list[str]) -> dict:
    """What the reviewer checks before publishing (spec 4.2 ingest_report)."""
    parents = [c for c in prepared.chunks if c.level == "dieu"]
    articles = sum(1 for c in parents if c.structure_path.startswith("Điều "))
    children = [c for c in prepared.chunks if c.level == "khoan"]
    warnings = []
    if not articles:
        warnings.append("no_article_structure")
    split = sum(1 for c in prepared.chunks if "(phần " in c.structure_path)
    if split:
        warnings.append(f"split_oversized_units:{split}")
    return {
        "articles": articles,
        "appendices": len(parents) - articles,
        "clauses": sum(1 for c in children if " > Khoản " in c.structure_path),
        "forms": sum(1 for c in prepared.chunks if c.level == "bieu_mau"),
        "chunks": len(children),
        "tax_types": list(tax_types),
        "warnings": warnings,
    }
```

- Thay chữ ký `run` và thêm phần đầu (thân cũ giữ nguyên ngay sau):

```python
    async def run(
        self,
        document_id: str,
        replaces: list[str] | None = None,
        trace: TraceContext | None = None,
        metadata: dict | None = None,
        tax_types: list[str] | None = None,
        *,
        mode: str = "publish",
        version_id: str | None = None,
    ) -> dict:
        """Ingest one stored document. `tax_types` given (e.g. from the corpus catalog) skips LLM tagging.

        mode="publish" (CLI catalog, legacy jobs): searchable as soon as it commits. mode="stage": the reviewer's
        draft `version_id` is chunked and embedded as `staged`; it reaches chat only when the reviewer publishes it.
        """
        if mode == "stage":
            return await self._stage(document_id, version_id, trace, tax_types)
        if mode != "publish":
            raise ValueError(f"Unknown ingestion mode: {mode}")
```

- Thêm hai phương thức sau `_mark_failed`:

```python
    async def _stage(self, document_id: str, version_id: str | None, trace, tax_types) -> dict:
        if not version_id:
            raise IngestionError("version_required", "stage mode needs a version_id")
        async with self.uow_factory() as uow:
            version = await uow.get_version(version_id)
            if version is None or version.document_id != document_id:
                raise IngestionError("version_not_found", f"version {version_id} of {document_id} does not exist")
            if version.review_status != "ingesting":
                # A redelivered job after the version was staged, failed or rejected: nothing to redo.
                return {"document_id": document_id, "version_id": version_id, "skipped": version.review_status}
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    path = await self.downloader(version.minio_key, Path(tmp))
                    raw_text = extract_text(path)
                prepared = prepare_chunks(raw_text, self.settings.chunk_min_tokens, self.settings.chunk_max_tokens)
                children = [c for c in prepared.chunks if c.level == "khoan"]
                if not children:
                    raise IngestionError("empty_document", "no text could be chunked from the document")
                if tax_types is None and version.metadata.get("tax_types"):
                    tax_types = list(version.metadata["tax_types"])
                if tax_types is None:
                    tax_types = await tag_tax_types(
                        self.gateway, version.metadata.get("title", ""), prepared.headings, trace
                    )
                vectors = await self.embedder.embed_batch([c.content for c in children])
                vector_by_key = {c.key: v for c, v in zip(children, vectors, strict=True)}
                await uow.stage_chunks(
                    version_id, document_id, prepared.chunks, tax_types, vector_by_key, self.embedder.model_name
                )
                report = ingest_report(prepared, tax_types)
                await uow.finish_staging(version_id, report)
                await uow.commit()
            except IngestionError as exc:
                await uow.rollback()
                await self._mark_version_failed(version_id, exc.code)
                raise
            except Exception:
                await uow.rollback()
                await self._mark_version_failed(version_id, "ingestion_failed")
                raise
        return {"document_id": document_id, "version_id": version_id, "mode": "stage", **report}

    async def _mark_version_failed(self, version_id: str, code: str) -> None:
        async with self.uow_factory() as uow:
            await uow.mark_version_failed(version_id, code)
            await uow.commit()
```

- [ ] **Step 7: Cài đặt worker**

`app/workers/consumer.py`, trong `document_ingestion` thay khối `try:` đầu tiên:

```python
    try:
        pipeline = get_ingestion_pipeline()
        if scope.get("mode") == "stage":
            return await pipeline.run(scope["document_id"], trace=trace, mode="stage", version_id=scope["version_id"])
        # Jobs queued before the legal admin (and CLI-style scopes) keep publish mode.
        return await pipeline.run(
            scope["document_id"], scope.get("replaces") or [], trace, metadata=scope.get("metadata")
        )
    finally:
```

Docstring của hàm đổi thành `"""Luồng 0 job: scope = {document_id, version_id, mode="stage"} (reviewer draft) or legacy {document_id, replaces[], metadata}."""`.

- [ ] **Step 8: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_ingestion_pipeline.py tests/unit/test_worker_stage_mode.py tests/unit/test_worker_errors.py tests/unit/test_architecture.py -q`
Expected: PASS

Run (lần lượt): `tests/integration/test_legal_staging.py`, `tests/integration/test_ingestion_retrieval.py`, `tests/integration/test_ingest_corpus.py`, `tests/integration/test_schema_integrity.py`, `tests/integration/test_review_fixes.py` (mỗi file một lệnh `.\.venv\Scripts\python.exe -m pytest <file> -q`)
Expected: PASS cả năm; CLI catalog (`mode="publish"`) giữ hành vi cũ, fingerprint của corpus không đổi nên lần chạy lại vẫn "unchanged".

- [ ] **Step 9: Checkpoint.** Không commit. Ghi `ports.py`, `pipeline.py`, `ingestion_uow.py`, `legal_repository.py`, `consumer.py` và 3 file test vào danh sách bàn giao.

---

### Task 6: Sự kiện `legal.corpus_changed` (Redis stream + callback)

**Files:**
- Create: `app/workers/corpus_events.py`
- Modify: `app/modules/ingestion/ports.py` (thêm `CorpusEventPublisher`)
- Create: `tests/unit/test_corpus_events.py`

**Interfaces:**
- Consumes: `build_event(event_type, payload, trace_id)`, `deliver_event(event)` (`app/workers/callbacks.py`).
- Produces:
  - `CorpusEventPublisher` (Protocol): `async def corpus_changed(self, payload: dict, trace_id: str | None = None) -> dict`
  - `CorpusChangedNotifier(redis, stream: str, deliver=deliver_event)` với `corpus_changed(...)` trả envelope `{"event_id", "event_type": "legal.corpus_changed", "payload", "trace_id", "occurred_at"}`
  - `EVENT_TYPE = "legal.corpus_changed"`, `pending_deliveries() -> list[asyncio.Task]`
  - Payload: `{"document_id", "version_id", "action", "related_document_ids", "tax_types"}` (spec tích hợp 6.2, không có `job_id`)

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_corpus_events.py`:

```python
"""legal.corpus_changed reaches the Redis event stream and the signed Spring Boot callback with one event_id."""

import asyncio
import json
import logging

from fakeredis import aioredis as fakeredis_aio

from app.workers.corpus_events import EVENT_TYPE, CorpusChangedNotifier, pending_deliveries

PAYLOAD = {"document_id": "d", "version_id": "v", "action": "publish", "related_document_ids": ["a"],
           "tax_types": ["VAT"]}


async def test_event_goes_to_the_stream_and_the_callback_with_one_event_id():
    redis = fakeredis_aio.FakeRedis(decode_responses=True)
    delivered = []

    async def deliver(event):
        delivered.append(event)
        return True

    event = await CorpusChangedNotifier(redis, "ai:events", deliver=deliver).corpus_changed(PAYLOAD, "trace-1")
    await asyncio.gather(*pending_deliveries())
    assert set(event) == {"event_id", "event_type", "payload", "trace_id", "occurred_at"}
    assert event["event_type"] == EVENT_TYPE == "legal.corpus_changed"
    assert event["payload"] == PAYLOAD and event["trace_id"] == "trace-1"
    [(_, fields)] = await redis.xrange("ai:events")
    assert fields["type"] == EVENT_TYPE and fields["event_id"] == event["event_id"]
    assert json.loads(fields["payload"]) == PAYLOAD
    assert delivered == [event]


async def test_stream_and_callback_failures_never_raise(caplog):
    class BrokenRedis:
        async def xadd(self, *args, **kwargs):
            raise ConnectionError("redis down")

    async def deliver(event):
        return False

    with caplog.at_level(logging.WARNING):
        event = await CorpusChangedNotifier(BrokenRedis(), "ai:events", deliver=deliver).corpus_changed(PAYLOAD)
        await asyncio.gather(*pending_deliveries())
    assert event["payload"] == PAYLOAD
    assert "not delivered" in caplog.text and "stream" in caplog.text
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_corpus_events.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'app.workers.corpus_events'`

- [ ] **Step 3: Cài đặt**

`app/modules/ingestion/ports.py`, thêm sau `EventPublisher`:

```python
class CorpusEventPublisher(Protocol):
    async def corpus_changed(self, payload: dict, trace_id: str | None = None) -> dict: ...
```

`app/workers/corpus_events.py`:

```python
"""legal.corpus_changed (legal admin spec 6.2 step 6): what chat can read changed.

Two best-effort channels, both after the database commit and without an outbox:
- the Redis stream `ai:events`, like legal_document.updated, for listeners inside the AI service (calculator);
- the signed callback to Spring Boot (integration spec 6.2), same envelope and retry schedule as job.finished.
"""

import asyncio
import json
import logging

from app.workers.callbacks import build_event, deliver_event

log = logging.getLogger(__name__)
EVENT_TYPE = "legal.corpus_changed"
_tasks: set[asyncio.Task] = set()


def pending_deliveries() -> list[asyncio.Task]:
    return list(_tasks)


class CorpusChangedNotifier:
    def __init__(self, redis, stream: str, deliver=deliver_event) -> None:
        self.redis = redis
        self.stream = stream
        self.deliver = deliver

    async def corpus_changed(self, payload: dict, trace_id: str | None = None) -> dict:
        event = build_event(EVENT_TYPE, {"payload": payload}, trace_id)
        try:
            await self.redis.xadd(
                self.stream,
                {"type": EVENT_TYPE, "event_id": event["event_id"],
                 "payload": json.dumps(payload, ensure_ascii=False)},
            )
        except Exception:
            log.warning("legal.corpus_changed %s could not be added to the event stream", event["event_id"],
                        exc_info=True)
        task = asyncio.create_task(self._deliver(event))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return event

    async def _deliver(self, event: dict) -> None:
        try:
            if not await self.deliver(event):
                log.warning("legal.corpus_changed %s was not delivered to Spring Boot; it must re-read /ai/documents",
                            event["event_id"])
        except Exception:
            log.exception("legal.corpus_changed %s delivery crashed", event["event_id"])
```

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_corpus_events.py tests/unit/test_callbacks.py -q`
Expected: PASS

- [ ] **Step 5: Checkpoint.** Không commit. Ghi `corpus_events.py`, `ports.py`, `tests/unit/test_corpus_events.py` vào danh sách bàn giao.

---

### Task 7: Bản nháp — upload, phiên bản mới, đăng ký file Java (`LegalAdminService` phần 1)

**Files:**
- Modify: `app/config.py:24` (thêm `legal_upload_max_bytes`), `.env.example` (thêm biến)
- Modify: `app/modules/ingestion/ports.py` (`Actor`, `DocumentState`, `VersionState`, `LegalAdminUnitOfWork`, `LegalAdminUnitOfWorkFactory`; `ObjectStorage.delete`)
- Modify: `app/infrastructure/storage/minio.py` (`MinioObjectStorage.delete`)
- Create: `app/modules/ingestion/admin_service.py`
- Create: `app/infrastructure/persistence/legal_admin_uow.py`
- Create: `app/infrastructure/persistence/legal_audit_repository.py`
- Modify: `tests/conftest.py` (thêm `FakeObjectStorage`, `RecordingCorpusEvents`)
- Create: `tests/integration/legal_admin_helpers.py`
- Create: `tests/integration/test_legal_admin_drafts.py`
- Create: `tests/unit/test_legal_admin_service.py`
- Modify: `tests/unit/test_architecture.py:59` (thêm `admin_service.py` vào tập file không được import I/O)

**Interfaces:**
- Consumes: `lifecycle` (Task 2), `relations` (Task 3), `ApplicationError.extra` (Task 3), `legal_repository.mark_version_failed`, `document_snapshot` (Task 5), `CorpusEventPublisher` (Task 6), `create_job(session, redis, job_type, scope, created_by=...)`.
- Produces:
  - `Settings.legal_upload_max_bytes: int` (mặc định 20 MiB, env `LEGAL_UPLOAD_MAX_BYTES`)
  - `Actor(user_id: int, roles: tuple[str, ...] = ())`
  - `DocumentState(id, status, active_version_id, document_number, effective_from, effective_to, tax_types, metadata)`; `VersionState(id, document_id, version_no, review_status, minio_key, metadata_snapshot, pending_relations, ingest_report, created_at)`
  - `ObjectStorage.delete(key: str) -> None`
  - `LegalAdminService(uow_factory, storage, events: CorpusEventPublisher | None, max_upload_bytes: int)`:
    - `check_upload(filename: str | None, content: bytes) -> str`
    - `upload(actor, filename, content, metadata: dict, relations: list[RelationRequest] = (), tax_types: list[str] | None = None) -> dict`
    - `upload_version(actor, document_id, filename, content, changes: dict, relations: list[RelationRequest] | None = None, tax_types: list[str] | None = None) -> dict`
    - `register_stored(actor, document_id: str | None, minio_key: str, metadata: dict, replaces: list[str]) -> dict`
    - Kết quả: `{"document_id", "version_id", "job_id", "status": "queued"}`
  - `check_tax_types(codes: list[str] | None) -> list[str] | None`, `OWN_OBJECT_KEY` (regex)
  - `SqlAlchemyLegalAdminUnitOfWork(session_factory, redis)` với các phương thức của `LegalAdminUnitOfWork` bên dưới; `document_state(document)`, `version_state(version)`, `ADMIN_LOCK_KEY`
  - `legal_audit_repository.add_audit(session, *, actor_id, actor_roles, action, document_id, version_id, before, after, reason) -> None`, `jsonable(value)`
  - Test helpers (`tests/integration/legal_admin_helpers.py`): `REVIEWER`, `OWNER`, `CLAUSE`, `CHANGED_CLAUSE`, ngày tương đối `TODAY`, `START`, `BEFORE_SWITCH`, `AMEND`, `SWITCH`, `REPEAL`, `metadata(number, effective_from=START, **extra)`, `docx_bytes(tmp_path, number, replacements=None)`, `make_service(session_factory, storage, events=None, redis=None, max_bytes=5_000_000)`, `make_pipeline(session_factory, storage, embedder=None)`, `stage(pipeline, created)`, `search(session_factory, on_date=None)`
  - `tests/conftest.py`: `FakeObjectStorage(fail_delete: bool = False)` (`.objects`, `.deleted`, `.downloader()`), `RecordingCorpusEvents` (`.payloads`)

- [ ] **Step 1: Viết test hỏng**

`tests/conftest.py`, thêm `from pathlib import PurePosixPath` vào nhóm import chuẩn và thêm ở cuối file:

```python
class FakeObjectStorage:
    """In-memory MinIO stand-in. `fail_delete` simulates an object store error on delete."""

    def __init__(self, fail_delete: bool = False) -> None:
        self.objects: dict[str, bytes] = {}
        self.deleted: list[str] = []
        self.fail_delete = fail_delete

    async def put(self, key: str, content: bytes) -> None:
        self.objects[key] = content

    async def delete(self, key: str) -> None:
        if self.fail_delete:
            raise OSError("object store unavailable")
        self.deleted.append(key)
        self.objects.pop(key, None)

    def downloader(self):
        async def download(key, dest):
            target = dest / PurePosixPath(key).name
            target.write_bytes(self.objects[key])
            return target

        return download


class RecordingCorpusEvents:
    def __init__(self) -> None:
        self.payloads: list[dict] = []

    async def corpus_changed(self, payload: dict, trace_id: str | None = None) -> dict:
        self.payloads.append(payload)
        return {"event_type": "legal.corpus_changed", "payload": payload}
```

`tests/integration/legal_admin_helpers.py`:

```python
"""Shared setup for legal corpus admin tests: documents from the fixture, the admin service, a stage pipeline."""

import re
from datetime import date, timedelta
from functools import partial
from pathlib import Path

from fakeredis import aioredis as fakeredis_aio

from app.config import Settings
from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork
from app.modules.ingestion.admin_service import LegalAdminService
from app.modules.ingestion.ports import Actor
from app.services.ingestion.pipeline import IngestionPipeline, TagResult
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService, FakeLLMGateway

FIXTURE = Path(__file__).parent.parent / "fixtures" / "sample_thong_tu.txt"
REVIEWER = Actor(7, ("TAX_REVIEWER",))
OWNER = Actor(8, ("OWNER",))
CLAUSE = "1. Thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu."
CHANGED_CLAUSE = "1. Thuế suất 0% áp dụng đối với hàng hóa xuất khẩu và dịch vụ xuất khẩu."
# Dates relative to the day the tests run: nothing depends on the wall clock being past a fixed date.
TODAY = date.today()
START = TODAY - timedelta(days=400)  # default effective_from of test documents
BEFORE_SWITCH = TODAY - timedelta(days=200)
AMEND = TODAY - timedelta(days=150)
SWITCH = TODAY - timedelta(days=100)  # a replacement takes effect
REPEAL = TODAY - timedelta(days=50)


def metadata(number: str, effective_from: date | None = START, **extra) -> dict:
    return {
        "document_number": number,
        "title": f"Thông tư {number} hướng dẫn thuế giá trị gia tăng",
        "document_type": "thong_tu",
        "effective_from": effective_from,
        **extra,
    }


def docx_bytes(tmp_path: Path, number: str, replacements: dict[str, str] | None = None) -> bytes:
    """The fixture as a DOCX; the document number line makes every document's file (and hash) distinct."""
    from docx import Document

    text = FIXTURE.read_text(encoding="utf-8").replace("Số: 99/2099/TT-TEST", f"Số: {number}")
    for old, new in (replacements or {}).items():
        assert old in text, old
        text = text.replace(old, new)
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    path = tmp_path / (re.sub(r"\W", "_", number) + ".docx")
    document.save(path)
    return path.read_bytes()


def make_service(session_factory, storage, events=None, redis=None, max_bytes: int = 5_000_000):
    redis = redis or fakeredis_aio.FakeRedis(decode_responses=True)
    return LegalAdminService(partial(SqlAlchemyLegalAdminUnitOfWork, session_factory, redis), storage, events,
                             max_bytes)


def make_pipeline(session_factory, storage, embedder=None) -> IngestionPipeline:
    return IngestionPipeline(
        session_factory,
        embedder or FakeEmbeddingService(),
        FakeLLMGateway({"tag_document": TagResult(tax_types=["VAT"])}),
        storage.downloader(),
        None,
        Settings(_env_file=None, chunk_min_tokens=500, chunk_max_tokens=1000),
    )


async def stage(pipeline: IngestionPipeline, created: dict) -> dict:
    return await pipeline.run(created["document_id"], mode="stage", version_id=created["version_id"])


async def search(session_factory, on_date: date | None = None):
    service = RetrievalService(session_factory, FakeEmbeddingService(), settings=Settings(_env_file=None))
    return await service.hybrid_search("thuế suất xuất khẩu", ["xuất khẩu"], on_date=on_date)
```

`tests/unit/test_legal_admin_service.py`:

```python
"""Upload checks that run before any storage or database work."""

from types import SimpleNamespace

import pytest

from app.modules.ingestion.admin_service import LegalAdminService, check_tax_types
from app.shared.errors import InvalidInput


def service(max_bytes: int = 10) -> LegalAdminService:
    return LegalAdminService(lambda: None, SimpleNamespace(), None, max_bytes)


def test_upload_checks_type_size_and_emptiness_before_any_io():
    assert service().check_upload("C/dir/law.docx", b"x") == "law.docx"
    cases = [("law.exe", b"x", "invalid_input"), ("law.docx", b"", "empty_file"),
             ("law.docx", b"x" * 11, "file_too_large")]
    for filename, content, code in cases:
        with pytest.raises(InvalidInput) as exc:
            service().check_upload(filename, content)
        assert exc.value.code == code


def test_tax_types_must_be_known_codes():
    assert check_tax_types(None) is None
    assert check_tax_types(["VAT", "VAT", "CIT"]) == ["VAT", "CIT"]
    with pytest.raises(InvalidInput):
        check_tax_types(["VAT", "NOPE"])
```

`tests/integration/test_legal_admin_drafts.py`:

```python
"""Drafts (spec 5.2, 6.1): upload, new version, POST /ai/documents registration, and their failure paths."""

import asyncio
from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.models.ai_tables import AIJob, LegalAdminAudit, LegalDocument, LegalDocumentVersion
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import Conflict, InvalidInput, NotFound, ServiceUnavailable
from tests.conftest import FakeObjectStorage
from tests.integration.legal_admin_helpers import REVIEWER, docx_bytes, make_pipeline, make_service, metadata, stage
from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration


async def test_upload_creates_a_pending_draft_with_audit_and_a_stage_job(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    created = await service.upload(REVIEWER, "nested/law.docx", docx_bytes(tmp_path, "1/2026/TT"),
                                   metadata("1/2026/TT"), tax_types=["VAT"])
    assert created["status"] == "queued"
    [key] = storage.objects
    assert key.startswith("legal/") and key.endswith("/law.docx")
    async with session_factory() as session:
        document = await session.get(LegalDocument, created["document_id"])
        version = await session.get(LegalDocumentVersion, created["version_id"])
        job = await session.get(AIJob, created["job_id"])
        audit = (await session.scalars(select(LegalAdminAudit))).one()
    assert document.status == "pending" and document.uploaded_by == 7 and document.minio_key == key
    assert version.review_status == "ingesting" and version.version_no == 1 and len(version.file_hash) == 64
    assert version.metadata_snapshot["tax_types"] == ["VAT"] and version.uploaded_by == 7
    assert job.scope == {"document_id": created["document_id"], "version_id": created["version_id"], "mode": "stage"}
    assert job.created_by == 7
    assert (audit.action, audit.actor_id, audit.actor_roles, audit.before) == ("upload", 7, ["TAX_REVIEWER"], None)
    assert audit.after["metadata"]["document_number"] == "1/2026/TT"
    await stage(make_pipeline(session_factory, storage), created)
    async with session_factory() as session:
        assert (await session.get(LegalDocument, created["document_id"])).status == "in_review"


async def test_the_same_file_twice_is_a_409_unless_the_first_failed_or_was_rejected(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    content = docx_bytes(tmp_path, "1/2026/TT")
    first = await service.upload(REVIEWER, "law.docx", content, metadata("1/2026/TT"))
    with pytest.raises(Conflict) as exc:
        await service.upload(REVIEWER, "law.docx", content, metadata("2/2026/TT"))
    assert exc.value.code == "duplicate_file" and exc.value.extra["document_id"] == first["document_id"]
    assert len(storage.objects) == 1  # refused before storing anything
    async with session_factory() as session:
        (await session.get(LegalDocumentVersion, first["version_id"])).review_status = "failed"
        await session.commit()
    again = await service.upload(REVIEWER, "law.docx", content, metadata("2/2026/TT"))
    assert again["document_id"] != first["document_id"]


async def test_a_second_draft_of_one_document_is_refused_even_concurrently(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    results = await asyncio.gather(
        service.upload_version(REVIEWER, document_id, "v2.docx", docx_bytes(tmp_path, "v2"), {}),
        service.upload_version(REVIEWER, document_id, "v3.docx", docx_bytes(tmp_path, "v3"), {}),
        return_exceptions=True,
    )
    conflicts = [r for r in results if isinstance(r, Conflict)]
    assert len(conflicts) == 1 and conflicts[0].code == "pending_version_exists", results
    assert len(storage.objects) == 1
    async with session_factory() as session:
        assert (await session.get(LegalDocument, document_id)).status == "active"


async def test_the_database_allows_one_pending_version_per_document(session_factory):
    document_id = await add_document(session_factory)
    async with session_factory() as session:
        session.add_all([
            LegalDocumentVersion(document_id=document_id, version_no=1, minio_key="a", review_status="in_review"),
            LegalDocumentVersion(document_id=document_id, version_no=2, minio_key="b", review_status="ingesting"),
        ])
        with pytest.raises(IntegrityError):
            await session.commit()


async def test_a_database_error_after_storing_deletes_the_object(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    with pytest.raises(DBAPIError):  # document_number longer than its column: the insert fails after the put
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("X" * 150))
    assert storage.objects == {} and len(storage.deleted) == 1
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(LegalDocument)) == 0


async def test_a_queue_failure_marks_the_draft_failed_instead_of_leaving_it_ingesting(session_factory, tmp_path):
    class BrokenRedis:
        async def xadd(self, *args, **kwargs):
            raise ConnectionError("redis down")

    storage = FakeObjectStorage()
    service = make_service(session_factory, storage, redis=BrokenRedis())
    with pytest.raises(ServiceUnavailable):
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    async with session_factory() as session:
        version = (await session.scalars(select(LegalDocumentVersion))).one()
        document = await session.get(LegalDocument, version.document_id)
    assert version.review_status == "failed" and version.ingest_report["error_code"] == "queue_unavailable"
    assert document.status == "failed" and len(storage.objects) == 1  # the committed draft keeps its file


async def test_upload_version_rules(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    with pytest.raises(NotFound):
        await service.upload_version(REVIEWER, "00000000-0000-0000-0000-000000000000", "v.docx",
                                     docx_bytes(tmp_path, "x"), {})
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(make_pipeline(session_factory, storage), created)
    with pytest.raises(Conflict) as pending:
        await service.upload_version(REVIEWER, created["document_id"], "v2.docx", docx_bytes(tmp_path, "v2"), {})
    assert pending.value.code == "pending_version_exists"
    async with session_factory() as session:  # as after a rejection (Task 9)
        (await session.get(LegalDocumentVersion, created["version_id"])).review_status = "rejected"
        (await session.get(LegalDocument, created["document_id"])).status = "rejected"
        await session.commit()
    again = await service.upload_version(REVIEWER, created["document_id"], "v2.docx", docx_bytes(tmp_path, "v2"),
                                         {"title": "Tiêu đề đã sửa"})
    async with session_factory() as session:
        document = await session.get(LegalDocument, created["document_id"])
        version = await session.get(LegalDocumentVersion, again["version_id"])
    assert document.status == "pending" and version.version_no == 2
    assert version.metadata_snapshot["title"] == "Tiêu đề đã sửa"
    assert version.metadata_snapshot["document_number"] == "1/2026/TT"


async def test_register_stored_turns_replaces_into_a_dated_relation(session_factory, tmp_path):
    old_id = await add_document(session_factory, document_number="OLD/2020", effective_from=date(2020, 1, 1))
    await pipeline(session_factory, tmp_path).run(old_id)
    service = make_service(session_factory, FakeObjectStorage())
    created = await service.register_stored(REVIEWER, None, "legal/java-owned/new.docx",
                                            metadata("NEW/2026", date(2026, 7, 1)), [old_id])
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, created["version_id"])
    assert version.pending_relations == [{"target_document_id": old_id, "relation_type": "replaces",
                                          "effective_from": "2026-07-01", "affected_paths": [], "note": None}]
    assert version.file_hash is None and version.minio_key == "legal/java-owned/new.docx"
    with pytest.raises(InvalidInput) as undated:
        await service.register_stored(REVIEWER, None, "legal/java-owned/other.docx", metadata("OTHER/2026", None),
                                      [old_id])
    assert undated.value.code == "invalid_relation"
    with pytest.raises(InvalidInput):
        await service.register_stored(REVIEWER, None, "legal/data.xlsx", metadata("X/2026"), [])


async def test_two_concurrent_uploads_of_one_file_store_it_once(session_factory, tmp_path):
    storage = FakeObjectStorage()
    service = make_service(session_factory, storage)
    content = docx_bytes(tmp_path, "1/2026/TT")
    results = await asyncio.gather(
        service.upload(REVIEWER, "law.docx", content, metadata("1/2026/TT")),
        service.upload(REVIEWER, "law.docx", content, metadata("1/2026/TT-bis")),
        return_exceptions=True,
    )
    conflicts = [r for r in results if isinstance(r, Conflict)]
    assert len(conflicts) == 1 and conflicts[0].code == "duplicate_file", results
    assert len(storage.objects) == 1  # the loser's object was removed again
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(LegalDocument)) == 1


async def test_registering_a_new_file_for_an_existing_document_keeps_metadata_java_left_empty(session_factory,
                                                                                              tmp_path):
    document_id = await add_document(session_factory, issuer="Bộ Tài chính")
    await pipeline(session_factory, tmp_path).run(document_id)
    service = make_service(session_factory, FakeObjectStorage())
    created = await service.register_stored(
        REVIEWER, document_id, "legal/java-owned/v2.docx",
        {"document_number": "99/2099/TT-TEST", "title": "v2", "issuer": None, "effective_from": None}, [],
    )
    async with session_factory() as session:
        snapshot = (await session.get(LegalDocumentVersion, created["version_id"])).metadata_snapshot
    assert snapshot["title"] == "v2" and snapshot["issuer"] == "Bộ Tài chính"
    assert snapshot["effective_from"] == "2026-01-01"


async def test_relation_targets_by_number_must_be_unambiguous(session_factory, tmp_path):
    runner = pipeline(session_factory, tmp_path)
    for _ in range(2):
        document_id = await add_document(session_factory, document_number="68/2026/NĐ-CP",
                                         effective_from=date(2020, 1, 1))
        await runner.run(document_id)
    service = make_service(session_factory, FakeObjectStorage())
    relation = RelationRequest("replaces", target_document_number="68/2026/NĐ-CP", effective_from=date(2026, 7, 1))
    with pytest.raises(InvalidInput) as exc:
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "9/2026/TT"),
                             metadata("9/2026/TT", date(2026, 7, 1)), [relation])
    assert exc.value.code == "ambiguous_relation_target" and len(exc.value.extra["candidates"]) == 2


async def test_amended_paths_must_exist_in_the_target(session_factory, tmp_path):
    target_id = await add_document(session_factory, document_number="BASE/2020", effective_from=date(2020, 1, 1))
    await pipeline(session_factory, tmp_path).run(target_id)
    service = make_service(session_factory, FakeObjectStorage())
    bad = RelationRequest("amends", target_document_id=target_id, affected_paths=("Điều 99",))
    with pytest.raises(InvalidInput, match="Điều 99") as exc:
        await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "AM/2026"),
                             metadata("AM/2026", date(2026, 5, 1)), [bad])
    assert exc.value.code == "invalid_relation"
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_admin_service.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'app.modules.ingestion.admin_service'`

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_drafts.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'app.infrastructure.persistence.legal_admin_uow'`

- [ ] **Step 3: Cấu hình, port, MinIO**

`app/config.py`, thêm sau dòng `chat_session_lock_margin_seconds`:

```python
    legal_upload_max_bytes: int = Field(default=20 * 1024 * 1024, gt=0)  # legal corpus uploads (spec 6.1)
```

`.env.example`, thêm sau dòng `MINIO_BUCKET=legal-docs`:

```
# Legal corpus admin: largest accepted upload, in bytes (default 20 MiB)
LEGAL_UPLOAD_MAX_BYTES=20971520
```

`app/modules/ingestion/ports.py`:
- Import đầu file đổi thành `from collections.abc import Callable`, `from dataclasses import dataclass`, `from datetime import date, datetime`, `from typing import Protocol, Self`, và thêm `from app.modules.ingestion.domain.relations import RelationTarget`.
- `ObjectStorage` thêm `async def delete(self, key: str) -> None: ...`.
- Thêm ở cuối file:

```python
@dataclass(frozen=True)
class Actor:
    """The reviewer behind a write: users.id from the JWT `sub` (legal_write is user-only) and its roles."""

    user_id: int
    roles: tuple[str, ...] = ()


@dataclass(frozen=True)
class DocumentState:
    id: str
    status: str
    active_version_id: str | None
    document_number: str
    effective_from: date | None
    effective_to: date | None
    tax_types: list[str]
    metadata: dict  # JSON-ready snapshot fields + tax_types of the live document


@dataclass(frozen=True)
class VersionState:
    id: str
    document_id: str
    version_no: int
    review_status: str
    minio_key: str
    metadata_snapshot: dict
    pending_relations: list[dict]
    ingest_report: dict
    created_at: datetime


class LegalAdminUnitOfWork(Protocol):
    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, exc_type, exc_value, traceback) -> None: ...
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...
    async def lock_document(self, document_id: str) -> DocumentState | None: ...
    async def pending_version(self, document_id: str) -> VersionState | None: ...
    async def find_file(self, file_hash: str) -> tuple[str, str] | None: ...
    async def relation_targets(self, ids: list[str]) -> dict[str, RelationTarget]: ...
    async def targets_by_number(self, number: str) -> list[RelationTarget]: ...
    async def unmatched_paths(self, document_id: str, paths: list[str]) -> list[str]: ...
    async def replaces_edges(self) -> set[tuple[str, str]]: ...
    async def create_document(self, document_id: str, snapshot: dict, minio_key: str, uploaded_by: int) -> None: ...
    async def set_document_status(self, document_id: str, status: str) -> None: ...
    async def create_version(
        self, document_id: str, minio_key: str, file_hash: str | None, snapshot: dict, relations: list[dict],
        uploaded_by: int,
    ) -> VersionState: ...
    async def add_audit(
        self, actor: Actor, action: str, document_id: str, version_id: str | None, before: dict | None,
        after: dict | None, reason: str | None,
    ) -> None: ...
    async def enqueue_ingestion(self, document_id: str, version_id: str, created_by: int) -> str: ...
    async def mark_version_failed(self, version_id: str, code: str) -> None: ...


LegalAdminUnitOfWorkFactory = Callable[[], LegalAdminUnitOfWork]
```

`app/infrastructure/storage/minio.py`, thêm vào `MinioObjectStorage` sau `put`:

```python
    async def delete(self, key: str) -> None:
        # S3 semantics: deleting a key that is already gone succeeds.
        await asyncio.to_thread(get_minio().remove_object, get_settings().minio_bucket, key)
```

- [ ] **Step 4: Repository audit và unit of work**

`app/infrastructure/persistence/legal_audit_repository.py`:

```python
"""legal_admin_audit: append and read only (spec 4.3)."""

from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.models import LegalAdminAudit
from app.modules.ingestion.domain.lifecycle import AUDIT_ACTIONS


def jsonable(value):
    if isinstance(value, date | datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [jsonable(item) for item in value]
    return value


async def add_audit(
    session: AsyncSession,
    *,
    actor_id: int,
    actor_roles: tuple[str, ...] | list[str],
    action: str,
    document_id: str,
    version_id: str | None,
    before: dict | None,
    after: dict | None,
    reason: str | None,
) -> None:
    if action not in AUDIT_ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    session.add(
        LegalAdminAudit(
            actor_id=actor_id,
            actor_roles=list(actor_roles),
            action=action,
            document_id=document_id,
            version_id=version_id,
            before=None if before is None else jsonable(before),
            after=None if after is None else jsonable(after),
            reason=reason,
        )
    )
```

`app/infrastructure/persistence/legal_admin_uow.py`:

```python
"""SQLAlchemy unit of work for the legal corpus admin use cases (spec 5.2, 6)."""

from sqlalchemy import exists, func, or_, select
from sqlalchemy.exc import IntegrityError

from app.infrastructure.messaging.jobs import create_job
from app.infrastructure.persistence import legal_audit_repository as audit_repo
from app.infrastructure.persistence import legal_repository as legal_repo
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation, LegalDocumentVersion
from app.modules.ingestion.domain.lifecycle import DATE_FIELDS, PENDING_VERSION_STATUSES, SNAPSHOT_FIELDS, as_date
from app.modules.ingestion.domain.relations import RelationTarget
from app.modules.ingestion.ports import Actor, DocumentState, VersionState
from app.shared.errors import Conflict

# Every reviewer write takes this transaction lock before the document lock: relation checks read other documents
# (cycles, targets) and one fixed lock order cannot deadlock. Reviewer actions are rare; serialising them is cheap.
ADMIN_LOCK_KEY = 2026102901
PENDING_CONSTRAINTS = ("uq_legal_versions_one_pending", "uq_legal_versions_number")
FILE_CONSTRAINT = "uq_legal_versions_file_hash"


def document_state(document: LegalDocument) -> DocumentState:
    return DocumentState(
        id=document.id,
        status=document.status,
        active_version_id=document.active_version_id,
        document_number=document.document_number,
        effective_from=document.effective_from,
        effective_to=document.effective_to,
        tax_types=list(document.tax_types or []),
        metadata={**legal_repo.document_snapshot(document), "tax_types": list(document.tax_types or [])},
    )


def version_state(version: LegalDocumentVersion) -> VersionState:
    return VersionState(
        id=version.id,
        document_id=version.document_id,
        version_no=version.version_no,
        review_status=version.review_status,
        minio_key=version.minio_key,
        metadata_snapshot=dict(version.metadata_snapshot or {}),
        pending_relations=list(version.pending_relations or []),
        ingest_report=dict(version.ingest_report or {}),
        created_at=version.created_at,
    )


def relation_target(document: LegalDocument) -> RelationTarget:
    return RelationTarget(document.id, document.document_number, document.title, document.status,
                          document.effective_from)


def path_condition(path: str):
    return or_(
        LegalChunk.structure_path == path,
        LegalChunk.structure_path.startswith(path + " >", autoescape=True),
        LegalChunk.structure_path.startswith(path + " (phần ", autoescape=True),
    )


class SqlAlchemyLegalAdminUnitOfWork:
    def __init__(self, session_factory, redis) -> None:
        self.session_factory = session_factory
        self.redis = redis

    async def __aenter__(self):
        self.session = self.session_factory()
        await self.session.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        await self.session.__aexit__(exc_type, exc_value, traceback)

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()

    async def lock_document(self, document_id: str) -> DocumentState | None:
        await self.session.execute(select(func.pg_advisory_xact_lock(ADMIN_LOCK_KEY)))
        # Same key as legal_repository.replace_chunks: a CLI re-ingest of this document waits as well.
        await self.session.execute(select(func.pg_advisory_xact_lock(func.hashtext(document_id))))
        document = await self.session.scalar(
            select(LegalDocument)
            .where(LegalDocument.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return document_state(document) if document is not None else None

    async def pending_version(self, document_id: str) -> VersionState | None:
        version = await self.session.scalar(
            select(LegalDocumentVersion)
            .where(LegalDocumentVersion.document_id == document_id,
                   LegalDocumentVersion.review_status.in_(PENDING_VERSION_STATUSES))
            .execution_options(populate_existing=True)
        )
        return version_state(version) if version is not None else None

    async def find_file(self, file_hash: str) -> tuple[str, str] | None:
        row = (
            await self.session.execute(
                select(LegalDocumentVersion.document_id, LegalDocumentVersion.id)
                .where(LegalDocumentVersion.file_hash == file_hash,
                       LegalDocumentVersion.review_status.not_in(("rejected", "failed")))
                .limit(1)
            )
        ).first()
        return (row[0], row[1]) if row is not None else None

    async def relation_targets(self, ids: list[str]) -> dict[str, RelationTarget]:
        if not ids:
            return {}
        documents = await self.session.scalars(select(LegalDocument).where(LegalDocument.id.in_(ids)))
        return {document.id: relation_target(document) for document in documents}

    async def targets_by_number(self, number: str) -> list[RelationTarget]:
        documents = await self.session.scalars(
            select(LegalDocument).where(LegalDocument.document_number == number.strip()).order_by(LegalDocument.id)
        )
        return [relation_target(document) for document in documents]

    async def unmatched_paths(self, document_id: str, paths: list[str]) -> list[str]:
        missing = []
        for path in paths:
            found = await self.session.scalar(
                select(exists().where(LegalChunk.document_id == document_id, LegalChunk.status == "active",
                                      path_condition(path)))
            )
            if not found:
                missing.append(path)
        return missing

    async def replaces_edges(self) -> set[tuple[str, str]]:
        rows = await self.session.execute(
            select(LegalDocumentRelation.document_id, LegalDocumentRelation.related_document_id).where(
                LegalDocumentRelation.relation_type == "replaces"
            )
        )
        return {(source, target) for source, target in rows}

    async def create_document(self, document_id: str, snapshot: dict, minio_key: str, uploaded_by: int) -> None:
        fields = {
            name: as_date(snapshot[name]) if name in DATE_FIELDS else snapshot[name]
            for name in SNAPSHOT_FIELDS
            if name in snapshot
        }
        fields.setdefault("source_type", "legal")
        self.session.add(
            LegalDocument(id=document_id, status="pending", minio_key=minio_key, uploaded_by=uploaded_by,
                          tax_types=list(snapshot.get("tax_types") or []), **fields)
        )
        await self.session.flush()  # before the version row that references it

    async def set_document_status(self, document_id: str, status: str) -> None:
        document = await self.session.get(LegalDocument, document_id)
        document.status = status

    async def create_version(self, document_id, minio_key, file_hash, snapshot, relations, uploaded_by) -> VersionState:
        last = await self.session.scalar(
            select(func.max(LegalDocumentVersion.version_no)).where(LegalDocumentVersion.document_id == document_id)
        )
        version = LegalDocumentVersion(
            document_id=document_id,
            version_no=(last or 0) + 1,
            review_status="ingesting",
            minio_key=minio_key,
            file_hash=file_hash,
            metadata_snapshot=snapshot,
            pending_relations=relations,
            ingest_report={},
            uploaded_by=uploaded_by,
        )
        self.session.add(version)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            if FILE_CONSTRAINT in str(exc.orig):  # a concurrent upload of the same file won the race
                raise Conflict("This file is already stored", code="duplicate_file") from exc
            if any(name in str(exc.orig) for name in PENDING_CONSTRAINTS):
                raise Conflict("The document already has a version waiting for review",
                               code="pending_version_exists") from exc
            raise
        return version_state(version)

    async def add_audit(self, actor: Actor, action, document_id, version_id, before, after, reason) -> None:
        await audit_repo.add_audit(
            self.session, actor_id=actor.user_id, actor_roles=actor.roles, action=action, document_id=document_id,
            version_id=version_id, before=before, after=after, reason=reason,
        )

    async def enqueue_ingestion(self, document_id: str, version_id: str, created_by: int) -> str:
        job = await create_job(
            self.session, self.redis, "document_ingestion",
            {"document_id": document_id, "version_id": version_id, "mode": "stage"}, created_by=created_by,
        )
        return job.id

    async def mark_version_failed(self, version_id: str, code: str) -> None:
        await legal_repo.mark_version_failed(self.session, version_id, code)
```

- [ ] **Step 5: Use case**

`app/modules/ingestion/admin_service.py`:

```python
"""Legal corpus admin use cases (spec 5.2, 6): drafts, publish, reject, rollback, withdraw, relations, reads.

No SQL and no transport here: lifecycle rules come from domain/, persistence from the LegalAdminUnitOfWork port.
"""

import hashlib
import logging
import re
from pathlib import PurePosixPath
from uuid import uuid4

from app import tax_codes
from app.modules.ingestion.domain.lifecycle import as_date, check_dates, next_document_status, version_snapshot
from app.modules.ingestion.domain.relations import RelationRequest, RelationSpec, pick_target, validate_relations
from app.modules.ingestion.ports import Actor, CorpusEventPublisher, LegalAdminUnitOfWorkFactory, ObjectStorage
from app.modules.ingestion.service import check_file_type
from app.shared.errors import Conflict, InvalidInput, NotFound

log = logging.getLogger(__name__)
# Objects this service stored itself (upload, new version). Keys registered by Java belong to Java.
OWN_OBJECT_KEY = re.compile(r"^legal/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/[^/]+$")


def check_tax_types(codes: list[str] | None) -> list[str] | None:
    if codes is None:
        return None
    unknown = sorted(set(codes) - set(tax_codes.ALL_CODES))
    if unknown:
        raise InvalidInput(f"Unknown tax types: {', '.join(unknown)}", code="invalid_input")
    return list(dict.fromkeys(codes))


class LegalAdminService:
    def __init__(
        self,
        uow_factory: LegalAdminUnitOfWorkFactory,
        storage: ObjectStorage,
        events: CorpusEventPublisher | None,
        max_upload_bytes: int,
    ) -> None:
        self.uow_factory = uow_factory
        self.storage = storage
        self.events = events
        self.max_upload_bytes = max_upload_bytes

    def check_upload(self, filename: str | None, content: bytes) -> str:
        name = PurePosixPath(filename or "document").name
        check_file_type(name)
        if not content:
            raise InvalidInput("The file is empty", code="empty_file")
        if len(content) > self.max_upload_bytes:
            raise InvalidInput(f"The file is larger than {self.max_upload_bytes} bytes", code="file_too_large")
        return name

    # ------------------------------------------------------------------ drafts (spec 6.1)

    async def upload(self, actor: Actor, filename, content: bytes, metadata: dict,
                     relations: list[RelationRequest] = (), tax_types: list[str] | None = None) -> dict:
        name = self.check_upload(filename, content)
        return await self._draft(actor, None, f"legal/{uuid4()}/{name}", hashlib.sha256(content).hexdigest(),
                                 metadata, list(relations), tax_types, content=content, must_exist=False)

    async def upload_version(self, actor: Actor, document_id: str, filename, content: bytes, changes: dict,
                             relations: list[RelationRequest] | None = None,
                             tax_types: list[str] | None = None) -> dict:
        name = self.check_upload(filename, content)
        return await self._draft(actor, document_id, f"legal/{uuid4()}/{name}", hashlib.sha256(content).hexdigest(),
                                 changes, relations or [], tax_types, content=content, must_exist=True)

    async def register_stored(self, actor: Actor, document_id: str | None, minio_key: str, metadata: dict,
                              replaces: list[str]) -> dict:
        """POST /ai/documents: Java already stored the file; it goes through the same draft flow."""
        check_file_type(minio_key)
        # Fields Java left empty must not erase what is stored for an existing document.
        metadata = {name: value for name, value in metadata.items() if value is not None}
        starts = as_date(metadata.get("effective_from"))
        relations = [RelationRequest("replaces", target_document_id=target, effective_from=starts)
                     for target in dict.fromkeys(replaces)]
        return await self._draft(actor, document_id, minio_key, None, metadata, relations, None,
                                 content=None, must_exist=False)

    async def _draft(self, actor: Actor, document_id: str | None, key: str, file_hash: str | None, metadata: dict,
                     relations: list[RelationRequest], tax_types: list[str] | None, *, content: bytes | None,
                     must_exist: bool) -> dict:
        tax_types = check_tax_types(tax_types)
        async with self.uow_factory() as uow:
            document = await uow.lock_document(document_id) if document_id else None
            if document is None and must_exist:
                raise NotFound("Document not found")
            if document is not None:
                if await uow.pending_version(document.id) is not None:
                    raise Conflict("The document already has a version waiting for review",
                                   code="pending_version_exists")
                status = next_document_status(document.status, "upload_version")
                target_id = document.id
                snapshot = {**document.metadata, **version_snapshot(metadata, tax_types)}
            else:
                status = "pending"
                target_id = document_id or str(uuid4())
                snapshot = version_snapshot(metadata, tax_types)
            starts = as_date(snapshot.get("effective_from"))
            check_dates(starts, as_date(snapshot.get("effective_to")))
            if file_hash:
                await self._refuse_duplicate(uow, file_hash)
            specs = await self._resolve(uow, target_id, starts, relations)
            relations_json = [spec.to_json() for spec in specs]
            if content is not None:
                await self.storage.put(key, content)
            try:
                if document is None:
                    await uow.create_document(target_id, snapshot, key, actor.user_id)
                elif status != document.status:
                    await uow.set_document_status(target_id, status)
                version = await uow.create_version(target_id, key, file_hash, snapshot, relations_json,
                                                   actor.user_id)
                before = None if document is None else {"status": document.status,
                                                        "active_version_id": document.active_version_id}
                after = {"status": status, "version_no": version.version_no, "minio_key": key, "file_hash": file_hash,
                         "metadata": snapshot, "relations": relations_json}
                action = "upload" if document is None else "upload_version"
                await uow.add_audit(actor, action, target_id, version.id, before, after, None)
                await uow.commit()
            except Exception:
                await uow.rollback()
                if content is not None:
                    await self._delete_object(key)
                raise
            job_id = await self._enqueue(uow, target_id, version.id, actor.user_id)
        return {"document_id": target_id, "version_id": version.id, "job_id": job_id, "status": "queued"}

    async def _resolve(self, uow, source_id: str, source_effective_from, requests: list[RelationRequest],
                       existing_targets: set[str] | frozenset[str] = frozenset()):
        specs: list[RelationSpec] = []
        for request in requests:
            if request.target_document_id:
                target_id = request.target_document_id
            elif request.target_document_number:
                candidates = await uow.targets_by_number(request.target_document_number)
                target_id = pick_target(request.target_document_number, candidates, source_id)
            else:
                raise InvalidInput("A relation needs target_document_id or target_document_number",
                                   code="invalid_relation")
            paths = tuple(path.strip() for path in request.affected_paths)
            specs.append(RelationSpec(target_id, request.relation_type, request.effective_from, paths, request.note))
        if specs:
            targets = await uow.relation_targets([spec.target_document_id for spec in specs])
            validate_relations(source_id, source_effective_from, specs, targets, await uow.replaces_edges(),
                               existing_targets)
            for spec in specs:
                if spec.relation_type == "amends":
                    missing = await uow.unmatched_paths(spec.target_document_id, list(spec.affected_paths))
                    if missing:
                        raise InvalidInput(f"Not found in the target document: {', '.join(missing)}",
                                           code="invalid_relation")
        return specs

    @staticmethod
    async def _refuse_duplicate(uow, file_hash: str) -> None:
        found = await uow.find_file(file_hash)
        if found is not None:
            raise Conflict("This file is already stored", code="duplicate_file",
                           extra={"document_id": found[0], "version_id": found[1]})

    @staticmethod
    async def _enqueue(uow, document_id: str, version_id: str, created_by: int) -> str:
        try:
            return await uow.enqueue_ingestion(document_id, version_id, created_by)
        except Exception:
            # The draft is committed; without a job it would stay `ingesting` and block every new version.
            await uow.rollback()
            await uow.mark_version_failed(version_id, "queue_unavailable")
            await uow.commit()
            raise

    async def _delete_object(self, key: str) -> None:
        if not OWN_OBJECT_KEY.match(key):
            return
        try:
            await self.storage.delete(key)
        except Exception:
            log.warning("could not delete stored object %s", key, exc_info=True)
```

`tests/unit/test_architecture.py`, trong `test_domain_application_and_workflows_do_not_import_io_adapters` đổi tập tên file thành `{"pipeline.py", "service.py", "retrieval.py", "ports.py", "admin_service.py"}`.

- [ ] **Step 6: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_admin_service.py tests/unit/test_architecture.py tests/unit/test_document_application.py -q`
Expected: PASS

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_drafts.py -q`
Expected: PASS

- [ ] **Step 7: Checkpoint.** Không commit. Ghi `config.py`, `.env.example`, `ports.py`, `minio.py`, `admin_service.py`, `legal_admin_uow.py`, `legal_audit_repository.py`, `tests/conftest.py`, `legal_admin_helpers.py`, `test_legal_admin_drafts.py`, `test_legal_admin_service.py`, `test_architecture.py` vào danh sách bàn giao.

---

### Task 8: Công bố và rollback trong một transaction (`LegalAdminService` phần 2)

**Files:**
- Modify: `app/infrastructure/persistence/legal_repository.py` (import; thêm `activate_version`, `reapply_incoming_relations`, `apply_relations`, `_end_chunks`, `_upsert_relation`)
- Modify: `app/infrastructure/persistence/legal_admin_uow.py` (thêm `get_version`, `activate_version`, `apply_relations`)
- Modify: `app/modules/ingestion/ports.py` (3 phương thức vào `LegalAdminUnitOfWork`)
- Modify: `app/modules/ingestion/admin_service.py` (import; thêm `publish`, `restore`, `_locked_document`, `_locked`, `_expect`, `_tax_types`, `_notify`)
- Modify: `tests/integration/legal_admin_helpers.py` (thêm `publish_new`, `new_version`)
- Create: `tests/integration/test_legal_admin_publish.py`

**Interfaces:**
- Consumes: `next_version_status`, `next_document_status`, `require_reason`, `DATE_FIELDS`, `SNAPSHOT_FIELDS` (Task 2); `RelationSpec`, `validate_relations` (Task 3); `CorpusEventPublisher.corpus_changed` (Task 6); `LegalAdminService`, `SqlAlchemyLegalAdminUnitOfWork` (Task 7).
- Produces:
  - `legal_repository.activate_version(session, document_id, version_id, actor_id: int | None, from_statuses: tuple[str, ...]) -> None`
  - `legal_repository.apply_relations(session, document: LegalDocument, relations: list[dict]) -> list[str]` (id các văn bản đích; đích giữ `status`, chỉ nhận `effective_to`)
  - `legal_repository.reapply_incoming_relations(session, document) -> None` (gọi cuối `activate_version`)
  - `LegalAdminUnitOfWork.get_version(document_id, version_id) -> VersionState | None`, `.activate_version(document_id, version_id, actor_id, from_statuses) -> None`, `.apply_relations(document_id, relations: list[dict]) -> list[str]`
  - `LegalAdminService.publish(actor, document_id, version_id, expected_active_version_id: str | None) -> dict`
  - `LegalAdminService.restore(actor, document_id, version_id, expected_active_version_id: str | None, reason: str | None) -> dict`
  - Kết quả hai hàm: `{"document_id", "version_id", "status", "active_version_id", "related_document_ids"}`
  - Helpers: `publish_new(service, pipeline, content, meta, relations=(), actor=REVIEWER) -> dict`, `new_version(service, pipeline, document_id, content, changes=None, relations=None, actor=REVIEWER) -> dict`

- [ ] **Step 1: Viết test hỏng**

`tests/integration/legal_admin_helpers.py`, thêm ở cuối file:

```python
async def publish_new(service, pipeline, content: bytes, meta: dict, relations=(), actor=REVIEWER) -> dict:
    created = await service.upload(actor, "law.docx", content, meta, list(relations))
    await stage(pipeline, created)
    await service.publish(actor, created["document_id"], created["version_id"], None)
    return created


async def new_version(service, pipeline, document_id: str, content: bytes, changes: dict | None = None,
                      relations=None, actor=REVIEWER) -> dict:
    created = await service.upload_version(actor, document_id, "law-v.docx", content, changes or {}, relations)
    await stage(pipeline, created)
    return created
```

`tests/integration/test_legal_admin_publish.py`:

```python
"""Publish and rollback (spec 6.2, 6.3): atomic swap, expected active version, relations, events, audit."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.ai_tables import (
    LegalAdminAudit,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
    LegalDocumentVersion,
)
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import Conflict, InvalidInput, NotFound
from tests.conftest import FakeEmbeddingService, FakeObjectStorage, RecordingCorpusEvents
from tests.integration.legal_admin_helpers import (
    AMEND,
    BEFORE_SWITCH,
    CHANGED_CLAUSE,
    CLAUSE,
    REPEAL,
    REVIEWER,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    new_version,
    publish_new,
    search,
    stage,
)

pytestmark = pytest.mark.integration


def setup(session_factory, embedder=None):
    storage, events = FakeObjectStorage(), RecordingCorpusEvents()
    return make_service(session_factory, storage, events), make_pipeline(session_factory, storage, embedder), events


async def version_statuses(session_factory, version_id: str) -> set[str]:
    async with session_factory() as session:
        return set(await session.scalars(
            select(LegalChunk.status).where(LegalChunk.document_version_id == version_id)
        ))


async def active_windows(session_factory, document_id: str) -> list[tuple[str, object]]:
    async with session_factory() as session:
        return (await session.execute(select(LegalChunk.structure_path, LegalChunk.effective_to).where(
            LegalChunk.document_id == document_id, LegalChunk.status == "active"))).all()


async def test_a_new_document_is_invisible_until_published(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    assert await search(session_factory) == []
    result = await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    assert result["status"] == "active" and result["active_version_id"] == created["version_id"]
    found = await search(session_factory)
    assert found and {c.document_id for c in found} == {created["document_id"]}
    async with session_factory() as session:
        document = await session.get(LegalDocument, created["document_id"])
        version = await session.get(LegalDocumentVersion, created["version_id"])
        audit = await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "publish"))
    assert document.status == "active" and document.chunk_count > 0 and document.tax_types == ["VAT"]
    assert version.review_status == "published" and version.published_by == 7 and version.published_at
    assert audit.before["status"] == "in_review" and audit.after["status"] == "active"
    assert events.payloads == [{"document_id": created["document_id"], "version_id": created["version_id"],
                                "action": "publish", "related_document_ids": [], "tax_types": ["VAT"]}]


async def test_a_new_version_reaches_chat_only_when_published(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    old = {c.chunk_id for c in await search(session_factory)}
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    assert {c.chunk_id for c in await search(session_factory)} <= old  # spec criterion 2
    with pytest.raises(Conflict) as stale:
        await service.publish(REVIEWER, v1["document_id"], v2["version_id"], None)
    assert stale.value.code == "stale_active_version"
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    assert await version_statuses(session_factory, v1["version_id"]) == {"superseded"}
    assert await version_statuses(session_factory, v2["version_id"]) == {"active"}
    now = {c.chunk_id for c in await search(session_factory)}
    assert now and not now & old


async def test_publishing_a_version_that_is_still_ingesting_is_refused(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    with pytest.raises(Conflict) as exc:
        await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    assert exc.value.code == "version_not_ready"
    async with session_factory() as session:
        assert (await session.get(LegalDocument, created["document_id"])).status == "pending"
        assert (await session.get(LegalDocumentVersion, created["version_id"])).review_status == "ingesting"
    with pytest.raises(NotFound):
        await service.publish(REVIEWER, created["document_id"], str(uuid4()), None)
    await stage(pipeline, created)  # the worker still finishes normally afterwards
    await service.publish(REVIEWER, created["document_id"], created["version_id"], None)


async def test_two_concurrent_publishes_let_exactly_one_through(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    results = await asyncio.gather(
        *(service.publish(REVIEWER, created["document_id"], created["version_id"], None) for _ in range(2)),
        return_exceptions=True,
    )
    assert sum(isinstance(r, dict) for r in results) == 1, results
    assert sum(isinstance(r, Conflict) for r in results) == 1, results
    assert len(events.payloads) == 1


async def test_b_replacing_a_ends_a_and_keeps_answering_the_past(session_factory, tmp_path):
    service, pipeline, events = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    async with session_factory() as session:
        old = await session.get(LegalDocument, a["document_id"])
        relation = await session.scalar(select(LegalDocumentRelation))
    # Plan deviation 4: the target keeps status active and its active chunks, with an exclusive end date.
    assert old.status == "active" and old.effective_to == SWITCH
    assert {ends for _, ends in await active_windows(session_factory, a["document_id"])} == {SWITCH}
    assert (relation.document_id, relation.related_document_id, relation.relation_type, relation.effective_from) == (
        b["document_id"], a["document_id"], "replaces", SWITCH)
    past = await search(session_factory, BEFORE_SWITCH)
    assert past and {c.document_id for c in past} == {a["document_id"]}  # spec criterion 3
    now = await search(session_factory)
    assert now and {c.document_id for c in now} == {b["document_id"]}
    assert events.payloads[-1]["related_document_ids"] == [a["document_id"]]


async def test_amends_ends_only_the_affected_chunks_and_repeals_ends_the_target(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    base = await publish_new(service, pipeline, docx_bytes(tmp_path, "BASE/2026"), metadata("BASE/2026"))
    amends = RelationRequest("amends", target_document_id=base["document_id"], affected_paths=("Điều 3",))
    await publish_new(service, pipeline, docx_bytes(tmp_path, "AM/2026"), metadata("AM/2026", AMEND), [amends])
    rows = await active_windows(session_factory, base["document_id"])
    ended = {path for path, ends in rows if ends == AMEND}
    assert ended and all(path.startswith("Điều 3") for path in ended)
    assert all(ends is None for path, ends in rows if not path.startswith("Điều 3"))
    repeals = RelationRequest("repeals", target_document_id=base["document_id"], effective_from=REPEAL)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "REP/2026"), metadata("REP/2026", REPEAL), [repeals])
    async with session_factory() as session:
        repealed = await session.get(LegalDocument, base["document_id"])
    assert repealed.status == "active" and repealed.effective_to == REPEAL  # shown as expired (Task 11)


async def test_a_new_version_keeps_the_ends_other_documents_declared(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    base = await publish_new(service, pipeline, docx_bytes(tmp_path, "BASE/2026"), metadata("BASE/2026"))
    amends = RelationRequest("amends", target_document_id=base["document_id"], affected_paths=("Điều 3",))
    await publish_new(service, pipeline, docx_bytes(tmp_path, "AM/2026"), metadata("AM/2026", AMEND), [amends])
    replaces = RelationRequest("replaces", target_document_id=base["document_id"], effective_from=SWITCH)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "NEW/2026"), metadata("NEW/2026", SWITCH), [replaces])
    v2 = await new_version(service, pipeline, base["document_id"], docx_bytes(tmp_path, "BASE/2026", {CLAUSE: CHANGED_CLAUSE}),
                           {"effective_to": None})
    await service.publish(REVIEWER, base["document_id"], v2["version_id"], base["version_id"])
    rows = await active_windows(session_factory, base["document_id"])
    assert rows and all(ends == (AMEND if path.startswith("Điều 3") else SWITCH) for path, ends in rows), rows
    async with session_factory() as session:
        assert (await session.get(LegalDocument, base["document_id"])).effective_to == SWITCH


async def test_restore_reactivates_the_old_chunks_without_embedding(session_factory, tmp_path):
    embedder = FakeEmbeddingService()
    service, pipeline, events = setup(session_factory, embedder)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    calls = len(embedder.calls)
    with pytest.raises(InvalidInput):
        await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"], " ")
    result = await service.restore(REVIEWER, v1["document_id"], v1["version_id"], v2["version_id"],
                                   "Bản mới sai số liệu")
    assert result["active_version_id"] == v1["version_id"] and len(embedder.calls) == calls  # spec 6.3
    assert await version_statuses(session_factory, v1["version_id"]) == {"active"}
    assert await version_statuses(session_factory, v2["version_id"]) == {"superseded"}
    async with session_factory() as session:
        document = await session.get(LegalDocument, v1["document_id"])
        first = await session.get(LegalDocumentVersion, v1["version_id"])
        audit = await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "restore_version"))
    assert document.minio_key == first.minio_key and audit.reason == "Bản mới sai số liệu"
    assert events.payloads[-1]["action"] == "restore_version"


async def test_rollback_after_a_replaces_relation_keeps_the_target_ended(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    b2 = await new_version(service, pipeline, b1["document_id"],
                           docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, b1["document_id"], b2["version_id"], b1["version_id"])
    with pytest.raises(Conflict) as same:
        await service.restore(REVIEWER, b1["document_id"], b2["version_id"], b2["version_id"], "thử")
    assert same.value.code == "invalid_state"
    result = await service.restore(REVIEWER, b1["document_id"], b1["version_id"], b2["version_id"], "Bản 2 sai")
    assert result["related_document_ids"] == []
    async with session_factory() as session:
        old = await session.get(LegalDocument, a["document_id"])
        relations = list(await session.scalars(select(LegalDocumentRelation)))
    assert old.status == "active" and old.effective_to == SWITCH
    assert [(r.document_id, r.related_document_id) for r in relations] == [(b1["document_id"], a["document_id"])]


async def test_publish_rechecks_relations_whose_target_changed(session_factory, tmp_path):
    service, pipeline, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH),
                             [replaces])
    await stage(pipeline, b)
    async with session_factory() as session:
        (await session.get(LegalDocument, a["document_id"])).status = "withdrawn"
        await session.commit()
    with pytest.raises(InvalidInput) as exc:
        await service.publish(REVIEWER, b["document_id"], b["version_id"], None)
    assert exc.value.code == "invalid_relation"
    async with session_factory() as session:
        assert (await session.get(LegalDocument, b["document_id"])).status == "in_review"
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_publish.py -q`
Expected: FAIL, `AttributeError: 'LegalAdminService' object has no attribute 'publish'`

- [ ] **Step 3: Cài đặt repository**

`app/infrastructure/persistence/legal_repository.py`:
- Dòng import sqlalchemy đổi thành `from sqlalchemy import delete, func, or_, select, update`.
- Import lifecycle đổi thành `from app.modules.ingestion.domain.lifecycle import DATE_FIELDS, HIDDEN_DOCUMENT_STATUSES, SNAPSHOT_FIELDS, as_date, document_status_after_ingestion`.
- Thêm sau `mark_version_failed`:

```python
async def activate_version(
    session: AsyncSession, document_id: str, version_id: str, actor_id: int | None, from_statuses: tuple[str, ...]
) -> None:
    """Spec 6.2 steps 2-3 (publish: `staged` chunks) and 6.3 rollback (`superseded`/`archived` chunks).

    Stored chunks and vectors are reused: nothing is embedded again.
    """
    document = await session.get(LegalDocument, document_id)
    version = await session.get(LegalDocumentVersion, version_id)
    old_ids = list(
        await session.scalars(
            select(LegalChunk.id).where(LegalChunk.document_id == document_id, LegalChunk.status == "active")
        )
    )
    await invalidate_citations(session, old_ids)
    if old_ids:
        await session.execute(update(LegalChunk).where(LegalChunk.id.in_(old_ids)).values(status="superseded"))
    if document.active_version_id:
        await session.execute(
            update(TaxRule).where(TaxRule.legal_version_id == document.active_version_id).values(is_active=False)
        )
    await session.execute(
        update(LegalChunk)
        .where(LegalChunk.document_version_id == version_id, LegalChunk.status.in_(from_statuses))
        .values(status="active")
    )
    snapshot = version.metadata_snapshot or {}
    for name in SNAPSHOT_FIELDS:
        if name in snapshot:
            setattr(document, name, as_date(snapshot[name]) if name in DATE_FIELDS else snapshot[name])
    tax_types = snapshot.get("tax_types") or (version.ingest_report or {}).get("tax_types")
    if tax_types:
        document.tax_types = list(tax_types)
    document.minio_key = version.minio_key
    document.chunk_count = await session.scalar(
        select(func.count())
        .select_from(LegalChunk)
        .where(LegalChunk.document_version_id == version_id, LegalChunk.status == "active", LegalChunk.level == "khoan")
    )
    document.active_version_id = version_id
    document.status = "active"
    document.error = None
    version.review_status = "published"
    version.published_at = utcnow()
    version.published_by = actor_id
    await reapply_incoming_relations(session, document)


async def reapply_incoming_relations(session: AsyncSession, document: LegalDocument) -> None:
    """A newly active version starts from its own snapshot dates; ends that other documents declared on this one
    (amends on paths, replaces/repeals on the whole document) still hold, so apply them again."""
    relations = await session.scalars(
        select(LegalDocumentRelation)
        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.document_id)
        .where(LegalDocumentRelation.related_document_id == document.id,
               LegalDocument.status.not_in(HIDDEN_DOCUMENT_STATUSES))
        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
    )
    for relation in list(relations):
        starts = relation.effective_from
        if starts is None or (document.effective_from and starts <= document.effective_from):
            continue
        if relation.relation_type == "amends":
            await _end_chunks(session, document.id, starts, list(relation.affected_paths or []))
        else:
            if document.effective_to is None or document.effective_to > starts:
                document.effective_to = starts
            await _end_chunks(session, document.id, starts, None)


async def apply_relations(session: AsyncSession, document: LegalDocument, relations: list[dict]) -> list[str]:
    """Spec 6.2 step 4 under plan deviation 4. A replaced/repealed document keeps `status='active'` and its active
    chunks, and ends at the relation date (exclusive effective_to; only ever shortened, like the catalog's
    _derive_end_dates), so questions dated before that still find it with the unchanged retrieval query.
    "superseded"/"expired" is computed when reading. `amends` ends only the chunks under the affected paths."""
    related: list[str] = []
    for raw in relations:
        target = await session.get(LegalDocument, raw["target_document_id"], with_for_update=True)
        if target is None:
            continue
        kind = raw["relation_type"]
        starts = as_date(raw.get("effective_from")) or document.effective_from
        paths = list(raw.get("affected_paths") or [])
        if kind == "amends":
            await _end_chunks(session, target.id, starts, paths)
        else:
            if target.effective_to is None or target.effective_to > starts:
                target.effective_to = starts
            await _end_chunks(session, target.id, starts, None)
            await session.execute(
                update(TaxRule)
                .where(
                    TaxRule.legal_document_id == target.id,
                    or_(TaxRule.effective_from.is_(None), TaxRule.effective_from < starts),
                    or_(TaxRule.effective_to.is_(None), TaxRule.effective_to > starts),
                )
                .values(effective_to=starts)
            )
        await _upsert_relation(session, document.id, target.id, kind, starts, paths, raw.get("note"))
        related.append(target.id)
    return related


async def _end_chunks(session: AsyncSession, document_id: str, starts: date, paths: list[str] | None) -> None:
    conditions = [
        LegalChunk.document_id == document_id,
        LegalChunk.status == "active",
        or_(LegalChunk.effective_to.is_(None), LegalChunk.effective_to > starts),
        or_(LegalChunk.effective_from.is_(None), LegalChunk.effective_from < starts),
    ]
    if paths is not None:
        conditions.append(
            or_(
                *(
                    or_(
                        LegalChunk.structure_path == path,
                        LegalChunk.structure_path.startswith(path + " >", autoescape=True),
                        LegalChunk.structure_path.startswith(path + " (phần ", autoescape=True),
                    )
                    for path in paths
                )
            )
        )
    ids = list(await session.scalars(select(LegalChunk.id).where(*conditions)))
    if not ids:
        return
    await session.execute(update(LegalChunk).where(LegalChunk.id.in_(ids)).values(effective_to=starts))
    if starts <= date.today():
        # Same rule as supersede(): approved answers built on the old text go back to review once it ends.
        await invalidate_citations(session, ids)


async def _upsert_relation(session, source_id, target_id, kind, starts, paths, note) -> None:
    relation = await session.scalar(
        select(LegalDocumentRelation).where(
            LegalDocumentRelation.document_id == source_id,
            LegalDocumentRelation.related_document_id == target_id,
            LegalDocumentRelation.relation_type == kind,
        )
    )
    if relation is None:
        session.add(
            LegalDocumentRelation(document_id=source_id, related_document_id=target_id, relation_type=kind,
                                  effective_from=starts, affected_paths=paths, note=note)
        )
    else:
        relation.effective_from, relation.affected_paths, relation.note = starts, paths, note
```

- [ ] **Step 4: Cài đặt unit of work và port**

`app/infrastructure/persistence/legal_admin_uow.py`, thêm vào class sau `mark_version_failed`:

```python
    async def get_version(self, document_id: str, version_id: str) -> VersionState | None:
        version = await self.session.get(LegalDocumentVersion, version_id, populate_existing=True)
        if version is None or version.document_id != document_id:
            return None
        return version_state(version)

    async def activate_version(self, document_id, version_id, actor_id, from_statuses) -> None:
        await legal_repo.activate_version(self.session, document_id, version_id, actor_id, from_statuses)

    async def apply_relations(self, document_id: str, relations: list[dict]) -> list[str]:
        document = await self.session.get(LegalDocument, document_id)
        return await legal_repo.apply_relations(self.session, document, relations)
```

`app/modules/ingestion/ports.py`, trong `LegalAdminUnitOfWork` thêm:

```python
    async def get_version(self, document_id: str, version_id: str) -> VersionState | None: ...
    async def activate_version(
        self, document_id: str, version_id: str, actor_id: int | None, from_statuses: tuple[str, ...]
    ) -> None: ...
    async def apply_relations(self, document_id: str, relations: list[dict]) -> list[str]: ...
```

- [ ] **Step 5: Cài đặt use case**

`app/modules/ingestion/admin_service.py`: import lifecycle đổi thành

```python
from app.modules.ingestion.domain.lifecycle import (
    as_date,
    check_dates,
    next_document_status,
    next_version_status,
    require_reason,
    version_snapshot,
)
```

Thêm vào class `LegalAdminService` sau `_delete_object`:

```python
    # ------------------------------------------------------------------ publish and rollback (spec 6.2, 6.3)

    async def publish(self, actor: Actor, document_id: str, version_id: str,
                      expected_active_version_id: str | None) -> dict:
        async with self.uow_factory() as uow:
            document, version = await self._locked(uow, document_id, version_id)
            next_version_status(version.review_status, "publish")
            status = next_document_status(document.status, "publish")
            self._expect(document, expected_active_version_id)
            specs = [RelationSpec.from_json(raw) for raw in version.pending_relations]
            if specs:
                # Checked at upload; the targets may have changed since (withdrawn, replaced, a new cycle).
                targets = await uow.relation_targets([spec.target_document_id for spec in specs])
                validate_relations(document_id, as_date(version.metadata_snapshot.get("effective_from")), specs,
                                   targets, await uow.replaces_edges())
            relations_json = [spec.to_json() for spec in specs]
            await uow.activate_version(document_id, version_id, actor.user_id, ("staged",))
            related = await uow.apply_relations(document_id, relations_json)
            before = {"status": document.status, "active_version_id": document.active_version_id,
                      "metadata": document.metadata}
            after = {"status": status, "active_version_id": version_id, "metadata": version.metadata_snapshot,
                     "relations": relations_json}
            await uow.add_audit(actor, "publish", document_id, version_id, before, after, None)
            await uow.commit()
        await self._notify(document_id, version_id, "publish", related, self._tax_types(version, document))
        return {"document_id": document_id, "version_id": version_id, "status": status,
                "active_version_id": version_id, "related_document_ids": related}

    async def restore(self, actor: Actor, document_id: str, version_id: str,
                      expected_active_version_id: str | None, reason: str | None) -> dict:
        """Rollback to an earlier published version. Relations already applied are not reverted (spec 6.3)."""
        reason = require_reason(reason)
        async with self.uow_factory() as uow:
            document, version = await self._locked(uow, document_id, version_id)
            next_version_status(version.review_status, "restore")
            status = next_document_status(document.status, "restore")
            self._expect(document, expected_active_version_id)
            if version_id == document.active_version_id:
                raise Conflict("This version is already the active one", code="invalid_state")
            await uow.activate_version(document_id, version_id, actor.user_id, ("superseded", "archived"))
            before = {"active_version_id": document.active_version_id, "metadata": document.metadata}
            after = {"active_version_id": version_id, "metadata": version.metadata_snapshot}
            await uow.add_audit(actor, "restore_version", document_id, version_id, before, after, reason)
            await uow.commit()
        await self._notify(document_id, version_id, "restore_version", [], self._tax_types(version, document))
        return {"document_id": document_id, "version_id": version_id, "status": status,
                "active_version_id": version_id, "related_document_ids": []}

    @staticmethod
    async def _locked_document(uow, document_id: str):
        document = await uow.lock_document(document_id)
        if document is None:
            raise NotFound("Document not found")
        return document

    async def _locked(self, uow, document_id: str, version_id: str):
        document = await self._locked_document(uow, document_id)
        version = await uow.get_version(document_id, version_id)
        if version is None:
            raise NotFound("Version not found")
        return document, version

    @staticmethod
    def _expect(document, expected_active_version_id: str | None) -> None:
        if (expected_active_version_id or None) != document.active_version_id:
            raise Conflict(
                f"The active version is {document.active_version_id}, not {expected_active_version_id}",
                code="stale_active_version",
            )

    @staticmethod
    def _tax_types(version, document) -> list[str]:
        return list(version.metadata_snapshot.get("tax_types") or version.ingest_report.get("tax_types")
                    or document.tax_types)

    async def _notify(self, document_id: str, version_id: str | None, action: str, related: list[str],
                      tax_types: list[str]) -> None:
        if self.events is None:
            return
        payload = {"document_id": document_id, "version_id": version_id, "action": action,
                   "related_document_ids": list(related), "tax_types": list(tax_types or [])}
        try:
            await self.events.corpus_changed(payload)
        except Exception:  # the change is committed; a lost event is recovered by re-reading /ai/documents
            log.exception("legal.corpus_changed for %s was not published", document_id)
```

- [ ] **Step 6: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_publish.py -q` rồi `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_drafts.py -q`
Expected: PASS cả hai.

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_architecture.py -q`
Expected: PASS

- [ ] **Step 7: Checkpoint.** Không commit. Ghi `legal_repository.py`, `legal_admin_uow.py`, `ports.py`, `admin_service.py`, `legal_admin_helpers.py`, `test_legal_admin_publish.py` vào danh sách bàn giao.

---

### Task 9: Từ chối, ngừng dùng/dùng lại, sửa metadata, sửa quan hệ, xóa bản nháp (`LegalAdminService` phần 3)

**Files:**
- Modify: `app/infrastructure/persistence/legal_admin_uow.py` (import; 12 phương thức)
- Modify: `app/modules/ingestion/ports.py` (12 phương thức vào `LegalAdminUnitOfWork`)
- Modify: `app/modules/ingestion/admin_service.py` (import; tham số `stale_after` của `__init__`; `reject`, `_stale`, `_fail_stale`, `withdraw`, `reinstate`, `_switch`, `update_metadata`, `replace_relations`, `delete_draft`; `_resolve` nhận `existing_targets`)
- Modify: `app/config.py` (thêm `legal_ingest_stale_minutes`), `.env.example`
- Create: `tests/integration/test_legal_admin_writes.py`

**Interfaces:**
- Consumes: `DELETABLE_DOCUMENT_STATUSES`, `EDITABLE_FIELDS`, `follow_document_dates`, `json_ready` (Task 2); `delete_staged_chunks`, `invalidate_citations` (`legal_repository`); `_locked`, `_locked_document`, `_notify`, `_resolve`, `_delete_object` (Task 7–8).
- Produces:
  - `LegalAdminUnitOfWork`: `set_version_review(version_id, status) -> None`, `delete_staged_chunks(version_id) -> int`, `has_published_version(document_id) -> bool`, `delete_document(document_id) -> list[str]` (object key), `chunk_dates(version_id) -> list[tuple[str, date | None, date | None]]`, `set_chunk_dates(updates: dict[str, tuple[date | None, date | None]]) -> None`, `set_chunk_tax_types(version_id, tax_types) -> None`, `update_document_metadata(document_id, changes: dict) -> None`, `update_version_snapshot(version_id, changes: dict) -> None`, `set_pending_relations(version_id, relations: list[dict]) -> None`, `outgoing_relations(document_id) -> list[dict]`, `remove_outgoing_relations(document_id) -> None`
  - `LegalAdminService(uow_factory, storage, events, max_upload_bytes, stale_after: timedelta = timedelta(minutes=30))`; `Settings.legal_ingest_stale_minutes: int = 30` (env `LEGAL_INGEST_STALE_MINUTES`)
  - `LegalAdminService.reject(actor, document_id, version_id, reason) -> dict` — phiên bản `ingesting` quá hạn → `failed` (`ingest_timeout`), trả `status` của văn bản sau đó
  - `LegalAdminService.withdraw(actor, document_id, reason) -> dict`, `.reinstate(actor, document_id, reason) -> dict`
  - `LegalAdminService.update_metadata(actor, document_id, changes: dict, reason) -> {"document_id", "updated": list[str]}`
  - `LegalAdminService.replace_relations(actor, document_id, relations: list[RelationRequest], reason: str | None = None) -> {"document_id", "applied": bool, "relations": list[dict]}`
  - `LegalAdminService.delete_draft(actor, document_id) -> None` — văn bản `pending` chỉ còn bản nháp `ingesting` quá hạn thì đánh dấu `failed` rồi xóa

- [ ] **Step 1: Viết test hỏng**

`tests/integration/test_legal_admin_writes.py`:

```python
"""Reject, withdraw/reinstate, metadata and relation edits, draft deletion (spec 5.2, 6.3)."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.models.ai_tables import (
    LegalAdminAudit,
    LegalChunk,
    LegalDocument,
    LegalDocumentRelation,
    LegalDocumentVersion,
)
from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import Conflict, InvalidInput
from tests.conftest import FakeObjectStorage, RecordingCorpusEvents
from tests.integration.legal_admin_helpers import (
    CHANGED_CLAUSE,
    CLAUSE,
    REVIEWER,
    START,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    new_version,
    publish_new,
    search,
    stage,
)

pytestmark = pytest.mark.integration


def setup(session_factory, storage=None):
    storage = storage if storage is not None else FakeObjectStorage()
    events = RecordingCorpusEvents()
    return make_service(session_factory, storage, events), make_pipeline(session_factory, storage), storage, events


async def count(session_factory, model, *where) -> int:
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(model).where(*where))


async def test_reject_deletes_staged_chunks_and_keeps_the_file(session_factory, tmp_path):
    service, pipeline, storage, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    document_id, version_id = created["document_id"], created["version_id"]
    with pytest.raises(InvalidInput) as no_reason:
        await service.reject(REVIEWER, document_id, version_id, "")
    assert no_reason.value.code == "reason_required"
    result = await service.reject(REVIEWER, document_id, version_id, "Sai số hiệu")
    assert result["status"] == "rejected"
    assert await count(session_factory, LegalChunk, LegalChunk.document_id == document_id) == 0
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, version_id)
        audit = await session.scalar(select(LegalAdminAudit).where(LegalAdminAudit.action == "reject"))
    assert version.review_status == "rejected" and audit.reason == "Sai số hiệu"
    assert audit.after["staged_chunks_deleted"] > 0 and len(storage.objects) == 1
    with pytest.raises(Conflict) as again:
        await service.reject(REVIEWER, document_id, version_id, "lần nữa")
    assert again.value.code == "invalid_state"


async def test_rejecting_a_draft_of_an_active_document_keeps_it_active(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.reject(REVIEWER, v1["document_id"], v2["version_id"], "Chưa đúng")
    async with session_factory() as session:
        document = await session.get(LegalDocument, v1["document_id"])
    assert document.status == "active" and document.active_version_id == v1["version_id"]
    assert await search(session_factory)


async def test_withdraw_and_reinstate_only_switch_chat_visibility(session_factory, tmp_path):
    service, pipeline, _, events = setup(session_factory)
    created = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    active = await count(session_factory, LegalChunk, LegalChunk.status == "active")
    await service.withdraw(REVIEWER, created["document_id"], "Đang rà soát")
    assert await search(session_factory) == []
    assert await count(session_factory, LegalChunk, LegalChunk.status == "active") == active
    with pytest.raises(Conflict):
        await service.withdraw(REVIEWER, created["document_id"], "lần nữa")
    await service.reinstate(REVIEWER, created["document_id"], "Đã rà xong")
    assert await search(session_factory)
    assert [p["action"] for p in events.payloads] == ["publish", "withdraw", "reinstate"]


async def test_effective_date_edit_reaches_only_chunks_that_carried_the_old_dates(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    created = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    document_id = created["document_id"]
    own_end, new_from, new_to = START + timedelta(days=60), START + timedelta(days=30), START + timedelta(days=365)
    async with session_factory() as session:
        amended = await session.scalar(select(LegalChunk.id).where(
            LegalChunk.document_id == document_id, LegalChunk.level == "khoan",
            LegalChunk.structure_path.startswith("Điều 3")).limit(1))
        await session.execute(update(LegalChunk).where(LegalChunk.id == amended).values(effective_to=own_end))
        await session.commit()
    await service.update_metadata(REVIEWER, document_id, {"effective_from": new_from, "effective_to": new_to},
                                  "Đính chính ngày")
    async with session_factory() as session:
        rows = (await session.execute(select(LegalChunk.id, LegalChunk.effective_from, LegalChunk.effective_to).where(
            LegalChunk.document_id == document_id, LegalChunk.status == "active"))).all()
        document = await session.get(LegalDocument, document_id)
    windows = {chunk_id: (starts, ends) for chunk_id, starts, ends in rows}
    assert windows.pop(amended) == (new_from, own_end)
    assert set(windows.values()) == {(new_from, new_to)}
    assert (document.effective_from, document.effective_to) == (new_from, new_to)
    with pytest.raises(InvalidInput) as inverted:
        await service.update_metadata(REVIEWER, document_id, {"effective_to": START + timedelta(days=10)}, "sai")
    assert inverted.value.code == "invalid_dates"
    with pytest.raises(InvalidInput) as no_reason:
        await service.update_metadata(REVIEWER, document_id, {"title": "x"}, None)
    assert no_reason.value.code == "reason_required"
    with pytest.raises(InvalidInput):
        await service.update_metadata(REVIEWER, document_id, {"source_type": "user_guide"}, "không sửa được")


async def test_editing_a_never_published_document_also_edits_its_draft(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await service.update_metadata(REVIEWER, created["document_id"], {"title": "Tiêu đề mới"}, "Sửa tiêu đề")
    await stage(pipeline, created)
    await service.publish(REVIEWER, created["document_id"], created["version_id"], None)
    async with session_factory() as session:
        assert (await session.get(LegalDocument, created["document_id"])).title == "Tiêu đề mới"


async def test_editing_a_published_document_with_a_draft_also_edits_the_draft(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.update_metadata(REVIEWER, v1["document_id"], {"title": "Tiêu đề đính chính"}, "Sửa tiêu đề")
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    async with session_factory() as session:  # publishing the draft does not bring the old title back
        assert (await session.get(LegalDocument, v1["document_id"])).title == "Tiêu đề đính chính"


async def test_relations_go_to_the_draft_when_there_is_one_and_apply_otherwise(session_factory, tmp_path):
    service, pipeline, _, _ = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH))
    draft = await new_version(service, pipeline, b["document_id"],
                              docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    relation = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    pending = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Bổ sung quan hệ")
    assert pending["applied"] is False
    async with session_factory() as session:
        assert (await session.get(LegalDocument, a["document_id"])).effective_to is None
        version = await session.get(LegalDocumentVersion, draft["version_id"])
    assert [r["target_document_id"] for r in version.pending_relations] == [a["document_id"]]
    assert await count(session_factory, LegalDocumentRelation) == 0
    await service.reject(REVIEWER, b["document_id"], draft["version_id"], "Bỏ bản nháp")
    applied = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Áp ngay")
    assert applied["applied"] is True
    async with session_factory() as session:
        old = await session.get(LegalDocument, a["document_id"])
    assert old.status == "active" and old.effective_to == SWITCH  # plan deviation 4
    assert await count(session_factory, LegalDocumentRelation) == 1
    await service.withdraw(REVIEWER, a["document_id"], "Rà soát")
    again = await service.replace_relations(REVIEWER, b["document_id"], [relation], "Lưu lại danh sách")
    assert again["applied"] is True  # an existing relation to a target withdrawn since can be saved again
    await service.replace_relations(REVIEWER, b["document_id"], [], "Bỏ quan hệ")
    assert await count(session_factory, LegalDocumentRelation) == 0
    async with session_factory() as session:  # removing a relation does not revert what it applied
        assert (await session.get(LegalDocument, a["document_id"])).effective_to == SWITCH


async def test_a_draft_stuck_in_ingesting_can_be_rejected_and_deleted_after_the_timeout(session_factory, tmp_path):
    service, _, _, _ = setup(session_factory)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    with pytest.raises(Conflict) as fresh:  # a young draft is still being ingested
        await service.reject(REVIEWER, created["document_id"], created["version_id"], "Kẹt")
    assert fresh.value.code == "version_not_ready"
    async with session_factory() as session:  # the worker died: nothing moved for longer than the timeout
        version = await session.get(LegalDocumentVersion, created["version_id"])
        version.created_at = version.created_at - timedelta(minutes=31)
        await session.commit()
    result = await service.reject(REVIEWER, created["document_id"], created["version_id"], "Kẹt")
    assert result["status"] == "failed"
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, created["version_id"])
    assert version.review_status == "failed" and version.ingest_report["error_code"] == "ingest_timeout"
    await service.delete_draft(REVIEWER, created["document_id"])
    assert await count(session_factory, LegalDocument, LegalDocument.id == created["document_id"]) == 0

    stuck = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    async with session_factory() as session:
        version = await session.get(LegalDocumentVersion, stuck["version_id"])
        version.created_at = version.created_at - timedelta(minutes=31)
        await session.commit()
    await service.delete_draft(REVIEWER, stuck["document_id"])  # DELETE alone also clears a stuck draft
    assert await count(session_factory, LegalDocument, LegalDocument.id == stuck["document_id"]) == 0


async def test_delete_draft_rules(session_factory, tmp_path):
    service, pipeline, storage, _ = setup(session_factory)
    published = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    with pytest.raises(Conflict) as exc:
        await service.delete_draft(REVIEWER, published["document_id"])
    assert exc.value.code == "document_published"
    stored_before = set(storage.objects)
    draft = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    [key] = set(storage.objects) - stored_before
    with pytest.raises(Conflict) as busy:
        await service.delete_draft(REVIEWER, draft["document_id"])
    assert busy.value.code == "invalid_state"  # still ingesting
    await stage(pipeline, draft)
    document_id = draft["document_id"]
    await service.delete_draft(REVIEWER, document_id)
    assert await count(session_factory, LegalDocument, LegalDocument.id == document_id) == 0
    assert await count(session_factory, LegalDocumentVersion, LegalDocumentVersion.document_id == document_id) == 0
    assert await count(session_factory, LegalChunk, LegalChunk.document_id == document_id) == 0
    assert await count(session_factory, LegalAdminAudit, LegalAdminAudit.document_id == document_id,
                       LegalAdminAudit.action == "delete_draft") == 1
    assert key in storage.deleted and key not in storage.objects


async def test_deleting_a_draft_survives_a_missing_or_failing_object_store(session_factory, tmp_path):
    failing = FakeObjectStorage(fail_delete=True)
    service, pipeline, _, _ = setup(session_factory, failing)
    created = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    await stage(pipeline, created)
    await service.reject(REVIEWER, created["document_id"], created["version_id"], "Sai")
    await service.delete_draft(REVIEWER, created["document_id"])  # the store error is only logged
    assert await count(session_factory, LegalDocument, LegalDocument.id == created["document_id"]) == 0

    storage = FakeObjectStorage()
    service, pipeline, _, _ = setup(session_factory, storage)
    gone = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    await stage(pipeline, gone)
    storage.objects.clear()  # the object vanished from MinIO meanwhile
    await service.reject(REVIEWER, gone["document_id"], gone["version_id"], "Sai")
    await service.delete_draft(REVIEWER, gone["document_id"])
    assert await count(session_factory, LegalDocument, LegalDocument.id == gone["document_id"]) == 0

    storage.objects["legal/java-owned/law.docx"] = docx_bytes(tmp_path, "J/2026")
    java = await service.register_stored(REVIEWER, None, "legal/java-owned/law.docx", metadata("J/2026"), [])
    await stage(pipeline, java)
    await service.reject(REVIEWER, java["document_id"], java["version_id"], "Sai")
    deleted_before = list(storage.deleted)
    await service.delete_draft(REVIEWER, java["document_id"])
    assert storage.deleted == deleted_before and "legal/java-owned/law.docx" in storage.objects
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_writes.py -q`
Expected: FAIL, `AttributeError: 'LegalAdminService' object has no attribute 'reject'`

- [ ] **Step 3: Cài đặt unit of work và port**

`app/infrastructure/persistence/legal_admin_uow.py`:
- Thêm import chuẩn `from collections import defaultdict` và `from datetime import date`.
- Dòng import sqlalchemy đổi thành `from sqlalchemy import delete, exists, func, or_, select, update`.
- Thêm vào class sau `apply_relations`:

```python
    async def set_version_review(self, version_id: str, status: str) -> None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        version.review_status = status

    async def delete_staged_chunks(self, version_id: str) -> int:
        return await legal_repo.delete_staged_chunks(self.session, version_id)

    async def has_published_version(self, document_id: str) -> bool:
        return bool(await self.session.scalar(select(exists().where(
            LegalDocumentVersion.document_id == document_id, LegalDocumentVersion.review_status == "published"))))

    async def delete_document(self, document_id: str) -> list[str]:
        """Only for never-published documents: their chunks are staged and were never cited."""
        keys = list(await self.session.scalars(
            select(LegalDocumentVersion.minio_key).where(LegalDocumentVersion.document_id == document_id)))
        await self.session.execute(
            delete(LegalChunk).where(LegalChunk.document_id == document_id, LegalChunk.parent_chunk_id.is_not(None)))
        await self.session.execute(delete(LegalChunk).where(LegalChunk.document_id == document_id))
        await self.session.execute(delete(LegalDocumentVersion).where(LegalDocumentVersion.document_id == document_id))
        await self.session.execute(delete(LegalDocument).where(LegalDocument.id == document_id))
        return list(dict.fromkeys(keys))

    async def chunk_dates(self, version_id: str) -> list[tuple[str, date | None, date | None]]:
        rows = await self.session.execute(
            select(LegalChunk.id, LegalChunk.effective_from, LegalChunk.effective_to).where(
                LegalChunk.document_version_id == version_id, LegalChunk.status == "active"))
        return [(chunk_id, starts, ends) for chunk_id, starts, ends in rows]

    async def set_chunk_dates(self, updates: dict[str, tuple[date | None, date | None]]) -> None:
        groups: dict[tuple[date | None, date | None], list[str]] = defaultdict(list)
        for chunk_id, window in updates.items():
            groups[window].append(chunk_id)
        for (starts, ends), ids in groups.items():
            await self.session.execute(
                update(LegalChunk).where(LegalChunk.id.in_(ids)).values(effective_from=starts, effective_to=ends))
        # Answers checked against the old validity go back to review (same rule as the corpus metadata sync).
        await legal_repo.invalidate_citations(self.session, list(updates))

    async def set_chunk_tax_types(self, version_id: str, tax_types: list[str]) -> None:
        await self.session.execute(
            update(LegalChunk)
            .where(LegalChunk.document_version_id == version_id, LegalChunk.status == "active")
            .values(tax_types=list(tax_types)))

    async def update_document_metadata(self, document_id: str, changes: dict) -> None:
        document = await self.session.get(LegalDocument, document_id)
        for name, value in changes.items():
            setattr(document, name, as_date(value) if name in DATE_FIELDS else value)

    async def update_version_snapshot(self, version_id: str, changes: dict) -> None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        version.metadata_snapshot = {**(version.metadata_snapshot or {}), **changes}

    async def set_pending_relations(self, version_id: str, relations: list[dict]) -> None:
        version = await self.session.get(LegalDocumentVersion, version_id)
        version.pending_relations = relations

    async def outgoing_relations(self, document_id: str) -> list[dict]:
        relations = await self.session.scalars(
            select(LegalDocumentRelation).where(LegalDocumentRelation.document_id == document_id))
        return [
            {"target_document_id": r.related_document_id, "relation_type": r.relation_type,
             "effective_from": r.effective_from.isoformat() if r.effective_from else None,
             "affected_paths": list(r.affected_paths or []), "note": r.note}
            for r in relations
        ]

    async def remove_outgoing_relations(self, document_id: str) -> None:
        await self.session.execute(delete(LegalDocumentRelation).where(LegalDocumentRelation.document_id == document_id))
```

`app/modules/ingestion/ports.py`, trong `LegalAdminUnitOfWork` thêm:

```python
    async def set_version_review(self, version_id: str, status: str) -> None: ...
    async def delete_staged_chunks(self, version_id: str) -> int: ...
    async def has_published_version(self, document_id: str) -> bool: ...
    async def delete_document(self, document_id: str) -> list[str]: ...
    async def chunk_dates(self, version_id: str) -> list[tuple[str, date | None, date | None]]: ...
    async def set_chunk_dates(self, updates: dict[str, tuple[date | None, date | None]]) -> None: ...
    async def set_chunk_tax_types(self, version_id: str, tax_types: list[str]) -> None: ...
    async def update_document_metadata(self, document_id: str, changes: dict) -> None: ...
    async def update_version_snapshot(self, version_id: str, changes: dict) -> None: ...
    async def set_pending_relations(self, version_id: str, relations: list[dict]) -> None: ...
    async def outgoing_relations(self, document_id: str) -> list[dict]: ...
    async def remove_outgoing_relations(self, document_id: str) -> None: ...
```

- [ ] **Step 4: Cài đặt use case**

`app/config.py`, thêm sau `legal_upload_max_bytes`:

```python
    legal_ingest_stale_minutes: int = Field(default=30, ge=1)  # an `ingesting` draft older than this is stuck
```

`.env.example`, thêm sau `LEGAL_UPLOAD_MAX_BYTES=...`:

```
# Legal corpus admin: an ingesting draft untouched this long can be rejected/deleted (worker died)
LEGAL_INGEST_STALE_MINUTES=30
```

`app/modules/ingestion/admin_service.py`:
- Thêm import chuẩn `from datetime import UTC, datetime, timedelta`.
- `__init__` thêm tham số cuối `stale_after: timedelta = timedelta(minutes=30)` và dòng `self.stale_after = stale_after`.
- Import lifecycle đổi thành

```python
from app.modules.ingestion.domain.lifecycle import (
    DELETABLE_DOCUMENT_STATUSES,
    EDITABLE_FIELDS,
    as_date,
    check_dates,
    document_status_after_ingestion,
    follow_document_dates,
    json_ready,
    next_document_status,
    next_version_status,
    require_reason,
    version_snapshot,
)
```

Thêm vào class sau `restore`:

```python
    # ------------------------------------------------------------------ other writes (spec 5.2, 6.3)

    async def reject(self, actor: Actor, document_id: str, version_id: str, reason: str | None) -> dict:
        reason = require_reason(reason)
        async with self.uow_factory() as uow:
            document, version = await self._locked(uow, document_id, version_id)
            if self._stale(version):
                return await self._fail_stale(uow, actor, document, version, reason)
            review = next_version_status(version.review_status, "reject")
            status = next_document_status(document.status, "reject")
            removed = await uow.delete_staged_chunks(version_id)  # never published, never cited; the file stays
            await uow.set_version_review(version_id, review)
            if status != document.status:
                await uow.set_document_status(document_id, status)
            await uow.add_audit(actor, "reject", document_id, version_id,
                                {"status": document.status, "review_status": version.review_status},
                                {"status": status, "review_status": review, "staged_chunks_deleted": removed}, reason)
            await uow.commit()
        return {"document_id": document_id, "version_id": version_id, "status": status,
                "active_version_id": document.active_version_id, "related_document_ids": []}

    def _stale(self, version) -> bool:
        """Plan deviation 14: an `ingesting` draft untouched for longer than LEGAL_INGEST_STALE_MINUTES."""
        return version.review_status == "ingesting" and datetime.now(UTC) - version.created_at > self.stale_after

    async def _fail_stale(self, uow, actor: Actor, document, version, reason: str) -> dict:
        await uow.mark_version_failed(version.id, "ingest_timeout")
        status = document_status_after_ingestion(document.status, False)
        await uow.add_audit(actor, "reject", document.id, version.id,
                            {"status": document.status, "review_status": "ingesting"},
                            {"status": status, "review_status": "failed", "error_code": "ingest_timeout"}, reason)
        await uow.commit()
        return {"document_id": document.id, "version_id": version.id, "status": status,
                "active_version_id": document.active_version_id, "related_document_ids": []}

    async def withdraw(self, actor: Actor, document_id: str, reason: str | None) -> dict:
        return await self._switch(actor, document_id, "withdraw", reason)

    async def reinstate(self, actor: Actor, document_id: str, reason: str | None) -> dict:
        return await self._switch(actor, document_id, "reinstate", reason)

    async def _switch(self, actor: Actor, document_id: str, event: str, reason: str | None) -> dict:
        """Spec 6.3: only legal_documents.status changes; chunks and relations stay as they are."""
        reason = require_reason(reason)
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            status = next_document_status(document.status, event)
            await uow.set_document_status(document_id, status)
            await uow.add_audit(actor, event, document_id, document.active_version_id, {"status": document.status},
                                {"status": status}, reason)
            await uow.commit()
        await self._notify(document_id, document.active_version_id, event, [], document.tax_types)
        return {"document_id": document_id, "version_id": document.active_version_id, "status": status,
                "active_version_id": document.active_version_id, "related_document_ids": []}

    async def update_metadata(self, actor: Actor, document_id: str, changes: dict, reason: str | None) -> dict:
        reason = require_reason(reason)
        unknown = sorted(set(changes) - set(EDITABLE_FIELDS))
        if unknown:
            raise InvalidInput(f"Not editable: {', '.join(unknown)}", code="invalid_input")
        if not changes:
            raise InvalidInput("Nothing to change", code="invalid_input")
        if "tax_types" in changes:
            changes = {**changes, "tax_types": check_tax_types(changes["tax_types"] or [])}
        stored = json_ready(changes)
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            merged = {**document.metadata, **stored}
            new_from, new_to = as_date(merged.get("effective_from")), as_date(merged.get("effective_to"))
            check_dates(new_from, new_to)
            if document.active_version_id:
                updates = follow_document_dates(await uow.chunk_dates(document.active_version_id),
                                                document.effective_from, document.effective_to, new_from, new_to)
                await uow.set_chunk_dates(updates)
                if "tax_types" in stored:
                    await uow.set_chunk_tax_types(document.active_version_id, stored["tax_types"])
            # A draft's snapshot is applied on publish, so it must carry the edit too (published or not).
            pending = await uow.pending_version(document_id)
            if pending is not None:
                await uow.update_version_snapshot(pending.id, stored)
            await uow.update_document_metadata(document_id, stored)
            await uow.add_audit(actor, "update_metadata", document_id, document.active_version_id,
                                {name: document.metadata.get(name) for name in stored}, stored, reason)
            await uow.commit()
        if document.active_version_id and {"effective_from", "effective_to", "tax_types"} & stored.keys():
            await self._notify(document_id, document.active_version_id, "update_metadata", [],
                               stored.get("tax_types", document.tax_types))
        return {"document_id": document_id, "updated": sorted(stored)}

    async def replace_relations(self, actor: Actor, document_id: str, relations: list[RelationRequest],
                                reason: str | None = None) -> dict:
        """Spec 5.2: with a draft, the list waits in pending_relations; otherwise it applies now (spec 6.2 step 4).
        Relations dropped from the list are deleted but their effects on the target are not reverted."""
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            pending = await uow.pending_version(document_id)
            if pending is None and document.status != "active":
                raise Conflict(f"Relations of a {document.status} document without a draft cannot change",
                               code="invalid_state")
            starts = as_date(pending.metadata_snapshot.get("effective_from")) if pending else document.effective_from
            existing = {r["target_document_id"] for r in await uow.outgoing_relations(document_id)}
            specs = await self._resolve(uow, document_id, starts, relations, existing)
            relations_json = [spec.to_json() for spec in specs]
            related: list[str] = []
            if pending is not None:
                before = {"pending_relations": pending.pending_relations}
                await uow.set_pending_relations(pending.id, relations_json)
            else:
                before = {"relations": await uow.outgoing_relations(document_id)}
                await uow.remove_outgoing_relations(document_id)
                related = await uow.apply_relations(document_id, relations_json)
            version_id = pending.id if pending is not None else document.active_version_id
            await uow.add_audit(actor, "update_relations", document_id, version_id, before,
                                {"relations": relations_json, "applied": pending is None}, reason)
            await uow.commit()
        if pending is None:
            await self._notify(document_id, document.active_version_id, "update_relations", related,
                               document.tax_types)
        return {"document_id": document_id, "applied": pending is None, "relations": relations_json}

    async def delete_draft(self, actor: Actor, document_id: str) -> None:
        async with self.uow_factory() as uow:
            document = await self._locked_document(uow, document_id)
            if await uow.has_published_version(document_id):
                raise Conflict("A published document cannot be deleted; withdraw it instead",
                               code="document_published")
            status = document.status
            pending = await uow.pending_version(document_id)
            if status == "pending" and pending is not None and self._stale(pending):
                await uow.mark_version_failed(pending.id, "ingest_timeout")  # plan deviation 14
                status = "failed"
            if status not in DELETABLE_DOCUMENT_STATUSES:
                raise Conflict(f"Cannot delete a document in status {document.status}", code="invalid_state")
            keys = await uow.delete_document(document_id)
            await uow.add_audit(actor, "delete_draft", document_id, None,
                                {"status": document.status, "metadata": document.metadata, "minio_keys": keys},
                                None, None)
            await uow.commit()
        for key in keys:  # after the commit: a store error only leaves an orphan object, logged
            await self._delete_object(key)
```

- [ ] **Step 5: Chạy test, xác nhận qua**

Run (lần lượt): `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_writes.py -q`, rồi `tests/integration/test_legal_admin_publish.py`, rồi `tests/integration/test_legal_admin_drafts.py`
Expected: PASS cả ba.

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_architecture.py tests/unit/test_legal_admin_service.py -q`
Expected: PASS

- [ ] **Step 6: Checkpoint.** Không commit. Ghi `legal_admin_uow.py`, `ports.py`, `admin_service.py`, `config.py`, `.env.example`, `test_legal_admin_writes.py` vào danh sách bàn giao.

---

### Task 10: CLI catalog để yên văn bản người duyệt đã quản lý

**Files:**
- Modify: `app/modules/ingestion/corpus.py:28-33` (import), `:149-203` (`build_plan`), `:206-245` (`_plan_relations`); thêm `REVIEWER_ACTIONS`, `_reviewer_managed`
- Modify: `tests/integration/test_ingest_corpus.py` (thêm 3 test ở cuối)

**Interfaces:**
- Consumes: bảng `legal_admin_audit` (Task 1), quan hệ do admin áp (Task 8–9).
- Produces:
  - `REVIEWER_ACTIONS = ("upload_version", "publish", "restore_version", "update_metadata", "update_relations", "withdraw", "reinstate")` (`upload_version`: một bản nháp của người duyệt đang chờ cũng là quyết định của người duyệt)
  - `_reviewer_managed(session, document, wanted_ids) -> bool`
  - `build_plan`: văn bản do người duyệt quản lý giữ `action="unchanged"`, `reasons` có `"reviewer-managed (<status>)"`, kể cả khi `force=True`
  - `_plan_relations(session, catalog, wanted_ids, available, managed: set[str])`: chỉ xét quan hệ có nguồn là văn bản corpus (`minio_key` bắt đầu `corpus/`) và nguồn không do người duyệt quản lý

- [ ] **Step 1: Viết test hỏng**

`tests/integration/test_ingest_corpus.py`: import model đổi thành `from app.models.ai_tables import LegalAdminAudit, LegalChunk, LegalDocument, LegalDocumentRelation`, rồi thêm ở cuối file:

```python
async def test_a_reviewer_replacement_of_a_catalog_document_survives_a_corpus_rerun(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:  # what publishing an admin document that replaces OLD leaves behind
        replacing = LegalDocument(
            document_number="99/2026/TT-BTC", title="Thông tư thay thế", document_type="thong_tu", status="active",
            minio_key="legal/00000000-0000-0000-0000-000000000001/c.docx", effective_from=date(2026, 7, 1),
        )
        session.add(replacing)
        await session.flush()
        session.add(LegalDocumentRelation(document_id=replacing.id, related_document_id=old_id,
                                          relation_type="replaces", effective_from=date(2026, 7, 1)))
        old = await session.get(LegalDocument, old_id)
        old.effective_to = date(2026, 7, 1)  # status stays active (plan deviation 4)
        await session.commit()

    plan, results, embedder = await _run(session_factory, catalog, corpus)
    item = next(i for i in plan.items if i.document_id == old_id)
    assert item.action == "unchanged" and any("reviewer-managed" in r for r in item.reasons)
    assert plan.relations_remove == [] and embedder.calls == []
    async with session_factory() as session:
        old = await session.get(LegalDocument, old_id)
        assert old.status == "active" and old.effective_to == date(2026, 7, 1)
        assert await session.scalar(select(func.count()).select_from(LegalDocumentRelation)) == 1


async def test_a_pending_reviewer_draft_of_a_catalog_document_keeps_the_cli_away(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:
        session.add(LegalAdminAudit(actor_id=7, actor_roles=["TAX_REVIEWER"], action="upload_version",
                                    document_id=old_id, before={"status": "active"}, after={"version_no": 2},
                                    reason=None))
        await session.commit()
    plan, _, embedder = await _run(session_factory, catalog, corpus, force=True)
    assert next(i for i in plan.items if i.document_id == old_id).action == "unchanged" and embedder.calls == []


async def test_a_reviewer_edit_of_a_catalog_document_is_not_reverted(session_factory, corpus) -> None:
    catalog = _write_corpus(corpus, [_entry(OLD, "van_ban/old.docx")])
    await _run(session_factory, catalog, corpus)
    old_id = document_id_for("10/2020/ND-CP")
    async with session_factory() as session:
        session.add(LegalAdminAudit(actor_id=7, actor_roles=["TAX_REVIEWER"], action="update_metadata",
                                    document_id=old_id, before={"title": "cũ"}, after={"title": "Tiêu đề đã duyệt"},
                                    reason="đính chính"))
        (await session.get(LegalDocument, old_id)).title = "Tiêu đề đã duyệt"
        await session.commit()

    plan, _, embedder = await _run(session_factory, catalog, corpus, force=True)
    assert next(i for i in plan.items if i.document_id == old_id).action == "unchanged" and embedder.calls == []
    async with session_factory() as session:
        assert (await session.get(LegalDocument, old_id)).title == "Tiêu đề đã duyệt"
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_ingest_corpus.py -q`
Expected: 3 test mới FAIL (`item.action == "metadata"` do `effective_to` khác catalog, `"metadata"`, `"reindex"` do `force`); 3 test cũ PASS.

- [ ] **Step 3: Cài đặt**

`app/modules/ingestion/corpus.py`:
- Import sqlalchemy đổi thành `from sqlalchemy import delete, exists, select, update`.
- Import model đổi thành `from app.infrastructure.persistence.models import LegalAdminAudit, LegalChunk, LegalDocument, LegalDocumentRelation`.
- Thêm sau `BLOCKING_AUDIT_CODES_KEY = "blocking"`:

```python
# A reviewer write on a catalog document hands it to the legal admin (spec legal corpus admin, plan Task 10).
REVIEWER_ACTIONS = (
    "upload_version", "publish", "restore_version", "update_metadata", "update_relations", "withdraw", "reinstate",
)
```

- Thêm hàm trước `build_plan`:

```python
async def _reviewer_managed(session: AsyncSession, document: LegalDocument, wanted_ids: set[str]) -> bool:
    """The legal admin owns this catalog document now: a reviewer acted on it, or ended it through a relation
    from a document outside the catalog (the target stays `active` with an effective_to, plan deviation 4).
    The catalog must not re-ingest it, reset its dates or reactivate it."""
    if document.status == "withdrawn":
        return True
    acted = await session.scalar(
        select(exists().where(LegalAdminAudit.document_id == document.id,
                              LegalAdminAudit.action.in_(REVIEWER_ACTIONS)))
    )
    if acted:
        return True
    sources = await session.scalars(
        select(LegalDocumentRelation.document_id).where(
            LegalDocumentRelation.related_document_id == document.id,
            LegalDocumentRelation.relation_type.in_(("replaces", "repeals")),
        )
    )
    return any(source not in wanted_ids for source in sources)
```

- Trong `build_plan`, ngay trước `items: list[PlanItem] = []` thêm `managed: set[str] = set()`. Ngay sau khối `if document is None: ... continue` thêm:

```python
        if await _reviewer_managed(session, document, wanted_ids):
            item.reasons.append(f"reviewer-managed ({document.status})")
            managed.add(document_id)
            items.append(item)
            continue
```

- Cuối `build_plan`, đổi lời gọi thành `relations_add, relations_remove = await _plan_relations(session, catalog, wanted_ids, available, managed)`.
- `_plan_relations`: chữ ký thêm tham số `managed: set[str]`; thay khối `existing = list(...)`:

```python
    # Only relations the catalog declared itself: their source is a corpus document the reviewer has not taken over.
    corpus_sources = select(LegalDocument.id).where(LegalDocument.minio_key.startswith(KEY_PREFIX))
    existing = list(
        await session.scalars(
            select(LegalDocumentRelation).where(
                LegalDocumentRelation.document_id.in_(wanted_ids)
                | LegalDocumentRelation.related_document_id.in_(wanted_ids),
                LegalDocumentRelation.document_id.in_(corpus_sources),
                LegalDocumentRelation.document_id.not_in(managed),
            )
        )
    )
```

- Docstring đầu module, thêm một dòng sau dòng `- unchanged nothing to do.`: `- (reviewer-managed) a document a reviewer has acted on through the legal admin is left alone.`

- [ ] **Step 4: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_ingest_corpus.py -q`
Expected: PASS cả 6 test (bước 5 của test cũ vẫn xóa quan hệ NEW→OLD vì nguồn NEW là văn bản corpus).

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_catalog.py -q`
Expected: PASS

- [ ] **Step 5: Checkpoint.** Không commit. Ghi `corpus.py`, `tests/integration/test_ingest_corpus.py` vào danh sách bàn giao.

---

### Task 11: Đọc cho người duyệt — danh sách, chi tiết, preview + diff, chunk, nhật ký

**Files:**
- Create: `app/infrastructure/persistence/legal_catalog_queries.py`
- Modify: `app/infrastructure/persistence/legal_repository.py` (thêm `ended_by`; `validity_status` nhận `ended_by`)
- Modify: `app/infrastructure/persistence/document_registry.py` (`validity` dùng trạng thái tính)
- Modify: `app/infrastructure/persistence/legal_audit_repository.py` (thêm `audit_view`, `list_audit`)
- Modify: `app/infrastructure/persistence/legal_admin_uow.py` (5 phương thức đọc)
- Modify: `app/modules/ingestion/ports.py` (5 phương thức vào `LegalAdminUnitOfWork`)
- Modify: `app/modules/ingestion/admin_service.py` (`list_documents`, `document`, `preview`, `chunks`, `audit`)
- Create: `tests/integration/test_legal_catalog_reads.py`

**Interfaces:**
- Consumes: `diff_versions`, `effective_status`, `CHUNK_STATUSES`, `PENDING_VERSION_STATUSES` (Task 2).
- Produces:
  - `legal_repository.ended_by(session, document_ids: list[str], on: date) -> dict[str, str]` (id → `"replaces"`/`"repeals"` của quan hệ đến đã có hiệu lực; `replaces` thắng)
  - `legal_repository.validity_status(document, on, ended_by: str | None = None) -> str` (gọi `effective_status`; mặc định giữ hành vi cũ)
  - `GET /ai/documents/{id}/validity`: `status` là trạng thái tính (`superseded` khi đã bị thay)
  - Bộ lọc `status` của danh sách: `active`, `superseded`, `expired` là **trạng thái tính** hôm nay (kể cả trạng thái lưu cũ `superseded`/`expired`); các giá trị khác so với trạng thái lưu
  - `legal_catalog_queries`: `list_documents(session, *, q, tax_type, status, document_type, as_of, offset, limit) -> tuple[list[dict], int]`, `document_detail(session, document_id) -> dict | None`, `version_preview(session, document_id, version_id, offset, limit) -> dict | None`, `list_chunks(session, document_id, *, structure_path, status, version_id, chunk_id, offset, limit) -> tuple[list[dict], int] | None`, `like_pattern(text) -> str`
  - `legal_audit_repository.list_audit(session, *, document_id, actor_id, action, date_from, date_to, offset, limit) -> tuple[list[dict], int]`
  - `LegalAdminService.list_documents(*, q=None, tax_type=None, status=None, document_type=None, as_of=None, page=1, size=20) -> dict`, `.document(document_id) -> dict`, `.preview(document_id, version_id, page=1, size=50) -> dict`, `.chunks(document_id, *, structure_path=None, status=None, version_id=None, chunk_id=None, page=1, size=50) -> dict`, `.audit(*, document_id=None, actor_id=None, action=None, date_from=None, date_to=None, page=1, size=50) -> dict`
  - Khóa của dict (khớp DTO ở Task 12):
    - tóm tắt văn bản: `document_id, document_number, title, document_type, issuer, issued_date, effective_from, effective_to, status, effective_status, tax_types, chunk_count, active_version_id, pending_version{version_id, version_no, review_status} | None, updated_at`
    - chi tiết thêm: `error, uploaded_by, created_at, versions[], relations{outgoing[], incoming[]}, chunk_counts{staged, active, superseded, archived}`
    - phiên bản: `version_id, version_no, review_status, file_hash, minio_key, uploaded_by, created_at, published_at, published_by, ingest_report, pending_relations`
    - quan hệ: `relation_id, relation_type, document_id, document_number, title, status, effective_from, affected_paths, note`
    - chunk: `chunk_id, document_version_id, structure_path, level, order_no, status, effective_from, effective_to, tax_types, token_count, content, replaced_by{version_id, documents[]} | None`
    - preview: `document_id, version_id, version_no, review_status, ingest_report, pending_relations, against_version_id, diff{added, removed, changed}, structure{items, page, size, total}`
    - audit: `id, actor_id, actor_roles, action, document_id, version_id, before, after, reason, created_at`
    - trang: `{items, page, size, total}`

- [ ] **Step 1: Viết test hỏng**

`tests/integration/test_legal_catalog_reads.py`:

```python
"""Reviewer reads (spec 5.1): list filters, detail, preview with diff, chunk browser with replacements, audit log."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.modules.ingestion.domain.relations import RelationRequest
from app.shared.errors import NotFound
from tests.conftest import FakeObjectStorage
from tests.integration.legal_admin_helpers import (
    CHANGED_CLAUSE,
    CLAUSE,
    OWNER,
    REPEAL,
    REVIEWER,
    START,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    metadata,
    new_version,
    publish_new,
    stage,
)

pytestmark = pytest.mark.integration


def setup(session_factory):
    storage = FakeObjectStorage()
    return make_service(session_factory, storage), make_pipeline(session_factory, storage)


async def test_list_filters_and_paging(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "10/2026/TT-BTC"), metadata("10/2026/TT-BTC"))
    await publish_new(service, pipeline, docx_bytes(tmp_path, "20/2026/NĐ-CP"),
                      metadata("20/2026/NĐ-CP", document_type="nghi_dinh"))
    draft = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "30_2026"), metadata("30_2026"))
    page = await service.list_documents(size=2)
    assert page["total"] == 3 and len(page["items"]) == 2 and page["page"] == 1
    assert [d["document_number"] for d in (await service.list_documents(q="tt-btc"))["items"]] == ["10/2026/TT-BTC"]
    assert (await service.list_documents(q="%"))["total"] == 0  # typed characters are literal, not wildcards
    assert [d["document_number"] for d in (await service.list_documents(q="0_2"))["items"]] == ["30_2026"]
    assert (await service.list_documents(document_type="nghi_dinh"))["total"] == 1
    assert (await service.list_documents(tax_type="VAT"))["total"] == 2  # the draft has no tax types yet
    pending = (await service.list_documents(status="pending"))["items"]
    assert [d["document_id"] for d in pending] == [draft["document_id"]]
    assert pending[0]["pending_version"]["review_status"] == "ingesting"
    assert (await service.list_documents(as_of=START - timedelta(days=1)))["total"] == 0
    assert (await service.list_documents(as_of=START + timedelta(days=1)))["total"] == 2


async def test_superseded_and_expired_are_computed_for_the_list_filter(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    r = await publish_new(service, pipeline, docx_bytes(tmp_path, "R/2026"), metadata("R/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    repeals = RelationRequest("repeals", target_document_id=r["document_id"], effective_from=REPEAL)
    await publish_new(service, pipeline, docx_bytes(tmp_path, "X/2026"), metadata("X/2026", REPEAL), [repeals])
    numbers = lambda page: sorted(d["document_number"] for d in page["items"])  # noqa: E731
    assert numbers(await service.list_documents(status="superseded")) == ["A/2026"]
    assert numbers(await service.list_documents(status="expired")) == ["R/2026"]
    assert numbers(await service.list_documents(status="active")) == ["B/2026", "X/2026"]
    assert {d["document_number"]: d["status"] for d in (await service.list_documents())["items"]}["A/2026"] == "active"


async def test_detail_shows_versions_relations_and_chunk_counts(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    draft = await new_version(service, pipeline, b["document_id"],
                              docx_bytes(tmp_path, "B/2026", {CLAUSE: CHANGED_CLAUSE}))
    detail = await service.document(b["document_id"])
    assert detail["active_version_id"] == b["version_id"] and detail["status"] == "active"
    assert [(v["version_no"], v["review_status"]) for v in detail["versions"]] == [(2, "in_review"), (1, "published")]
    assert detail["versions"][1]["published_by"] == 7
    assert detail["pending_version"]["version_id"] == draft["version_id"]
    assert detail["chunk_counts"]["active"] > 0 and detail["chunk_counts"]["staged"] > 0
    [outgoing] = detail["relations"]["outgoing"]
    assert (outgoing["document_id"], outgoing["relation_type"]) == (a["document_id"], "replaces")
    old = await service.document(a["document_id"])
    assert old["status"] == "active" and old["effective_status"] == "superseded"  # computed (plan deviation 4)
    assert [r["document_id"] for r in old["relations"]["incoming"]] == [b["document_id"]]
    with pytest.raises(NotFound):
        await service.document(str(uuid4()))


async def test_preview_lists_the_structure_and_diffs_against_the_active_version(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    preview = await service.preview(v1["document_id"], v2["version_id"], page=1, size=3)
    assert preview["against_version_id"] == v1["version_id"] and preview["review_status"] == "in_review"
    assert preview["diff"]["changed"] and all(p.startswith("Điều 3") for p in preview["diff"]["changed"])
    assert preview["diff"]["added"] == [] and preview["diff"]["removed"] == []
    assert len(preview["structure"]["items"]) == 3 and preview["structure"]["total"] > 3
    assert {i["status"] for i in preview["structure"]["items"]} == {"staged"}
    assert preview["ingest_report"]["articles"] == 5
    fresh = await service.upload(REVIEWER, "law.docx", docx_bytes(tmp_path, "2/2026/TT"), metadata("2/2026/TT"))
    await stage(pipeline, fresh)
    first = await service.preview(fresh["document_id"], fresh["version_id"])
    assert first["against_version_id"] is None and first["diff"]["added"] and first["diff"]["changed"] == []
    with pytest.raises(NotFound):
        await service.preview(v1["document_id"], fresh["version_id"])


async def test_chunks_of_a_replaced_version_stay_readable_with_their_replacement(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    v1 = await publish_new(service, pipeline, docx_bytes(tmp_path, "1/2026/TT"), metadata("1/2026/TT"))
    cited = (await service.chunks(v1["document_id"], version_id=v1["version_id"]))["items"][0]["chunk_id"]
    v2 = await new_version(service, pipeline, v1["document_id"],
                           docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    await service.publish(REVIEWER, v1["document_id"], v2["version_id"], v1["version_id"])
    [chunk] = (await service.chunks(v1["document_id"], chunk_id=cited))["items"]  # spec criterion 4
    assert chunk["status"] == "superseded"
    assert chunk["replaced_by"] == {"version_id": v2["version_id"], "documents": []}
    article = (await service.chunks(v1["document_id"], structure_path="Điều 3", status="active"))["items"]
    assert article and all(i["structure_path"].startswith("Điều 3") and i["status"] == "active" for i in article)

    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    replaces = RelationRequest("replaces", target_document_id=a["document_id"], effective_from=SWITCH)
    b = await publish_new(service, pipeline, docx_bytes(tmp_path, "B/2026"), metadata("B/2026", SWITCH), [replaces])
    [replaced] = (await service.chunks(a["document_id"], size=1))["items"]
    assert replaced["replaced_by"]["version_id"] is None
    assert [d["document_id"] for d in replaced["replaced_by"]["documents"]] == [b["document_id"]]
    with pytest.raises(NotFound):
        await service.chunks(str(uuid4()))


async def test_audit_log_filters_newest_first(session_factory, tmp_path):
    service, pipeline = setup(session_factory)
    a = await publish_new(service, pipeline, docx_bytes(tmp_path, "A/2026"), metadata("A/2026"))
    b = await service.upload(OWNER, "law.docx", docx_bytes(tmp_path, "B/2026"), metadata("B/2026"))
    everything = await service.audit()
    assert everything["total"] == 3 and everything["items"][0]["document_id"] == b["document_id"]
    assert [e["action"] for e in (await service.audit(document_id=a["document_id"]))["items"]] == ["publish",
                                                                                                    "upload"]
    assert (await service.audit(actor_id=8))["total"] == 1
    assert (await service.audit(action="publish"))["items"][0]["actor_roles"] == ["TAX_REVIEWER"]
    today = datetime.now(UTC).date()
    assert (await service.audit(date_from=today, date_to=today))["total"] == 3
    assert (await service.audit(date_to=today - timedelta(days=1)))["total"] == 0
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_catalog_reads.py -q`
Expected: FAIL, `AttributeError: 'LegalAdminService' object has no attribute 'list_documents'`

- [ ] **Step 3: Cài đặt trạng thái tính**

`app/infrastructure/persistence/legal_repository.py`:
- Import lifecycle thêm `effective_status`.
- Thay `validity_status` và thêm `ended_by` ngay sau nó:

```python
def validity_status(document: LegalDocument, on: date, ended_by: str | None = None) -> str:
    """Effective status on a given day (lifecycle.effective_status). `ended_by` names an incoming replaces/repeals
    in force on that day: the admin keeps such documents `active` with an end date (plan deviation 4)."""
    return effective_status(document.status, document.effective_from, document.effective_to, on, ended_by)


async def ended_by(session: AsyncSession, document_ids: list[str], on: date) -> dict[str, str]:
    if not document_ids:
        return {}
    rows = await session.execute(
        select(LegalDocumentRelation.related_document_id, LegalDocumentRelation.relation_type).where(
            LegalDocumentRelation.related_document_id.in_(document_ids),
            LegalDocumentRelation.relation_type.in_(("replaces", "repeals")),
            LegalDocumentRelation.effective_from <= on,
        )
    )
    found: dict[str, str] = {}
    for target, kind in rows:
        if found.get(target) != "replaces":
            found[target] = kind
    return found
```

`app/infrastructure/persistence/document_registry.py`, trong `validity` đổi dòng `"status": ...` thành:

```python
            "status": legal_repo.validity_status(
                document, date.today(), (await legal_repo.ended_by(self.session, [document_id], date.today())).get(document_id)
            ),
```

Hành vi cũ không đổi khi văn bản không có quan hệ đến (`effective_status` với `ended_by=None` trả đúng như `validity_status` cũ: trạng thái lưu nếu khác `active`, `not_yet_effective`, `expired` theo `effective_to`, `active`). Chạy lại `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_lifecycle.py -q`: PASS.

- [ ] **Step 4: Cài đặt truy vấn đọc**

`app/infrastructure/persistence/legal_catalog_queries.py`:

```python
"""Read models for the reviewer UI (spec 5.1): documents, versions with their diff, chunks with replacements."""

from datetime import date

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.legal_repository import ended_by, validity_status
from app.infrastructure.persistence.models import LegalChunk, LegalDocument, LegalDocumentRelation, LegalDocumentVersion
from app.modules.ingestion.domain.lifecycle import CHUNK_STATUSES, PENDING_VERSION_STATUSES, diff_versions

NO_DIFF = {"added": [], "removed": [], "changed": []}


def like_pattern(text: str) -> str:
    """ILIKE pattern in which % and _ typed by the reviewer are literal."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def under_path(path: str):
    return or_(
        LegalChunk.structure_path == path,
        LegalChunk.structure_path.startswith(path + " >", autoescape=True),
        LegalChunk.structure_path.startswith(path + " (phần ", autoescape=True),
    )


def path_matches(path: str, prefixes: list[str]) -> bool:
    return any(path == p or path.startswith(p + " >") or path.startswith(p + " (phần ") for p in prefixes)


def _ended(kind: str, on: date):
    """An incoming relation of this kind is in force on `on` (the document it targets is ended by it)."""
    return exists().where(
        LegalDocumentRelation.related_document_id == LegalDocument.id,
        LegalDocumentRelation.relation_type == kind,
        LegalDocumentRelation.effective_from <= on,
    )


def computed_status(status: str, on: date):
    """SQL for lifecycle.effective_status == status; replaced/repealed documents stay `active` in storage."""
    active = LegalDocument.status == "active"
    replaced, repealed = _ended("replaces", on), _ended("repeals", on)
    past_end = and_(LegalDocument.effective_to.is_not(None), LegalDocument.effective_to <= on)
    if status == "superseded":
        return or_(LegalDocument.status == "superseded", and_(active, replaced))
    if status == "expired":
        return or_(LegalDocument.status == "expired", and_(active, ~replaced, or_(repealed, past_end)))
    if status == "active":
        return and_(active, ~replaced, ~repealed, ~past_end)
    return LegalDocument.status == status


def document_summary(document: LegalDocument, pending: LegalDocumentVersion | None,
                     ended: str | None = None) -> dict:
    return {
        "document_id": document.id,
        "document_number": document.document_number,
        "title": document.title,
        "document_type": document.document_type,
        "issuer": document.issuer,
        "issued_date": document.issued_date,
        "effective_from": document.effective_from,
        "effective_to": document.effective_to,
        "status": document.status,
        "effective_status": validity_status(document, date.today(), ended),
        "tax_types": list(document.tax_types or []),
        "chunk_count": document.chunk_count,
        "active_version_id": document.active_version_id,
        "pending_version": None if pending is None else {
            "version_id": pending.id, "version_no": pending.version_no, "review_status": pending.review_status,
        },
        "updated_at": document.updated_at,
    }


def version_view(version: LegalDocumentVersion) -> dict:
    return {
        "version_id": version.id,
        "version_no": version.version_no,
        "review_status": version.review_status,
        "file_hash": version.file_hash,
        "minio_key": version.minio_key,
        "uploaded_by": version.uploaded_by,
        "created_at": version.created_at,
        "published_at": version.published_at,
        "published_by": version.published_by,
        "ingest_report": dict(version.ingest_report or {}),
        "pending_relations": list(version.pending_relations or []),
    }


def relation_view(relation: LegalDocumentRelation, other: LegalDocument) -> dict:
    return {
        "relation_id": relation.id,
        "relation_type": relation.relation_type,
        "document_id": other.id,
        "document_number": other.document_number,
        "title": other.title,
        "status": other.status,
        "effective_from": relation.effective_from,
        "affected_paths": list(relation.affected_paths or []),
        "note": relation.note,
    }


def chunk_view(chunk: LegalChunk, document: LegalDocument, incoming: list[dict]) -> dict:
    newer_version = (
        document.active_version_id
        if chunk.status in ("superseded", "archived") and document.active_version_id
        and chunk.document_version_id != document.active_version_id
        else None
    )
    by_documents = [
        relation for relation in incoming
        if relation["relation_type"] in ("replaces", "repeals")
        or path_matches(chunk.structure_path, relation["affected_paths"])
    ]
    return {
        "chunk_id": chunk.id,
        "document_version_id": chunk.document_version_id,
        "structure_path": chunk.structure_path,
        "level": chunk.level,
        "order_no": chunk.order_no,
        "status": chunk.status,
        "effective_from": chunk.effective_from,
        "effective_to": chunk.effective_to,
        "tax_types": list(chunk.tax_types or []),
        "token_count": chunk.token_count,
        "content": chunk.content,
        "replaced_by": {"version_id": newer_version, "documents": by_documents}
        if newer_version or by_documents else None,
    }


async def _pending(session: AsyncSession, document_ids: list[str]) -> dict[str, LegalDocumentVersion]:
    if not document_ids:
        return {}
    versions = await session.scalars(
        select(LegalDocumentVersion).where(LegalDocumentVersion.document_id.in_(document_ids),
                                           LegalDocumentVersion.review_status.in_(PENDING_VERSION_STATUSES))
    )
    return {version.document_id: version for version in versions}


async def _relations(session: AsyncSession, document_id: str) -> dict[str, list[dict]]:
    outgoing = (await session.execute(
        select(LegalDocumentRelation, LegalDocument)
        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.related_document_id)
        .where(LegalDocumentRelation.document_id == document_id)
        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
    )).all()
    incoming = (await session.execute(
        select(LegalDocumentRelation, LegalDocument)
        .join(LegalDocument, LegalDocument.id == LegalDocumentRelation.document_id)
        .where(LegalDocumentRelation.related_document_id == document_id)
        .order_by(LegalDocumentRelation.effective_from, LegalDocumentRelation.id)
    )).all()
    return {"outgoing": [relation_view(r, d) for r, d in outgoing],
            "incoming": [relation_view(r, d) for r, d in incoming]}


async def list_documents(session: AsyncSession, *, q=None, tax_type=None, status=None, document_type=None,
                         as_of: date | None = None, offset: int = 0, limit: int = 20) -> tuple[list[dict], int]:
    conditions = []
    if q and q.strip():
        pattern = like_pattern(q.strip())
        conditions.append(or_(LegalDocument.document_number.ilike(pattern, escape="\\"),
                              LegalDocument.title.ilike(pattern, escape="\\")))
    if tax_type:
        conditions.append(LegalDocument.tax_types.contains([tax_type]))
    if status:
        conditions.append(computed_status(status, date.today()))
    if document_type:
        conditions.append(LegalDocument.document_type == document_type)
    if as_of is not None:  # same validity as chat retrieval (chunk_repository.validity_filters, unchanged)
        conditions += [
            LegalDocument.status == "active",
            or_(LegalDocument.effective_from.is_(None), LegalDocument.effective_from <= as_of),
            or_(LegalDocument.effective_to.is_(None), LegalDocument.effective_to > as_of),
        ]
    total = await session.scalar(select(func.count()).select_from(LegalDocument).where(*conditions))
    documents = list(await session.scalars(
        select(LegalDocument).where(*conditions).order_by(LegalDocument.document_number, LegalDocument.id)
        .offset(offset).limit(limit)
    ))
    pending = await _pending(session, [d.id for d in documents])
    ended = await ended_by(session, [d.id for d in documents], date.today())
    return [document_summary(d, pending.get(d.id), ended.get(d.id)) for d in documents], total


async def document_detail(session: AsyncSession, document_id: str) -> dict | None:
    document = await session.get(LegalDocument, document_id)
    if document is None:
        return None
    versions = list(await session.scalars(
        select(LegalDocumentVersion).where(LegalDocumentVersion.document_id == document_id)
        .order_by(LegalDocumentVersion.version_no.desc())
    ))
    pending = next((v for v in versions if v.review_status in PENDING_VERSION_STATUSES), None)
    counts = dict((await session.execute(
        select(LegalChunk.status, func.count()).where(LegalChunk.document_id == document_id).group_by(LegalChunk.status)
    )).all())
    ended = await ended_by(session, [document_id], date.today())
    return {
        **document_summary(document, pending, ended.get(document_id)),
        "error": document.error,
        "uploaded_by": document.uploaded_by,
        "created_at": document.created_at,
        "versions": [version_view(v) for v in versions],
        "relations": await _relations(session, document_id),
        "chunk_counts": {status: counts.get(status, 0) for status in CHUNK_STATUSES},
    }


async def _leaves(session: AsyncSession, version_id: str) -> list[tuple[str, str]]:
    rows = await session.execute(
        select(LegalChunk.structure_path, LegalChunk.content).where(
            LegalChunk.document_version_id == version_id, LegalChunk.level != "dieu")
    )
    return [(path, content) for path, content in rows]


async def version_preview(session: AsyncSession, document_id: str, version_id: str, offset: int,
                          limit: int) -> dict | None:
    version = await session.get(LegalDocumentVersion, version_id)
    if version is None or version.document_id != document_id:
        return None
    document = await session.get(LegalDocument, document_id)
    in_version = LegalChunk.document_version_id == version_id
    total = await session.scalar(select(func.count()).select_from(LegalChunk).where(in_version))
    chunks = list(await session.scalars(
        select(LegalChunk).where(in_version).order_by(LegalChunk.order_no, LegalChunk.id).offset(offset).limit(limit)
    ))
    against = document.active_version_id
    if against == version_id:
        diff = dict(NO_DIFF)
    else:
        diff = diff_versions(await _leaves(session, against) if against else [], await _leaves(session, version_id))
    return {
        "document_id": document_id,
        "version_id": version_id,
        "version_no": version.version_no,
        "review_status": version.review_status,
        "ingest_report": dict(version.ingest_report or {}),
        "pending_relations": list(version.pending_relations or []),
        "against_version_id": against,
        "diff": diff,
        "structure": {"items": [chunk_view(c, document, []) for c in chunks], "total": total},
    }


async def list_chunks(session: AsyncSession, document_id: str, *, structure_path=None, status=None, version_id=None,
                      chunk_id=None, offset: int = 0, limit: int = 50) -> tuple[list[dict], int] | None:
    document = await session.get(LegalDocument, document_id)
    if document is None:
        return None
    conditions = [LegalChunk.document_id == document_id]
    if structure_path:
        conditions.append(under_path(structure_path))
    if status:
        conditions.append(LegalChunk.status == status)
    if version_id:
        conditions.append(LegalChunk.document_version_id == version_id)
    if chunk_id:
        conditions.append(LegalChunk.id == chunk_id)
    total = await session.scalar(select(func.count()).select_from(LegalChunk).where(*conditions))
    chunks = list(await session.scalars(
        select(LegalChunk).where(*conditions).order_by(LegalChunk.order_no, LegalChunk.id).offset(offset).limit(limit)
    ))
    incoming = (await _relations(session, document_id))["incoming"]
    return [chunk_view(c, document, incoming) for c in chunks], total
```

`app/infrastructure/persistence/legal_audit_repository.py`:
- Import đổi thành `from datetime import UTC, date, datetime, time, timedelta` và thêm `from sqlalchemy import func, select`.
- Thêm ở cuối file:

```python
def audit_view(entry: LegalAdminAudit) -> dict:
    return {
        "id": entry.id,
        "actor_id": entry.actor_id,
        "actor_roles": list(entry.actor_roles or []),
        "action": entry.action,
        "document_id": entry.document_id,
        "version_id": entry.version_id,
        "before": entry.before,
        "after": entry.after,
        "reason": entry.reason,
        "created_at": entry.created_at,
    }


async def list_audit(session: AsyncSession, *, document_id=None, actor_id=None, action=None,
                     date_from: date | None = None, date_to: date | None = None, offset: int = 0,
                     limit: int = 50) -> tuple[list[dict], int]:
    """Newest first; date_from/date_to are inclusive UTC days."""
    conditions = []
    if document_id:
        conditions.append(LegalAdminAudit.document_id == document_id)
    if actor_id is not None:
        conditions.append(LegalAdminAudit.actor_id == actor_id)
    if action:
        conditions.append(LegalAdminAudit.action == action)
    if date_from:
        conditions.append(LegalAdminAudit.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC))
    if date_to:
        conditions.append(LegalAdminAudit.created_at < datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=UTC))
    total = await session.scalar(select(func.count()).select_from(LegalAdminAudit).where(*conditions))
    entries = await session.scalars(
        select(LegalAdminAudit).where(*conditions)
        .order_by(LegalAdminAudit.created_at.desc(), LegalAdminAudit.id.desc()).offset(offset).limit(limit)
    )
    return [audit_view(entry) for entry in entries], total
```

- [ ] **Step 5: Unit of work, port, use case**

`app/infrastructure/persistence/legal_admin_uow.py`: thêm `from app.infrastructure.persistence import legal_catalog_queries as queries` và thêm vào class:

```python
    async def list_documents(self, **filters) -> tuple[list[dict], int]:
        return await queries.list_documents(self.session, **filters)

    async def document_detail(self, document_id: str) -> dict | None:
        return await queries.document_detail(self.session, document_id)

    async def version_preview(self, document_id: str, version_id: str, offset: int, limit: int) -> dict | None:
        return await queries.version_preview(self.session, document_id, version_id, offset, limit)

    async def list_chunks(self, document_id: str, **filters) -> tuple[list[dict], int] | None:
        return await queries.list_chunks(self.session, document_id, **filters)

    async def list_audit(self, **filters) -> tuple[list[dict], int]:
        return await audit_repo.list_audit(self.session, **filters)
```

`app/modules/ingestion/ports.py`, trong `LegalAdminUnitOfWork` thêm:

```python
    async def list_documents(self, **filters) -> tuple[list[dict], int]: ...
    async def document_detail(self, document_id: str) -> dict | None: ...
    async def version_preview(self, document_id: str, version_id: str, offset: int, limit: int) -> dict | None: ...
    async def list_chunks(self, document_id: str, **filters) -> tuple[list[dict], int] | None: ...
    async def list_audit(self, **filters) -> tuple[list[dict], int]: ...
```

`app/modules/ingestion/admin_service.py`, thêm vào class sau `delete_draft`:

```python
    # ------------------------------------------------------------------ reads (spec 5.1)

    async def list_documents(self, *, q=None, tax_type=None, status=None, document_type=None, as_of=None,
                             page: int = 1, size: int = 20) -> dict:
        async with self.uow_factory() as uow:
            items, total = await uow.list_documents(q=q, tax_type=tax_type, status=status,
                                                    document_type=document_type, as_of=as_of,
                                                    offset=(page - 1) * size, limit=size)
        return {"items": items, "page": page, "size": size, "total": total}

    async def document(self, document_id: str) -> dict:
        async with self.uow_factory() as uow:
            detail = await uow.document_detail(document_id)
        if detail is None:
            raise NotFound("Document not found")
        return detail

    async def preview(self, document_id: str, version_id: str, page: int = 1, size: int = 50) -> dict:
        async with self.uow_factory() as uow:
            preview = await uow.version_preview(document_id, version_id, (page - 1) * size, size)
        if preview is None:
            raise NotFound("Version not found")
        preview["structure"].update(page=page, size=size)
        return preview

    async def chunks(self, document_id: str, *, structure_path=None, status=None, version_id=None, chunk_id=None,
                     page: int = 1, size: int = 50) -> dict:
        async with self.uow_factory() as uow:
            found = await uow.list_chunks(document_id, structure_path=structure_path, status=status,
                                          version_id=version_id, chunk_id=chunk_id,
                                          offset=(page - 1) * size, limit=size)
        if found is None:
            raise NotFound("Document not found")
        items, total = found
        return {"items": items, "page": page, "size": size, "total": total}

    async def audit(self, *, document_id=None, actor_id=None, action=None, date_from=None, date_to=None,
                    page: int = 1, size: int = 50) -> dict:
        async with self.uow_factory() as uow:
            items, total = await uow.list_audit(document_id=document_id, actor_id=actor_id, action=action,
                                                date_from=date_from, date_to=date_to,
                                                offset=(page - 1) * size, limit=size)
        return {"items": items, "page": page, "size": size, "total": total}
```

- [ ] **Step 6: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_catalog_reads.py -q` rồi `.\.venv\Scripts\python.exe -m pytest tests/integration/test_api_flow.py -q` (`/validity` vẫn đúng)
Expected: PASS

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_architecture.py -q`
Expected: PASS

- [ ] **Step 7: Checkpoint.** Không commit. Ghi `legal_repository.py`, `document_registry.py`, `legal_catalog_queries.py`, `legal_audit_repository.py`, `legal_admin_uow.py`, `ports.py`, `admin_service.py`, `test_legal_catalog_reads.py` vào danh sách bàn giao.

---

### Task 12: HTTP API, DTO, policy và OpenAPI

**Files:**
- Modify: `app/entrypoints/schemas.py` (thêm Literal trạng thái, DTO quản trị; `DocumentJobCreated` thêm `version_id`)
- Modify: `app/modules/ingestion/api.py` (thay toàn file)
- Modify: `app/bootstrap.py` (thêm `get_legal_admin_service`)
- Modify: `app/main.py:22-24` (gắn `documents.audit_router`)
- Modify: `tests/unit/test_route_policies.py` (thêm 14 dòng `EXPECTED`)
- Modify: `tests/unit/test_openapi_contract.py` (thêm test)
- Modify: `tests/integration/test_api_flow.py` (fixture + bước công bố)
- Create: `tests/unit/test_legal_admin_api.py`
- Regenerate: `docs/integration/openapi.json`

`DocumentService.register/upload` chưa bị gỡ ở task này (chỉ không còn được route gọi); Task 13 gỡ chúng và cập nhật tài liệu bàn giao.

**Interfaces:**
- Consumes: mọi phương thức `LegalAdminService` (Task 7–11); `require_policy`, `Principal.user_ref` (`app/auth.py`).
- Produces:
  - Schemas: `DocumentStatus`, `VersionStatus`, `ChunkStatus`, `AuditAction` (Literal, bằng đúng hằng `lifecycle`), `RelationIn`, `RelationOut`, `RelationsUpdate`, `RelationsUpdated`, `DocumentMetadataPatch`, `MetadataUpdated`, `PublishRequest`, `RestoreRequest`, `ReasonRequest`, `VersionActionResult`, `PendingVersionRef`, `LegalDocumentSummary`, `LegalDocumentPage`, `LegalVersionView`, `LegalRelationView`, `LegalRelations`, `LegalDocumentDetail`, `ChunkReplacement`, `LegalChunkView`, `LegalChunkPage`, `VersionDiff`, `LegalVersionPreview`, `AuditEntry`, `AuditPage`; `DocumentJobCreated.version_id: str | None`
  - `get_legal_admin_service(redis = Depends(redis_dependency)) -> LegalAdminService` (`app/bootstrap.py`)
  - Router `/ai/documents` và `audit_router` (`/ai/admin/audit`) theo bảng route dưới đây

| Method | Path | Policy | Use case |
|---|---|---|---|
| GET | `/ai/documents` | legal_read | `list_documents` |
| POST | `/ai/documents` | legal_write | `register_stored` |
| POST | `/ai/documents/upload` | legal_write | `upload` |
| GET | `/ai/documents/{document_id}` | legal_read | `document` |
| PATCH | `/ai/documents/{document_id}` | legal_write | `update_metadata` |
| DELETE | `/ai/documents/{document_id}` | legal_write | `delete_draft` (204) |
| POST | `/ai/documents/{document_id}/versions` | legal_write | `upload_version` |
| PUT | `/ai/documents/{document_id}/relations` | legal_write | `replace_relations` |
| POST | `/ai/documents/{document_id}/versions/{version_id}/publish` | legal_write | `publish` |
| POST | `/ai/documents/{document_id}/versions/{version_id}/reject` | legal_write | `reject` |
| POST | `/ai/documents/{document_id}/versions/{version_id}/restore` | legal_write | `restore` |
| POST | `/ai/documents/{document_id}/withdraw` | legal_write | `withdraw` |
| POST | `/ai/documents/{document_id}/reinstate` | legal_write | `reinstate` |
| GET | `/ai/documents/{document_id}/versions/{version_id}/preview` | legal_read | `preview` |
| GET | `/ai/documents/{document_id}/chunks` | legal_read | `chunks` |
| GET | `/ai/documents/{document_id}/status`, `/validity` | legal_read | giữ nguyên |
| GET | `/ai/admin/audit` | legal_read | `audit` |

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_legal_admin_api.py`:

```python
"""HTTP contract of the legal corpus admin (spec 5): roles, request mapping, multipart JSON fields, error bodies."""

import time
from datetime import date
from types import SimpleNamespace
from typing import get_args
from unittest.mock import AsyncMock

import httpx
import jwt
import pytest

from app.auth import create_internal_token
from app.bootstrap import get_legal_admin_service
from app.config import get_settings
from app.entrypoints.schemas import AuditAction, ChunkStatus, DocumentStatus, VersionStatus
from app.main import app
from app.modules.ingestion.domain import lifecycle
from app.modules.ingestion.domain.relations import RelationRequest
from app.modules.ingestion.ports import Actor
from app.shared.errors import InvalidInput

DOC = "11111111-1111-1111-1111-111111111111"
VERSION = "22222222-2222-2222-2222-222222222222"
DRAFT = {"document_id": DOC, "version_id": VERSION, "job_id": "33333333-3333-3333-3333-333333333333",
         "status": "queued"}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def admin():
    fake = SimpleNamespace(
        upload=AsyncMock(return_value=DRAFT),
        upload_version=AsyncMock(return_value=DRAFT),
        register_stored=AsyncMock(return_value=DRAFT),
        update_metadata=AsyncMock(return_value={"document_id": DOC, "updated": ["title"]}),
        publish=AsyncMock(return_value={"document_id": DOC, "version_id": VERSION, "status": "active",
                                        "active_version_id": VERSION, "related_document_ids": []}),
        list_documents=AsyncMock(return_value={"items": [], "page": 1, "size": 20, "total": 0}),
    )
    app.dependency_overrides[get_legal_admin_service] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_legal_admin_service, None)


def token(*roles: str, sub: str = "7") -> str:
    return create_internal_token(get_settings(), sub, list(roles))


async def call(method: str, path: str, bearer: str | None = None, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {bearer}"} if bearer else {}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        return await client.request(method, path, headers=headers, **kwargs)


def test_response_literals_match_the_lifecycle_constants():
    assert get_args(DocumentStatus) == lifecycle.DOCUMENT_STATUSES
    assert get_args(VersionStatus) == lifecycle.VERSION_STATUSES
    assert get_args(ChunkStatus) == lifecycle.CHUNK_STATUSES
    assert get_args(AuditAction) == lifecycle.AUDIT_ACTIONS


async def test_writes_refuse_readers_admins_service_tokens_and_bad_tokens(admin):
    body = {"json": {"title": "Tiêu đề", "reason": "đính chính"}}
    url = f"/ai/documents/{DOC}"
    for roles in (["ACCOUNTANT"], ["ADMIN"], []):
        response = await call("PATCH", url, token(*roles), **body)
        assert response.status_code == 403 and response.json()["code"] == "role_forbidden", roles
    service = await call("PATCH", url, token("OWNER", sub="ai-service"), **body)
    assert service.status_code == 403 and service.json()["code"] == "service_principal_forbidden"
    settings = get_settings()
    now = int(time.time())
    expired = jwt.encode({"iss": settings.internal_jwt_issuer, "sub": "7", "roles": ["OWNER"], "iat": now - 120,
                          "exp": now - 60}, settings.internal_jwt_secret, algorithm="HS256")
    assert (await call("PATCH", url, expired, **body)).json()["code"] == "token_expired"
    forged = jwt.encode({"iss": settings.internal_jwt_issuer, "sub": "7", "roles": ["OWNER"], "iat": now,
                         "exp": now + 60}, "another-secret-0123456789abcdef0123", algorithm="HS256")
    assert (await call("PATCH", url, forged, **body)).json()["code"] == "invalid_token"
    assert (await call("PATCH", url, None, **body)).status_code == 401
    admin.update_metadata.assert_not_awaited()


async def test_reviewer_and_owner_reach_the_use_case_as_themselves(admin):
    for roles, user in ((["TAX_REVIEWER"], "7"), (["OWNER"], "8")):
        response = await call("PATCH", f"/ai/documents/{DOC}", token(*roles, sub=user),
                              json={"title": "Tiêu đề", "issuer": None, "reason": "đính chính"})
        assert response.status_code == 200, response.text
        actor, document_id, changes, reason = admin.update_metadata.await_args.args
        assert actor == Actor(int(user), tuple(roles)) and document_id == DOC
        assert changes == {"title": "Tiêu đề", "issuer": None} and reason == "đính chính"


async def test_patch_cannot_clear_required_fields(admin):
    response = await call("PATCH", f"/ai/documents/{DOC}", token("OWNER"), json={"title": None, "reason": "x"})
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"


async def test_upload_parses_json_relations_and_tax_types(admin):
    relations = ('[{"relation_type": "replaces", "target_document_number": "68/2026/NĐ-CP",'
                 ' "effective_from": "2026-07-01"}]')
    response = await call(
        "POST", "/ai/documents/upload", token("TAX_REVIEWER"),
        data={"document_number": "1/2026/TT", "title": "Thông tư", "effective_from": "2026-07-01",
              "tax_types": '["VAT"]', "relations": relations},
        files={"file": ("law.docx", b"content", DOCX)},
    )
    assert response.status_code == 200, response.text
    assert response.json() == DRAFT
    actor, filename, content, metadata, requests, tax_types = admin.upload.await_args.args
    assert (actor.user_id, filename, content, tax_types) == (7, "law.docx", b"content", ["VAT"])
    assert metadata["effective_from"] == date(2026, 7, 1) and metadata["source_type"] == "legal"
    assert requests == [RelationRequest("replaces", None, "68/2026/NĐ-CP", date(2026, 7, 1), (), None)]


async def test_malformed_json_form_fields_are_422_before_the_use_case(admin):
    response = await call("POST", "/ai/documents/upload", token("OWNER"),
                          data={"document_number": "1", "title": "T", "relations": "{not json"},
                          files={"file": ("law.docx", b"x", DOCX)})
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"
    admin.upload.assert_not_awaited()


async def test_publish_requires_the_expected_active_version_key(admin):
    url = f"/ai/documents/{DOC}/versions/{VERSION}/publish"
    assert (await call("POST", url, token("OWNER"), json={})).status_code == 422
    ok = await call("POST", url, token("OWNER"), json={"expected_active_version_id": None})
    assert ok.status_code == 200 and admin.publish.await_args.args[1:] == (DOC, VERSION, None)


async def test_reads_are_open_to_every_authenticated_role(admin):
    response = await call("GET", "/ai/documents", token("ACCOUNTANT"), params={"q": "thuế", "size": 5})
    assert response.status_code == 200 and admin.list_documents.await_args.kwargs["size"] == 5
    assert (await call("GET", "/ai/documents", token("ACCOUNTANT"), params={"size": 101})).status_code == 422


async def test_replaces_must_be_document_ids(admin):
    body = {"minio_key": "legal/a.docx", "document_number": "1/2026/TT", "title": "T", "replaces": ["not-a-uuid"]}
    response = await call("POST", "/ai/documents", token("OWNER"), json=body)
    assert response.status_code == 422 and response.json()["code"] == "invalid_input"
    admin.register_stored.assert_not_awaited()
    ok = await call("POST", "/ai/documents", token("OWNER"), json={**body, "replaces": [DOC]})
    assert ok.status_code == 200 and admin.register_stored.await_args.args[4] == [DOC]


async def test_ambiguous_target_errors_list_the_candidates(admin):
    admin.upload.side_effect = InvalidInput("ambiguous", code="ambiguous_relation_target",
                                            extra={"candidates": [{"document_id": "a"}]})
    response = await call("POST", "/ai/documents/upload", token("OWNER"), data={"document_number": "1", "title": "T"},
                          files={"file": ("law.docx", b"x", DOCX)})
    assert response.status_code == 422
    assert response.json() == {"code": "ambiguous_relation_target", "detail": "ambiguous",
                               "candidates": [{"document_id": "a"}]}
```

`tests/unit/test_route_policies.py`, thêm vào `EXPECTED` (giữ các dòng cũ):

```python
    ("GET", "/ai/documents"): "legal_read",
    ("GET", "/ai/documents/{document_id}"): "legal_read",
    ("PATCH", "/ai/documents/{document_id}"): "legal_write",
    ("DELETE", "/ai/documents/{document_id}"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions"): "legal_write",
    ("PUT", "/ai/documents/{document_id}/relations"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions/{version_id}/publish"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions/{version_id}/reject"): "legal_write",
    ("POST", "/ai/documents/{document_id}/versions/{version_id}/restore"): "legal_write",
    ("POST", "/ai/documents/{document_id}/withdraw"): "legal_write",
    ("POST", "/ai/documents/{document_id}/reinstate"): "legal_write",
    ("GET", "/ai/documents/{document_id}/versions/{version_id}/preview"): "legal_read",
    ("GET", "/ai/documents/{document_id}/chunks"): "legal_read",
    ("GET", "/ai/admin/audit"): "legal_read",
```

`tests/unit/test_openapi_contract.py`, thêm ở cuối:

```python
def test_contract_lists_the_legal_admin_endpoints():
    paths = __import__("json").loads(load().render())["paths"]
    assert {
        "/ai/documents",
        "/ai/documents/{document_id}",
        "/ai/documents/{document_id}/versions",
        "/ai/documents/{document_id}/relations",
        "/ai/documents/{document_id}/versions/{version_id}/publish",
        "/ai/documents/{document_id}/versions/{version_id}/preview",
        "/ai/documents/{document_id}/chunks",
        "/ai/admin/audit",
    } <= set(paths)
    assert {"get", "patch", "delete"} <= set(paths["/ai/documents/{document_id}"])
    assert {"get", "post"} <= set(paths["/ai/documents"])
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_admin_api.py tests/unit/test_route_policies.py tests/unit/test_openapi_contract.py -q`
Expected: FAIL, `ImportError: cannot import name 'get_legal_admin_service' from 'app.bootstrap'`

- [ ] **Step 3: DTO**

`app/entrypoints/schemas.py`: `DocumentJobCreated` đổi thành

```python
class DocumentJobCreated(BaseModel):
    document_id: str
    job_id: str
    version_id: str | None = None  # the draft version; publish it with POST .../versions/{version_id}/publish
    status: Literal["queued"] = "queued"
```

`DocumentIngestRequest`: `replaces: list[str] = Field(default_factory=list)` đổi thành `replaces: list[UUID] = Field(default_factory=list, max_length=50)`; trong `validate_effectivity` đổi `str(self.document_id) in self.replaces` thành `self.document_id in self.replaces` (id sai định dạng → 422, không còn 500 khi truy vấn).

Thêm ở cuối file:

```python
# ---------------------------------------------------------------- legal corpus admin (spec legal admin 5)

DocumentStatus = Literal["pending", "in_review", "active", "superseded", "expired", "failed", "rejected", "withdrawn"]
VersionStatus = Literal["ingesting", "in_review", "published", "rejected", "failed"]
ChunkStatus = Literal["staged", "active", "superseded", "archived"]
AuditAction = Literal["upload", "upload_version", "update_metadata", "update_relations", "publish", "reject",
                      "restore_version", "withdraw", "reinstate", "delete_draft"]
RelationType = Literal["replaces", "amends", "repeals"]


class RelationIn(BaseModel):
    relation_type: RelationType
    target_document_id: UUID | None = None
    target_document_number: str | None = Field(default=None, min_length=1, max_length=100,
                                               description="Must match exactly one document")
    effective_from: date | None = Field(default=None, description="Required for replaces and repeals")
    affected_paths: list[Annotated[str, Field(min_length=1, max_length=512)]] = Field(
        default_factory=list, max_length=200, description='Required for amends, e.g. ["Điều 3"]')
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.target_document_id is None) == (self.target_document_number is None):
            raise ValueError("Give exactly one of target_document_id or target_document_number")
        return self


class RelationOut(BaseModel):
    target_document_id: str
    relation_type: RelationType
    effective_from: date | None
    affected_paths: list[str]
    note: str | None


class RelationsUpdate(BaseModel):
    relations: list[RelationIn] = Field(default_factory=list, max_length=50)
    reason: str | None = Field(default=None, max_length=4000)


class RelationsUpdated(BaseModel):
    document_id: str
    applied: bool  # false: stored on the pending draft, applied when it is published
    relations: list[RelationOut]


class DocumentMetadataPatch(BaseModel):
    document_number: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1)
    document_type: str | None = Field(default=None, min_length=1, max_length=50)
    issuer: str | None = Field(default=None, max_length=255)
    issued_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    tax_types: list[str] | None = Field(default=None, max_length=20)
    reason: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def required_fields_stay_set(self):
        for name in ("document_number", "title", "document_type"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be cleared")
        return self


class MetadataUpdated(BaseModel):
    document_id: str
    updated: list[str]


class PublishRequest(BaseModel):
    expected_active_version_id: UUID | None = Field(
        description="The version the reviewer saw as active (null for a document never published); 409 if it changed"
    )


class RestoreRequest(PublishRequest):
    reason: str = Field(min_length=1, max_length=4000)


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=4000)


class VersionActionResult(BaseModel):
    document_id: str
    version_id: str | None = None
    status: DocumentStatus
    active_version_id: str | None = None
    related_document_ids: list[str] = Field(default_factory=list)


class PendingVersionRef(BaseModel):
    version_id: str
    version_no: int
    review_status: VersionStatus


class LegalDocumentSummary(BaseModel):
    document_id: str
    document_number: str
    title: str
    document_type: str
    issuer: str | None
    issued_date: date | None
    effective_from: date | None
    effective_to: date | None
    status: DocumentStatus
    effective_status: str  # status on today's date (validity_status)
    tax_types: list[str]
    chunk_count: int
    active_version_id: str | None
    pending_version: PendingVersionRef | None
    updated_at: datetime


class LegalDocumentPage(BaseModel):
    items: list[LegalDocumentSummary]
    page: int
    size: int
    total: int


class LegalVersionView(BaseModel):
    version_id: str
    version_no: int
    review_status: VersionStatus
    file_hash: str | None
    minio_key: str
    uploaded_by: int | None
    created_at: datetime
    published_at: datetime | None
    published_by: int | None
    ingest_report: dict[str, Any]
    pending_relations: list[dict[str, Any]]


class LegalRelationView(BaseModel):
    relation_id: str
    relation_type: RelationType
    document_id: str  # the other side of the relation
    document_number: str
    title: str
    status: DocumentStatus
    effective_from: date | None
    affected_paths: list[str]
    note: str | None


class LegalRelations(BaseModel):
    outgoing: list[LegalRelationView]
    incoming: list[LegalRelationView]


class LegalDocumentDetail(LegalDocumentSummary):
    error: str | None
    uploaded_by: int | None
    created_at: datetime
    versions: list[LegalVersionView]
    relations: LegalRelations
    chunk_counts: dict[str, int]


class ChunkReplacement(BaseModel):
    version_id: str | None  # newer active version of the same document
    documents: list[dict[str, Any]]  # incoming replaces/repeals, or amends covering this path


class LegalChunkView(BaseModel):
    chunk_id: str
    document_version_id: str | None
    structure_path: str
    level: str
    order_no: int
    status: ChunkStatus
    effective_from: date | None
    effective_to: date | None
    tax_types: list[str]
    token_count: int
    content: str
    replaced_by: ChunkReplacement | None


class LegalChunkPage(BaseModel):
    items: list[LegalChunkView]
    page: int
    size: int
    total: int


class VersionDiff(BaseModel):
    added: list[str]
    removed: list[str]
    changed: list[str]


class LegalVersionPreview(BaseModel):
    document_id: str
    version_id: str
    version_no: int
    review_status: VersionStatus
    ingest_report: dict[str, Any]
    pending_relations: list[dict[str, Any]]
    against_version_id: str | None
    diff: VersionDiff
    structure: LegalChunkPage


class AuditEntry(BaseModel):
    id: str
    actor_id: int
    actor_roles: list[str]
    action: AuditAction
    document_id: str
    version_id: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str | None
    created_at: datetime


class AuditPage(BaseModel):
    items: list[AuditEntry]
    page: int
    size: int
    total: int
```

- [ ] **Step 4: Composition root và router**

`app/bootstrap.py`:
- Thêm import: `from datetime import timedelta`, `from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork`, `from app.modules.ingestion.admin_service import LegalAdminService`, `from app.workers.corpus_events import CorpusChangedNotifier`.
- Thêm sau `get_document_service`:

```python
def get_legal_admin_service(redis: Redis = Depends(redis_dependency)) -> LegalAdminService:
    """Own sessions per use case: publish commits before legal.corpus_changed is emitted."""
    settings = get_settings()
    return LegalAdminService(
        partial(SqlAlchemyLegalAdminUnitOfWork, get_session_factory(), redis),
        MinioObjectStorage(),
        CorpusChangedNotifier(redis, settings.events_stream),
        settings.legal_upload_max_bytes,
        stale_after=timedelta(minutes=settings.legal_ingest_stale_minutes),
    )
```

`app/main.py`, ngay sau vòng `for module in (...)`:

```python
app.include_router(documents.audit_router, dependencies=protected)  # GET /ai/admin/audit (legal_read)
```

`app/modules/ingestion/api.py` (thay toàn file):

```python
"""Legal corpus endpoints (spec legal admin 5): reads for every authenticated user, writes for legal_write."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from pydantic import TypeAdapter, ValidationError

from app.auth import Principal, require_internal_jwt, require_policy
from app.bootstrap import get_document_service, get_legal_admin_service
from app.config import Settings, get_settings
from app.entrypoints.schemas import (
    AuditAction,
    AuditPage,
    ChunkStatus,
    DocumentIngestRequest,
    DocumentJobCreated,
    DocumentMetadataPatch,
    DocumentStatus,
    LegalChunkPage,
    LegalDocumentDetail,
    LegalDocumentPage,
    LegalVersionPreview,
    MetadataUpdated,
    PublishRequest,
    ReasonRequest,
    RelationIn,
    RelationsUpdate,
    RelationsUpdated,
    RestoreRequest,
    VersionActionResult,
)
from app.modules.ingestion.admin_service import LegalAdminService
from app.modules.ingestion.domain.relations import RelationRequest
from app.modules.ingestion.ports import Actor
from app.modules.ingestion.service import DocumentService
from app.shared.errors import InvalidInput

router = APIRouter(prefix="/ai/documents", tags=["documents"])
audit_router = APIRouter(prefix="/ai/admin", tags=["documents"])
READ = [Depends(require_policy("legal_read"))]
WRITE = [Depends(require_policy("legal_write"))]
RELATIONS = TypeAdapter(list[RelationIn])
TAX_TYPES = TypeAdapter(list[str])


def actor(principal: Principal) -> Actor:
    return Actor(principal.user_ref, principal.roles)  # legal_write is user-only: user_ref is set


def relation_requests(items: list[RelationIn] | None) -> list[RelationRequest] | None:
    if items is None:
        return None
    return [
        RelationRequest(
            item.relation_type,
            str(item.target_document_id) if item.target_document_id else None,
            item.target_document_number,
            item.effective_from,
            tuple(item.affected_paths),
            item.note,
        )
        for item in items
    ]


def json_form(raw: str | None, adapter: TypeAdapter, name: str):
    """Multipart cannot nest: tax_types and relations arrive as JSON text."""
    if raw is None or not raw.strip():
        return None
    try:
        return adapter.validate_json(raw)
    except ValidationError as exc:
        raise InvalidInput(f"{name} must be a JSON array: {exc.errors()[0]['msg']}", code="invalid_input") from exc


def present(**fields) -> dict:
    return {name: value for name, value in fields.items() if value is not None}


# ------------------------------------------------------------------ reads


@router.get("", response_model=LegalDocumentPage, dependencies=READ)
async def list_documents(
    q: str | None = Query(None, max_length=200, description="Document number or title, case-insensitive"),
    tax_type: str | None = Query(None, max_length=20),
    status: DocumentStatus | None = None,
    document_type: str | None = Query(None, max_length=50),
    as_of_date: date | None = Query(None, description="Only documents in force on that day"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.list_documents(q=q, tax_type=tax_type, status=status, document_type=document_type,
                                        as_of=as_of_date, page=page, size=size)


@router.get("/{document_id}", response_model=LegalDocumentDetail, dependencies=READ)
async def document_detail(document_id: UUID, service: LegalAdminService = Depends(get_legal_admin_service)) -> dict:
    return await service.document(str(document_id))


@router.get("/{document_id}/versions/{version_id}/preview", response_model=LegalVersionPreview, dependencies=READ)
async def preview_version(
    document_id: UUID,
    version_id: UUID,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.preview(str(document_id), str(version_id), page=page, size=size)


@router.get("/{document_id}/chunks", response_model=LegalChunkPage, dependencies=READ)
async def document_chunks(
    document_id: UUID,
    structure_path: str | None = Query(None, max_length=512, description='e.g. "Điều 3" (includes its clauses)'),
    status: ChunkStatus | None = None,
    version_id: UUID | None = None,
    chunk_id: UUID | None = Query(None, description="Open one cited chunk"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.chunks(
        str(document_id), structure_path=structure_path, status=status,
        version_id=str(version_id) if version_id else None, chunk_id=str(chunk_id) if chunk_id else None,
        page=page, size=size,
    )


@router.get("/{document_id}/status", dependencies=READ)
async def document_status(document_id: UUID, service: DocumentService = Depends(get_document_service)) -> dict:
    return await service.status(str(document_id))


@router.get("/{document_id}/validity", dependencies=READ)
async def document_validity(document_id: UUID, service: DocumentService = Depends(get_document_service)) -> dict:
    return await service.validity(str(document_id))


@audit_router.get("/audit", response_model=AuditPage, dependencies=READ)
async def audit_log(
    document_id: UUID | None = None,
    actor_id: int | None = Query(None, gt=0),
    action: AuditAction | None = None,
    date_from: date | None = None,
    date_to: date | None = Query(None, description="Inclusive (UTC day)"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.audit(document_id=str(document_id) if document_id else None, actor_id=actor_id,
                               action=action, date_from=date_from, date_to=date_to, page=page, size=size)


# ------------------------------------------------------------------ writes


@router.post("", response_model=DocumentJobCreated, dependencies=WRITE)
async def ingest_document(
    request: DocumentIngestRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> DocumentJobCreated:
    """Spring Boot already stored the file in MinIO. The document becomes a draft and needs a publish."""
    metadata = request.model_dump(exclude={"document_id", "replaces", "uploaded_by", "minio_key"})
    result = await service.register_stored(
        actor(principal), str(request.document_id) if request.document_id else None, request.minio_key, metadata,
        [str(target) for target in request.replaces],
    )
    return DocumentJobCreated(**result)


@router.post("/upload", response_model=DocumentJobCreated, dependencies=WRITE)
async def upload_document(
    file: UploadFile = File(...),
    document_number: str = Form(..., min_length=1, max_length=100),
    title: str = Form(..., min_length=1),
    document_type: str = Form("thong_tu", max_length=50),
    issuer: str | None = Form(None, max_length=255),
    issued_date: date | None = Form(None),
    effective_from: date | None = Form(None),
    effective_to: date | None = Form(None),
    source_type: str = Form("legal"),
    tax_types: str | None = Form(None, description='JSON array of tax codes, e.g. ["VAT"]'),
    relations: str | None = Form(None, description="JSON array of RelationIn"),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> DocumentJobCreated:
    """Store the file in MinIO, create the draft (version `ingesting`) and queue its stage-mode ingestion."""
    content = await file.read(settings.legal_upload_max_bytes + 1)
    metadata = {
        "document_number": document_number, "title": title, "document_type": document_type, "issuer": issuer,
        "issued_date": issued_date, "effective_from": effective_from, "effective_to": effective_to,
        "source_type": "user_guide" if source_type == "user_guide" else "legal",
    }
    result = await service.upload(
        actor(principal), file.filename, content, metadata,
        relation_requests(json_form(relations, RELATIONS, "relations")) or [],
        json_form(tax_types, TAX_TYPES, "tax_types"),
    )
    return DocumentJobCreated(**result)


@router.post("/{document_id}/versions", response_model=DocumentJobCreated, dependencies=WRITE)
async def upload_version(
    document_id: UUID,
    file: UploadFile = File(...),
    document_number: str | None = Form(None, min_length=1, max_length=100),
    title: str | None = Form(None, min_length=1),
    document_type: str | None = Form(None, max_length=50),
    issuer: str | None = Form(None, max_length=255),
    issued_date: date | None = Form(None),
    effective_from: date | None = Form(None),
    effective_to: date | None = Form(None),
    tax_types: str | None = Form(None, description='JSON array of tax codes, e.g. ["VAT"]'),
    relations: str | None = Form(None, description="JSON array of RelationIn, applied on publish"),
    principal: Principal = Depends(require_internal_jwt),
    settings: Settings = Depends(get_settings),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> DocumentJobCreated:
    """Replacement file for a document; chat keeps the active version until this one is published."""
    content = await file.read(settings.legal_upload_max_bytes + 1)
    changes = present(document_number=document_number, title=title, document_type=document_type, issuer=issuer,
                      issued_date=issued_date, effective_from=effective_from, effective_to=effective_to)
    result = await service.upload_version(
        actor(principal), str(document_id), file.filename, content, changes,
        relation_requests(json_form(relations, RELATIONS, "relations")), json_form(tax_types, TAX_TYPES, "tax_types"),
    )
    return DocumentJobCreated(**result)


@router.patch("/{document_id}", response_model=MetadataUpdated, dependencies=WRITE)
async def update_document(
    document_id: UUID,
    body: DocumentMetadataPatch,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    return await service.update_metadata(actor(principal), str(document_id), changes, body.reason)


@router.delete("/{document_id}", status_code=204, dependencies=WRITE)
async def delete_draft(
    document_id: UUID,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> Response:
    """Only a document that was never published; otherwise 409 document_published (withdraw it instead)."""
    await service.delete_draft(actor(principal), str(document_id))
    return Response(status_code=204)


@router.put("/{document_id}/relations", response_model=RelationsUpdated, dependencies=WRITE)
async def replace_relations(
    document_id: UUID,
    body: RelationsUpdate,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.replace_relations(actor(principal), str(document_id), relation_requests(body.relations),
                                           body.reason)


@router.post("/{document_id}/versions/{version_id}/publish", response_model=VersionActionResult,
             dependencies=WRITE)
async def publish_version(
    document_id: UUID,
    version_id: UUID,
    body: PublishRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    expected = str(body.expected_active_version_id) if body.expected_active_version_id else None
    return await service.publish(actor(principal), str(document_id), str(version_id), expected)


@router.post("/{document_id}/versions/{version_id}/reject", response_model=VersionActionResult, dependencies=WRITE)
async def reject_version(
    document_id: UUID,
    version_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.reject(actor(principal), str(document_id), str(version_id), body.reason)


@router.post("/{document_id}/versions/{version_id}/restore", response_model=VersionActionResult,
             dependencies=WRITE)
async def restore_version(
    document_id: UUID,
    version_id: UUID,
    body: RestoreRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    expected = str(body.expected_active_version_id) if body.expected_active_version_id else None
    return await service.restore(actor(principal), str(document_id), str(version_id), expected, body.reason)


@router.post("/{document_id}/withdraw", response_model=VersionActionResult, dependencies=WRITE)
async def withdraw_document(
    document_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.withdraw(actor(principal), str(document_id), body.reason)


@router.post("/{document_id}/reinstate", response_model=VersionActionResult, dependencies=WRITE)
async def reinstate_document(
    document_id: UUID,
    body: ReasonRequest,
    principal: Principal = Depends(require_internal_jwt),
    service: LegalAdminService = Depends(get_legal_admin_service),
) -> dict:
    return await service.reinstate(actor(principal), str(document_id), body.reason)
```

(`source_type` giữ kiểu `str` với ánh xạ cũ `user_guide`/`legal` để client hiện có không bị 422.)

- [ ] **Step 5: Sửa test integration đang dựa vào kích hoạt ngay**

`tests/integration/test_api_flow.py`:
- Thêm import: `from functools import partial`, `from app.infrastructure.persistence.legal_admin_uow import SqlAlchemyLegalAdminUnitOfWork`, `from app.modules.ingestion.admin_service import LegalAdminService`; dòng import `tests.conftest` thêm `FakeObjectStorage`.
- Trong fixture `client`, ngay sau dòng `app.dependency_overrides[redis_dependency] = lambda: redis` thêm:

```python
    app.dependency_overrides[dependencies.get_legal_admin_service] = lambda: LegalAdminService(
        partial(SqlAlchemyLegalAdminUnitOfWork, session_factory, redis), FakeObjectStorage(), None, 5_000_000
    )
```

- Trong `test_document_ingestion_then_chat_with_real_citations`, thay hai dòng `status = ...` / `assert status["status"] == "active" ...` bằng:

```python
    # POST /ai/documents now goes through the draft flow: staged until a reviewer publishes it.
    status = (await client.get(f"/ai/documents/{document_id}/status")).json()
    assert status["status"] == "in_review"
    published = await client.post(
        f"/ai/documents/{document_id}/versions/{created.json()['version_id']}/publish",
        json={"expected_active_version_id": None},
    )
    assert published.status_code == 200, published.text
    status = (await client.get(f"/ai/documents/{document_id}/status")).json()
    assert status["status"] == "active" and status["chunk_count"] > 0
```

(`test_failed_ingestion_is_reported_on_job_and_document` giữ nguyên: bản nháp lỗi của văn bản mới vẫn `failed`. `tests/integration/test_review_fixes.py::test_reregistering_an_active_document_keeps_it_searchable` giữ nguyên: đăng ký lại tạo phiên bản nháp, văn bản vẫn `active`.)

- [ ] **Step 6: Sinh OpenAPI**

Run: `.\.venv\Scripts\python.exe scripts/export_openapi.py`
Expected: `docs/integration/openapi.json` được ghi lại; mở kiểm không có secret.

- [ ] **Step 7: Chạy test, xác nhận qua**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q`
Expected: PASS toàn bộ unit (gồm `test_route_policies.py` với 14 dòng mới, `test_openapi_contract.py`, `test_legal_admin_api.py`; `test_document_application.py` cũ vẫn qua vì `DocumentService` chưa đổi).

Run (lần lượt): `tests/integration/test_api_flow.py`, `tests/integration/test_review_fixes.py`, `tests/integration/test_platform_flow.py`
Expected: PASS cả ba.

- [ ] **Step 8: Checkpoint.** Không commit. Ghi `schemas.py`, `api.py`, `bootstrap.py`, `main.py`, `openapi.json` và 4 file test vào danh sách bàn giao.

---

### Task 13: Gỡ đường ghi cũ và cập nhật tài liệu bàn giao cho platform

**Files:**
- Modify: `app/modules/ingestion/service.py:21-30` (gỡ `register`, `upload`)
- Modify: `app/modules/ingestion/ports.py:46-50` (gỡ `DocumentRegistry.register`)
- Modify: `app/infrastructure/persistence/document_registry.py:15-34` (gỡ `register`, import `create_job`)
- Modify: `tests/unit/test_document_application.py` (bỏ 2 test của đường ghi cũ)
- Modify: `docs/integration/PLATFORM_INTEGRATION.md`

**Interfaces:**
- Consumes: route Task 12 (không còn gọi `DocumentService.register/upload`).
- Produces: `DocumentService` chỉ còn `status`, `validity` và hàm `check_file_type`; `DocumentRegistry` chỉ còn `status`, `validity`.

- [ ] **Step 1: Sửa test trước**

`tests/unit/test_document_application.py`: xóa `test_unsupported_upload_never_stores_or_registers_content` và `test_upload_registers_the_stored_object_and_preserves_metadata` (đường ghi cũ bị gỡ; kiểm tra tương đương ở `test_legal_admin_service.py` và `test_legal_admin_drafts.py`); import đổi thành `from app.shared.errors import NotFound`.

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_document_application.py -q`
Expected: PASS (chỉ còn test `NotFound`; đây là bước dọn test, không có test hỏng mới vì chỉ xóa code chết).

- [ ] **Step 2: Gỡ code**

`app/modules/ingestion/service.py`: xóa `register` và `upload` khỏi `DocumentService`; xóa import `from uuid import uuid4`; docstring module đổi thành `"""Document status/validity use cases and the shared file-type check (writes live in admin_service)."""`. `check_file_type`, `status`, `validity` giữ nguyên.

`app/modules/ingestion/ports.py`: xóa phương thức `register` khỏi `DocumentRegistry`.

`app/infrastructure/persistence/document_registry.py`: xóa phương thức `register` và dòng `from app.infrastructure.messaging.jobs import create_job`; xóa import `LegalDocument` nếu không còn dùng. Docstring đổi thành `"""Document status/validity adapter for PostgreSQL."""`.

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q` rồi `.\.venv\Scripts\python.exe -m pytest tests/integration/test_api_flow.py -q`
Expected: PASS; `grep -rn "\.register(\|service.upload(" app/modules/ingestion/api.py` không còn gọi `DocumentService`.

- [ ] **Step 3: Cập nhật tài liệu bàn giao**

`docs/integration/PLATFORM_INTEGRATION.md`:
- Mục 0, thêm điểm 6: "**Migration `0008_legal_corpus_admin`** phải áp sau `0007`. `POST /ai/documents` và `/upload` giờ tạo **bản nháp**: văn bản chỉ vào chat sau `POST /ai/documents/{id}/versions/{version_id}/publish`. `replaces` của `POST /ai/documents` bắt buộc có `effective_from`. Response có thêm `version_id`."
- Mục 3, thêm 14 dòng route mới vào bảng endpoint (policy đúng như `EXPECTED`; timeout read 15 s; upload/versions read 30 s).
- Mục 5 (proxy multipart): thêm "Giới hạn kích thước phía AI: `LEGAL_UPLOAD_MAX_BYTES` (mặc định 20 MiB) → 422 `file_too_large`. Trường `tax_types` và `relations` là chuỗi JSON. Cùng quy tắc cho `POST /ai/documents/{id}/versions`."
- Mục 6, bảng mã lỗi: 409 thêm `version_not_ready`, `duplicate_file` (body có `document_id`, `version_id`), `pending_version_exists`, `stale_active_version`, `document_published`; 422 thêm `invalid_dates`, `invalid_relation`, `ambiguous_relation_target` (body có `candidates`), `reason_required`, `file_too_large`, `empty_file`.
- Mục 7, thay câu "Sự kiện `legal.corpus_changed` ... chưa được phát" bằng mẫu envelope:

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

  kèm: "Không có `job_id`. Cùng chữ ký, header, retry như `job.finished`. Cũng được ghi vào Redis stream `ai:events` (`type=legal.corpus_changed`). Java dùng để làm mới cache danh sách văn bản; mất sự kiện thì đọc lại `GET /ai/documents`."
- Thêm mục mới "## 12. Quy trình kho luật cho FE" (một bảng): upload → theo dõi job → `GET .../preview` → `publish` (gửi `expected_active_version_id` = `active_version_id` đang thấy) hoặc `reject`; xử lý 409 `stale_active_version` bằng tải lại chi tiết; rollback bằng `restore`; `withdraw`/`reinstate`; citation cũ mở bằng `GET /ai/documents/{id}/chunks?chunk_id=`.
- Mục 3 và mục 12 ghi rõ: văn bản bị thay/bãi bỏ vẫn `status="active"`, xem `effective_status` (`superseded`/`expired`) và `effective_to`; bộ lọc `status=superseded|expired` của `GET /ai/documents` là trạng thái tính.
- Mục 6: 409 `duplicate_file` cũng xảy ra khi hai upload cùng file chạy đồng thời; `reject`/`DELETE` bản nháp kẹt `ingesting` quá `LEGAL_INGEST_STALE_MINUTES` đánh dấu nó `failed` (`ingest_timeout`).

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_openapi_contract.py -q`
Expected: PASS (tài liệu không ảnh hưởng contract; `openapi.json` đã sinh ở Task 12).

- [ ] **Step 4: Checkpoint.** Không commit. Ghi `service.py`, `ports.py`, `document_registry.py`, `tests/unit/test_document_application.py`, `PLATFORM_INTEGRATION.md` vào danh sách bàn giao.

---

### Task 14: Nghiệm thu qua HTTP + worker (tiêu chí đạt 1–5, kiểm thử integration 1–6)

**Files:**
- Create: `tests/integration/test_legal_admin_api.py`

**Interfaces:**
- Consumes: mọi route Task 12; `consumer.process_job(job_id) -> bool`; helpers Task 7 (`docx_bytes`, `make_service`, `make_pipeline`, `search`, `CLAUSE`, `CHANGED_CLAUSE`); `AUDIT_ACTIONS` (Task 2).
- Produces: không có API mới; chỉ test.

- [ ] **Step 1: Viết test**

`tests/integration/test_legal_admin_api.py`:

```python
"""Acceptance over HTTP and the worker (spec 1 criteria, spec 8 integration 1-6): real PostgreSQL; models,
MinIO and Redis are fakes."""

import asyncio
import json
from collections import Counter
from types import SimpleNamespace

import httpx
import pytest
from fakeredis import aioredis as fakeredis_aio

import app.bootstrap as bootstrap
import app.workers.consumer as consumer
from app.auth import create_internal_token
from app.config import get_settings
from app.infrastructure.messaging.redis import redis_dependency
from app.infrastructure.persistence.database import get_session
from app.main import app
from app.modules.ingestion.domain.lifecycle import AUDIT_ACTIONS
from tests.conftest import FakeEmbeddingService, FakeObjectStorage, RecordingCorpusEvents
from tests.integration.legal_admin_helpers import (
    BEFORE_SWITCH,
    CHANGED_CLAUSE,
    CLAUSE,
    START,
    SWITCH,
    docx_bytes,
    make_pipeline,
    make_service,
    search,
)

pytestmark = pytest.mark.integration
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
async def legal(session_factory, monkeypatch):
    redis = fakeredis_aio.FakeRedis(decode_responses=True)
    storage, events, embedder = FakeObjectStorage(), RecordingCorpusEvents(), FakeEmbeddingService()
    service = make_service(session_factory, storage, events, redis)
    pipeline = make_pipeline(session_factory, storage, embedder)

    async def test_session():
        async with session_factory() as session:
            yield session
            await session.commit()

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[redis_dependency] = lambda: redis
    app.dependency_overrides[bootstrap.get_legal_admin_service] = lambda: service
    monkeypatch.setattr(bootstrap, "get_ingestion_pipeline", lambda: pipeline)
    monkeypatch.setattr(consumer, "get_session_factory", lambda: session_factory)
    monkeypatch.setattr(consumer, "schedule_callback", lambda job: None)
    token = create_internal_token(get_settings(), user_id="7", roles=["TAX_REVIEWER"])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"}) as http:
        yield SimpleNamespace(http=http, storage=storage, events=events, embedder=embedder)
    app.dependency_overrides.clear()


async def upload(http, content: bytes, number: str, effective_from=START, relations=None) -> dict:
    data = {"document_number": number, "title": f"Thông tư {number}", "effective_from": effective_from.isoformat()}
    if relations is not None:
        data["relations"] = json.dumps(relations)
    response = await http.post("/ai/documents/upload", data=data, files={"file": ("law.docx", content, DOCX)})
    assert response.status_code == 200, response.text
    return response.json()


async def upload_version(http, document_id: str, content: bytes) -> httpx.Response:
    return await http.post(f"/ai/documents/{document_id}/versions", files={"file": ("law-v.docx", content, DOCX)})


async def run_job(job_id: str) -> None:
    assert await consumer.process_job(job_id) is True


async def publish(http, created: dict, expected: str | None = None) -> httpx.Response:
    return await http.post(f"/ai/documents/{created['document_id']}/versions/{created['version_id']}/publish",
                           json={"expected_active_version_id": expected})


async def test_reviewer_lifecycle_over_http(legal, session_factory, tmp_path):
    http = legal.http
    v1 = await upload(http, docx_bytes(tmp_path, "99/2099/TT-TEST"), "99/2099/TT-TEST")
    document_id = v1["document_id"]
    await run_job(v1["job_id"])
    detail = (await http.get(f"/ai/documents/{document_id}")).json()
    assert detail["status"] == "in_review" and detail["pending_version"]["review_status"] == "in_review"
    assert await search(session_factory) == []  # criterion 1: not in chat before publish
    assert (await publish(http, v1)).status_code == 200
    before = await search(session_factory)
    assert before and {c.document_id for c in before} == {document_id}
    cited = before[0].chunk_id

    response = await upload_version(http, document_id, docx_bytes(tmp_path, "99/2099/TT-TEST", {CLAUSE: CHANGED_CLAUSE}))
    assert response.status_code == 200, response.text
    v2 = response.json()
    await run_job(v2["job_id"])
    assert {c.chunk_id for c in await search(session_factory)} <= {c.chunk_id for c in before}  # criterion 2
    preview = (await http.get(f"/ai/documents/{document_id}/versions/{v2['version_id']}/preview")).json()
    assert preview["against_version_id"] == v1["version_id"] and preview["diff"]["changed"]
    stale = await publish(http, v2)
    assert stale.status_code == 409 and stale.json()["code"] == "stale_active_version"
    assert (await publish(http, v2, v1["version_id"])).status_code == 200

    page = (await http.get(f"/ai/documents/{document_id}/chunks", params={"chunk_id": cited})).json()
    [chunk] = page["items"]  # criterion 4: an old citation still opens, with its replacement
    assert chunk["status"] == "superseded" and chunk["replaced_by"]["version_id"] == v2["version_id"]

    calls = len(legal.embedder.calls)
    restored = await http.post(f"/ai/documents/{document_id}/versions/{v1['version_id']}/restore",
                               json={"expected_active_version_id": v2["version_id"], "reason": "Bản mới sai số liệu"})
    assert restored.status_code == 200, restored.text
    assert len(legal.embedder.calls) == calls and cited in {c.chunk_id for c in await search(session_factory)}


async def test_replacement_over_http_keeps_the_past_answerable(legal, session_factory, tmp_path):
    http = legal.http
    a = await upload(http, docx_bytes(tmp_path, "11/2026/TT-TEST"), "11/2026/TT-TEST")
    await run_job(a["job_id"])
    assert (await publish(http, a)).status_code == 200
    relation = {"relation_type": "replaces", "target_document_number": "11/2026/TT-TEST",
                "effective_from": SWITCH.isoformat()}
    b = await upload(http, docx_bytes(tmp_path, "22/2026/TT-TEST"), "22/2026/TT-TEST", SWITCH, [relation])
    await run_job(b["job_id"])
    assert (await publish(http, b)).status_code == 200
    old = (await http.get(f"/ai/documents/{a['document_id']}")).json()
    assert old["status"] == "active" and old["effective_status"] == "superseded"  # criterion 3, plan deviation 4
    assert old["effective_to"] == SWITCH.isoformat()
    validity = (await http.get(f"/ai/documents/{a['document_id']}/validity")).json()
    assert validity["status"] == "superseded" and validity["superseded_by"] == [b["document_id"]]
    assert [r["document_id"] for r in old["relations"]["incoming"]] == [b["document_id"]]
    past = await search(session_factory, BEFORE_SWITCH)
    assert past and {c.document_id for c in past} == {a["document_id"]}
    now = await search(session_factory)
    assert now and {c.document_id for c in now} == {b["document_id"]}
    assert legal.events.payloads[-1]["related_document_ids"] == [a["document_id"]]
    listed = (await http.get("/ai/documents", params={"status": "superseded"})).json()["items"]
    assert [d["document_id"] for d in listed] == [a["document_id"]]


async def test_concurrent_publishes_and_second_drafts_over_http(legal, tmp_path):
    http = legal.http
    created = await upload(http, docx_bytes(tmp_path, "1/2026/TT"), "1/2026/TT")
    await run_job(created["job_id"])
    responses = await asyncio.gather(publish(http, created), publish(http, created))
    assert sorted(r.status_code for r in responses) == [200, 409]
    first = await upload_version(http, created["document_id"], docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE}))
    assert first.status_code == 200
    second = await upload_version(http, created["document_id"], docx_bytes(tmp_path, "1/2026/TT-v3"))
    assert second.status_code == 409 and second.json()["code"] == "pending_version_exists"


async def test_every_write_leaves_an_audit_entry_with_before_and_after(legal, tmp_path):
    http = legal.http
    v1 = await upload(http, docx_bytes(tmp_path, "1/2026/TT"), "1/2026/TT")
    document_id = v1["document_id"]
    await run_job(v1["job_id"])
    assert (await publish(http, v1)).status_code == 200
    reason = {"reason": "Rà soát định kỳ"}
    assert (await http.patch(f"/ai/documents/{document_id}", json={"title": "Tiêu đề mới", **reason})).status_code == 200
    assert (await http.put(f"/ai/documents/{document_id}/relations", json={"relations": [], **reason})).status_code == 200
    assert (await http.post(f"/ai/documents/{document_id}/withdraw", json=reason)).status_code == 200
    assert (await http.post(f"/ai/documents/{document_id}/reinstate", json=reason)).status_code == 200
    changed = docx_bytes(tmp_path, "1/2026/TT", {CLAUSE: CHANGED_CLAUSE})
    v2 = (await upload_version(http, document_id, changed)).json()
    await run_job(v2["job_id"])
    assert (await http.post(f"/ai/documents/{document_id}/versions/{v2['version_id']}/reject", json=reason)).status_code == 200
    v3 = (await upload_version(http, document_id, changed)).json()  # a rejected file may be uploaded again
    await run_job(v3["job_id"])
    assert (await publish(http, v3, v1["version_id"])).status_code == 200
    restored = await http.post(f"/ai/documents/{document_id}/versions/{v1['version_id']}/restore",
                               json={"expected_active_version_id": v3["version_id"], **reason})
    assert restored.status_code == 200
    other = await upload(http, docx_bytes(tmp_path, "2/2026/TT"), "2/2026/TT")
    await run_job(other["job_id"])
    rejected = await http.post(f"/ai/documents/{other['document_id']}/versions/{other['version_id']}/reject", json=reason)
    assert rejected.status_code == 200
    assert (await http.delete(f"/ai/documents/{other['document_id']}")).status_code == 204

    entries = (await http.get("/ai/admin/audit", params={"size": 100})).json()["items"]
    assert set(Counter(e["action"] for e in entries)) == set(AUDIT_ACTIONS)  # spec 8 integration 6
    for entry in entries:
        assert entry["actor_id"] == 7 and entry["actor_roles"] == ["TAX_REVIEWER"]
        assert (entry["before"] is None) == (entry["action"] == "upload"), entry
        assert (entry["after"] is None) == (entry["action"] == "delete_draft"), entry
    mine = (await http.get("/ai/admin/audit", params={"document_id": other["document_id"]})).json()["items"]
    assert [e["action"] for e in mine] == ["delete_draft", "reject", "upload"]
```

- [ ] **Step 2: Chạy test**

Run: `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_api.py -q`
Expected: PASS. Nếu một dòng dài quá 120 ký tự làm ruff báo `E501`, ngắt dòng; không đổi logic.

Nếu FAIL: dùng skill superpowers:systematic-debugging, tìm nguyên nhân trong code Task 7–12; không nới assertion.

- [ ] **Step 3: Checkpoint.** Không commit. Ghi `tests/integration/test_legal_admin_api.py` vào danh sách bàn giao.

---

### Task 15: Kiểm tra tiền điều kiện migration, hồi quy đầy đủ, tài liệu dự án, bàn giao commit

**Files:**
- Create: `scripts/check_legal_admin_upgrade.py`
- Create: `tests/unit/test_legal_admin_upgrade_check.py`
- Create: `tests/integration/test_legal_admin_upgrade_check.py`
- Modify: `docs/CLAUDE_HANDOFF_20261028.md` (mục trạng thái)
- Modify: `PROJECT_SYNC.md` (mục mới đầu file, ngày 29/10/2026)
- Modify: `C:\Đồ_án\Tailieu\Báo cáo.md` (mục quyết định + một dòng Nhật ký thay đổi ở mục 13)

**Interfaces:**
- Consumes: `DOCUMENT_STATUSES`, `CHUNK_STATUSES` (Task 2).
- Produces: `evaluate(documents: dict[str, int], chunks: dict[str, int]) -> tuple[bool, list[str]]` (thuần), `check(engine) -> tuple[bool, list[str]]`, `main() -> int` trong `scripts/check_legal_admin_upgrade.py`. Chỉ kiểm điều kiện để migration không hỏng (trạng thái lạ vi phạm CHECK mới); không còn cổng truy hồi vì `validity_filters` không đổi.

- [ ] **Step 1: Viết test hỏng**

`tests/unit/test_legal_admin_upgrade_check.py`:

```python
"""The read-only pre-upgrade check blocks statuses that the new CHECK constraints of 0008 would reject."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "check_legal_admin_upgrade.py"


def load():
    spec = importlib.util.spec_from_file_location("check_legal_admin_upgrade", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_known_statuses_pass_and_unknown_ones_block():
    evaluate = load().evaluate
    ok, lines = evaluate({"active": 280}, {"active": 14704, "archived": 12, "superseded": 3})
    assert ok and lines[-1] == "OK"
    ok, lines = evaluate({"active": 1, "draft": 2}, {"active": 1, "deleted": 4})
    assert not ok and lines[-1] == "BLOCKED"
    assert any("draft" in line for line in lines) and any("deleted" in line for line in lines)
```

`tests/integration/test_legal_admin_upgrade_check.py`:

```python
"""check() reads only counts from a real database."""

import importlib.util
from pathlib import Path

import pytest

from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration
SCRIPT = Path(__file__).parents[2] / "scripts" / "check_legal_admin_upgrade.py"


def load():
    spec = importlib.util.spec_from_file_location("check_legal_admin_upgrade", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_check_reads_status_counts(engine, session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    ok, lines = await load().check(engine)
    assert ok, lines
    assert "legal_documents by status: {'active': 1}" in lines
```

- [ ] **Step 2: Chạy test, xác nhận hỏng**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_admin_upgrade_check.py -q`
Expected: FAIL, `FileNotFoundError` (script chưa có).

- [ ] **Step 3: Viết script**

`scripts/check_legal_admin_upgrade.py`:

```python
"""Read-only preconditions before `alembic upgrade 0008` on a populated `ai` database.

Prints counts only (never the connection URL). Exit 1 when an existing legal_documents/legal_chunks status would
violate the CHECK constraints added by 0008. Retrieval is unchanged by the feature (plan deviation 4), so there is
no retrieval gate.
Run: .\\.venv\\Scripts\\python.exe scripts/check_legal_admin_upgrade.py
"""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.modules.ingestion.domain.lifecycle import CHUNK_STATUSES, DOCUMENT_STATUSES  # noqa: E402


def evaluate(documents: dict[str, int], chunks: dict[str, int]) -> tuple[bool, list[str]]:
    lines = [f"legal_documents by status: {documents}", f"legal_chunks by status: {chunks}"]
    unknown_documents = sorted(set(documents) - set(DOCUMENT_STATUSES))
    unknown_chunks = sorted(set(chunks) - set(CHUNK_STATUSES))
    if unknown_documents:
        lines.append(f"BLOCKED: unknown document statuses {unknown_documents} (ck_legal_documents_status)")
    if unknown_chunks:
        lines.append(f"BLOCKED: unknown chunk statuses {unknown_chunks} (ck_legal_chunks_status)")
    ok = not unknown_documents and not unknown_chunks
    lines.append("OK" if ok else "BLOCKED")
    return ok, lines


async def check(engine) -> tuple[bool, list[str]]:
    async with engine.connect() as conn:
        documents = dict((await conn.execute(text("SELECT status, count(*) FROM legal_documents GROUP BY status"))).all())
        chunks = dict((await conn.execute(text("SELECT status, count(*) FROM legal_chunks GROUP BY status"))).all())
    return evaluate(documents, chunks)


async def main() -> int:
    from app.infrastructure.persistence.database import get_engine

    engine = get_engine()
    try:
        ok, lines = await check(engine)
    finally:
        await engine.dispose()
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
```

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit/test_legal_admin_upgrade_check.py -q` rồi `.\.venv\Scripts\python.exe -m pytest tests/integration/test_legal_admin_upgrade_check.py -q`
Expected: PASS cả hai.

- [ ] **Step 4: Hồi quy đầy đủ — unit, rồi TỪNG file integration một (không bỏ file nào)**

Run: `.\.venv\Scripts\python.exe -m pytest tests/unit -q --tb=short`
Expected: PASS. Ghi số passed.

Run (PowerShell, tuần tự, một tiến trình pytest tại một thời điểm):

```powershell
Get-ChildItem tests/integration -Filter "test_*.py" | Sort-Object Name | ForEach-Object { Write-Output "== $($_.Name)"; .\.venv\Scripts\python.exe -m pytest $_.FullName -q --tb=short }
```

Expected: mọi file PASS, gồm file cũ và các file mới `test_legal_admin_migration.py`, `test_legal_retrieval_invariants.py`, `test_legal_staging.py`, `test_legal_admin_drafts.py`, `test_legal_admin_publish.py`, `test_legal_admin_writes.py`, `test_legal_catalog_reads.py`, `test_legal_admin_api.py`, `test_legal_admin_upgrade_check.py`. Ngoại lệ đã biết trước feature: `test_erp_schema.py` (2 failed, khóa ngoại `invoices_warehouse_id_fkey` khi dựng DB ERP từ `../db/init.sql`, ngoài AI_service) — xác nhận vẫn đúng 2 lỗi đó, không thêm. Postgres dev phải đang chạy; nếu file nào báo skip vì DB không kết nối thì **không** được báo là pass. Ghi bảng file → passed/failed/skipped.

Run: `.\.venv\Scripts\python.exe -m ruff check .` và `.\.venv\Scripts\python.exe scripts/export_openapi.py --check`
Expected: không lỗi; exit 0.

Nếu có FAIL: dùng skill superpowers:systematic-debugging; sửa code của task gây lỗi; chạy lại file đó và mọi file integration sau nó.

- [ ] **Step 5: Cập nhật tài liệu dự án**

`docs/CLAUDE_HANDOFF_20261028.md` và `PROJECT_SYNC.md` (mục mới "Quản trị kho luật cho người duyệt (29/10/2026)"), ghi đúng các ý:
- **Đã làm:** luồng nháp (`staged`) cho upload/phiên bản mới/`POST /ai/documents`; công bố nguyên tử có `expected_active_version_id`; quan hệ `replaces/amends/repeals` áp khi công bố; từ chối, rollback (không embed lại), ngừng dùng/dùng lại, sửa metadata (ngày hiệu lực chỉ áp chunk mang ngày cũ), sửa quan hệ, xóa bản nháp; API đọc (danh sách, chi tiết, preview + diff, chunk + `replaced_by`, nhật ký); `legal_admin_audit`; sự kiện `legal.corpus_changed` (Redis + callback); CLI catalog để yên văn bản người duyệt đã quản lý; migration `0008`.
- **Chưa làm và cần người dùng quyết:**
  1. Chạy `.\.venv\Scripts\python.exe scripts/check_legal_admin_upgrade.py` trên DB `ai` thật (chỉ đọc), rồi `pg_dump -Fc` vào `backups/`, rồi `alembic upgrade head` lên `0008` — chỉ khi người dùng cho phép.
  2. Sinh lại `../db/ai_schema.sql` (`uv run alembic upgrade head --sql`): file ngoài AI_service, cần người dùng/nhóm đồng ý.
  3. Nhóm platform: proxy các route mới, ký JWT có role `TAX_REVIEWER`; xác nhận DB erp đã có role `TAX_REVIEWER` (migration 002).
  4. FE: chưa làm (chỉ có contract).
- **Thay đổi phá vỡ:** `POST /ai/documents` và `/upload` không còn kích hoạt ngay, cần `publish`; `replaces` cần `effective_from`; response thêm `version_id`.
- **Rủi ro còn mở:** rollback và `PUT relations` không tự đảo quan hệ đã áp; sự kiện không có outbox; số đo đánh giá phải ghi snapshot corpus vì trạng thái chunk/văn bản giờ đổi được qua API.
- **Chi phí LLM của feature:** 0 USD; không có lần chạy model trả phí.
- **Kết quả hồi quy:** dán bảng từ Step 4 (số thật).

`C:\Đồ_án\Tailieu\Báo cáo.md`: thêm mục "Quản trị kho luật cho người duyệt" theo khuôn bắt buộc (bối cảnh; phương án đã xét: kích hoạt ngay như cũ / nháp `staged` + công bố; lưu `superseded`/`expired` cho đích (phải đổi truy vấn RAG) / giữ đích `active` + `effective_to` và tính trạng thái khi đọc (đã chọn, cùng quy ước corpus); quyết định và lý do — tiêu chí đạt 3, transaction công bố có khóa; bằng chứng — tên các file test và số pass ở Step 4; hạn chế — mục "Rủi ro còn mở" ở trên). Thêm một dòng vào Nhật ký thay đổi (mục 13): `29/10/2026 — Quản trị kho luật (migration 0008, luồng nháp, công bố nguyên tử, audit, legal.corpus_changed); không tốn chi phí LLM.` Không có bảng LLM/chi phí mới (không đo model).

- [ ] **Step 6: Bàn giao cho người dùng commit tay**

In danh sách file đã tạo hoặc sửa từ mọi checkpoint, nhóm theo:
- app: `app/modules/ingestion/{admin_service,api,corpus,pipeline,ports,service}.py`, `app/modules/ingestion/domain/{lifecycle,relations}.py`, `app/infrastructure/persistence/{models,legal_repository,chunk_repository,ingestion_uow,legal_admin_uow,legal_audit_repository,legal_catalog_queries,document_registry}.py`, `app/infrastructure/storage/minio.py`, `app/workers/{consumer,corpus_events}.py`, `app/entrypoints/{schemas,errors}.py`, `app/shared/errors.py`, `app/{bootstrap,main,config}.py`, `.env.example`
- migration: `migrations/versions/0008_legal_corpus_admin.py`
- scripts: `scripts/check_legal_admin_upgrade.py`
- test: các file test ở Task 1–15, `tests/integration/conftest.py`, `tests/conftest.py`, `tests/integration/legal_admin_helpers.py`
- docs: `SCHEMA.md`, `docs/integration/{PLATFORM_INTEGRATION.md,openapi.json}`, `docs/plans/2026-10-29-legal-corpus-admin.md`, `docs/CLAUDE_HANDOFF_20261028.md`, `PROJECT_SYNC.md` (và `C:\Đồ_án\Tailieu\Báo cáo.md`, ngoài repo)

Gợi ý một commit cho cả feature (không có dòng ghi công AI):

```
feat(ai): legal corpus admin — draft ingestion, atomic publish, relations, rollback, audit

- migration 0008: review states, version review columns, one pending version per document,
  legal_documents.active_version_id (backfilled), legal_admin_audit
- uploads, new versions and POST /ai/documents ingest as staged drafts; chat reads them only after publish
- publish in one transaction with expected_active_version_id; replaces/amends/repeals applied on publish;
  replaced laws keep answering dates before their end
- reject, restore (no re-embedding), withdraw/reinstate, metadata and relation edits, draft deletion
- reviewer reads: list, detail, preview with diff, chunks with replaced_by, audit log
- legal.corpus_changed on the Redis event stream and the Spring Boot callback
- corpus CLI leaves reviewer-managed documents alone; openapi.json and PLATFORM_INTEGRATION.md updated
```

Lệnh gợi ý cho người dùng: tạo nhánh `feature/legal-corpus-admin` từ `dev`, rồi `git add <từng đường dẫn>`; không dùng `git add -A`.

- [ ] **Step 7: Checkpoint cuối.** Báo người dùng: kết quả test thật (bảng Step 4), những gì chưa chạy (migration DB thật, `../db/ai_schema.sql`), và các bước cần họ cho phép.

---

## Tự rà soát (đã làm khi viết plan, làm lại sau vòng sửa của reviewer)

**1. Độ phủ spec → task**

| Spec | Nội dung | Task |
|---|---|---|
| 1 tiêu chí 1 | Nháp không vào chat, công bố thì vào | 5, 8, 14 |
| 1 tiêu chí 2 | Thay file: chat dùng bản cũ đến khi công bố | 5, 8, 14 |
| 1 tiêu chí 3 | `replaces` đóng A (`effective_to`), quá khứ vẫn ra A, A hiển thị `superseded` | 4 (quy ước truy hồi), 8, 11, 14 |
| 1 tiêu chí 4 | Citation cũ mở được, kèm trạng thái và thay thế | 11, 14 |
| 1 tiêu chí 5 | 401/403 | 12 (unit), policy có sẵn |
| 1 ngoài phạm vi | Không đổi câu truy vấn RAG | 4 (test khóa `validity_filters`), chỗ lệch #4 |
| 3.1–3.2 | Phân quyền (dùng `require_policy`, chỗ lệch #1) | 12 |
| 4.1 | Trạng thái + check constraint | 1, 2 |
| 4.2 | Cột phiên bản, unique index một phần, `active_version_id` + backfill | 1 (migration test), 5 (ghi ở chế độ publish) |
| 4.3 | `legal_admin_audit`, chỉ thêm và đọc | 1, 7, 11 |
| 4.4 | Vòng đời | 2 (bảng, `effective_status`), 5, 8, 9 |
| 5.1 | API đọc + `status`/`validity` | 11 (trạng thái tính), 12 |
| 5.2 | API ghi, `POST /ai/documents` qua luồng nháp | 7, 8, 9, 12, 13 |
| 5.3 | Mã lỗi | Global Constraints, 2, 3, 7–9, 12 |
| 6.1 | Kiểm loại/dung lượng/hash (cả khi đồng thời), MinIO + dọn khi DB lỗi, worker `stage`, lỗi, `publish` giữ nguyên | 1, 5, 7 |
| 6.2 | `FOR UPDATE`, `expected_active_version_id`, đổi chunk, metadata, quan hệ (đích giữ `active`, chỗ lệch #4), áp lại ngày do văn bản khác khai, audit, sự kiện sau commit | 6, 8 |
| 6.3 | Từ chối (kể cả bản nháp kẹt), rollback không embed, ngừng/dùng lại, sửa ngày (cả bản nháp đang chờ), citation | 8, 9, 11 |
| 6.4 | Kiểm tra quan hệ (+ lưu lại quan hệ cũ) | 3, 7, 8, 9 |
| 7 | Thành phần code | Bản đồ file |
| 8 unit | Xác thực (thiếu/sai/hết hạn, role đọc, ADMIN, service token); bảng chuyển trạng thái; quan hệ; ngày hiệu lực; diff; test tĩnh `validity_filters` | 12; 2; 3; 2; 2; 4 |
| 8 integration 1–8 | Mới/thay file/replaces/từ chối + rollback/đồng thời + unique/audit/migration/CLI | 8+14; 8+14; 8+11+14; 9+8+14; 7+8+14; 14; 1; 5+10 |
| 8 hồi quy | Lệnh handoff + ruff, không lượt live trả phí, migration DB thật cần cho phép | 15 |
| `SCHEMA.md` | Revision 0008 | 1 |
| Spec tích hợp 6.2 | `legal.corpus_changed` qua callback (tên có dấu chấm) | 6, 13 (tài liệu) |

**2. Quét placeholder:** không có "TBD", "TODO", "tương tự Task N", "thêm validation" chung chung. Mỗi bước code có code đầy đủ; mỗi bước chạy có lệnh và kết quả mong đợi. Chỗ hướng dẫn sửa theo dòng (`SCHEMA.md`, `PLATFORM_INTEGRATION.md`, tài liệu dự án) ghi rõ nội dung cần viết.

**3. Nhất quán tên/kiểu (đã đối chiếu):**
- `LegalAdminService`: `upload`, `upload_version`, `register_stored` (Task 7); `publish`, `restore` (8); `reject`, `withdraw`, `reinstate`, `update_metadata`, `replace_relations`, `delete_draft`, `_stale`, `_fail_stale` (9); `list_documents`, `document`, `preview`, `chunks`, `audit` (11) — đúng tên route ở Task 12 và fake ở `test_legal_admin_api.py`. `__init__(..., stale_after=timedelta(minutes=30))` (Task 9) được bootstrap truyền từ `LEGAL_INGEST_STALE_MINUTES` (Task 12).
- `VersionState.created_at` (Task 7) được `_stale` dùng (Task 9).
- `LegalAdminUnitOfWork` (port, Task 7/8/9/11) khớp từng phương thức của `SqlAlchemyLegalAdminUnitOfWork`; `lock_document` luôn khóa `ADMIN_LOCK_KEY` → `hashtext(document_id)` → `FOR UPDATE`. `create_version` đổi `uq_legal_versions_file_hash` thành 409 `duplicate_file`, `uq_legal_versions_one_pending`/`uq_legal_versions_number` thành 409 `pending_version_exists`.
- `RelationRequest` / `RelationSpec` / `RelationTarget`; `validate_relations(..., existing_targets)` và `_resolve(..., existing_targets)` dùng nhất quán ở Task 3, 7, 8, 9, 12.
- `IngestionPipeline.run(..., *, mode, version_id)` và scope job `{"document_id", "version_id", "mode": "stage"}` khớp giữa Task 5 và Task 7.
- `activate_version(..., from_statuses)`: publish `("staged",)`, restore `("superseded", "archived")`; luôn kết thúc bằng `reapply_incoming_relations`.
- `effective_status` (Task 2) là nguồn duy nhất của trạng thái hiển thị: `validity_status(document, on, ended_by)` và SQL `computed_status` (Task 11) cùng quy tắc; `ended_by` ưu tiên `replaces`.
- Literal trong `schemas.py` được test so với hằng `lifecycle`; `DocumentIngestRequest.replaces: list[UUID]`.
- `validity_filters`/`build_filters` không đổi (test `test_validity_filters_still_read_only_active_chunks_of_active_documents`); bộ lọc `as_of` của danh sách dùng đúng điều kiện đó.

**4. Review Focus:** 5 mục đầu file, mỗi mục có test ở task sở hữu: Task 8 (`test_publishing_a_version_that_is_still_ingesting_is_refused`, `test_rollback_after_a_replaces_relation_keeps_the_target_ended`), Task 4 (`test_a_withdrawn_amending_document_is_ignored_by_the_amendment_traversal`, kèm `test_the_hidden_status_filter_is_a_no_op_when_every_document_is_active`), Task 9 (`test_deleting_a_draft_survives_a_missing_or_failing_object_store`), Task 10 (`test_a_reviewer_replacement_of_a_catalog_document_survives_a_corpus_rerun`, `test_a_reviewer_edit_of_a_catalog_document_is_not_reverted`, `test_a_pending_reviewer_draft_of_a_catalog_document_keeps_the_cli_away`).

**Thay đổi ở vòng sửa theo reviewer:**
- R1: đích của `replaces`/`repeals` giữ `active` + `effective_to`; `superseded`/`expired` tính khi đọc (Task 2 `effective_status`, Task 11 `ended_by`/`computed_status`/`/validity`); gỡ thay đổi `validity_filters`; gỡ cổng truy hồi khỏi script tiền điều kiện (Task 15 chỉ còn kiểm trạng thái lạ); assert Task 8, 9, 10, 11, 14 cập nhật. Chỗ lệch #4 ghi lại.
- R2: giữ bộ lọc trạng thái ẩn trong duyệt sửa đổi (chỗ lệch #13), thêm test no-op.
- R3: ghi chú tên `legal.corpus_changed` trong chỗ lệch #8.
- B1: Task 1 Step 6 sửa fixture `engine` (xóa `legal_documents CASCADE` trước `drop_all`; `DROP CONSTRAINT IF EXISTS` rồi `drop_all` vẫn hỏng vì SQLAlchemy lại phát lệnh drop).
- N1 (Task 3, 9), N2 (Task 9), N3 (Task 7), N4 (Task 8 `reapply_incoming_relations`), N5 (Task 9, chỗ lệch #14), N6 (Task 12), N7 (hằng ngày tương đối trong helpers; Task 7–11, 14), N8 (Task 10), N9 (Task 1 index + Task 7 test đồng thời), N10 (Task 12 tách thành 12 và 13; task sau đánh số lại 14, 15).

**Chỗ đã sửa trong lúc tự rà:** test xóa bản nháp lấy key mới từ storage (không dựa vào byte DOCX giống nhau); `docx_bytes` thay dòng số hiệu để mỗi văn bản có hash file khác nhau; bộ lọc quan hệ của CLI giữ hành vi cũ khi văn bản rời catalog; `test_audit_log_filters_newest_first` dùng ngày UTC; test sửa ngày hiệu lực ở Task 9 tính mọi mốc từ `START` để cửa sổ chunk luôn hợp lệ; `_reviewer_managed` xét quan hệ đến từ văn bản ngoài catalog bất kể trạng thái (đích giờ vẫn `active`).

## Chuyển sang thực thi

Plan lưu tại `docs/plans/2026-10-29-legal-corpus-admin.md`. Người dùng duyệt plan và chọn cách thực thi (subagent-driven hoặc native) trước khi bắt đầu Task 1.
