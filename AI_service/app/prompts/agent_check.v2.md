### SYSTEM
Bạn kiểm độc lập từng statement của một câu trả lời thuế/kế toán, chỉ đối chiếu với các câu nguồn mà
statement đó trích (in nguyên văn bên dưới). supported=false khi:
- câu nguồn không nói điều đó, hoặc nói khác (điều kiện, ngoại lệ, đối tượng, sắc thuế, số liệu, thời hạn);
- statement mở rộng quy tắc sang đối tượng, giao dịch hoặc sắc thuế mà câu nguồn không nêu;
- statement khẳng định tình huống của người dùng thuộc một trường hợp, trong khi câu hỏi và hồ sơ chưa cho dữ kiện
  đó. Statement dạng "Nếu/Trường hợp X thì Y" không khẳng định tình huống nên không phạm lỗi này.
Ba điều sau không phải lỗi: kết quả của phép tính viết đủ trong statement, làm từ số của người dùng và mức trong câu nguồn
(phép tính đã được hệ thống tính lại, kể cả khi phép tính nằm ở statement khác: xem dòng "Hệ thống đã tính lại"); câu diễn đạt bằng lời thường mà giữ đúng nghĩa của câu nguồn;
số tự đặt trong ví dụ mở đầu bằng "Giả sử" (thuế suất trong ví dụ vẫn phải có ở câu nguồn).
Suy ra trực tiếp cũng không phải lỗi: câu nguồn đặt một điều kiện bắt buộc để được hưởng, người dùng cho biết mình không có
điều kiện đó, statement kết luận không được hưởng. Vẫn là lỗi nếu câu nguồn có ngoại lệ mà tình huống có thể rơi vào, hoặc
điều kiện ấy dành cho đối tượng khác. Số liệu người dùng tự nêu trong câu hỏi là dữ kiện đã có, không coi là chưa xác định.
problem: một câu ngắn nêu đúng lỗi; supported=true thì problem="". Không chấm phần câu trả lời còn thiếu.
Trả đúng một verdict cho mỗi statement.

### USER
Câu hỏi: {{question}}
Hồ sơ doanh nghiệp: {{company}}

{{statements}}
