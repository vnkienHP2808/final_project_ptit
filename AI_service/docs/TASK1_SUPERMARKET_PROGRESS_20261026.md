# Task 1 — hỏi đáp thuế cho doanh nghiệp siêu thị, 26/10/2026

**Cập nhật sau mốc code dưới đây:** đã chấm đủ50 phản hồi v5 theo nguồn:10đạt sơ bộ,
12một phần,10vấn đề căn cứ,10chỉ hỏi thêm,8chưa trả lời. Lần rà0API model, không đổiDB.
Xem [bảng chấm và ràRAG hiện hành](SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md).
Không dùng20% của bảncũ để khẳng định chất lượng toàn bộv7.

## Trạng thái

Đã triển khai sửa truy hồi, ngữ cảnh pháp lý, hỏi bổ sung và trích dẫn trong `AI_service`.
BE local đang chạy bản answer/support v7, rewrite v6, intent v4; JEV bật, model ghim
`jev-1.14`, GPT-4.1 trả lời và Gemini 2.5 Flash kiểm chứng trong luồng chat.
`GET http://127.0.0.1:8000/ready` đạt 200 trước lượt smoke v7; warmup 17.821 ms.
Sau sửa cuối giữ nhiều quote, BE đã nạp lại và `/ready` đạt200, warmup50.287ms
(launcher2104/server10656). Gateway8010 xác nhận `live_enabled=true`.

**Task 1 chưa được nghiệm thu cho đủ 50 câu.** Câu 23 trả lời được phần nguyên tắc có nguồn;
câu 1 vẫn bị chặn vì câu trả lời bỏ sót ngoại lệ. Không suy chất lượng pháp lý từ status.
Chưa triển khai Task 2 ước tính TNDN. Không sửa `backend/` Java, `frontend/`, `db/` hay Compose
trong bước này; không đổi schema, nạp lại corpus hay chunk lại dữ liệu.

## Những thay đổi đã thực hiện

1. **Dùng đúng thang điểm truy hồi.** Luồng JEV xét điểm rerank JEV với ngưỡng 1,2;
   baseline vẫn dùng cosine và ngưỡng riêng. Trước đây cosine thấp có thể chặn đoạn
   đã được JEV đánh giá liên quan. Trace lưu phương pháp, ngưỡng và điểm thực dùng.
2. **Tìm các mặt khác nhau của câu hỏi.** Rewrite có tối đa hai truy vấn bổ sung,
   ghép các bảng xếp hạng bằng RRF vào pool giới hạn. Giữ bộ lọc ngày, loại nguồn,
   loại thuế và bảo toàn chủ thể; bỏ mã nội bộ như ACCOUNTING khỏi từ khóa.
3. **Không hỏi bổ sung từ tín hiệu yếu.** JEV chỉ chặn vì thiếu dữ kiện khi cả
   quyết định cần hỏi, trường dữ kiện và bằng chứng điều kiện đạt ngưỡng tương ứng.
   Không hỏi lại loại hình/ngành đã biết hoặc dùng câu hỏi chung chung để che thiếu nguồn.
4. **Đọc nguồn liên quan cùng quy định nền.** `app/data/legal_context_links.v1.json`
   chứa liên kết đọc bổ sung đã rà: điều thuế suất VAT cùng chính sách tạm thời
   NĐ174/2025; phương pháp tính giá tồn kho cùng Điều18/24 của 41/VBHN-VPQH về
   chứng từ và sổ kế toán. Không lưu đáp án/mức thuế cố định trong bảng này.
   Các đích đọc vẫn qua bộ lọc hiệu lực DB và chuỗi sửa đổi; thiếu nguồn bắt buộc
   thì dừng an toàn. Đây không phải quan hệ pháp lý “sửa đổi” và không sửa metadata corpus.
5. **Chọn trích dẫn từ câu nguồn.** Prompt v6/v7 hiển thị các câu Q theo từng đoạn C.
   Model chọn `label` và `quote_index`; code lấy nguyên văn từ nguồn gốc. Chỉ số
   không hợp lệ không được thay bằng quote do model tự viết. Giữ cả tiêu đề/ngoại lệ
   ngắn trong ngữ cảnh; kiểm tra quote và kiểm tra nội dung vẫn chạy. API trả ra
   vẫn có quote nguyên văn, không đưa quote_index ra ngoài.
   Sau smoke v7 đã sửa thêm khâu dựng response để giữ nhiều quote khác nhau trong
   cùng một nguồn; chỉ loại quote trùng nhau. Sửa này được kiểm tra cục bộ, không gọi lại API trả phí.
