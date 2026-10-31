# Bàn giao cho Claude — chatbot thuế/kế toán cho doanh nghiệp siêu thị

Ngày chốt: **28/10/2026**. Thư mục làm việc: `C:\Đồ_án\final_project_ptit\AI_service`. Nhánh hiện tại: **`feature/ai`**.

Tài liệu này ưu tiên trạng thái và các task hiện tại. Những báo cáo ngày 26–27/10 là bằng chứng lịch sử; cấu hình, số test và kết quả trong các báo cáo đó không tự trở thành kết quả của phiên bản mới nhất.

## 1. Đích đến và nguyên tắc tiếp quản

Người dùng đang xây chatbot cho platform quản lý doanh nghiệp, trước mắt phục vụ **siêu thị/tạp hóa bán nhiều nhóm hàng**. Có hai task nghiệp vụ chính:

1. **Hỏi đáp thuế/kế toán và thuế của sản phẩm doanh nghiệp**: nhận diện sản phẩm platform, xác định đúng tình huống, tra cứu nguồn nhà nước tại ngày áp dụng, trả lời có trích dẫn; hỏi làm rõ khi thiếu dữ kiện, từ chối ngoài phạm vi.
2. **Thuế thu nhập doanh nghiệp (TNDN)**: xác định mức thuế, giải thích căn cứ và hướng dẫn công thức; khi đủ dữ kiện thì ước tính số tiền. Phải phân biệt doanh thu để xét mức với thu nhập tính thuế để tính tiền.

Trò chuyện nối tiếp, phân loại yêu cầu, kiểm chứng nguồn và tối ưu độ trễ là các năng lực dùng chung để phục vụ hai task, không phải các chatbot riêng.

Các ràng buộc đã thống nhất:

- Được sửa **AI_service**, gồm BE Python và UI test riêng. **Không sửa tay Java BE `../backend`, frontend platform `../frontend` hoặc SQL platform `../db`.** Việc đã merge code upstream từ dev không phải cho phép tự sửa các phần này.
- Làm trên nhánh hiện tại; không tự tạo nhánh, commit hoặc push. Working tree đang có rất nhiều thay đổi từ các đợt trước, kể cả file chưa được Git theo dõi: phải giữ lại.
- Không re-chunk/nạp lại corpus hoặc chạy lại seed chỉ vì một câu thiếu nguồn. Trước hết kiểm tra nguồn đã có, bộ lọc ngày/chủ thể/sắc thuế và thứ tự truy hồi.
- Sửa cơ chế dùng chung, tránh hardcode đáp án, mức thuế hoặc mẫu câu cho một case.
- Người dùng ưu tiên **phân tích một lỗi cụ thể → sửa → kiểm tra offline → một lượt live mục tiêu**. Không tự chạy lại 10/50 câu nhiều lần để dò lỗi bằng tiền.
- Giữ nguyên artifact thất bại, tính cả chi phí lượt hỏng; không ghi đè kết quả cũ hoặc ghép các phiên bản thành một batch đạt.
- Không công bố AI luôn đúng. Nguồn thật/quote khớp không đủ chứng minh áp dụng pháp luật đúng; cần thể hiện phạm vi, điều kiện và hướng người dùng đối chiếu nguồn. `confidence=1` là trường nội bộ, không phải cam kết chính xác tuyệt đối.
- Không đưa `.env`, connection URL có mật khẩu hoặc private key vào log/báo cáo/commit. Chỉ đọc các trường cấu hình cần thiết qua allowlist.

## 2. Trạng thái hiện tại, phần nào đã và chưa hoàn tất

| Hạng mục | Đã có bằng chứng | Chưa được kết luận |
|---|---|---|
| Task 1 — thuế/kế toán siêu thị | Có bộ 50 câu, rà nội dung lịch sử, sửa truy hồi/grounding, tích hợp sản phẩm ERP | Chưa nghiệm thu đủ 50 câu trên code hiện tại; chưa có tỷ lệ đúng hiện tại |
| Thuế sản phẩm cụ thể | Hỏi tự nhiên tên/SKU, giải quyết mơ hồ, đọc lại ERP; một chuỗi Trà xanh nhập khẩu đã hỏi thêm và trả lời đúng trọng tâm sau bổ sung | Chưa chứng minh mọi nhóm hàng/SKU/khâu giao dịch, chưa xác nhận các rate seed đều hợp pháp |
| Task 2 — TNDN | Một số câu luật, mức thuế/công thức đã chạy thật; ca đủ dữ kiện tính ra 75 triệu đồng | Chưa hoàn tất ca thiếu số liệu, tính nhiều bước, ưu đãi thực tế hoặc tự đọc tài chính ERP |
| Hội thoại nối tiếp | Task context có nguồn, giữ sản phẩm/yêu cầu qua làm rõ, đổi chủ đề không kéo sản phẩm cũ; có integration và một chuỗi live sản phẩm | Chưa benchmark tổng quát trên hội thoại mới; không được báo mọi cách nói đều đúng |
| Tối ưu độ trễ lượt đầu | Đã bật local; một ca TNDN giảm 31,895 → 25,984 giây; 1.101 test qua | Chưa có p50/p95, tải đồng thời hoặc đối chứng chất lượng rộng |
| UI | UI test riêng tại cổng 8010, có API thật và mock/replay; nhập tên sản phẩm trực tiếp được | Chưa phải UI chung cuối cùng của platform |
| Đánh giá báo cáo | Có runner, trace và artifact cũ; RAGAS nằm ngoài chat | Chưa có đối chứng baseline/JEV đủ và đồng nhất với code hiện tại |

