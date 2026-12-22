# SmallBiz Manager

Hệ thống quản lý cho doanh nghiệp nhỏ (bán hàng, kho, nhập hàng, nhân sự, chấm công, bảng lương, thanh toán QR) kèm
Trợ lý AI về thuế: hỏi đáp có căn cứ pháp lý, quét cảnh báo thuế suất sản phẩm, nhập sản phẩm từ file.

| Thư mục | Nội dung |
|---|---|
| `backend/` | Spring Boot 3, Java 21: API nghiệp vụ, đăng nhập JWT, proxy `/api/ai/**` sang AI Service |
| `frontend/` | React + TypeScript + Vite, giao diện web |
| `AI_service/` | Python 3.12, FastAPI + LangGraph: Trợ lý thuế, kho văn bản luật, quét cảnh báo thuế, worker nền |
| `db/` | `init.sql` (schema ERP), `seed.sql` (dữ liệu demo quý 4/2026), `migrations/` (chạy sau seed) |
| `api-specs/` | Đặc tả OpenAPI của từng nhóm API backend |
| `attendance-inbox/` | File CSV chấm công mẫu để nhập ở trang Chấm công |
| `docker-compose.yml` | Chạy toàn bộ hệ thống |
| `.env.example` | Mẫu cấu hình duy nhất cho cả dự án |

## 1. Chạy toàn bộ bằng Docker Compose (khuyên dùng)

Cần Docker Desktop (hoặc Docker Engine + Compose v2), RAM trống khoảng 8 GB (AI nạp model bge-m3 và bge-reranker trên CPU).

```bash
cp .env.example .env        # rồi điền các biến ở mục 3 (ít nhất các ô đang để trống ở nhóm 1 và 2)
docker compose up -d --build
docker compose ps           # chờ ai-service "healthy" (lần đầu vài phút: tải model, khôi phục kho luật)
```

| Dịch vụ | Địa chỉ trên máy |
|---|---|
| Giao diện web | http://localhost:3000 |
| Backend API | http://localhost:8080/api |
| PostgreSQL ERP | localhost:5433 (DB `POSTGRES_DB`) |
| MinIO console | http://localhost:9001 |
| AI Service | chỉ trong mạng Docker (`ai-service:8000`), gọi qua backend `/api/ai/...` |

Lần đầu tạo volume, Postgres tự chạy `db/init.sql`, `db/seed.sql` rồi `db/migrations/002…007`. Muốn nạp lại seed từ
đầu: `docker compose down -v` (xóa hết dữ liệu) rồi `up` lại. AI có DB riêng (`ai-postgres`) khôi phục từ
`AI_service/deploy/database/ai.sql.gz` (kho 280 văn bản luật đã chia đoạn và embed); `ai-init` chạy một lần để tạo
tài khoản chỉ đọc `ai_reader` trên DB ERP, chạy migration AI và chuẩn bị model.

### Tài khoản demo (seed)

Mật khẩu chung: `123456`. Đổi ngay nếu đưa hệ thống ra ngoài mạng.

| Tài khoản | Vai trò |
|---|---|
| `nhankien` | Chủ doanh nghiệp (OWNER) |
| `admin` | Quản trị viên |
| `ketoan01` | Kế toán |
| `hr01` | Nhân sự |
| `banhang01`, `banhang02` | Nhân viên bán hàng |
| `khovu01`, `khovu02` | Nhân viên kho |
| `taxreview01` | Người duyệt kho luật thuế |

Dữ liệu seed: công ty kê khai thuế GTGT theo phương pháp khấu trừ; hóa đơn từ 01/10 đến 22/12/2026; chấm công tháng
10–11 có sẵn, tháng 12 nhập bằng file `attendance-inbox/cham-cong-mau-2026-12.csv` ở trang Chấm công.

## 2. Chạy từng phần khi phát triển

Có thể để hạ tầng trong Docker (`docker compose up -d postgres redis minio`) và chạy code ngoài Docker.

**Backend** (JDK 21):

```bash
cd backend
./mvnw spring-boot:run          # Windows: mvnw.cmd spring-boot:run
./mvnw test                     # chạy test
```

`application.yaml` tự đọc `../.env`. Chạy ngoài Docker thì đặt `DB_URL=jdbc:postgresql://localhost:5433/<POSTGRES_DB>`
cùng `DB_USERNAME`/`DB_PASSWORD` (mục 3.3).

