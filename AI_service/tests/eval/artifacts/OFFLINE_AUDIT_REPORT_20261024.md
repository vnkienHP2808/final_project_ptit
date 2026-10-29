# Rà soát tại máy: câu trả lời, metadata và truy hồi — 24/10/2026

**Đã thực hiện đủ ba bước theo thứ tự. Phí API bổ sung: 0 USD.** Không chunk lại, không ingest, không sửa metadata/schema hay văn bản trong kho. Không đổi prompt, ngưỡng hoặc tham số ranking để chọn kết quả tốt. RAGAS/JEV thật vẫn đang dừng theo chỉ đạo người dùng.

## 1. Câu trả lời và context đã lưu

Đọc đúng lượt baseline dev 25 câu (`baseline_closeout_dev_20261024.json`, SHA `e6585d09ecc5a7b3a3b7b090675996404e79029dc4349988122508dab2ccc8f8`); không sinh lại answer. Có 13 answered, 1 hỏi lại, 5 thiếu căn cứ, 5 ngoài phạm vi và 1 lỗi deadline. **20/20 quote và 20/20 danh tính nguồn khớp**. Phán quyết thủ công đủ 25 ID, gắn hash source/dataset; đây là rà soát của cùng tác giả code, chưa có chuyên gia thuế xác nhận và không thay thế RAGAS độc lập.

| Vấn đề nổi bật | Bằng chứng trong output/context | Hướng xử lý đúng tầng |
|---|---|---|
| gqa_003 | Chưa xác nhận hộ hay công ty nhưng áp thẳng thủ tục hộ kinh doanh | Điều kiện áp dụng/thiếu dữ kiện; không phải thiếu văn bản trong kho |
| gqa_022 | Điều 29 về chứng từ được dùng để kết luận nghĩa vụ chung cho cả hóa đơn | Căn cứ đủ cho từng đối tượng; tách lỗi đánh giá nguồn cũ theo ngày ở mục 3 |
| gqa_045 | Nhắc ngoại lệ nhưng vẫn chốt khấu trừ phần 1,6 tỷ khi chưa có mục đích dùng xe | Model/checker chưa phát hiện đúng điều kiện; không tuyên bố đã sửa xong bằng mock |
| gqa_016 | Classifier baseline từ chối câu vốn góp vào dịch vụ kế toán trước truy hồi | Cần thống nhất phạm vi nghiệp vụ với rubric; bộ vàng hiện coi câu này trả lời được |
| gqa_009 / 047 | Câu hỏi lại chung chung / status thiếu nguồn đồng thời có câu hỏi doanh thu | Rà chất lượng hỏi lại và cách hiển thị trường clarification; không tự sửa status để tăng điểm |
| gqa_033 / 049 | 033 kết luận cuối đúng nhánh nhưng câu mở đầu khó đọc; 049 nêu rõ điều kiện | Tách chất lượng diễn đạt khỏi lỗi pháp lý; không buộc mọi câu có điều kiện phải hỏi lại |

Ba câu 003/022/045 đều confidence >= 0,9, không HITL và checker đã pass. Quote khớp không đồng nghĩa áp dụng luật đúng. Các trường hợp từ chối/hỏi lại/lỗi được giữ riêng, không cộng thành điểm chính xác nội dung. Phán quyết đầy đủ: `BASELINE25_OFFLINE_REVIEW_20261024.json`; kết quả kiểm bằng máy: `../results/offline_saved_baseline_reviewed_20261024.json`.

## 2. Metadata đã có; kiểm tra bằng SELECT, không xây lại

| Kiểm tra | Kết quả |
|---|---|
| Văn bản/chunk/quan hệ trong DB | 274 / 13.623 / 27 |
| File nguồn trong catalog được chọn để nạp | Đủ 274/274 file; danh sách số hiệu khớp DB |
| Quan hệ của các văn bản được chọn | 27/27 khớp catalog; 49 resolved của catalog toàn bộ còn gồm các bản không được chọn nạp |
| Chunk có vector | 8.671, cùng model BAAI/bge-m3; không phát hiện vector sai chiều/zero trong phép kiểm |
| Khoản có metadata cho phép truy hồi ngày 24/10/2026 | 5.294 |
| Kiểm tra liên kết, text/token, khoảng hiệu lực và vector bắt buộc | 0 lỗi trong các bất biến đã kiểm |
| Fingerprint DB trước/sau cả audit và truy hồi | Giống nhau: `517fe1edfa37a90168a1bf2eef498ac326b9f2ea30cb0c4088418e3f4cc34bb0` |

