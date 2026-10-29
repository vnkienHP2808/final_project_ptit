# Tối ưu độ trễ lượt đầu — 28/10/2026

Đã triển khai và bật trên BE local. Câu tính thuế TNDN đủ dữ kiện giảm từ **31,895 xuống 25,984 giây**, tiết kiệm **5,911 giây (18,5%)**. Đây là đối chiếu một mẫu trước và một mẫu sau, không phải p50/p95 hoặc cam kết tốc độ của toàn bộ chatbot.

## Thay đổi

1. Chuẩn hóa keyword dư tại local, giữ thuật ngữ tìm kiếm trong query thay vì gọi model sửa định dạng. Nếu không thể bảo toàn query trong giới hạn thì vẫn đi qua validator/repair cũ. Không tự sửa dữ kiện người dùng hoặc kết luận pháp lý.
2. Chạy tối đa ba luồng truy xuất độc lập đồng thời. Giữ ngân sách rerank tổng 30, phân bổ theo unit và thứ tự kết quả ổn định; hủy các task còn lại khi request bị hủy/lỗi. BGE local vẫn dùng khóa chung để tránh chồng xử lý model.
3. Bỏ metadata thực thi bị lặp trong prompt sinh/kiểm tra: fallback query, keyword, danh sách ID ứng viên và số lượng ứng viên. Giữ câu hỏi, dữ kiện có nguồn, mục tiêu từng unit, liên kết citation và toàn bộ ngữ cảnh pháp luật được chọn theo ngân sách cũ.
4. Cho tối đa 12 fact ở schema rewrite tối ưu thay vì 8; mỗi fact vẫn phải có quote và nguồn USER hợp lệ, không bỏ fact để ép vừa schema. Bộ nhớ vẫn giới hạn 48 fact.
5. Ghép đoạn nguồn quá ngắn chỉ có số thứ tự với nội dung liền kề khi chúng vẫn là chuỗi nguyên văn của nguồn. Giữ ngưỡng quote tối thiểu 12 ký tự. Generator và checker dùng chung chỉ mục mới; phiên bản cũ giữ nguyên chỉ mục.

Không đổi model, ngưỡng JEV, top-k, deadline hoặc bỏ các bước xác minh. Phần Java/DB platform không nằm trong thay đổi này.

## Kết quả đo

Cùng câu hỏi, company_context và ngày áp dụng; cùng model cấu hình: Gemini 2.5 Flash cho rewrite/checker, GPT-4.1 cho câu trả lời, JEV 1.14 cho route/rerank/verify. Mỗi lượt dùng session mới, không seed đáp án. BGE đã warm trước khi gửi request.

| Chỉ số | Trước | Sau sửa |
|---|---:|---:|
| Thời gian client | 31,895 giây | 25,984 giây |
| Thời gian server | 31,890 giây | 25,639 giây |
| Rewrite, gồm repair nếu có | 10,853 giây | 7,664 giây |
| Truy xuất các unit | khoảng 4,744 giây | 2,520 giây |
| Sinh đáp án | 7,351 giây | 4,974 giây |
| Checker | 6,209 giây | 7,095 giây |
| Số lần sửa schema bằng model | 1 | 0 |
| Input token sinh đáp án | 11.589 | 10.249 |
| Input token checker | 12.059 | 10.810 |
| Chi phí trace request | 0,048107568 USD | 0,042035056 USD |

Số truy xuất trước là tổng các phase chạy nối tiếp; số sau là wall time cả batch song song. Không cộng thời lượng các nhánh song song thành wall time. Nguồn truy xuất thực tế giữa hai lượt có khác nhau; không quy toàn bộ thay đổi token hoặc thời gian cho việc rút gọn prompt. Cache và độ trễ nhà cung cấp cũng có thể ảnh hưởng kết quả.

## Chất lượng trong phạm vi ca này

- Vẫn trả lời thuế suất **15%**, tính trên **500 triệu thu nhập tính thuế** thành **75 triệu đồng**, không nhân thuế suất với 2,5 tỷ doanh thu.
- Trạng thái `answered`; đủ 3/3 yêu cầu: số tiền, thuế suất, cách tính.
- Checker kiểm tra 2 quote và 4 claim, không có lỗi; JEV kiểm tra cuối không loại claim nào, không retry đáp án.
- Nguồn lượt mới: 19/VBHN-BTC, Điều 11 và Điều 12. Lượt gốc dẫn 113/VBHN-VPQH, Điều 10 và Điều 11. Đây không phải phép thử giữ nguyên từng chunk nguồn.
- Các số checker là xác nhận của pipeline, không phải chấm đúng pháp lý độc lập trên tập câu hỏi rộng.

