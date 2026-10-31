# Kiến trúc AI Service

AI Service được chia module theo tính năng, áp dụng dependency inversion ở các ranh giới
nghiệp vụ và tích hợp, sử dụng LangGraph để điều phối hỏi đáp. API và worker vẫn thuộc cùng
codebase, chạy bằng các lệnh hiện có. Đây là cấu trúc nội bộ của AI Service; Spring Boot,
frontend và ranh giới database AI/ERP được giữ nguyên.

Hỏi đáp thuế/kế toán có [khung tổ chức câu trả lời theo loại yêu cầu](docs/REQUEST_PROFILES_20261026.md)
trong cùng pipeline RAG và kiểm chứng. Khung này dùng lại cờ `TAX_QA_EXPLANATION_ENABLED`
(mặc định tắt), kết hợp được nhiều loại trong một câu và giữ nguyên API public.

## Bản đồ code

```text
app/
  modules/
    tax_qa/
      api.py                   HTTP boundary
      application/
        service.py             Hỏi đáp, lịch sử, duyệt, phản hồi
        ports.py               Repository, Unit of Work, workflow, LLM, retrieval
      domain/                  Quy tắc sở hữu, hiệu lực căn cứ, grounding, ranking
      retrieval.py             Hybrid retrieval, rerank và mở rộng ngữ cảnh
      workflows/
        graph.py               Các cạnh, nhánh, retry, deadline
        state.py, schemas.py   Trạng thái graph và structured output
        nodes/                 Understanding, retrieval, generation, verification, decision
    ingestion/
      api.py, service.py       Đăng ký, upload, xem trạng thái tài liệu
      ports.py, pipeline.py    Hợp đồng IO và điều phối nhập tài liệu
      domain/                  Làm sạch, phân tích cấu trúc và chia chunk
      extract.py               Đọc PDF/DOCX/HTML
      catalog.py, corpus.py    Công cụ quản trị kho tài liệu
    tax_alert/                 API và bộ khung cảnh báo thuế
    forecasting/              API và bộ khung dự báo
  infrastructure/
    persistence/               ORM, repository, transaction, truy vấn pgvector
    llm/                       Gateway, embedding, reranker
    messaging/                 Job lifecycle, Redis Streams, sự kiện tài liệu
    storage/                   MinIO
    erp/                       Bộ đọc ERP bằng tài khoản chỉ đọc
  entrypoints/                 DTO HTTP, ánh xạ lỗi, API quản trị và jobs
  shared/                      Lỗi ứng dụng, trace records và port dùng chung
  bootstrap.py                 Composition root và FastAPI dependency providers
  main.py                      Đăng ký router, auth và error handler
  workers/                     Redis consumer và callback Spring Boot
  prompts/                     Các tệp prompt có phiên bản hiện có
```

## Quy tắc phụ thuộc

Lịch sử nội bộ giữ cả câu trả lời và trường `clarification` của trợ lý, kể cả các trao đổi cũ đã lưu.
Lựa chọn loại hình được người dùng xác nhận được lưu vào hồ sơ phiên qua use case hiện có;
không suy ra loại hình từ ngành nghề hay từ truy vấn LLM viết lại. Khi người dùng trả lời câu
hỏi làm rõ, bỏ tiền kiểm hỏi thiếu dữ kiện lần nữa và chuyển cho generator có đầy đủ lịch sử/
nguồn; validation và kiểm chứng trích dẫn vẫn chạy. Generator có thể hỏi dữ kiện quyết định
khác nhưng không được hỏi lại loại hình đã rõ hoặc hỏi `details` chung chung. Nếu không có
căn cứ thì báo thiếu nguồn/chuyển chuyên gia. JEV vẫn phân luồng, rerank và kiểm chứng; nó không
được tự coi thiếu nguồn luật là thiếu dữ kiện người dùng.

`entrypoints/lifespan.py` warmup embedder dùng chung trước khi API nhận request. `/health` là
liveness, `/ready` chỉ báo readiness của embedding. Truy hồi giữ nguyên kho vector, tái dùng
vector query viết lại trong cùng request và ghi timer embedding/SQL/rerank/expand, kể cả khi
deadline hủy request. Không có re-chunk hay tái nạp dữ liệu trong các bước này.

- Domain chứa quy tắc và dữ liệu, độc lập với FastAPI, SQLAlchemy, Redis và SDK model.
- Application, retrieval orchestration và các node gọi port; implementation được nối tại `bootstrap.py`.
- Infrastructure triển khai port và ánh xạ ORM sang record. Repository chat không commit;
  use case gọi `UnitOfWork.commit()` tại ranh giới giao dịch. Session chưa commit được rollback khi đóng.