Cảnh báo metadata cần được đọc đúng ngữ cảnh:

- Còn **5 nhóm đường dẫn có nhiều chuỗi phần**: TT 58/2026 Điều 10 khoản 5 điểm b; TT 152/2025 Điều 6 khoản 5 điểm b; TT 133/2016 Điều 81 khoản 2 các điểm a/b/c. Đối chiếu nội dung cho thấy các mục/biểu và các cấp đánh số lặp được gắn cùng đường dẫn; chưa đủ cơ sở nói bị mất phần. Các phần đều còn trong DB với ID/order riêng. Cần rà độ chi tiết đường dẫn khi xử lý parser sau này, không có căn cứ chunk lại toàn kho để sửa 003/022/045.
- **1 nhóm trùng nguyên văn** là hai tiêu đề Phụ lục II của TT 80/2021, cấp `dieu`, không thuộc các Khoản được tìm kiếm. Không tự xóa một bản chỉ vì hash trùng.
- `affected_paths` trống ở 27 quan hệ, gồm 10 quan hệ sửa đổi; các quan hệ thay thế toàn văn không nhất thiết cần danh sách Điều. Runtime hiện duyệt nguồn liên quan và lọc theo heading khi xác định được, giữ thận trọng khi chưa rõ. Đây không phải bằng chứng mọi chuỗi sửa đổi đã được xác minh pháp lý đầy đủ.
- Audit parser đã lưu trước đó có 274 văn bản và không ghi issue cho ba Thông tư có đường dẫn lặp trên. Lần này chỉ đọc lại bằng chứng cũ, không chạy lại parser hay thay kết quả kiểm định gốc.

Xem `../results/offline_corpus_audit_refined_20261024.json` và `../results/offline_corpus_warning_evidence_20261024.json`. Metadata hiện tại được kiểm tra về tính nhất quán, chưa được xác nhận lại ngày hiệu lực từ nguồn pháp luật bên ngoài. Hash file nguồn là danh tính file ở thời điểm kiểm tra, không tự chứng minh trùng byte với lần ingest ban đầu.

## 3. Truy hồi cục bộ với cấu hình giữ nguyên

Đã chạy đủ 25 dev cũ bằng bge-m3 và bge-reranker-v2-m3 đã cache, dùng intent/rewrite lịch sử trong `contexts_dev.json`. Không gọi model hiểu câu hỏi, model sinh answer, JEV hay Gemini. External DNS/socket bị chặn và SQL chỉ đọc. Một số lần chạy công cụ bị dở do môi trường dev tắt hoặc lỗi helper; giữ checkpoint/log, chỉ file `offline_local_retrieval_fixed_20261024.json` có đủ 25 câu và `complete=true`. Không chọn lại đáp án hoặc ngưỡng theo các lần đó.

Thời gian tải model được ghi riêng: embedding **15.117s**, reranker **5.649s**. Sau tải model: 20 context_ready, 4 bỏ qua theo cached intent ngoài phạm vi, 1 relevance_rejected; **0 reranker fallback**. Đây là truy hồi với model đã tải, không phải latency toàn chatbot và không so trực tiếp với graph có cold-start.

| Chỉ số, macro trên 18 câu dev được bộ vàng xem là trả lời được | Kết quả giữ nguyên vàng cũ |
|---|---|
| Recall chunk trong top 20 candidate | 0.7500 |
| Recall chunk@5 sau rerank | 0.7222 |
| Recall Điều@5 | 0.7500 |
| MRR chunk@5 | 0.6991 |

Không dùng bảng này để kết luận chất lượng answer tốt hơn, hoặc thay cột baseline/JEV chính thức. Mẫu dev đã được dùng trước, cached understanding và warm-up khác phép đo graph; gold exact-chunk không bao phủ mọi căn cứ thay thế hợp lệ.

