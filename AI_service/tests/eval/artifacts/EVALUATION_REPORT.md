# Trạng thái code và thực nghiệm RAG/JEV/RAGAS — cập nhật 26/10/2026

**Cập nhật26/10:** đã triển khai mở rộng truy hồi và chỉnh JEV/phạm vi dịch vụ kế toán theo yêu cầu,579 unit test đạt. Smoke3 request0,043154404USD xác nhận gqa_016 đã có đáp án/nguồn; gqa_010 vẫn chưa đạt. Các phần24/10 bên dưới giữ bối cảnh lịch sử tạm dừng API; lượt50 câu25/10 và smoke26/10 được người dùng yêu cầu tiếp tục.

## Nâng cấp truy hồi/JEV sau lượt live 50 câu (26/10/2026)

Pool Hybrid/local reranker/JEV được nâng đồng bộ từ20 lên30, đầu ra rerank vẫn top5. Ngưỡng claim riêng0,45 thay cho ngưỡng dùng chung0,5; ngưỡng route/missing vẫn0,5. JEV được hướng dẫn chấp nhận diễn đạt tương đương, tiếp tục kiểm tra điều kiện/ngày/chủ thể/ngoại lệ. Intent/rewritev4 và JEV guardv4 nhận điều kiện thành lập/góp vốn/chứng chỉ của công ty dịch vụ kế toán, đại lý thuế; giữ các phiên bản prompt cũ. Sửa thêm lỗi tách mảnh chỉ chứa nhãn nguồn sau dấu chấm thành claim độc lập.

`.venv/Scripts/python.exe -X utf8 -m pytest tests/unit -q`: **579 đạt,0 skip,26,89s**; lint đạt. BE local đã restart, /ready200, embedding warmed13.688ms. Ba chat smoke có phí tổng**$0.043154404**: gqa_016 nay nhận accounting_question/ACCOUNTING, trả lời có nguồn02/VBHN-BTC Điều26; gqa_010 vẫn insufficient_evidence sau sửa cuối, claim kết luận0,33 dưới0,45 dù quote và semantic checker thường đạt. Trace cho thấy bản nháp tiếp tục suy dịch vụ hoàn thành trong tháng12, trong khi câu hỏi chỉ xác nhận tháng xuất hóa đơn và thời điểm thu tiền. Không coi đây chỉ là khác câu chữ hoặc hạ ngưỡng tiếp để ép qua.

Chưa chạy lại toàn bộ50 câu/RAGAS; chưa chứng minh12 ca thiếu nguồn đều do pool cũ hoặc tổng chất lượng đã tăng. Chi phí/độ trễ có thể tăng khi chấm30 ứng viên. Bằng chứng: [`RETRIEVAL_JEV_UPGRADE_20261026.json`](../../../docs/verification/RETRIEVAL_JEV_UPGRADE_20261026.json). Request gqa_016 thành công nhưng tiện ích đọc trace lỗi do lặp asyncio loop; đã đọc lại history/trace đã lưu, không gửi lại request trả phí.

## Code đã hoàn thiện và kiểm chứng

Cập nhật mới nhất: [ba sửa đổi sau audit](OFFLINE_FIXES_REPORT_20261024.md) đã hoàn tất với
**554 test đạt, 0 skip**. Có policy reference theo ngày (giữ legacy), nguồn030/034 đã vào context
trong hồi quy hai ca dev, guard chặn draft cũ003/045 thiếu dữ kiện. Không có câu trả lời model mới;
CPU rerank21–28s còn chậm. Protocol chuẩn bị hiện hành là
`../paired_protocol_offline_fixes_final_20261024.json`. Mọi API trả phí vẫn dừng.

- JEV đi qua OpenRouter bằng `typesafe-sdk` async: `OPENROUTER_API_KEY` có sẵn, base URL `https://openrouter.ai/api`, model pin `jev-1.14`; không cần tài khoản TypeSafe riêng.
- Đã nối ba chức năng route/thiếu dữ kiện, batch rerank và kiểm chứng nhận định vào pipeline có cờ tắt mặc định. Quote, hiệu lực và semantic checker hiện có được giữ; không tự fallback thành baseline khi JEV hỏng.
- Ghi chi phí từ raw `usage.cost`; thiếu trường này mới ước lượng theo giá pin 0,042 USD/1M input và output 0. Mất usage hoặc request chưa hoàn tất phải báo phí chưa biết.
- `run_eval --mode baseline|jev --split all --ragas` hỗ trợ đủ 50 câu và cùng Gemini chấm ngoại tuyến. Runtime chat không gọi RAGAS. Context/trace/corpus fingerprint được lưu để chấm lại không truy hồi nguồn mới.
- Chấm tiếp RAGAS giữ phán quyết thành công, failure history và source/prompt/judge cố định. Gặp provider lỗi hoặc không rõ chi phí thì dừng ngay, không tiếp tục gọi hàng loạt câu.
- Báo cáo đối chứng kiểm soát cùng source/dataset/corpus/model/prompt và đủ coverage RAGAS; chưa có số liệu thì không xuất bảng đầy đủ.