**Không có cơ sở để đưa một phần trăm hoàn thiện chung cho dự án ở thời điểm bàn giao.** Phân biệt hoàn tất cơ chế code với nghiệm thu chất lượng nghiệp vụ.

## 3. Runtime local đã xác minh khi viết báo cáo

Đã kiểm tra cấu hình qua Settings và HTTP chỉ đọc, không gửi chat/không gọi model trả phí:

- BE: `http://127.0.0.1:8000`; `/ready` trả `ready`, `scope=embedding`, `local_model_warmed=true`, `warmup_ms=15765`.
- UI/gateway: `http://127.0.0.1:8010`; `/dev-api/config` trả `live_enabled=true`.
- `/ready` xác nhận embedder sẵn sàng, **không** chứng nhận OpenRouter/ERP hay toàn pipeline hoạt động đúng.
- Git HEAD: `d039eb3`, merge dev; có nhiều thay đổi chưa commit phía trên HEAD. **Chỉ checkout HEAD sẽ không có toàn bộ code đang dùng.**

| Vai trò | Cấu hình hiện hành |
|---|---|
| Sinh câu trả lời | `openai/gpt-4.1` |
| Rewrite/phân tích yêu cầu | `google/gemini-2.5-flash` |
| Checker | `google/gemini-2.5-flash` |
| Query embedding | Local `BAAI/bge-m3` |
| JEV | Bật, ghim `jev-1.14`, dùng OpenRouter |
| Prompt đang chọn | Rewrite **v19**, answer **v17**, support **v17**, intent v4, conversation v2 |
| Deadline chat | 55 giây |
| Retrieval concurrency | 3 |

Các cờ local đang bật: `TAX_QA_EXPLANATION_ENABLED`, `TAX_QA_STATEMENT_GROUNDING_ENABLED`, `TAX_QA_CONVERSATION_MEMORY_ENABLED`, `TAX_QA_REQUEST_UNITS_ENABLED`, `TAX_QA_CASE_RESOLUTION_ENABLED`, `TAX_QA_LATENCY_OPTIMIZATION_ENABLED`, `ENABLE_JEV`.

Config và `.env.example` có những cờ mặc định false; không suy runtime từ file mẫu. Các biến môi trường của tiến trình có thể ghi đè `.env`, cần kiểm tra nếu hành vi không khớp.

## 4. Kiến trúc và đường đi cần hiểu trước khi sửa

Kiến trúc là **module theo tính năng, tách domain/application/infrastructure có chọn lọc**, LangGraph điều phối. Không có kế hoạch viết lại toàn bộ base. Đọc [ARCHITECTURE.md](../ARCHITECTURE.md).

Luồng nghiệp vụ hiện tại ở mức khái quát:

`Chat API → đọc lịch sử/nhận diện sản phẩm → router → rewrite + memory/request units → bind task context → truy hồi luật → mở rộng nguồn → sinh câu trả lời/đánh giá đủ dữ kiện → kiểm tra quote, claim, độ đủ ý và điều kiện áp dụng → JEV/quyết định cuối → lưu trao đổi + trace`.

- Câu giao tiếp thông thường đi nhánh `conversation`, gọi LLM với vai trò đã định nghĩa; không dùng kho câu chào mock trong luồng thật. Nhánh này không cần truy hồi pháp luật/BGE. Câu nghiệp vụ kèm lời chào vẫn phải vào RAG.
- BGE ở lượt chat là để **embed câu truy vấn**, không phải embed/chunk lại các văn bản đã nạp. Embedder được warmup trước khi nhận request; model local dùng khóa chung để tránh chồng inference.
- **RAG** lấy luật và tạo đáp án. **JEV** phân luồng/rerank/kiểm tra quyết định, không thay GPT-4.1 làm model trả lời. **RAGAS** là giám khảo offline trong eval, không nằm trên đường chat.
- JEV dùng `TypeSafeClient`, `api_key=OPENROUTER_API_KEY`, `base_url=https://openrouter.ai/api`, `model=jev-1.14`; không cần tài khoản TypeSafe riêng.
- Không kéo dài transaction của lịch sử chat qua cuộc gọi model. Application quản lý Unit of Work, workflow chạy ngoài transaction đó.

| Nơi đọc/sửa | Trách nhiệm |
|---|---|
| `app/bootstrap.py`, `app/modules/tax_qa/application/service.py` | Nối dependency, use case chat, lịch sử, đọc sản phẩm |
| `app/entrypoints/schemas.py`, `app/modules/tax_qa/api.py` | DTO và HTTP contract |
| `app/modules/tax_qa/workflows/graph.py`, `nodes/` | Luồng, nhánh, deadline, retry, phân loại, retrieval, generation, verification |
| `app/modules/tax_qa/domain/conversation_memory.py`, `domain/task_context.py`, `workflows/nodes/task_context.py` | Memory, nguồn dữ kiện, kế thừa sản phẩm/tác vụ |
| `workflows/request_units.py`, `workflows/request_coverage.py` | Tách yêu cầu và kiểm đủ từng ý; các đường dẫn ở đây tương đối với `app/modules/tax_qa/` |
| `workflows/case_resolution.py`, `statement_answer.py`, `unit_support.py`, `support_certificate.py` | Điều kiện áp dụng, claim có nguồn, kiểm chứng độc lập và certificate |
| `app/modules/tax_qa/retrieval.py`, `app/infrastructure/persistence/` | Hybrid search, nguồn bổ sung, pgvector/repository |
| `app/modules/tax_qa/domain/product_resolution.py`, `app/infrastructure/erp/` | Phân giải tên/SKU và ERP reader |
| `workflows/rewrite_normalization.py`, `domain/citations.py` | Keyword normalization và quote blocks tối ưu |
| `app/prompts/`, `app/data/` | Prompt có phiên bản, quan hệ đọc nguồn có phạm vi |
| `devtools/ui_gateway.py`, `test_ui/` | Gateway và UI thử; không phải FE platform |