Vẫn còn các hạn chế đã có: câu công thức bị lặp, chưa giải thích riêng vì sao lấy doanh thu năm trước; `needs_expert=true` do bộ nhận diện rủi ro bắt chuỗi “ưu đãi” trong câu phủ định. Trong trace, field `tax_method` đang gắn với dữ kiện thu nhập tính thuế; một số case evidence chọn tiêu đề Điều thay cho câu chứa điều kiện cụ thể. Không dùng ca này để kết luận mọi trường hợp thiếu số liệu hoặc nối tiếp hội thoại đã đạt.

## Lượt đo hỏng và tổng chi phí

Lượt đầu sau tối ưu timeout **55,643 giây**, tốn **0,076885214 USD**. Có hai nguyên nhân thể hiện trong trace: rewrite trả 9 fact vượt giới hạn 8 và checker chọn quote chỉ là “2.”, dẫn đến schema repair và retry. Không xuất bản bản nháp chưa qua kiểm tra.

Đã tạm tắt flag cho UI, sửa hai vấn đề trên và kiểm tra offline trước khi bật lại để chạy đúng một lượt xác nhận. Lượt xác nhận tốn **0,042035056 USD**. **Tổng trace cost của đợt tối ưu: 0,118920270 USD**, gồm cả lượt thất bại; không tính request baseline 0,048107568 USD đã chạy trước đó. Đây là chi phí ghi nhận trong trace, không phải đối soát hóa đơn ví nhà cung cấp.

## Kiểm tra và vận hành

**1.101 test qua, 0 lỗi**: toàn bộ unit test và bốn bộ integration về storage bộ nhớ, conversation chat, product chat, product task memory. Các test bao gồm bảo toàn keyword, từ chối fact không có nguồn, truy xuất song song có giới hạn/hủy đúng, giữ thứ tự/budget và kiểm tra nhánh hỏi làm rõ/nối tiếp. Ruff các file thay đổi liên quan đã qua.

Local hiện bật:

```dotenv
TAX_QA_CASE_RESOLUTION_ENABLED=true
TAX_QA_LATENCY_OPTIMIZATION_ENABLED=true
TAX_QA_RETRIEVAL_CONCURRENCY=3
```

Phiên bản hiệu lực: rewrite **v19**, answer **v17**, support **v17**. Model trả lời vẫn GPT-4.1. BE đã khởi động lại tại `127.0.0.1:8000`; `/ready` xác nhận embedding đã warm. Không cần đổi FE.

Muốn quay về profile trước: đặt `TAX_QA_LATENCY_OPTIMIZATION_ENABLED=false` trong `.env`, khởi động lại BE; giữ `CASE_RESOLUTION_ENABLED=true` để dùng v18/v16/v16. File `.env.example` mặc định để flag tối ưu false nhằm triển khai có chủ đích.

Nút thắt còn lại trong lượt mới là rewrite 7,664 giây và checker 7,095 giây. Không tự chạy thêm tập đo có phí trong đợt này. Chưa đủ mẫu để suy ra độ trễ trung vị hoặc tỷ lệ lỗi toàn chatbot.

## Bằng chứng

- [Câu hỏi và toàn bộ phản hồi mới](verification/CIT_CALCULATION_LATENCY_ROUND1_R2_READABLE_20261028.md).
- [Raw lượt xác nhận: request, response và 68 trace events](verification/CIT_CALCULATION_LATENCY_ROUND1_R2_LIVE_20261028.json).
- [Lượt timeout đầu tiên](verification/CIT_CALCULATION_LATENCY_ROUND1_LIVE_20261028.json).
- [Đối chiếu thời gian, token, kiểm tra và tổng chi phí](verification/LATENCY_ROUND1_COMPARISON_20261028.json).
- [Kết quả 1.101 test](verification/LATENCY_ROUND1_REGRESSION_20261028.xml).