| Ca cần theo dõi | Chẩn đoán đã quan sát |
|---|---|
| 003, 045 | Nguồn được kỳ vọng trong top 5, riêng 045 đứng thứ nhất; không có dấu hiệu mất chunk gây ra hai lỗi kết luận ở output đã lưu |
| 022 | Nguồn 254/2026 Điều 29 có candidate #6, ranked #3; nguồn thứ hai 123/2020 Điều 22 bị loại đúng khoảng hiệu lực theo metadata tại ngày câu hỏi. Thiếu căn cứ chung cho hai loại giấy tờ vẫn là vấn đề riêng |
| 030 | Hai nguồn hiện có metadata hợp lệ (108/2025 Điều 24, 252/2026 Điều 36) đều không vào top 20. Reranker không thể đưa lên một đoạn không có trong candidate pool |
| 034 | Nguồn hiện tại 254/2026 Điều 9 khoản 1–3 ở candidate #13, ngoài pool 10 của local reranker. Top 5 có cùng Điều nhưng khác Khoản, nên Recall Điều cao hơn Recall chunk |
| 016 | Với cached intent cho đi tiếp, nguồn kế toán đứng top 5; không thể dùng điều này tuyên bố classifier live đã được sửa |

Có **6 tham chiếu chunk cũ** nằm ngoài khoảng hiệu lực theo metadata: thuộc 022, 023, 029, 030, 033, 034. Các câu thời gian có cả phiên bản luật ở hai mốc; cần làm rõ đơn vị nguồn được yêu cầu trong metric thay vì mặc định mọi reference đều phải xuất hiện đồng thời. Giữ nguyên vàng và chỉ số; ghi danh sách để rà rubric/đơn vị nguồn theo thời điểm ở bước chuẩn bị thực nghiệm. Không tự bỏ các nguồn khó lấy để tăng recall, cũng không đưa nguồn đã hết khoảng hiệu lực vào context chỉ để khớp gold.

## Việc đã hoàn tất và hướng tiếp theo

Ba việc miễn phí đã hoàn tất: rà đủ output/context lưu, kiểm tra kho hiện có, và chẩn đoán truy hồi tại máy. Đã có bằng chứng riêng cho lỗi áp dụng nguồn, lỗi candidate, giới hạn pool rerank và tham chiếu vàng theo ngày. Bước xử lý tiếp theo nên nhắm vào các lớp đó trên dev, đồng thời giữ cặp so sánh RAG/JEV cùng cấu hình; chưa có lý do làm lại toàn bộ metadata hoặc ingest lại 274 văn bản.

Trong lượt này thêm công cụ và báo cáo, không sửa runtime RAG/JEV. **18 test mới đạt trong 0,90s**, kiểm gắn sai nguồn/label, source/gold thay đổi, thiếu/duplicate ID, ngày hiệu lực end-exclusive và chặn provider mạng/paid mode. Lượt full suite 477 test của phần chatbot trước đó vẫn là bằng chứng lịch sử riêng; không cộng số để giả làm một lượt full suite mới. Ruff/diff-check được chạy trước bàn giao. 131 artifact lịch sử và source/dataset trong protocol chuẩn bị trước đó giữ nguyên. Không commit/push.

### Lệnh tái tạo, đều không gọi API trả phí

Dùng đường dẫn output mới; công cụ không ghi đè output đã tồn tại. Docker/PostgreSQL dev phải chạy cho hai lệnh cuối. `audit_offline_qa.py` đọc catalog có sẵn, không gọi build_catalog hoặc parser.

```powershell
.venv/Scripts/python.exe -X utf8 scripts/audit_offline_qa.py saved --source tests/eval/results/baseline_closeout_dev_20261024.json --review tests/eval/artifacts/BASELINE25_OFFLINE_REVIEW_20261024.json --output tests/eval/results/NEW_saved_audit.json
.venv/Scripts/python.exe -X utf8 scripts/audit_offline_qa.py corpus --corpus 'C:/Đồ_án/Tailieu/du_lieu_phap_luat' --on-date 2026-10-24 --output tests/eval/results/NEW_corpus_audit.json
.venv/Scripts/python.exe -X utf8 scripts/diagnose_local_retrieval.py --frozen tests/eval/frozen/contexts_dev.json --output tests/eval/results/NEW_local_retrieval.json
.venv/Scripts/python.exe -X utf8 -m pytest tests/unit/test_offline_qa_audit.py -q
```