Các đường dẫn cũ trong `app/services/`, `app/graphs/` có lớp tương thích. Xác định code canonical trước khi sửa; không sửa nhầm wrapper rồi cho rằng runtime đã đổi.

HTTP nhận JSON typed fields: `session_id`, `question`, `company_context`, `product_ids` (tối đa 3), `as_of_date`. Trả `answer`, `citations`, `status`, `clarification`, `caveats`, `needs_expert`, `citation_check`, `intent`, `trace_id`, `product_resolution`... Structured output nội bộ dùng Pydantic; không phải toàn pipeline regex. UI đảm nhận trình bày chuỗi trả lời và citation; API không trả một trang HTML hoàn chỉnh.

## 5. Hai database và sản phẩm platform

Theo lần setup/audit đã lưu, hai **logical database** cùng trên PostgreSQL Docker `ai_service-postgres-1`, `localhost:5433`:

- **`ai`**: corpus, chat, memory, trace; Alembic `0006`. Snapshot đã lưu: 280 văn bản, 14.704 chunk tổng, 14.639 active và 65 archived. Đây là số snapshot, không phải đếm DB mới khi viết báo cáo.
- **`erp`**: schema/seed platform, owner `erp_owner`; AI đọc bằng **`ai_reader`** với SELECT giới hạn. Snapshot: 8 sản phẩm/8 SKU, 4 nhóm thuế, 15 hóa đơn/15 dòng hàng, 13 đơn nhập.
- DB integration `ai_test` là DB kiểm thử riêng; **không chạy đồng thời nhiều tiến trình integration pytest** vì fixture có thao tác dọn bảng dùng chung.

Seed platform ở `../db/init.sql`, `../db/seed.sql`, `../db/migrations/002_ai_inputs.sql`. Đã nạp vào ERP local và nối `ERP_READ_DATABASE_URL`. Không cần dựng lại hoặc chạy root Compose. Hai Compose có thể tranh cổng 5433; không xóa volume AI để giải quyết.

Đọc [LOCAL_ERP_SETUP_20261027.md](LOCAL_ERP_SETUP_20261027.md) và [PLATFORM_SEED_AND_DATABASE_AUDIT_20261027.md](PLATFORM_SEED_AND_DATABASE_AUDIT_20261027.md). Báo cáo audit ban đầu nói chưa có ERP; cập nhật setup phía sau mới là trạng thái mới hơn.

Sản phẩm seed có nhãn 0/5/8/10 nhưng metadata còn `LEGACY_*`/`UNCLASSIFIED`, mô tả thiếu và chưa có HS code ở product master. Hồ sơ doanh nghiệp chưa mặc nhiên được xác nhận. **Không dùng thuế ERP làm bằng chứng pháp luật hoặc suy cách chế biến từ tên Trà xanh.**

Người dùng đã có thể hỏi trực tiếp tên/SKU, không bắt chọn trước. Khớp mơ hồ thì trả candidates, không đoán ID; lượt phân biệt candidates không gọi LLM. Sau khi đã chọn, các lượt liên quan đọc lại ERP, không dùng snapshot cũ khi đọc lỗi. UI picker vẫn là tùy chọn. Chưa có luồng thuế khác nhau theo thuộc tính từng variant.

## 6. Task 1: scope siêu thị và sản phẩm — tình trạng chính xác

### Bộ 50 câu và câu 23

Dataset: `tests/eval/supermarket_qa.v1.json`, ID `retail_001`...`retail_050`. Đây là bộ hồi quy đã dùng để sửa, không còn là holdout độc lập. Không nhầm với bộ `gqa_*` dùng trong các lượt baseline cũ.

**Câu 23 chính xác:** “Siêu thị tính giá vốn hàng bán theo phương pháp bình quân. Hồ sơ nào cần lưu để chứng minh giá vốn?”

Nguồn chứng từ/sổ/biểu mẫu có trong DB; không có căn cứ nói chỉ cần nạp thêm DB là xong. Phải chọn đúng chế độ kế toán, phương pháp theo dõi tồn kho và phân biệt nghĩa vụ bắt buộc với gợi ý hồ sơ thực hành. Bản sửa lịch sử trả được nguyên tắc có giới hạn, chưa nghiệm thu checklist đầy đủ trên cấu hình hiện tại.

Lần chấm nội dung đầy đủ gần nhất là **50 phản hồi v5 lịch sử**: 10 đạt sơ bộ, 12 một phần, 10 vấn đề căn cứ trọng yếu, 10 chỉ hỏi thêm, 8 chưa trả lời. `32/50 answered` không phải tỷ lệ đúng; `10/50` cũng không phải điểm của code hiện tại.

Đọc [SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md](SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md) và [bảng chấm từng câu](../tests/eval/results/supermarket_manual_review_final_20261026.md). Các lỗi cần giữ làm danh sách rà: chính sách VAT tạm thời, nhầm sắc thuế/chủ thể, dùng hướng dẫn cũ, chứng từ giá vốn, mua từ cá nhân, nhập khẩu và đăng ký địa điểm/kho. Một số khoảng trống đã được bổ sung sau audit; phải kiểm inventory hiện tại trước khi kết luận còn thiếu nguồn.

