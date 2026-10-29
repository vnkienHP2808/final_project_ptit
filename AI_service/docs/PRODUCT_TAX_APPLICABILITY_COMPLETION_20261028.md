# Đủ dữ kiện trước khi kết luận thuế — kết quả triển khai 28/10/2026

Đã triển khai cơ chế áp dụng theo từng yêu cầu, bật tại local và kiểm chứng một chuỗi Trà xanh qua API thật. Cơ chế dùng chung cho các loại yêu cầu; kết quả live dưới đây chỉ xác nhận chuỗi đã đo, không phải điểm đúng của toàn bộ chatbot.

## Hành vi đã kiểm chứng

Ngữ cảnh được thiết lập sẵn bằng fixture có sản phẩm Trà xanh ID 2 / TEST-TEA-001, doanh nghiệp bán lẻ, phương pháp khấu trừ. Lượt seed ghi rõ là dữ liệu thiết lập kiểm thử, không gọi mô hình và không phải một câu trả lời pháp luật.

Hai lượt tiếp theo gọi mô hình thật:

1. USER: **“Thế còn nhập khẩu?”**
   - Bot giữ đúng sản phẩm và mục đích xác định mức cho trường hợp cụ thể.
   - Trả `needs_clarification`, hỏi dạng nguyên liệu/sơ chế hoặc sản phẩm đã chế biến/đồ uống pha sẵn.
   - Không công bố một mức thuế mặc định kèm caveat.
2. USER: **“Đây là lá trà xanh chỉ phơi khô, không tẩm ướp, không thêm đường hay pha thành đồ uống; nhập khẩu về bán tại siêu thị.”**
   - Bot trả `answered`, không hỏi lặp, giữ đúng yêu cầu **nhập khẩu** thay vì quay lại bán trong nước.
   - Kết luận: lá trà xanh theo mô tả thuộc đối tượng **không chịu thuế GTGT khi nhập khẩu**.
   - Dẫn Khoản 1 Điều 4, 18/VBHN-BTC. Checker xác nhận điều kiện known với quote từ chính lượt USER bổ sung; case_checks=resolved.

Đối chiếu độc lập về nguyên tắc sản phẩm cây trồng chỉ sơ chế ở khâu nhập khẩu và các hình thức phơi/sấy: [trả lời chính thức của Bộ Tài chính](https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/161788), phần viện dẫn Khoản 1 Điều 5 Luật Thuế GTGT và Khoản 1 Điều 4 Nghị định 181/2025/NĐ-CP. Không suy kết quả này cho mọi loại trà hoặc cho khâu bán ra tại siêu thị.

## Thay đổi trong code

- **Rewrite v18:** phân biệt general_rule với apply_to_case; thiếu thông tin không làm một câu hỏi áp dụng thành hỏi nguyên tắc. Giữ yêu cầu mức thuế qua câu hỏi nối tiếp.
- Backend gắn requested_kinds từ phân loại đầu ra vào unit. Với rate_or_threshold, truy xuất/rerank có thêm hướng mức, ngưỡng, điều kiện và phạm vi chịu/không chịu thuế GTGT; không chuyển sang tìm giá tính thuế hoặc công thức chung. Không tăng top_k, ngân sách rerank hay nạp lại corpus.
- **Answer v16:** case_assessments cho từng unit gồm trạng thái, căn cứ và các điều kiện known/unknown. Fact phải có quote từ USER, hồ sơ đã xác nhận hoặc mô tả ERP trong đúng phạm vi. Tên/SKU/thuế ERP không chứng minh dạng chế biến hay quyền hưởng mức thuế.
- Căn cứ điều kiện được chọn bằng C#/Q#, backend lấy nguyên văn. Không bắt mô hình chép lại câu luật vào một hợp đồng trích dẫn thứ hai.
- Khi quyết định là hỏi thêm, phần nháp provisional bị loại trước khi công bố. Không gọi thêm mô hình chỉ để bỏ đoạn nháp thừa.
- **Support v16:** kiểm tra độc lập cả đúng nguồn và đủ dữ kiện áp dụng. supported=true không đủ để unit apply_to_case được coi hoàn tất. Quyết định missing_facts hạ coverage và chuyển sang câu hỏi làm rõ; source_missing đi theo repair có giới hạn đang có.
- Dùng cùng gate khi kiểm tra lại phần trả lời sau pruning. Certificate/fingerprint gắn thêm quyết định áp dụng để kết quả cũ không chứng nhận một quyết định đã thay đổi.
- Task frame giữ riêng root_turn_ids của ngữ cảnh sản phẩm và pending_request_turn_ids của yêu cầu đang chờ. Lượt bổ sung không quay lại khâu/giao dịch cũ. Lưu application_intent trong memory để giữ mục đích qua chuỗi làm rõ.
- Bỏ precheck làm rõ trùng lặp ở nhánh v16; JEV vẫn phân luồng, rerank và kiểm tra trích dẫn. Không thêm một judge gọi riêng cho mọi lượt chat.
- Bổ sung trace chat_history_load, chat_product_lookup, chat_workflow_total, qa_graph_total, chat_pre_persist_total, chat_save_exchange và HTTP Server-Timing.