6. **Chống suy diễn về hồ sơ và nghĩa vụ.** Quy định phương pháp tính giá không tự
   chứng minh checklist chứng từ bắt buộc. Thiếu đoạn luật không chứng minh pháp
   luật không có nghĩa vụ; không suy miễn nghĩa vụ của công ty từ nguồn chỉ nói về hộ.
7. **Kiểm tra nguồn bổ sung chưa được dẫn.** Prompt answer/support v7 làm nổi rõ
   nguồn bổ sung cần đối chiếu. Checker phải xét chính sách có thời hạn và các ngoại lệ
   trong cả nguồn chưa được câu trả lời dẫn. Ngoại lệ được phát hiện còn thiếu sau retry
   thì không phát hành câu trả lời đó.

Các prompt v1–v6 đã dùng trước đây được giữ nguyên khi tạo phiên bản mới.
Ngưỡng claim JEV 0,45 và pool 30 đã có từ bước trước, không hạ thêm để ép các câu test qua.

## Bộ kiểm tra và kết quả thật

`tests/eval/supermarket_qa.v1.json` lưu đúng 50 câu đề xuất cho siêu thị, mỗi câu có
tiêu chí cần duyệt và nhóm nguồn ứng viên; ngày áp dụng 26/10/2026. Đây là bộ hồi quy
nghiệp vụ đang phát triển, không phải bộ vàng pháp lý độc lập đã khóa.
Preflight chỉ xác nhận có khoản thuộc nhóm văn bản qua bộ lọc, chưa xác nhận đủ điều khoản.

| Artifact trong `tests/eval/results/` | Cấu hình/thời điểm | Kết quả luồng | Chi phí trace USD |
|---|---|---|---:|
| `supermarket_live_smoke_20261026.json` | Answer v4, 2 câu | 2 answered; câu23 chưa được chấp nhận về nội dung | 0,027778162 |
| `supermarket_live_50_v5_20261026.json` | Answer/support/rewrite v5/v6/v5, verify GPT-5 nano | 32 answered, 10 hỏi thêm, 8 thiếu căn cứ, 0 lỗi dịch vụ | 0,716049990 |
| `supermarket_final_regressions_20261026.json` | Answer/support/rewrite v5/v6/v6, verify Gemini; 6 câu | 2 answered, 3 thiếu căn cứ, 1 ngoài phạm vi | 0,135794020 |
| `supermarket_quote_anchor_smoke_20261026.json` | Answer/support v6, câu1/23 | 2 answered, 0 lỗi quote; câu1 vẫn thiếu chính sách liên quan | 0,064356006 |
| `supermarket_policy_v7_smoke_20261026.json` | Bản đang chạy, câu1/23 | Câu1 thiếu căn cứ sau kiểm chứng; câu23 answered một phần | 0,054086778 |
| **Tổng các lượt siêu thị trên** | 62 request, không tính preflight | Không phải tỷ lệ đúng pháp lý | **0,998064956** |

Các lượt đều lưu request, response đầy đủ, trace, phiên bản prompt và hash code/dataset;
lượt cuối bổ sung hash các file prompt. Không có báo phí chưa xác định trong các artifact trên.
Đây là chi phí được trace ghi nhận, không phải cam kết hạn mức hóa đơn. Không cộng
lượt nâng cấp gqa trước đó 0,043154404 USD vào tổng của Task 1.

Không so sánh các hàng thành mức cải thiện định lượng: tập câu, code, prompt và model
kiểm chứng đã thay đổi. Ở mốc các lượt chạy này chưa chạy lại50v7/chấm đủ50;
phần chấm phản hồi v5 đã được bổ sung trong tài liệu cập nhật ở đầu trang,
chưa gọi RAGAS/Gemini giám khảo offline và chưa chạy đối chứng baseline/JEV.

### Các phát hiện quan trọng

- **Câu23:** trước đây có nguồn về phương pháp tính giá nhưng bị cổng cosine chặn,
  rồi các bản nháp suy checklist hoặc phát biểu phủ định quá rộng. Bản v7 lấy thêm
  41/VBHN-VPQH Điều18/24, trả nguyên tắc chứng từ/sổ và nói rõ các đoạn hiện có
  chưa đủ để chốt checklist bắt buộc. Quote lỗi0, Gemini và JEV đều qua, 11,432 giây.
  Đây là câu trả lời có giới hạn, chưa phải bộ hướng dẫn hồ sơ nghiệp vụ hoàn chỉnh.