### Cơ chế đủ dữ kiện áp dụng vừa hoàn tất

`application_intent` phân biệt **hỏi nguyên tắc** với **áp dụng cho trường hợp cụ thể**. Mỗi unit có case assessment: căn cứ luật, điều kiện known/unknown, fact kèm nguồn. Backend lấy quote bằng C#/Q#; checker kiểm độc lập cả nguồn lẫn đủ điều kiện áp dụng. Thiếu fact → hỏi đúng field; thiếu nguồn → repair có giới hạn hoặc báo thiếu căn cứ, không hỏi người dùng để che thiếu luật.

Không công bố một mức mặc định rồi thêm caveat “có thể khác” nếu dữ kiện quyết định vẫn chưa biết. Certificate gắn cả quyết định áp dụng, không dùng kết quả checker cũ để chứng nhận nội dung đã đổi.

Chuỗi live đã đạt, với fixture thiết lập trước Trà xanh ID 2 / `TEST-TEA-001`, doanh nghiệp bán lẻ/phương pháp khấu trừ:

1. “Thế còn nhập khẩu?” → giữ sản phẩm và mục tiêu, hỏi dạng hàng; không tự chốt mức.
2. Bổ sung lá trà chỉ phơi khô, không tẩm ướp/đường/pha đồ uống, nhập khẩu bán siêu thị → `answered`, kết luận không chịu GTGT ở **khâu nhập khẩu**; dẫn 18/VBHN-BTC Điều 4 Khoản 1.

Đây là hai lượt live sau fixture, **không phải toàn bộ cuộc chat từ đầu đều do model tự thực hiện**. Không suy sang mọi loại trà hoặc khâu bán trong nước. Câu trả lời còn lặp; cần cải thiện độ cụ thể của quote về sơ chế.

Bằng chứng: [PRODUCT_TAX_APPLICABILITY_COMPLETION_20261028.md](PRODUCT_TAX_APPLICABILITY_COMPLETION_20261028.md), [toàn bộ hai lượt](verification/CASE_RESOLUTION_PILOT_READABLE_20261028.md), [raw trace](verification/CASE_RESOLUTION_PILOT_V3_LIVE_20261028.json).

## 7. Hội thoại nối tiếp: đã sửa gì, còn gì

Task context lưu `root_turn_ids` (gốc ngữ cảnh), `pending_request_turn_ids` (yêu cầu đang chờ), `entity_refs` (ID sản phẩm và nguồn), `pending_field`. Hai loại turn ID không được gộp: bổ sung dạng hàng cho câu nhập khẩu phải tiếp tục nhập khẩu, không quay về câu bán nội địa ban đầu.

Rewrite phân biệt `new_topic`, `follow_up`, `clarification`, `correction`, `summary`, `ambiguous`; fact có quote USER, kỳ số liệu và trạng thái thay thế. Câu trợ lý cũ và thuế suất ERP không trở thành nguồn luật. Memory giới hạn 16 request/48 fact. Đổi chủ đề TNDN không tự mang sản phẩm cũ; nhiều đối tượng mơ hồ phải hỏi lại.

Các integration xác nhận storage, kế thừa qua nhiều field, correction và tách chủ đề. Có chuỗi live sản phẩm nêu trên; chưa có bằng chứng tổng quát cho mọi hội thoại kế toán/thuế. Không quay lại thiết kế chỉ bắt regex “mặt hàng này” để kế thừa sản phẩm.

Chi tiết: [SHARED_TASK_CONTEXT_20261028.md](SHARED_TASK_CONTEXT_20261028.md). Các mô tả cũ “API không tự kế thừa ID” trong tài liệu chọn sản phẩm ban đầu đã được thiết kế này thay thế có điều kiện.

## 8. Task 2: thuế TNDN — đã tính được ca nào

Ca thật gần nhất dùng doanh nghiệp siêu thị hoạt động từ 2018; doanh thu **2025 = 2,5 tỷ**, thu nhập tính thuế **2026 = 500 triệu**, không liên kết/công ty con/ưu đãi/miễn giảm/trích Quỹ KH&CN; ngày tra cứu 28/10/2026.

Bot trả **15%; 500 triệu × 15% = 75 triệu đồng**, đủ ba mục tiêu số tiền/mức/cách tính. Số liệu do người kiểm thử cung cấp, không phải bot tự tổng hợp doanh số hoặc lợi nhuận từ ERP. Không nhân doanh thu 2,5 tỷ với mức thuế.

Bản mới dẫn **19/VBHN-BTC Điều 11 và 12**; baseline dẫn **113/VBHN-VPQH Điều 10 và 11**. Phải giữ số văn bản thật, không đổi nhãn citation thành luật gốc để trông khớp đáp án.

Còn tồn đọng được xác định từ trace:

- Field nội bộ `tax_method` đang được dùng để gắn fact thu nhập tính thuế: cần chuẩn hóa field trước khi mở rộng hỏi bổ sung số liệu.
- Câu trả lời lặp công thức, chưa giải thích riêng vì sao doanh thu kỳ trước quyết định mức kỳ hiện tại.
- `needs_expert=true` do `is_risky()` trong `workflows/nodes/common.py` bắt chữ “ưu đãi” cả khi có phủ định. Chưa sửa trong đợt tối ưu; không phải phép tính sai.
- Một số case evidence chọn tiêu đề Điều thay vì câu chứa điều kiện cụ thể. Checker hiện qua nhưng chất lượng bằng chứng còn cần cải thiện.
- Chưa kiểm chứng đầy đủ: chỉ có doanh thu; thiếu thu nhập tính thuế/chi phí; người dùng sửa số/kỳ; ưu đãi có thật; dữ liệu tài chính ERP; phép tính nhiều bước. Chưa có căn cứ tuyên bố task ước tính hoàn tất.

