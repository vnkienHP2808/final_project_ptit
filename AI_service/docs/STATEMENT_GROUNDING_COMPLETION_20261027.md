# Hoàn tất sửa luồng nhận định, phân loại và truy xuất — 27/10/2026

## Trạng thái sử dụng

BE local ở `http://127.0.0.1:8000` đã khởi động lại, `/ready` trả 200 và embedding
đã warmup. `.env` local bật `TAX_QA_STATEMENT_GROUNDING_ENABLED=true`,
`MODEL_REWRITE=google/gemini-2.5-flash`. Sinh câu trả lời vẫn dùng GPT-4.1;
Gemini kiểm chứng và JEV vẫn hoạt động. Prompt là rewrite v15, answer v15,
support v14. Mặc định trong `.env.example` vẫn tắt cờ thử nghiệm để các môi trường
khác chỉ bật khi đã kiểm tra cấu hình riêng.

Khởi động lại cấu hình local này bằng `./scripts/restart_statement_backend.ps1`.
Script chỉ dừng listener cổng 8000 khi xác nhận command line là `uvicorn app.main:app`.
Muốn thử cấu hình answer/checker cũ trong một lần chạy dùng tham số `-Legacy`.
Tham số đó không khôi phục model rewrite cũ; đổi `MODEL_REWRITE` riêng nếu cần
đối chứng đúng toàn bộ cấu hình trước đây. Không có commit/push hoặc đổi nhánh.

## Phần đã triển khai

1. Generator gắn từng ý và từng lưu ý với câu nguồn Q cụ thể. Code sao chép quote,
   chèn citation cạnh từng ý và giữ liên kết chỉ số citation. Nếu model gộp nhiều
   câu trong một mục, code tách thành claim riêng để kiểm chứng từng câu, dùng đúng
   nhóm evidence do model đã gắn cho mục đó.
2. Checker trả verdict cùng evidence cho từng claim/caveat; kiểm tra đủ ID, không
   trùng, chỉ dùng citation đã gắn cho chính ý đó và verdict không mâu thuẫn danh
   sách lỗi. Lỗi schema/evidence của checker được sửa ở gateway, không bắt generator
   sinh lại vì checker sai định dạng. Nếu không kiểm chứng được, không trả như đã
   xác minh. Khi bỏ ý hoặc lưu ý, ID và citation được đánh số lại đồng thời.
3. Loại yêu cầu giải thích được giữ khi cùng xuất hiện với loại khác; nguồn phân
   loại giữ câu cha. `document_effectivity` phân biệt thông tin hiệu lực/kỳ áp dụng/
   thay thế với `deadline` thực hiện nghĩa vụ. Gemini thay GPT-5-nano ở bước rewrite
   local sau khi trace phát hiện nano vẫn nhầm câu hỏi trần phần trăm thành eligibility.
4. Có đường tìm candidate theo số văn bản/điều khoản chính xác, dùng lại query
   embedding và giữ cosine thật; reranker/JEV vẫn chấm mức liên quan. Khi mở rộng
   ngữ cảnh, điều được người dùng nêu đích danh được đưa lên đầu; giữ nguyên nguồn
   hướng dẫn và chuỗi sửa đổi cần đối chiếu. Không lấy tỷ lệ của nghị định rồi gán
   thành quy định trong điều luật được hỏi.
5. Metadata `document_reading_links.v1.json` ghi quan hệ bản đọc theo từng điều,
   nguồn công bố, thời điểm đã rà soát và hash nội dung. Đã đối chiếu Điều 9, 10,
   17, 19 của luật 67/2025 với bản hợp nhất 113. Các điều này trùng sau chuẩn hóa
   NFC/khoảng trắng và bỏ header trang Công báo trong bản gốc. DB cũng khớp hash.
   Citation luôn giữ số văn bản thực tế 113, không đổi nhãn thành 67.

Quan hệ bản đọc chỉ có hiệu lực trong khoảng đã kiểm tra `2026-05-20 <= ngày tra
cứu < 2026-10-28`; ngoài khoảng đó hoặc nội dung đổi thì không dùng alias. Những
điều khác, nhiều văn bản chưa xác định được điều thuộc văn bản nào, và dữ liệu lịch
sử chưa được kiểm chứng vẫn dùng đường truy xuất chung. Đây không phải chứng nhận
toàn bộ corpus tương đương với luật gốc. Không chunk hoặc nạp lại corpus trong đợt này.

## Kết quả thực đo

Lượt chốt `STATEMENT_V15_CLOSEOUT_LIVE_20261027.json` chạy bốn request độc lập trên
cùng code/prompt đã chụp hash trước khi gọi. Đáp án chuẩn dùng chấm sau, không được
đưa vào request hoặc prompt. Chấm ý chính thủ công bởi agent, không phải giám khảo
pháp lý độc lập hoặc holdout.