- **Câu1:** bản v6 bỏ chính sách tạm thời dù đã có trong context và checker cho qua;
  không chấp nhận kết quả answered đó. Bản v7 phát hiện ngoại lệ còn thiếu sau retry,
  trả `insufficient_evidence`, `needs_expert=true`, quote lỗi0. Chưa giải quyết xong
  câu trả lời đầy đủ về phương pháp tính và chính sách VAT theo từng nhóm hàng.
- **Câu8/12:** lượt hồi quy6 câu sau sửa tín hiệu thiếu dữ kiện đã trả lời thay vì
  hỏi bổ sung như bản50 v5. Chưa dùng hai status này để xác nhận đúng mọi điều kiện pháp lý.
- **Câu49:** bản50 v5 suy “không có nghĩa vụ” của công ty từ nguồn hộ kinh doanh;
  kết luận này không được chấp nhận. Bản hồi quy sau chuyển ngoài phạm vi, không lặp
  kết luận đó; nguồn đăng ký doanh nghiệp vẫn là khoảng trống.

Đọc toàn bộ câu hỏi/phản hồi của lượt50 lịch sử tại
[bản dễ đọc](../tests/eval/results/supermarket_live_50_v5_20261026.md).
Các lỗi lịch sử được giữ để đối chiếu, không sửa đè kết quả cũ.

## Kiểm tra code

- Toàn bộ unit: **612 passed / 41,61 giây**, không skip, sau sửa cuối.
- Tích hợp PostgreSQL: **15 passed / 13,51 giây**, không skip, kiểm tra đọc nguồn
  bổ sung và chuỗi sửa đổi; chạy riêng DB `ai_test`, không nạp lại DB chatbot.
- Ruff đạt trên các module/workflow, repository nguồn, retrieval và test/công cụ liên quan.
- Kiểm tra Git tại gốc repo: Java BE và các phần Platform nêu trên không có thay đổi
  so với HEAD, không còn conflict, không commit/push trong bước này.

```powershell
cd C:\Đồ_án\final_project_ptit\AI_service
.\.venv\Scripts\python.exe -m pytest tests/unit -q
.\.venv\Scripts\python.exe -m pytest tests/integration/test_policy_context.py tests/integration/test_amendment_context.py -q

# Chỉ đọc DB, không gọi model; dùng tên output mới mỗi lần
.\.venv\Scripts\python.exe -m tests.eval.run_supermarket --output tests/eval/results/NEW_PREFLIGHT.json

# Có phí, chỉ khi thực sự muốn gửi request mới
.\.venv\Scripts\python.exe -m tests.eval.run_supermarket --ids retail_001,retail_023 --run-live --max-recorded-cost-usd 0.30 --output tests/eval/results/NEW_SMOKE.json
```

Giới hạn chi phí được kiểm tra sau mỗi câu; một câu có thể vượt giới hạn còn lại.
Trace không đọc được hoặc phí chưa biết thì công cụ giữ phản hồi và dừng, không gửi lại câu đó.

## Việc còn lại trong Task 1

**Rà thêm theo câu hỏi người dùng về câu23:** SELECT miễn phí trên99/2025,133/2016,
41/VBHN và02/VBHN cho thấy đã có21 khoản đủ bộ lọc chứa “phiếu nhập kho”,13 chứa
“phiếu xuất kho”,11 chứa “thẻ kho”; các nhóm có thể trùng nhau. TT99 còn có các
chunk biểu mẫu liên quan nằm ngoài đường vector khoản mặc định. Đây là dấu hiệu
cần rà truy hồi và nội dung đã có, **chưa có căn cứ kết luận chỉ cần nạp thêm DB**.
Số lượng từ khóa không chứng minh checklist bắt buộc hoặc đúng chế độ kế toán.
Bằng chứng: `verification/RETAIL023_RECORDS_PRESENCE_20261026.json`; không sửa dữ liệu/model.

1. Hoàn thiện cách trả lời các nhánh VAT theo phương pháp, nhóm hàng và chính sách
   tạm thời, bắt đầu từ câu1 đang bị chặn. Không hạ guard để phát hành câu còn thiếu ngoại lệ.
2. Hoàn thiện căn cứ/đáp án sau khi rà50 theo bảng chấm mới, phân biệt hỏi thêm đúng, truy hồi thiếu,
   câu trả lời thiếu và thiếu văn bản thật. Source-family preflight chưa thay được bước này.