Các câu 30 tỷ/Quỹ KH&CN/R&D/hiệu lực đã có kết quả dev tốt ở phiên bản trước, không dùng chúng làm số đo mới của v19/v17. Đọc [STATEMENT_GROUNDING_COMPLETION_20261027.md](STATEMENT_GROUNDING_COMPLETION_20261027.md) nếu cần lần theo nguyên nhân cũ.

## 9. Tối ưu lượt đầu vừa xong — tiếp tục từ đây

Đã triển khai: chuẩn hóa keyword dư tại local nhưng bảo toàn thuật ngữ; truy hồi tối đa ba unit song song với thứ tự/budget ổn định; bỏ metadata thực thi lặp trong prompt; cho tối đa 12 fact rewrite có nguồn; ghép quote quá ngắn với nội dung liền kề khi vẫn nguyên văn. Không đổi model/top-k/ngưỡng JEV/deadline và không bỏ checker.

| Cùng ca TNDN đủ dữ kiện | Baseline | Sau sửa |
|---|---:|---:|
| Client | 31,895 giây | 25,984 giây |
| Rewrite, gồm repair | 10,853 giây | 7,664 giây |
| Retrieval | ~4,744 giây nối tiếp | 2,520 giây cả batch |
| Generate | 7,351 giây | 4,974 giây |
| Verify | 6,209 giây | 7,095 giây |
| Trace cost | 0,048107568 USD | 0,042035056 USD |

Một lượt đầu bị timeout 55,643 giây, phí 0,076885214 USD, do vượt 8 fact và checker chọn quote “2.”; đã giữ artifact, sửa offline rồi chạy một lần xác nhận. **Tổng đợt tối ưu 0,118920270 USD**, gồm lượt hỏng; không tính baseline đã chạy trước. Đây là trace cost, không phải đối soát ví và không phải tổng chi phí toàn dự án.

Lượt cuối `answered`, 3/3 unit, 2 quote/4 claim qua checker, không answer retry. Một mẫu trước/sau chỉ cho thấy giảm 18,5% trên ca này. Nguồn lấy được cũng khác; không quy toàn bộ mức giảm cho code hoặc suy thành chất lượng/tốc độ toàn hệ thống.

Nút thắt còn rõ nhất là **rewrite ~7,7 giây và checker ~7,1 giây**. Nếu tối ưu tiếp, phân tích hai phần này trước; chưa tự chọn model rẻ hơn, hạ guard hoặc chạy thêm benchmark rộng.

Đọc [LATENCY_ROUND1_COMPLETION_20261028.md](LATENCY_ROUND1_COMPLETION_20261028.md), [phản hồi nguyên văn](verification/CIT_CALCULATION_LATENCY_ROUND1_R2_READABLE_20261028.md), [raw 68 trace events](verification/CIT_CALCULATION_LATENCY_ROUND1_R2_LIVE_20261028.json), [bảng so sánh](verification/LATENCY_ROUND1_COMPARISON_20261028.json).

## 10. Thứ tự công việc đề xuất cho người tiếp quản

Đây là backlog bàn giao, không phải yêu cầu chạy toàn bộ ngay. Ưu tiên theo việc người dùng giao tiếp theo; không tự mở đợt đo trả phí diện rộng.

| Thứ tự | Công việc cụ thể | Điều kiện hoàn tất |
|---|---|---|
| 1 | Chuẩn hóa field số liệu TNDN, phân biệt doanh thu/kỳ/thu nhập tính thuế và nguồn dữ kiện; sửa diễn đạt lặp, giải thích cơ sở chọn mức | Offline giữ phép tính đúng, thiếu số liệu hỏi đúng field; sửa kỳ/số không dùng fact cũ; claim giải thích có nguồn |
| 2 | Rà `needs_expert` khi có phủ định và chất lượng case evidence | Không loại nhầm “không ưu đãi”; trường hợp ưu đãi/rủi ro thật vẫn giữ escalation; quote điều kiện đủ cụ thể, không nới validator |
| 3 | Hoàn thiện scope siêu thị theo nhóm lỗi còn mở | Kiểm dữ liệu hiện có trước; chọn một case đại diện/nhóm, sửa truy hồi hoặc nguồn có mục tiêu; phân biệt đúng hỏi thêm/thiếu nguồn/sai nội dung |
| 4 | Mở rộng nghiệm thu hội thoại | Chuỗi mới về sản phẩm và TNDN: thiếu dữ kiện → bổ sung → sửa dữ kiện → đổi chủ đề/quay lại; không lặp hỏi hoặc trộn sản phẩm/kỳ |
| 5 | Tối ưu tiếp rewrite/checker khi được yêu cầu | Dùng trace hiện có, giữ provenance/coverage/guard, kiểm offline; chỉ đo live nhỏ để xác nhận giả thuyết |
| 6 | Đánh giá và báo cáo khi code/nguồn ổn định, có ngân sách thống nhất | Khóa dataset/corpus/code/prompt/model; baseline và JEV đồng nhất các yếu tố khác; RAGAS offline, Recall@5/MRR@5, tỷ lệ trạng thái, latency/cost và duyệt nội dung |

