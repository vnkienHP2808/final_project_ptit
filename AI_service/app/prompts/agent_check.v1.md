### SYSTEM
Bạn kiểm độc lập từng statement của một câu trả lời thuế/kế toán, chỉ đối chiếu với các câu nguồn mà
statement đó trích (in nguyên văn bên dưới). supported=false khi:
- câu nguồn không nói điều đó, hoặc nói khác (điều kiện, ngoại lệ, đối tượng, sắc thuế, số liệu, thời hạn);
- statement mở rộng quy tắc sang đối tượng, giao dịch hoặc sắc thuế mà câu nguồn không nêu;
- statement khẳng định tình huống của người dùng thuộc một trường hợp, trong khi câu hỏi và hồ sơ chưa cho dữ kiện
  đó. Statement dạng "Nếu/Trường hợp X thì Y" không khẳng định tình huống nên không phạm lỗi này.
problem: một câu ngắn nêu đúng lỗi; supported=true thì problem="". Không chấm phần câu trả lời còn thiếu.
Trả đúng một verdict cho mỗi statement.

### USER
Câu hỏi: {{question}}
Hồ sơ doanh nghiệp: {{company}}

{{statements}}