Snapshot trước sửa offline: **477 test đạt (415 unit, 62 integration), không skip, 106.63 giây**. Provider được mock; SDK/HTTP mock transport thật và PostgreSQL/pgvector ai_test thật. Ruff, diff-check và uv lock check đạt ở snapshot đó. Các test này kiểm chứng code, không xác nhận JEV xử lý đúng nội dung thuế.

## Đã đo trước yêu cầu tạm dừng — giữ nguyên lịch sử

| Lượt | Kết quả thực đo | Giới hạn |
|---|---|---|
| Baseline dev 25 câu trước đó | 13 answered, 1 hỏi lại, 5 thiếu căn cứ, 5 ngoài phạm vi, 1 lỗi; trace 0,35499126 USD | Chưa phải cặp đối chứng đủ 50 |
| RAGAS Pro trên source đó | 6/13 câu thành công, 7 lỗi provider; trace 0,366365 USD | Chưa đủ, không đại diện cả bộ |
| Smoke gateway OpenRouter JEV trong lượt sửa này, trước khi anh yêu cầu dừng | Một request Choice/Noul/Score thành công; model trả `typesafe/jev-1.14-20261014`, 406 input/69 output tokens, phí 0,000017052 USD | Chỉ xác nhận kết nối/schema, không phải benchmark |

Từ sau yêu cầu dừng, **0 lượt API trả phí**; chỉ sửa code và chạy mock/local. Có 131 tệp golden/frozen/results/prompt lịch sử được giữ nguyên hash; bản trước sửa trong `C:/Đồ_án/.jev-openrouter-20261024/before.zip`. Không ghi corpus ai, không đổi schema/ERP/backend/frontend, không commit/push.

