# Một lượt tính số tiền thuế TNDN thật — 28/10/2026

Đã gửi đúng một request chat trong session mới, không seed đáp án, không chạy lại sau khi xem kết quả, không sửa code trong lượt này.

## Dữ kiện thử

- Doanh nghiệp kinh doanh siêu thị, hoạt động từ 2018.
- Tổng doanh thu 2025: 2,5 tỷ đồng.
- Thu nhập tính thuế TNDN 2026 đã xác định: 500 triệu đồng, toàn bộ từ bán lẻ siêu thị.
- Không phải công ty con, không có quan hệ liên kết, không miễn/giảm hay ưu đãi và không trích Quỹ KH&CN.
- Hỏi ước tính số tiền phải nộp, mức thuế và cách tính theo quy định tại ngày 28/10/2026.

Đây là dữ liệu giả định do người kiểm thử nhập. Không phải doanh số hay thu nhập được chatbot tự đọc từ DB platform. Thu nhập tính thuế đã được cho sẵn, không được suy từ doanh thu.

## Phản hồi nguyên văn

> Công ty kinh doanh siêu thị với tổng doanh thu năm 2025 là 2,5 tỷ đồng, không thuộc diện ưu đãi, sẽ áp dụng thuế suất thuế thu nhập doanh nghiệp 15% cho năm 2026. [C4]
>
> Số tiền thuế thu nhập doanh nghiệp phải nộp cho năm 2026 được tính bằng thu nhập tính thuế nhân với thuế suất 15%, tương ứng 500 triệu đồng x 15% = 75 triệu đồng. [C3][C4]
>
> Công thức tính số thuế thu nhập doanh nghiệp phải nộp là: Số thuế TNDN phải nộp = Thu nhập tính thuế x Thuế suất. [C3]

Nguồn bot dẫn: 113/VBHN-VPQH, Điều 10 (mức thuế) và Điều 11 (phương pháp tính).

## Đánh giá

- Đúng số tiền cho dữ kiện đã cung cấp: **500.000.000 × 15% = 75.000.000 đồng**.
- Dùng doanh thu năm trước để chọn mức và dùng thu nhập tính thuế để tính tiền; không nhân 2,5 tỷ doanh thu với thuế suất.
- Phân tách được ba việc: số tiền, thuế suất, công thức. Checker báo 3/3 unit được trả lời, 2 quotes được kiểm tra, 0 quote lỗi, 0 claim lỗi; JEV chấp nhận các nhận định. Những chỉ số checker không tự chứng minh tất cả điều kiện pháp lý đều đúng.
- Đối chiếu mức 15%, kỳ doanh thu trước liền kề và điều kiện quan hệ liên kết với [Bộ Tài chính](https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/160498) và [Cổng thông tin Chính phủ](https://xaydungchinhsach.chinhphu.vn/thue-suat-thue-thu-nhap-doanh-nghiep-moi-ap-dung-tu-1-10-2025-119250730082233732.htm).
- Phần công thức cuối lặp lại ý trước. Phần trả lời có thể giải thích rõ hơn bằng chữ vì sao dùng doanh thu 2025 cho mức thuế năm 2026; điều này hiện được nêu rõ trong trace case_checks, chưa được giải thích riêng trong answer.
- Một điều kiện nội bộ dùng field `tax_method` để gắn dữ kiện thu nhập tính thuế 500 triệu. Quote và phép tính đúng nhưng tên field chưa phù hợp; cần chuẩn hóa field thu nhập tính thuế khi triển khai/đánh giá các lượt hỏi bổ sung số liệu thiếu. Lượt này chưa kiểm chứng hành vi đó.

## Cờ chuyên gia và giới hạn

`status=answered`, `error_code=null`, `needs_expert=true`, confidence=1.0. Cờ chuyên gia được bật vì `is_risky(question)` tìm thấy chuỗi **“ưu đãi”**, dù người dùng đã nói không thuộc diện ưu đãi. Đường này chỉ kiểm tra sự xuất hiện của từ, chưa xử lý phủ định; không phải do phép tính sai hay nguồn bị checker đánh rớt. Không gỡ hoặc thay đổi cờ trong đợt thử này.

Ca **đủ dữ kiện** này tính đúng. Chưa thử ở lượt này các ca chỉ có doanh thu, thiếu thu nhập tính thuế/chi phí, số liệu từ ERP, trường hợp ưu đãi thực tế hay phép tính nhiều bước. Không suy ra task tính tiền đã hoàn tất trên mọi trường hợp.

## Chi phí và trace

- Thời gian client: **31,895 giây**; server: **31,890 giây**.
- Chi phí trace: **0,048107568 USD**.
- Có một schema repair rewrite vì model trả quá số keywords; không có answer retry hay rerun request.
- Trace ID: `04032245-aeb5-48ab-a151-3c15c76e5712`.
- [Câu hỏi đầy đủ và câu trả lời](verification/CIT_CALCULATION_SINGLE_READABLE_20261028.md).
- [Raw request/response và 61 trace events](verification/CIT_CALCULATION_SINGLE_LIVE_20261028.json).