- API tiếp nhận DTO, gọi use case và trả response. `entrypoints/errors.py` ánh xạ lỗi ứng dụng
  sang mã HTTP và giữ cấu trúc `{"detail": ...}`.
- Module tính năng không import lẫn nhau. Taxonomy dùng chung tại `app/tax_codes.py`.
- Code canonical không import qua các đường dẫn tương thích cũ.

Áp dụng Clean có chọn lọc: LangGraph và Pydantic vẫn được dùng trong workflow; bộ đọc file,
catalog và công cụ batch `ingestion/corpus.py` thực hiện IO. Riêng `corpus.py` tiếp tục điều phối
SQL cho thao tác quản trị offline; nó không được gọi từ domain, chat application hoặc graph.
API quản trị usage và vòng đời job cũng là các boundary vận hành. Chưa tạo thêm tầng abstraction
cho từng thao tác quản trị này.

Các quy tắc import được kiểm tra trong `tests/unit/test_architecture.py`.

## Luồng hỏi đáp

1. API gọi `ChatService.ask()`.
2. Use case mở Unit of Work, lấy phiên và lịch sử, kiểm tra chủ sở hữu, commit và đóng session.
3. Workflow chạy ngoài transaction database của chat. Graph bắt đầu bằng router ngữ nghĩa:
   JEV khi bật, LLM với `intent_classify.v3` khi tắt JEV; cả hai nhận câu gốc và lịch sử.
   Intent `conversation` đi vào `workflows/conversation.py`, gọi LLM bằng `conversation.v2`
   để tạo câu trả lời theo vai trò/khả năng thực tế. Không dùng regex hoặc kho câu chào dựng sẵn.
   Câu nghiệp vụ, kể cả kèm lời chào hoặc bổ sung dữ kiện ngắn, đi vào RAG và các gate hiện có.
   Hỏi về khả năng thao tác khác với yêu cầu thực hiện/hướng dẫn một thao tác cụ thể.
   Nếu model giao tiếp nhận ra router chuyển nhầm, schema cho phép trả lại nhánh nghiệp vụ;
   bản nháp bị giữ lại, không gửi kết luận chưa có nguồn tới người dùng. Nhãn nguồn giả `[C1]`
   trong câu giao tiếp bị schema từ chối. Đây không phải bảo đảm phát hiện mọi sai ngữ nghĩa.
   Retrieval có transaction đọc riêng qua chunk repository.
4. Use case mở Unit of Work mới để lưu hội thoại, citations, trạng thái chờ chuyên gia và trace.
5. Expert review và feedback thực hiện trong transaction có khóa các bản ghi liên quan.

Route `conversation` dùng `MODEL_ANSWER` và fallback tương ứng, timeout20s, có trace
`generate_conversation` với model/token/chi phí. Khi JEV bật, một lượt xã giao cần JEV router
và LLM sinh câu, không gọi retrieval. Khi tắt JEV, LLM intent thay router này. Lỗi router/sinh
câu trả về `router_unavailable`/`conversation_unavailable`, không đoán bằng từ khóa hoặc giả
thành công bằng câu chào cố định. Các thông báo lỗi, từ chối phạm vi và hỏi dữ kiện theo chính
sách hiện có vẫn có thể cố định. Không thêm quyền ghi ERP, schema DB hoặc endpoint mới.

`RetrievalService` phụ thuộc `ChunkRepository`. `PgVectorChunkRepository` thực hiện vector/full-text
search và ánh xạ passage. RRF, cosine gate và reranker fallback giữ hành vi hiện có.
Lỗi SQLAlchemy được adapter chuyển thành `RetrievalError` để graph không phụ thuộc driver database.

Sau đợt rà soát 23/10, `ChunkRepository` thêm `legal_companions(chunks, on_date)` và parent lookup
nhận cùng ngày áp dụng. Adapter đọc quan hệ sửa đổi và clause trong database; quy tắc chọn phạm vi
thuần Python nằm ở `domain/amendments.py`. Service dự trữ ngân sách cho các khoản sửa đổi trước
khi mở rộng điều cha. Thiếu clause, không giải quyết được quan hệ thay thế/bãi bỏ, chu trình hoặc
vượt ngân sách sẽ trả `IncompleteLegalContext`; graph dừng trước LLM và chuyển chuyên gia.