Không dùng các bộ đã sửa nhiều lần làm holdout. Bộ siêu thị 50 và bộ vàng `gqa_*` là hai tập khác nhau; chọn rõ câu hỏi nghiên cứu trước khi đo. Giá và protocol ước lượng trong tài liệu cũ phải cập nhật theo cấu hình hiện tại trước khi đề nghị ngân sách.

## 11. Kiểm tra, khởi động và rollback

Kết quả hồi quy cuối đã lưu: **1.101 test, 0 failure/error/skip, 55,612 giây**; toàn bộ unit và bốn integration về memory/chat/product. Đã đọc lại XML khi viết bàn giao, không chạy lại test hay trả phí trong lượt viết báo cáo. Ruff các file thay đổi ở đợt tối ưu đã qua. Đây không phải toàn bộ mọi integration của repo hoặc chứng nhận đúng pháp lý.

Lệnh tái kiểm tra khi đã có thay đổi code cần xác minh, chạy trong **terminal riêng với BE** để biến môi trường test không ảnh hưởng server:

```powershell
cd C:\Đồ_án\final_project_ptit\AI_service
$env:TAX_QA_CASE_RESOLUTION_ENABLED='false'
$env:TAX_QA_LATENCY_OPTIMIZATION_ENABLED='false'
.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration/test_conversation_memory_storage.py tests/integration/test_conversation_chat.py tests/integration/test_product_chat.py tests/integration/test_product_task_memory.py -q --tb=short
```

Các test chủ động bật cấu hình của ca cần kiểm tra; không lấy hai flag nền false ở lệnh test để suy runtime local tắt tính năng. Các suite này dùng provider giả lập; không đo chất lượng model thật. Chạy một tiến trình integration tại một thời điểm, không chạy script restart rồi pytest trong cùng terminal/cùng invocation.

BE/UI đang chạy, không cần restart chỉ để đọc báo cáo. Khi cần khởi động:

```powershell
cd C:\Đồ_án\final_project_ptit\AI_service
.\scripts\restart_statement_backend.ps1
Invoke-RestMethod http://127.0.0.1:8000/ready

# Chỉ khởi động gateway nếu cổng 8010 chưa có listener.
# -Live mở khả năng gửi request có phí; khởi động tự nó không gửi chat.
.\scripts\start_test_ui.ps1 -Background -Live
```

Restart BE kiểm tra cổng 8000 có đúng command `uvicorn app.main:app` trước khi dừng. Log tên `backend-statement-v15.*.log` là tên lịch sử, **không** có nghĩa đang dùng prompt v15. Truy cập `/` trên cổng 8000 có thể 404; UI ở 8010, `/ready` là điểm kiểm embedding.

Rollback riêng tối ưu: đặt `TAX_QA_LATENCY_OPTIMIZATION_ENABLED=false` trong `.env`, giữ `TAX_QA_CASE_RESOLUTION_ENABLED=true`, loại bỏ biến môi trường ghi đè nếu có, rồi restart. Profile trở về **v18/v16/v16**. Không dùng `-Legacy` như một cách rollback riêng tối ưu: script còn thay các cờ khác và case-resolution có ưu tiên chọn prompt riêng.

Các công cụ có sẵn: `scripts/run_multiturn_chat.py` gửi kịch bản và lưu raw trace; `scripts/render_multiturn_chat.py` dựng bản dễ đọc; `scripts/compare_latency_round1.py` đối chiếu artifact đã lưu. Runner live là có phí. Một số script cố ý dùng chế độ tạo file mới (`open('x')`); dùng output mới khi chạy lượt mới, không xóa artifact cũ để ép chạy lại. Script compare hiện cố định tên các artifact của đợt này, không chạy lại không cần thiết.

## 12. Bộ tài liệu tối thiểu Claude cần đọc

1. Báo cáo này và [ARCHITECTURE.md](../ARCHITECTURE.md).
2. [SHARED_TASK_CONTEXT_20261028.md](SHARED_TASK_CONTEXT_20261028.md) — context và các bảo đảm không được làm hồi quy.
3. [PRODUCT_TAX_APPLICABILITY_COMPLETION_20261028.md](PRODUCT_TAX_APPLICABILITY_COMPLETION_20261028.md) — đủ dữ kiện trước khi kết luận.
4. [CIT_CALCULATION_SINGLE_RESULT_20261028.md](CIT_CALCULATION_SINGLE_RESULT_20261028.md) và [LATENCY_ROUND1_COMPLETION_20261028.md](LATENCY_ROUND1_COMPLETION_20261028.md) — ca tính tiền, lỗi còn lại, tối ưu mới nhất.
5. [SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md](SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md) — backlog nội dung 50 câu, đọc như audit lịch sử.
6. [LOCAL_ERP_SETUP_20261027.md](LOCAL_ERP_SETUP_20261027.md) — ranh giới hai DB và dữ liệu chưa xác nhận.
7. [XML hồi quy cuối](verification/LATENCY_ROUND1_REGRESSION_20261028.xml) và các raw trace được dẫn ở phần trên khi cần kiểm chứng số liệu.

Điểm tiếp nhận: **code tối ưu lượt đầu đã hoàn tất và đang bật local; chưa có lượt đo trả phí nào được yêu cầu tiếp sau đó.** Giữ các phần đang hoạt động, giải quyết tồn đọng bằng ca cụ thể và báo rõ phần nào mới được chứng minh bằng mock, bằng trace model thật hoặc bằng rà pháp lý độc lập.