**Frontend** (Node 20+):

```bash
cd frontend
npm ci
npm run dev                     # http://localhost:5173
npm test                        # vitest
npm run build                   # kiểm tra kiểu (tsc) rồi build
```

**AI Service** (Python 3.12, [uv](https://docs.astral.sh/uv/)):

```bash
cd AI_service
uv sync
uv run alembic upgrade head                                 # schema DB `ai`
uv run uvicorn app.main:app --port 8000                     # API
uv run python -m app.workers.consumer                       # worker nền (quét thuế, nạp văn bản)
uv run pytest tests/unit                                    # test, không gọi model
```

Chạy ngoài Docker, AI cần `DATABASE_URL` (DB `ai`), `ERP_READ_DATABASE_URL` (đọc DB ERP), `REDIS_URL` và
`OPENROUTER_API_KEY` (mục 3.4). Embedding chạy trên máy: lần đầu đặt `LOCAL_EMBEDDING_FILES_ONLY=false` để tải
BAAI/bge-m3 và bge-reranker-v2-m3 về bộ nhớ đệm Hugging Face.

## 3. Biến cấu hình trong `.env.example`

Một file `.env` ở gốc dùng cho cả Docker Compose, backend, AI và frontend. Biến môi trường thật của shell luôn thắng
giá trị trong file. Không commit `.env`. Các ô `(bí mật)` phải tự đặt giá trị riêng, không dùng giá trị mẫu.

### 3.1 Dùng chung backend và AI

| Biến | Ý nghĩa |
|---|---|
| `INTERNAL_JWT_SECRET` | (bí mật) Khóa HS256, ít nhất 32 byte. Backend ký JWT nội bộ khi gọi AI, AI kiểm bằng cùng khóa |
| `OPENROUTER_API_KEY` | (bí mật) Khóa OpenRouter cho mọi model ngôn ngữ của AI. Để trống thì chat, quét thuế, đọc ảnh không chạy |

### 3.2 Hạ tầng khi chạy bằng Docker Compose

| Biến | Ý nghĩa |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | DB ERP của backend. Mật khẩu là bí mật. Giữ nguyên nếu volume cũ đã có dữ liệu |
| `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` | Tài khoản MinIO (lưu file đính kèm, ảnh sản phẩm, văn bản luật). Mật khẩu là bí mật |
| `MINIO_PUBLIC_ENDPOINT` | Địa chỉ trình duyệt dùng để mở file MinIO (link tải ký sẵn) |
| `MINIO_BUCKET` | Bucket file đính kèm của backend |
| `JWT_SECRET` | (bí mật) Khóa ký token đăng nhập của người dùng |
| `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD` | Máy chủ SMTP gửi mail tài khoản (mật khẩu khi tạo hoặc đặt lại tài khoản nhân viên). Mật khẩu là bí mật |
| `SEPAY_WEBHOOK_SECRET` | (bí mật) Secret HMAC-SHA256 của webhook SePay. Phải trùng secret khai trên my.sepay.vn; webhook gửi tới `https://<tên miền>/api/webhooks/payments` |
| `AI_APP_ENV` | Môi trường của AI trong Docker (`production`) |
| `AI_POSTGRES_PASSWORD` | (bí mật) Mật khẩu tài khoản `ai_service` của DB `ai` |
| `AI_READER_PASSWORD` | (bí mật) Mật khẩu tài khoản chỉ đọc `ai_reader` mà AI dùng để đọc DB ERP |
| `AI_CALLBACK_JWT_SECRET` | (bí mật) Khóa AI ký callback gửi về backend. Để trống thì dùng `INTERNAL_JWT_SECRET` |
| `AI_MODEL_ANSWER` | Model viết câu trả lời của Trợ lý trong Docker |

Cờ tính năng của AI trong Docker: Compose đọc `AI_<TÊN>` trước, không có thì đọc `<TÊN>` ở mục 3.4. Một dòng ở 3.4
áp cho cả hai cách chạy.

### 3.3 Backend chạy ngoài Docker (để trống thì dùng mặc định trong `application.yaml`)

| Biến | Ý nghĩa |
|---|---|
| `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` | Kết nối Postgres ERP |
| `REDIS_HOST`, `REDIS_PORT` | Redis (cache dashboard, danh sách token đã đăng xuất, sinh mã chứng từ) |
| `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` | MinIO |
| `AI_BASE_URL` | Địa chỉ AI Service, mặc định `http://localhost:8000` |
| `AI_PRODUCT_IMPORT_ENABLED` | Nhập sản phẩm có AI ghép cột và đọc Word/PDF/ảnh (mặc định bật) |

### 3.4 AI Service chạy ngoài Docker

**Ứng dụng, xác thực**

| Biến | Ý nghĩa |
|---|---|
| `APP_NAME`, `APP_ENV` | Tên và môi trường (`development`/`production`) |
| `INTERNAL_JWT_ISSUER`, `CALLBACK_JWT_AUDIENCE` | Bên phát và bên nhận của JWT nội bộ, giữ `spring-boot` |
| `SPRING_BOOT_CALLBACK_URL` | Nơi AI gửi kết quả job về backend |

**Cơ sở dữ liệu, hàng đợi, lưu trữ**

| Biến | Ý nghĩa |
|---|---|
| `DATABASE_URL` | DB riêng `ai` (kho luật, hội thoại, cảnh báo) |
| `ERP_READ_DATABASE_URL` | Đọc DB ERP bằng tài khoản `ai_reader` (doanh thu, sản phẩm, lương) |
| `REDIS_URL` | Redis của AI (hàng đợi job, cache embedding) |
| `REDIS_CONNECT_TIMEOUT_S`, `REDIS_COMMAND_TIMEOUT_S` | Chờ tối đa khi Redis chậm, quá thì báo lỗi ngay |
| `JOBS_STREAM`, `EVENTS_STREAM`, `CONSUMER_GROUP` | Tên Redis Stream của job, sự kiện và nhóm worker |
| `JOB_CLAIM_IDLE_MS` | Job treo quá thời gian này (ms) thì worker khác nhận lại |
| `AI_MINIO_ENDPOINT`, `AI_MINIO_ACCESS_KEY`, `AI_MINIO_SECRET_KEY`, `AI_MINIO_SECURE`, `AI_MINIO_BUCKET` | MinIO chứa file văn bản luật (tách tên với MinIO của backend) |
| `LEGAL_UPLOAD_MAX_BYTES` | Dung lượng tối đa một file văn bản tải lên (mặc định 20 MB) |
| `LEGAL_INGEST_STALE_MINUTES` | Lần nạp văn bản treo quá số phút này thì coi là lỗi |

**Model ngôn ngữ (OpenRouter)**

| Biến | Ý nghĩa |
|---|---|
| `LLM_PROVIDER`, `LLM_BASE_URL` | Nhà cung cấp và địa chỉ API (OpenRouter) |
| `OPENROUTER_SITE_URL`, `OPENROUTER_APP_TITLE` | Thông tin ứng dụng gửi kèm request OpenRouter |
| `LLM_MAX_RETRIES` | Số lần thử lại khi model lỗi |
| `MODEL_ANSWER`, `MODEL_VISION`, `MODEL_VISION_FALLBACK`, `MODEL_FALLBACK_LITE` (đang là chú thích) | Ghi đè model theo từng bước; để trống dùng mặc định đã đo trong `AI_service/app/config.py` |

**Tìm kiếm văn bản luật (RAG)**

| Biến | Ý nghĩa |
|---|---|
| `EMBEDDING_PROVIDER`, `LOCAL_EMBEDDING_MODEL` | Embedding chạy trên máy bằng BAAI/bge-m3 |
| `EMBEDDING_DEVICE`, `RERANKER_DEVICE` | `auto`/`cpu`/`cuda` |
| `LOCAL_EMBEDDING_MAX_LENGTH`, `LOCAL_EMBEDDING_BATCH_SIZE`, `EMBEDDING_BATCH_SIZE` | Độ dài tối đa và cỡ lô khi embed |
| `LOCAL_EMBEDDING_FILES_ONLY` | `true`: chỉ dùng model đã có trong bộ đệm, không tải mạng |
| `EMBEDDING_WARMUP_ON_STARTUP`, `EMBEDDING_WARMUP_TIMEOUT_SECONDS` | Nạp sẵn model lúc khởi động và thời gian chờ tối đa |
| `CONNECTION_WARMUP_ON_STARTUP` | Mở sẵn kết nối OpenRouter và DB lúc khởi động |
| `EMBEDDING_DIM` | Số chiều vector (1024, phải khớp kho đã embed) |
| `RERANKER_ENABLED`, `RERANKER_MODEL`, `RERANK_CANDIDATES`, `RERANK_TIMEOUT_S` | Xếp hạng lại bằng bge-reranker trên máy |
| `ENABLE_JEV`, `JEV_BASE_URL`, `JEV_MODEL`, `JEV_RERANK_CANDIDATES`, `JEV_CLAIM_NOUL_THRESHOLD` | Xếp hạng đoạn luật bằng dịch vụ JEV qua OpenRouter (nhanh hơn bge-reranker trên CPU) |
| `JEV_FALLBACK_LOCAL_RERANK` | JEV lỗi thì có quay về bge-reranker trên máy không |
| `RELEVANCE_THRESHOLD` | Điểm liên quan tối thiểu để dùng một đoạn luật |
| `ESCALATION_CONFIDENCE` | Độ tin cậy dưới mức này thì câu hỏi được chuyển người duyệt |
| `RRF_K`, `RETRIEVE_TOP_K`, `RERANK_TOP_K` | Tham số trộn kết quả tìm từ khóa + vector, số đoạn lấy về và số đoạn giữ lại |
| `MAX_CONTEXT_TOKENS` | Giới hạn token đoạn luật đưa vào model |
| `CHUNK_MIN_TOKENS`, `CHUNK_MAX_TOKENS` | Cỡ đoạn khi chia văn bản mới nạp |
| `HISTORY_MAX_TURNS` | Số lượt hội thoại gần nhất đưa vào ngữ cảnh |

**Trợ lý thuế (`TAX_QA_*`)**: các cờ bật từng bước của luồng hỏi đáp; giá trị trong `.env.example` là cấu hình đã đo
(Báo cáo 9.x), nên giữ nguyên.

| Biến | Ý nghĩa |
|---|---|
| `TAX_QA_EXPLANATION_ENABLED` … `TAX_QA_AGENT_ANSWER_ENABLED` | Giải thích, đối chiếu từng nhận định với nguồn, nhớ hội thoại, tách câu hỏi nhiều ý, ca chuyên gia, tối ưu độ trễ, hỏi lại khi thiếu thông tin, agent trả lời |
| `TAX_QA_VAT_RULES_ENABLED` | Tầng luật thuế suất GTGT tính bằng code |
| `TAX_QA_CIT_CALCULATOR_ENABLED`, `TAX_QA_CIT_ERP_REVENUE_ENABLED`, `TAX_QA_CIT_INCOME_PARTS_ENABLED`, `TAX_QA_CIT_ERP_COSTS_ENABLED` | Tính thuế TNDN: dùng doanh thu, giá vốn, lương lấy từ ERP |
| `TAX_QA_PERIOD_TAX_ENABLED` | Tính thuế GTGT, TNCN của một kỳ từ ERP |
| `TAX_QA_BUSINESS_DATA_ENABLED` | Trả lời số liệu cửa hàng (bán hàng, tồn kho, nhập hàng, công nợ) theo quyền người hỏi |
| `TAX_QA_AGENT_PROMPT_VERSION` | Phiên bản prompt agent (`v10`) |
| `TAX_QA_CONVERSATION_FAST_PATH_ENABLED`, `TAX_QA_CONVERSATION_STREAM_ENABLED`, `TAX_QA_CONVERSATION_REPLY_PROMPT_VERSION` | Câu xã giao trả lời nhanh, chạy chữ dần |
| `TAX_QA_AGENT_TOOLS` | Công cụ agent được dùng: tìm luật, đọc điều, tìm web, đề xuất đổi thuế suất sản phẩm / hồ sơ thuế |
| `TAX_QA_AGENT_ACTION_CHECK`, `TAX_QA_AGENT_ACTION_CHECK_PROMPT_VERSION` | Bước kiểm xem câu trả lời có cần đề xuất đổi dữ liệu không |
| `TAX_QA_AGENT_TAX_SCOPE`, `TAX_QA_AGENT_TAX_SCOPE_PROMPT_VERSION`, `TAX_QA_AGENT_TAX_SCOPE_LAW_WORDS` | Xác định trước câu hỏi chạm những loại thuế nào và tìm theo chữ luật |
| `TAX_QA_AGENT_CASE_SOURCES` | Ca chuyên gia mang theo đoạn luật đã dẫn |
| `TAX_QA_REWRITE_LEGAL_QUERY` | Viết thêm câu tìm theo ngôn ngữ luật |
| `TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES` | Dùng bản prompt đã bỏ ví dụ chép từ bộ câu đo |
| `TAX_QA_BLOCK_UNLISTED_TAX`, `TAX_QA_AGENT_WEB_FOR_UNCLASSIFIED_TAX`, `TAX_QA_AGENT_WEB_ON_PROVINCIAL_RULE`, `TAX_QA_WEB_SEARCH_ON_REQUEST` | Xử lý loại thuế kho chưa có và khi nào được tìm web |
| `TAX_QA_RETRIEVAL_CONCURRENCY` | Số lượt tìm luật chạy song song |

**Tìm web (Tavily)**

| Biến | Ý nghĩa |
|---|---|
| `TAVILY_API_KEY` | (bí mật) Khóa Tavily; trống thì tắt tìm web |
| `WEB_SEARCH_DOMAINS` | Chỉ tìm trong các tên miền này (cổng pháp luật nhà nước và trang tổng hợp) |
| `WEB_SEARCH_SECONDARY_DOMAINS` | Tên miền được ghi là "trang tổng hợp" bên cạnh nguồn |
| `WEB_SEARCH_MAX_RESULTS`, `WEB_SEARCH_TIMEOUT_S`, `WEB_SEARCH_MAX_CALLS_PER_TURN` | Giới hạn kết quả, thời gian chờ, số lần tìm mỗi lượt |

**Hành động có xác nhận, chat**

| Biến | Ý nghĩa |
|---|---|
| `AGENT_ACTION_ROLES` | Vai trò được xác nhận từng loại đề xuất; phải khớp `ai.actions.roles` của backend |
| `AGENT_ACTION_TTL_MINUTES`, `AGENT_ACTION_UNDO_HOURS`, `AGENT_ACTION_MAX_PER_TURN`, `AGENT_ACTION_CLAIM_LEASE_S` | Hạn của thẻ đề xuất, thời gian được hoàn tác, số đề xuất mỗi lượt, khóa khi đang thực hiện |
| `CHAT_STREAM_ENABLED` | Gửi tiến trình và câu trả lời dần qua `/ai/chat/stream` |
| `CHAT_FILES_ENABLED` | Cho hỏi về file đính kèm trong chat |

**Theo dõi (LangSmith, tùy chọn)**

| Biến | Ý nghĩa |
|---|---|
| `LANGSMITH_TRACING` | Bật gửi vết chạy lên LangSmith (mặc định tắt) |
| `LANGSMITH_API_KEY` | (bí mật) Khóa LangSmith |
| `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT` | Tên project và địa chỉ máy chủ |
| `LANGSMITH_HIDE_INPUTS`, `LANGSMITH_HIDE_OUTPUTS` | `true` thì không gửi nội dung prompt/câu trả lời, chỉ gửi cây run và thời gian |

**Quét cảnh báo thuế, biến dự phòng**

| Biến | Ý nghĩa |
|---|---|
| `TAX_ALERT_SCAN_ENABLED` | Worker nhận job quét cảnh báo thuế (nút Quét ở trang Cảnh báo thuế) |
| `CLASSIFY_BATCH_SIZE`, `SLOW_MOVING_DAYS`, `SAFETY_STOCK_FACTOR`, `MIN_MARGIN_PERCENT` | Dành cho phân tích tồn kho chưa làm: có trong `config.py` nhưng hiện không code nào đọc, đổi giá trị không có tác dụng |

### 3.5 Frontend

| Biến | Ý nghĩa |
|---|---|
| `VITE_BACKEND_URL` | Địa chỉ API backend trình duyệt gọi. Biến `VITE_*` lộ ra trình duyệt, không đặt bí mật ở đây |
| `CORS_ALLOWED_ORIGINS` | Tên miền giao diện được backend cho phép gọi API (cách nhau bằng dấu phẩy). Server thật phải có tên miền trang web |