Checker `citation_support.v5` đối chiếu cả nguồn chưa được trả lời dẫn, nhận bằng chứng mâu thuẫn
theo claim ID/label/quote. Code kiểm tra ID và quote có thật, yêu cầu sửa lại một lần rồi loại phần
không được hỗ trợ nếu vẫn lỗi. Đây vẫn là kiểm tra ngữ nghĩa bằng LLM; không bảo đảm phát hiện
mọi suy luận sai hoặc văn bản sửa đổi chưa có trong metadata. Điều khoản chưa rõ phạm vi được
giữ lại, vì vậy có thể tăng từ chối an toàn khi hết ngân sách. Không thay ngưỡng cosine theo test.

Answer v4 và checker v5 phân biệt mốc hóa đơn/thu tiền với bàn giao hoặc hoàn thành công việc.
Checker có thể trả `unresolved_conditions` gồm claim ID, label, quote nguồn, mã dữ kiện và hai
nhánh kết luận. Code kiểm tra bằng chứng trước khi dùng mã để hỏi lại bằng câu dựng sẵn. Sau một
lần thử lại, điều kiện còn thiếu phải được hỏi rõ hoặc kết luận bị giữ lại để chuyên gia xem;
không khôi phục bản nháp thiếu ngoại lệ và chỉ thêm cảnh báo. Câu trả lời nêu đủ nhánh hoặc đã có
dữ kiện xác nhận vẫn có thể được trả bình thường. Nhận diện điều kiện thiếu vẫn phụ thuộc LLM.

## Lớp JEV tùy chọn

`application/jev_guard.py` nhận decision client qua protocol; SDK chỉ nằm ở adapter
`infrastructure/llm/typesafe.py`. `TaxQADeps.jev` là phụ thuộc tùy chọn. Bootstrap chỉ tạo guard khi
`ENABLE_JEV=true`; baseline giữ mặc định false. Workflow decorator thay phân luồng/rerank và thêm
kiểm chứng nhận định, giữ các kiểm tra quote/ngữ nghĩa/hiệu lực hiện có. Các câu hỏi Choice/Noul/Score
và ngưỡng thuộc source được khóa cho thực nghiệm; không coi threshold là xác suất đúng đã hiệu chỉnh.

Hỏi thiếu dữ kiện được xác nhận sau retrieval với label nguồn và enum; không hiển thị lời tự do từ
provider. Error/timeout không được âm thầm chuyển thành baseline. Adapter dùng `OPENROUTER_API_KEY`
hiện có, base URL `https://openrouter.ai/api`, pin `jev-1.14`; không cần khóa TypeSafe riêng.
Ưu tiên billed `usage.cost` trong raw response, rồi mới ước lượng từ token theo giá cấu hình và ghi rõ
cơ sở tính. Thiếu usage thì `cost_known=false`, không cộng thành 0 USD; runner dừng trước câu kế tiếp.
Default off đã được regression. Một smoke gateway trước yêu cầu dừng không chứng minh chất lượng JEV.
RAGAS chỉ nằm trong CLI đánh giá, chấm context đã lưu; không tham gia runtime chat. Code hỗ trợ đủ
50 câu ở hai mode, resume judge và báo cáo kiểm soát cùng source/corpus/model/prompt.
Hiện dừng mọi API trả phí theo người dùng; xem `tests/eval/artifacts/EVALUATION_REPORT.md` và
`tests/eval/artifacts/MEASUREMENT_PLAN_OPENROUTER_20261024.md` để phân biệt code đã xong và phép đo còn lại.

## Luồng nhập tài liệu

`DocumentService` nhận đăng ký/upload qua `DocumentRegistry` và `ObjectStorage`. Registry tạo
job theo vòng đời cũ. Worker gọi pipeline; pipeline dùng `IngestionUnitOfWork` để thay chunk,
áp metadata và supersede nguyên tử, rồi publish sự kiện sau commit. Nếu re-ingestion lỗi,
chunk và metadata cũ tiếp tục được giữ; transaction riêng ghi mã lỗi.

Việc commit job rồi publish Redis và việc phát sự kiện tài liệu vẫn giữ chính sách hiện có.
Sự kiện tài liệu là best effort; đợt refactor này không thêm transactional outbox hoặc thay đổi
cam kết giao nhận message.

## Tương thích và cách mở rộng

Các đường dẫn `app/api`, `app/services`, `app/graphs`, `app/repositories`, `app/models`, `app/db.py`,
`app/dependencies.py`, `app/storage.py`, `app/redis_client.py`, `app/tools/erp_data.py` được giữ
để script/test cũ chạy tiếp. Phần lớn là alias của module canonical nên exception identity,
monkeypatch và FastAPI dependency override vẫn dùng chung đối tượng.