| Câu | Kết quả chính | Trạng thái | Giây |
|---|---|---|---:|
| Doanh thu 30 tỷ | 17%, doanh thu kỳ trước liền kề; lưu ý trường hợp riêng có thể có mức khác | answered | 14,350 |
| Quỹ KH&CN | Tối đa 20% thu nhập tính thuế hằng năm | answered | 8,339 |
| Chi R&D theo Điều 9 | Nguyên tắc chi thực tế và phần chi bổ sung; chi tiết theo hướng dẫn Chính phủ | answered | 10,228 |
| Hiệu lực/kỳ áp dụng/thay thế | Đủ ba ý người dùng hỏi | answered | 9,865 |

Cả bốn không cần retry; trung bình 10,696 giây. 8/8 claim có nhãn nguồn cạnh từng
ý, 11/11 quote trích dẫn khớp DB; câu hỏi lưu phía server khớp chính xác dữ liệu gửi.
Các bước kiểm chứng và JEV đều chạy. Đây là đúng ý chính trên bốn ca dev đã dùng
trong quá trình sửa, không phải độ chính xác chung của chatbot.

Sau lượt đó phát hiện routing nano còn nhầm câu Quỹ KH&CN. Đã đo riêng 8 câu đối
chứng đóng băng bằng Gemini: **8/8 đúng nhóm, 0 classification không hợp lệ, không
fallback**. Bộ đo v15 không tính fallback do source ID sai thành kết quả đúng dù
nhãn tình cờ là general. Đã đổi rewrite local sang Gemini và chạy lại riêng câu
Quỹ KH&CN qua API: đúng `rate`, trả 20%, `answered`, quote khớp DB, 12,340 giây.
Không gộp request đó thành lượt bốn câu cùng cấu hình. Các câu còn lại chưa được
chạy lại toàn pipeline với model rewrite mới; đã kiểm tra phân loại trong tập 8 câu.

Hai control kiểm chứng bằng Gemini thật:
- Quote chuẩn về 17% được chấp nhận.
- Caveat sai cũ “17% không áp dụng nếu thuộc đối tượng ưu đãi” được phát hiện và loại.
  Checker cần một lần sửa cấu trúc verdict ở control này; kết quả cuối đã nhất quán.

## Chi phí và giới hạn

Tổng đợt triển khai phần còn lại có 15 request chat (gồm các lần lỗi và sửa),
2 control chỉ kiểm chứng và 8 ca chỉ phân loại. Theo trace:
- Chat: 0,250397224 USD.
- Control checker: 0,004269270 USD.
- Routing Gemini: 0,006937760 USD.
- Tổng: **0,261604254 USD**; riêng batch chốt bốn câu là **0,061995398 USD**.

Đây là tổng chi phí ghi trong trace, không phải đối soát hóa đơn; DB chưa lưu
`cost_known`. Không bao gồm các lượt sửa cũ trước đợt statement grounding. Một lượt
routing trong sandbox bị chặn mạng và các lượt test bị lỗi quyền thư mục tạm được
giữ lại, không được tính là đạt hoặc thành kết quả chất lượng.

Lịch sử lỗi được giữ nguyên: checker mượn quote của ý khác, R&D sinh nhiều câu trong
một mục, từ chối do mở rộng sang tỷ lệ hướng dẫn/điều kiện không được hỏi. Không
ghép kết quả thành công ở các phiên bản khác nhau để báo một batch đạt.

Kiểm thử code hoàn tất: **873 unit test đạt**, Ruff đạt trên các file được sửa;
xem số liệu chốt trong `verification/STATEMENT_V15_COMPLETION_SUMMARY_20261027.json`.
Unit test kiểm tra logic; mô hình vẫn có thể diễn
giải sai và quan hệ bản đọc mới bao phủ bốn điều đã rà soát. Đánh giá diện rộng
50 câu/RAGAS và đo khả năng tổng quát hóa vẫn thuộc đợt đánh giá riêng.

## Bằng chứng và lệnh kiểm tra

- `verification/STATEMENT_V15_COMPLETION_AUDIT_20261027.json`: toàn bộ trace 15 chat,
  chi phí, question/quote đối chiếu DB, hash snapshot code/prompt.
- `verification/STATEMENT_V15_CLOSEOUT_SOURCE_SNAPSHOT_20261027.json`: hash trước lượt chốt.
- `verification/STATEMENT_ROUTING_GEMINI_LIVE_20261027.json`: 8 ca chỉ phân loại thực.
- `verification/STATEMENT_CHECKER_CONTROLS_20261027.json`: hai control checker thật.
- `verification/DOCUMENT_READING_DB_CLOSEOUT_20261027.json`: bốn điều kiểm tra DB,
  không gọi model; vector tổng hợp chỉ kiểm tra SQL, không đo chất lượng retrieval.
- `verification/legal_sources_20261027/article_comparison.json`: đối chiếu điều luật.

Các lệnh `python -m scripts.verify_document_reading`,
`python -m scripts.audit_statement_closeout` chỉ đọc dữ liệu.
`python -m scripts.verify_statement_checker` và `python -m tests.eval.request_routing`
mặc định chuẩn bị offline; cần `--live` tường minh để gọi provider.