## Tích hợp Platform: phân quyền, idempotency, khóa phiên (29/10/2026)

Đã làm (Task 1-14 của kế hoạch tích hợp; chi tiết hợp đồng ở `docs/integration/PLATFORM_INTEGRATION.md`, OpenAPI ở `docs/integration/openapi.json`):
- Phân quyền theo `AI_ROLE_POLICY` (`require_policy` trên mọi route `/ai`); quyền sở hữu phiên chat chặt, riêng reviewer có ngoại lệ.
- `Idempotency-Key` cho `POST /ai/chat`; khóa phiên `chat_sessions.locked_until`.
- Endpoint mới: `GET /ai/chat/sessions`, `GET /ai/chat/review-queue`, `GET /ai/jobs`; `ai_jobs.created_by/updated_at` (migration 0007).
- Envelope callback có `event_id`, retry nền 10-300 s, trạng thái `CALLBACK_FAILED`; lỗi trả `{"code","detail"}`; compose overlay.
- Hồi quy 29/10 (vòng sửa cuối): `tests/unit` = 1256 passed; toàn bộ `tests/integration` chạy từng file một: 25 file, 24 file đạt (86 test passed, 0 skip), 1 file lỗi là `test_erp_schema.py` (2 failed, vi phạm khóa ngoại `invoices_warehouse_id_fkey` khi dựng DB ERP từ `db/init.sql`, nằm ngoài AI_service và không do tính năng này); `ruff check .` sạch; `export_openapi.py --check` exit 0.
- Thay đổi phá vỡ tương thích: gateway demo công khai (`deploy/public_gateway.py`) giờ gửi `Idempotency-Key` (UUID của trình duyệt nếu hợp lệ, ngược lại tự sinh) khi chuyển tiếp `POST /ai/chat`.

Chưa làm, cần người dùng cho phép:
1. Áp migration 0007 lên DB `ai` thật (`alembic upgrade head`) — bắt buộc trước khi restart BE với code này.
2. Chạy `scripts/simulate_platform.py` với service dev.
3. Chuyển DB `ai` sang `ai-postgres`.

Thay đổi phá vỡ: `expert-review` bỏ qua `reviewer_id` trong body (lấy từ JWT sub); user sub số phải gửi `Idempotency-Key` khi gọi chat; ngoài môi trường development, tài khoản dịch vụ bị tắt.

Chi phí LLM của feature: 0 USD (không có lần chạy model trả phí).

## Quản trị kho luật cho người duyệt (29/10/2026)

Kế hoạch `docs/plans/2026-10-29-legal-corpus-admin.md` (Task 1-15); hợp đồng API ở `docs/integration/PLATFORM_INTEGRATION.md` và `docs/integration/openapi.json`; migration `0008_legal_corpus_admin`.

Đã làm:
- Luồng nháp (`staged`) cho upload, phiên bản mới và `POST /ai/documents`: chat chỉ đọc sau khi công bố.
- Công bố nguyên tử (một transaction, khóa văn bản) có `expected_active_version_id`; quan hệ `replaces/amends/repeals` áp khi công bố.
- Từ chối, rollback (không embed lại), ngừng dùng/dùng lại, sửa metadata (ngày hiệu lực chỉ áp lên chunk mang ngày cũ), sửa quan hệ, xóa bản nháp.
- API đọc: danh sách, chi tiết, preview + diff, chunk + `replaced_by`, nhật ký; bảng `legal_admin_audit`.
- Sự kiện `legal.corpus_changed` (Redis stream và callback Java); CLI catalog để yên văn bản người duyệt đã quản lý.
- Quyết định Option B: đích của `replaces/repeals` giữ `active` + `effective_to`, `superseded/expired` tính khi đọc, nên câu truy vấn RAG (`validity_filters`) không đổi. Danh sách chỗ lệch so với spec ở phần "Chỗ plan đi khác spec" của plan (14 mục).

Hồi quy 29/10 (số thật): `tests/unit` = 1347 passed. `tests/integration` chạy từng file một, 34 file: 33 file đạt, tổng 167 test passed, 0 skip; 1 file lỗi là `test_erp_schema.py` (2 failed, `invoices_warehouse_id_fkey` khi dựng DB ERP từ `../db/init.sql`, có từ trước, ngoài AI_service). File mới đều đạt: `test_legal_admin_migration` 1, `test_legal_retrieval_invariants` 11, `test_legal_staging` 8, `test_legal_admin_drafts` 12, `test_legal_admin_publish` 14, `test_legal_admin_writes` 13, `test_legal_catalog_reads` 7, `test_legal_admin_api` 5, `test_legal_admin_upgrade_check` 1. `ruff check .` sạch; `export_openapi.py --check` exit 0.

Kiểm tiền điều kiện chỉ đọc `scripts/check_legal_admin_upgrade.py` (SELECT trong transaction READ ONLY) đã chạy một lần trên DB `ai` thật: `legal_documents` {active: 280}, `legal_chunks` {active: 14639, archived: 65}, 0 chunk active thiếu `document_version_id` -> OK. Không áp migration.

Chưa làm, cần người dùng cho phép:
1. `pg_dump -Fc` vào `backups/` rồi `alembic upgrade head` lên `0008` trên DB `ai` thật.
2. Sinh lại `../db/ai_schema.sql` (`alembic upgrade head --sql`): file ngoài AI_service, là việc bàn giao cho platform/người dùng.
3. Nhóm platform: proxy các route mới, ký JWT có role `TAX_REVIEWER`, xác nhận DB erp có role này (migration 002). FE chưa làm (chỉ có contract).