## Kiểm thử và giới hạn

**1.080 kiểm thử đạt trong 48,58 giây**: toàn bộ unit tests và integration về conversation memory, chat, product chat và product task memory. Ruff đạt.

Đã kiểm thử hợp đồng trường hợp thiếu/đủ dữ kiện; câu hỏi nguyên tắc/công thức không phải phân loại sản phẩm; nguồn/fact bịa, fact bị sửa, trộn dữ kiện hàng khác; không bỏ gate sau pruning; schema strict; sửa intent qua câu bổ sung; giữ đúng yêu cầu nhập khẩu; hướng truy xuất theo đầu ra. Bộ hồi quy có các ca TNDN, thủ tục và hội thoại trước đó.

Các test fake gateway chứng minh hợp đồng và đường xử lý, không đo khả năng hiểu ngôn ngữ của model thật. Live mới kiểm chứng một chuỗi sản phẩm. Câu trả lời cuối còn lặp ý; quote đã chọn chưa gắn riêng với câu định nghĩa các hình thức sơ chế trong đoạn nguồn. Các nhóm hàng khác cần đánh giá có kiểm soát trước khi báo cáo độ chính xác chung.

Phát sinh lỗi vận hành kiểm thử do hai tiến trình cùng dùng DB test; đã chạy lại tuần tự và đạt. Các thao tác đó chỉ ở DB kiểm thử riêng, không làm thay đổi DB corpus/ERP thật.

## Các lượt trả phí, gồm cả lượt chưa đạt

| Lượt | Kết quả | USD |
|---|---|---:|
| Pilot đầu | answer_contract_invalid: mô hình chép căn cứ không khớp nguồn | 0,028694874 |
| Pilot sau đổi C#/Q# | insufficient_evidence: rewrite nhầm thành general_rule, truy xuất lệch sang giá tính thuế | 0,029008974 |
| Rewrite-only sau sửa | apply_to_case + rate_or_threshold đúng; có một schema repair ngày kế thừa | 0,003811030 |
| Pilot cuối — hỏi nhập khẩu | needs_clarification đúng product_form; có một schema repair để thống nhất field và quyết định | 0,036809326 |
| Pilot cuối — bổ sung dạng hàng | answered, case resolved; có một repair rewrite để giảm keywords từ 5 xuống 4 | 0,026296906 |
| **Tổng đợt triển khai** | Gồm toàn bộ lượt lỗi và chẩn đoán nêu trên | **0,124621110** |

Riêng chuỗi cuối đạt: **0,063106232 USD**. Số tiền là chi phí ghi từ usage/trace, không phải số đo chất lượng. Không chạy tập 10/50 câu hay RAGAS.

## Độ trễ

| Lượt cuối | Client | HTTP server | Graph |
|---|---:|---:|---:|
| Hỏi nhập khẩu | 14,900 s | 14,612 s | 14,470 s |
| Bổ sung dạng hàng | 18,028 s | 18,024 s | 17,933 s |

Hai lượt đều trong deadline 55 giây. Bất thường 310 giây của lượt lịch sử không tái hiện; chưa xác định được nguyên nhân của khoảng chênh cũ. Không dùng nó để tuyên bố tốc độ tăng bao nhiêu lần. Các mốc mới giúp khoanh vùng nếu tái diễn.

## Cấu hình và artifact

Local đã bật `TAX_QA_CASE_RESOLUTION_ENABLED=true`; khi bật chọn rewrite v18 / answer v16 / support v16. Mặc định trong config và .env.example là false. Tắt flag sẽ dùng các nhánh đã có theo cấu hình cũ; prompt lịch sử v17/v15 giữ nguyên. Toàn bộ thay đổi nằm ở AI_service, trên nhánh feature/ai, chưa commit/push; Java backend không có sửa tay.

- [Nguyên văn hai lượt cuối](verification/CASE_RESOLUTION_PILOT_READABLE_20261028.md).
- [Raw request/response, source hashes và trace hai lượt](verification/CASE_RESOLUTION_PILOT_V3_LIVE_20261028.json).
- [Tổng hợp các lượt, chi phí và kiểm tra kết quả](verification/CASE_RESOLUTION_CLOSEOUT_20261028.json).
- [Báo cáo hồi quy](verification/CASE_RESOLUTION_REGRESSION_20261028.xml).
- [Pilot chưa đạt đầu tiên](verification/CASE_RESOLUTION_PILOT_LIVE_20261028.json).
- [Pilot chưa đạt thứ hai](verification/CASE_RESOLUTION_PILOT_V2_LIVE_20261028.json).
- [Đo riêng rewrite](verification/CASE_RESOLUTION_ROUTE_LIVE_20261028.json).
- Fixture source replay: tests/fixtures/product_case_failure_20261028.json, đóng băng từ nguồn của baseline và kiểm tra hash.

BE và UI test local đang chạy tại 8000/8010. Không có migration hoặc thay đổi dữ liệu corpus/ERP trong đợt sửa này.