Ba constructor cũ có adapter riêng:

- `app.services.chat.ChatService(session_factory, deps)` giữ cả lỗi `HTTPException` cho caller cũ.
  Application service mới nhận Unit of Work factory, workflow và số lượt lịch sử.
- `app.services.retrieval.RetrievalService(session_factory, ...)` nối pgvector repository;
  service canonical nhận `ChunkRepository`.
- `app.services.ingestion.pipeline.IngestionPipeline(session_factory, ..., redis, settings)`
  nối Unit of Work và event publisher; pipeline canonical nhận các port đó trực tiếp.

Code mới import từ `app.modules`, `app.infrastructure` hoặc dùng provider tại `app.bootstrap`.
Khi sửa logic, sửa implementation canonical. Không thêm nghiệp vụ vào các alias cũ.

Script đánh giá vẫn có thể đặt `nodes.ANSWER_PROMPT_VERSION` trước khi tạo graph.
Phiên bản được chụp khi khởi tạo mỗi workflow; các workflow đang chạy không bị ảnh hưởng bởi
lần đổi sau. Code mới có thể truyền `TaxQADeps(..., prompts=PromptVersions(answer="v2"))`.
Tệp prompt, tập golden, context đóng băng và kết quả đánh giá cũ không được viết lại.
Manifest hash mã nguồn thay đổi khi refactor; tiếp tục dùng tag mới cho một lượt đánh giá mới.

Cảnh báo thuế và dự báo tiếp tục có trạng thái chức năng như trước: worker chưa triển khai
vẫn báo `HANDLER_NOT_IMPLEMENTED`. Thay đổi cấu trúc không bổ sung nghiệp vụ cho hai luồng này.

## Bổ sung sau kiểm tra offline 24/10/2026

Truy hồi vẫn dùng chunk và metadata hiện có. Repository dành một phần pool cho từng cụm từ khóa;
service xét tối đa 20 ứng viên và giữ cụm hành động pháp lý tường minh qua bước chọn cuối.
Điểm cosine, điểm cross-encoder và thứ tự chọn được giữ riêng. Khi cả Điều không vừa ngân sách,
context có thể bổ sung Khoản đầu tiên còn hiệu lực của cùng Điều vào phần dung lượng còn lại;
không loại seed hay nguồn sửa đổi bắt buộc để lấy chỗ. Đây là mở rộng context lúc hỏi, không phải chunk lại.

`domain/applicability.py` bổ sung hai kiểm tra hẹp cho kết luận áp trực tiếp cho người hỏi:
loại hình kinh doanh khi quote chỉ dành cho hộ/cá nhân kinh doanh, và mục đích dùng tài sản khi
nguồn nêu ngoại lệ theo cách dùng. Thiếu dữ kiện dẫn đến retry/hỏi lại; dữ kiện đã biết trái nguồn
dẫn đến không đủ căn cứ. Kiểm tra này không thay thế thẩm định toàn bộ nội dung pháp lý.

`tests/eval/reference_policy.py` khóa mẫu số theo giao khoảng hiệu lực văn bản và Khoản tại ngày hỏi.
Nguồn ngoài khoảng được lưu riêng; nguồn thiếu, nhãn thuế hoặc embedding không được dùng để giảm mẫu số.
Legacy metrics và bộ vàng được giữ. Hai mode đối chứng phải có cùng policy, source và cấu hình.

Embedding và reranker cục bộ dùng chung khóa thực thi để tránh chồng lấn tác vụ native khi timeout.
`RERANKER_DEVICE` cho phép chọn CPU/GPU độc lập. Máy dev hiện ghim hai model vào CPU sau các lượt
GPU không hoàn tất; GPU FP16 vẫn là lựa chọn cấu hình, chưa được chứng nhận ổn định trên máy này.
Timeout trả quyền điều khiển nhưng không thể dừng kernel native đang chạy; tác vụ sau phải đợi khóa.

## Kiểm tra

```powershell
.venv/Scripts/python.exe -m pytest tests/unit -q
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m ruff check .
```

Integration test dùng database `ai_test` riêng và fake LLM/embedding/Redis/MinIO; fixture sẽ
drop/recreate các bảng trong database test. Không trỏ `TEST_DATABASE_URL` vào database có dữ liệu thật.
Đợt refactor không thay model/schema, migration, cấu hình model, prompt hoặc HTTP contract.