Thay đổi phá vỡ: `POST /ai/documents` và `/upload` không còn kích hoạt ngay, cần `publish`; `replaces` cần `effective_from`; response thêm `version_id`.
Rủi ro còn mở: rollback và `PUT relations` không tự đảo quan hệ đã áp; sự kiện không có outbox; số đo đánh giá phải ghi snapshot corpus vì trạng thái chunk/văn bản giờ đổi được qua API.
Chi phí LLM của feature: 0 USD (không có lần chạy model trả phí).

## Calculator thuế TNDN bằng code (29/10/2026)

Kế hoạch `docs/plans/2026-10-29-cit-calculator.md` (Task 1-9); spec `docs/specs/2026-10-29-cit-calculator-design.md`; hợp đồng cho phiên chat `docs/integration/CALCULATOR_CONTRACT.md`; migration `0009_cit_calculator`.

Đã có: module `app/modules/calculators/` (tính TNDN bằng `Decimal`, không gọi LLM; mức thuế và ngưỡng chỉ nằm trong bảng `calculator_rules`), API người duyệt `/ai/calculators/rules` (GET danh sách/chi tiết, POST tạo, `/confirm`, `/retire`, `/flag`; đọc `legal_read`, ghi `legal_write` chỉ người dùng; không có trang FE, vận hành bằng script), seed `scripts/seed_calculator_rules.py`, script chỉ đọc `scripts/check_calculator_rules.py`, bộ đánh giá `tests/eval/cit_calculator_cases.v1.json` (34 ca: 20 ca gốc và 14 cách nói gây nhầm cit-21..34 đều phải từ chối; chấm offline 34/34).

Cho phiên song song (`tax_qa/workflows/**`): file hợp đồng là `app/shared/calculation.py` và `app/shared/money.py`; gọi `get_cit_calculator().compute(facts, tax_year)` từ `app/bootstrap.py` (`CitCalculatorPort`); `CalculatorUnavailable` nghĩa là không ra số. Kiểm con số trong câu trả lời bằng `scan_amounts(text)`: `None` nghĩa là có token giống tiền mà không đọc được, tức là "không thể kiểm", không được coi là "không có số" (`amounts_in_text` trả `[]` trong trường hợp này; `rates_in_text` trả các mức %). Kết quả: `rate` là `None` khi thiếu `related_party`; `needs_expert` không có `rate` và `amount`; `warnings` theo thứ tự `approximate_input`, `incentives_not_considered`, `loss_no_tax`; fact `incentive`/`new_business` là `True` thì `needs_expert`; fact cờ có thể kèm `value: bool`. Chưa gắn vào chat; việc này thuộc phiên song song, phiên calculator không sửa `tax_qa`.

Hồi quy 29/10 (số thật): `tests/unit` = 1548 passed; `tests/integration` từng file một, 38 file: 37 đạt, 200 test passed, 0 skip, 1 file lỗi là `test_erp_schema.py` (2 failed, `invoices_warehouse_id_fkey`, có từ trước, ngoài AI_service); `ruff check .` sạch; `export_openapi.py --check` exit 0.

Vòng sửa cuối sau review toàn nhánh (29/10, số thật): các cách đọc tiếng Việt cho ra con số sai (lỗ đặt sai chỗ, "không chỉ/mà/ngoài" với công ty con, "ít nhất"/"trở lên"/ngoại tệ, bậc thuế hở, `superseded_by`, kỳ "năm ngoái", câu sửa không đọc được) nay đều từ chối; `rule_ids` là id dòng DB; tạo dòng luật kiểm `value`/`unit`/ngưỡng theo quote. `tests/unit` = 1705 passed; `test_calculator_layer_a` 7, `test_calculator_api` 3, `test_calculator_seed` 16, `test_calculator_migration` 1 đạt; `ruff check .` sạch; `export_openapi.py --check` exit 0.

Sau khi đổi sang allow-list và thêm cận dưới cho mức 20% (29/10, số thật): `tests/unit` = 2004 passed; `tests/integration` chạy từng file một (38 file, ai_test): 37 file đạt, 204 test passed, 1 file lỗi là `test_erp_schema.py` (2 failed, đã biết từ trước, ngoài AI_service); `ruff check .` sạch; `export_openapi.py --check` exit 0. Mọi file integration chạy từng file một, tuần tự. Đọc quote theo allow-list (không hiểu hết thì từ chối); dòng 20% có cận dưới tường minh 50 tỷ nên bậc 17% bị ngừng hay hạ ngưỡng cho `no_rule_for_period`; fact `incentive`/`new_business` không đọc được thành `False` thì `needs_expert`. Chi tiết `docs/integration/CALCULATOR_CONTRACT.md` §3.

Chưa làm, cần người dùng cho phép: migration 0009 và seed CHƯA áp lên DB `ai` thật (kiểm chỉ đọc 29/10: cả 6 quote seed khớp đúng một chunk active). Lệnh sau này: `alembic upgrade head`; `scripts/seed_calculator_rules.py --dry-run`, rồi chạy không `--dry-run`; `scripts/check_calculator_rules.py` để xem dòng lệch (dùng sau khi công bố văn bản hoặc trước demo). Baseline LLM trả phí `scripts/eval_cit_llm_baseline.py --confirm-paid` chưa chạy. Chi phí LLM của feature: 0 USD.