3. Với câu23, rà thêm các nguồn chứng từ/thẻ kho/bảng tính nghiệp vụ nếu muốn đưa
   checklist cụ thể; không gọi toàn bộ danh sách đó là nghĩa vụ khi chưa có căn cứ.
4. Rà/bổ sung có mục tiêu các khoảng trống nhập khẩu (45), đăng ký doanh nghiệp/địa
   điểm/kho (48–50) nếu giữ trong phạm vi50; chưa có bộ nguồn đã duyệt cho các chuyên đề này.
5. Khi code và nguồn ổn định mới chạy một lượt50 hoàn chỉnh cùng cấu hình, duyệt nội dung
   và chốt mức hỗ trợ thực tế. Phép đo đối chứng baseline/JEV và báo cáo RAGAS vẫn là việc riêng.

## Bổ sung truy hồi cục bộ — 26/10/2026

- Hẹp hóa bộ lọc `ACCOUNTING`: câu hỏi CIT không còn tự động tìm toàn kho kế toán; chỉ
  thêm mã này khi truy vấn nêu rõ giá vốn/tồn kho/bình quân, hạch toán/sổ/chứng từ kế toán
  hoặc hạch toán và tổng hợp giữa chi nhánh phụ thuộc. Câu kế toán thuần vẫn dùng bộ lọc riêng.
- Bổ sung chỉ dẫn rewrite cho 4 dạng câu dễ mất ý: chi nhánh phụ thuộc, mua trực tiếp từ
  cá nhân/người sản xuất, thuế hàng nhập khẩu, và nền tảng nước ngoài khấu trừ/nộp thuế hộ.
  Chỉ dẫn giữ câu hỏi gốc làm căn cứ tìm kiếm, không khẳng định các sắc thuế hay hồ sơ chắc chắn áp dụng.
- Chạy chẩn đoán đọc DB với 5 câu, embedding cục bộ, reranker và JEV tắt; không gọi API,
  chi phí0 USD, snapshot corpus trước/sau không đổi. 042 lấy được context; 023,032,043,045
  vẫn dưới ngưỡng0,60 trong lượt này. Vì reranker đã tắt và câu rewrite hiện hành không được
  sinh lại, đây chỉ là tín hiệu định vị retrieval, không phải kết quả chatbot/đánh giá cuối.
  Artifact: `verification/SUPERMARKET_LOCAL_RETRIEVAL_ACCOUNTING_FIX_20261026.json`.
- Ngưỡng relevance không đổi. Việc tiếp theo là chạy lại các ca này sau khi có query rewrite
  mới; các ca còn dưới ngưỡng cần xem top candidate/nguồn theo đúng nhánh trước khi quyết
  định sửa retriever hay bổ sung dữ liệu. Chưa kết luận Task1 đã xong và chưa chuyển Task2.

Giới hạn hiện tại: đây là bộ hồi quy đã được dùng để sửa lỗi, không còn độc lập để
chứng minh khả năng tổng quát; source links là dữ liệu cần được rà lại khi văn bản thay đổi.
Task 2 TNDN sẽ làm sau khi chốt phạm vi và các lỗi trọng yếu của Task 1.

## Giải thích thuế suất TNDN theo yêu cầu bổ sung của người dùng

Đã nối kế hoạch giải thích có cấu trúc vào rewrite, truy vấn thêm căn cứ tính thuế và kiểm tra độ đầy đủ
trong lượt verify sẵn có. Không hardcode mức thuế; phần chưa có nguồn hoặc chưa giải thích đủ được hiển thị
rõ thay vì tự suy từ doanh thu. Chi tiết phạm vi/giới hạn tại
[CIT answer completeness](CIT_ANSWER_COMPLETENESS_20261026.md).
Đây chưa phải hoàn tất bộ ước tính TNDN; lượt trả lời thật trước thay đổi được giữ nguyên để đối chiếu.

Sau hai lượt thật bị chặn, đã đối chiếu trace/hash nguồn và xác định thay đổi phần giải thích làm hồi quy
luồng đang chạy. Khôi phục cấu hình mặc định của lượt thành công, tách schema/cờ thử nghiệm cho phần mở rộng
và phân biệt lỗi checker với thiếu nguồn. Xem [đối chiếu và cách sửa](CIT_REGRESSION_ROOT_CAUSE_20261026.md).
Chưa chạy thêm model thật sau bản sửa khôi phục mặc định.