Nhận định trước đây rằng cần khóa TypeSafe riêng đã được đính chính theo [tài liệu OpenRouter](https://openrouter.ai/blog/insights/what-is-jev/). Báo cáo trước sửa gateway được lưu riêng ở `EVALUATION_REPORT_BEFORE_OPENROUTER_20261024.md`.

## Chưa được tuyên bố hoàn tất

Chưa có đối chứng đầy đủ 50 câu và RAGAS ở cả hai mode; chưa chứng minh JEV cải thiện, chưa xác nhận các ca lỗi nội dung baseline 022/045 đã khỏi. Giai đoạn 3 còn số liệu chính thức cần chốt; giai đoạn 4 đã xong phần code, còn phép đo thật; giai đoạn 5 chưa commit/PR.

Danh sách các lượt đo, ngưỡng ngân sách và lệnh **chưa chạy** ở [MEASUREMENT_PLAN_OPENROUTER_20261024.md](MEASUREMENT_PLAN_OPENROUTER_20261024.md). Không cần chi thêm để chấm nốt đợt 25 cũ nếu chọn cặp 50 mới làm đối chứng chính. Cần giữ cùng protocol và cả kết quả xấu khi thực hiện đo sau này.

## Kiểm thử chatbot tại máy, không gọi model trả phí (24/10/2026)

Đã tìm và sửa lỗi thật ở hợp đồng HTTP: workflow có `error_code` nhưng `ChatResponse` loại mất trường này. Trước sửa, bốn ca JEV lỗi ở route/rerank/verify và hết deadline cùng thất bại vì thiếu mã; sau sửa API giữ mã `jev_unavailable`/`deadline_exceeded`. Đây là trường tùy chọn được thêm vào response; không đổi HTTP status hay schema DB.

Regression sau sửa đầu phát hiện thêm lỗi: `JevUnavailableError` kế thừa `LLMError` nên bị nhánh catch chung của retrieve đổi thành `retrieval_unavailable`. Lượt đó 476 đạt/1 lỗi trong 106,81 giây; không sửa kỳ vọng test để bỏ qua. Đã thêm nhánh truyền tiếp lỗi JEV để handler workflow hiện có giữ đúng `jev_unavailable`; không đổi logic xếp hạng hoặc các ngưỡng.

Thêm 7 ca tích hợp qua HTTP in-process và PostgreSQL/pgvector `ai_test`: hỏi mục đích rồi trả lời khi đủ dữ kiện, lấy nguồn bằng truy hồi SQL thật và embedding giả lập, lưu lịch sử/citation/trace, lỗi provider, deadline, chuyển chuyên gia và từ chối ngoài phạm vi. Chỉ dùng luật tổng hợp riêng cho test và provider giả; không dùng câu vàng để sửa đáp án.

**477 test đạt (415 unit, 62 integration), không skip, 106.63 giây**. Lệnh: `.venv/Scripts/python.exe -X utf8 -m pytest tests/unit tests/integration -q`; lint đạt. Lượt này **0 request trả phí, 0 USD phí API**. 131 artifact lịch sử giữ nguyên; corpus production không đổi; không commit/push. Kết quả này xác nhận luồng phần mềm, không chứng minh chất lượng quyết định JEV/GPT hoặc sửa xong lỗi nội dung 022/045.

Bản protocol chuẩn bị mới là `paired_protocol_offline_chat_20261024.json`, ghi nhận thay đổi source HTTP. Bản `paired_protocol_openrouter_20261024.json` và bằng chứng 470 test giữ nguyên như lịch sử; không dùng hash bản cũ cho lần chạy tương lai. Chi tiết tái hiện/test trong `results/offline_chatbot_verification_20261024.json`.

Các việc khác vẫn làm được miễn phí: rà dữ liệu/context/câu trả lời đã lưu, kiểm toàn vẹn corpus và chuỗi hiệu lực tại máy, chẩn đoán truy hồi bằng embedding/reranker cục bộ, rà hợp đồng API/quyền truy cập và chuẩn bị kịch bản demo. Việc kết luận chất lượng model thật vẫn cần phép đo riêng; hiện tiếp tục dừng mọi API trả phí.


## Kiểm tra miễn phí tiếp theo

Đã hoàn tất ba kiểm tra trên dữ liệu hiện có; không chunk/ingest lại hay đổi metadata. Kết quả và hạn chế ở [OFFLINE_AUDIT_REPORT_20261024.md](OFFLINE_AUDIT_REPORT_20261024.md). Các metric truy hồi cục bộ mới không thay điểm baseline/RAGAS/JEV chính thức; tiếp tục dừng API trả phí.


## Chạy live end-to-end 50 câu trên máy local (25/10/2026)

Theo yêu cầu chạy thử, toàn bộ `tests/eval/golden_qa.jsonl` (25 dev + 25 test; SHA-256 `fe4a8d9c…`) được gửi tuần tự qua UI gateway thật `127.0.0.1:8010` tới BE `127.0.0.1:8000`, mỗi câu dùng một phiên mới. Cấu hình lúc chạy: `openai/gpt-4.1`, JEV `jev-1.14`, embedding cục bộ BGE-M3. Không gọi RAGAS/Gemini judge và không sửa prompt/dữ liệu theo kết quả.

- 50/50 HTTP 200; trung bình 8,807 ms/câu; tổng 440,3 giây. Chi phí trace ghi nhận **$0.47852475**: GPT-4.1 $0.420014, JEV $0.044468, GPT-5 nano $0.014042; embedding cục bộ không tính phí API.
- Trạng thái: 21 answered, 12 insufficient_evidence, 9 out_of_scope, 8 needs_clarification. Bộ vàng kỳ vọng 36 trả lời, 8 từ chối, 6 hỏi làm rõ: cả 8 ca từ chối và 6 ca làm rõ được nhận diện; có thêm 1 ca bị xếp ngoài phạm vi và 2 ca hỏi lại ngoài nhãn. Trong 36 câu kỳ vọng trả lời, hệ thống trả lời 21 câu (58,3%); 12 câu thiếu căn cứ, 1 câu bị từ chối nhầm, 2 câu hỏi lại.
- 20/21 câu đã trả lời có trích đúng văn bản kỳ vọng. Kiểm tra quote tự động: 45/46 lượt kiểm khớp, 1 lượt lỗi. Đây không đánh giá độc lập độ đúng đầy đủ của toàn bộ nội dung pháp lý.
- Ca cần xử lý tiếp: gqa_003 (mở thêm địa điểm hộ kinh doanh) thiếu bằng chứng dù gold kỳ vọng trả lời theo TT 18/2026/TT-BTC; gqa_016 bị out-of-scope nhầm; gqa_029/030 hỏi làm rõ dù gold không yêu cầu; gqa_018 trả lời nhưng trích văn bản khác nguồn kỳ vọng.

Đây là lượt kiểm tra chatbot live tích hợp trên bộ vàng, **không phải** phép đo baseline/RAGAS đối chứng đã kiểm soát; có trộn split dev/test và chưa chấm tay 50 nội dung. Không dùng các con số này để kết luận JEV cải thiện so với baseline. Bằng chứng request/response, nhãn vàng, trace và chi phí: [`../results/local_live_golden_50_20261025.json`](../results/local_live_golden_50_20261025.json).
