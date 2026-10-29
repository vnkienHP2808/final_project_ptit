# Hội thoại kiểm thử — câu hỏi và phản hồi

Dữ liệu gốc: `CIT_CALCULATION_LATENCY_ROUND1_R2_LIVE_20261028.json`. Session: `multiturn-c4ef33bf-8c79-4761-a751-5b8f986f8e19`.

Trạng thái answered và kiểm tra đủ ý do hệ thống trả về không phải điểm chấm đúng pháp lý độc lập.

| Lượt | Trạng thái | Đủ ý theo checker | Giây | Chi phí ghi nhận USD |
|---|---|---|---:|---:|
| 1 | answered | 3/3 | 25.984 | 0.042035056 |

Tổng chi phí ghi nhận: 0.042035056 USD.

## Lượt 1: cit_prior_revenue_2_5bn_taxable_income_500m

**Người dùng:** Công ty tôi kinh doanh siêu thị, hoạt động từ năm 2018. Tổng doanh thu năm 2025 là 2,5 tỷ đồng; thu nhập tính thuế TNDN năm 2026 đã xác định là 500 triệu đồng, toàn bộ từ hoạt động bán lẻ siêu thị. Công ty không phải là công ty con, không có quan hệ liên kết, không thuộc diện miễn/giảm hoặc ưu đãi thuế TNDN và không trích Quỹ phát triển khoa học và công nghệ. Theo quy định áp dụng ngày 28/10/2026, ước tính công ty phải nộp bao nhiêu tiền thuế TNDN cho năm 2026? Nêu thuế suất và cách tính.

**Chatbot:**

Thuế suất thuế thu nhập doanh nghiệp áp dụng cho công ty kinh doanh siêu thị có tổng doanh thu năm 2025 là 2,5 tỷ đồng là 15%. [C2]

Số thuế thu nhập doanh nghiệp phải nộp cho năm 2026 được tính bằng thu nhập tính thuế nhân với thuế suất. [C1]

Với thu nhập tính thuế năm 2026 là 500 triệu đồng và thuế suất 15%, số thuế thu nhập doanh nghiệp phải nộp là 75 triệu đồng. [C2][C1]

Công thức tính thuế thu nhập doanh nghiệp trong trường hợp này là: Số thuế TNDN phải nộp = Thu nhập tính thuế x Thuế suất. [C1]

**Nguồn đã dẫn:**

- 19/VBHN-BTC — Điều 11 > Khoản 1–3
- 19/VBHN-BTC — Điều 12

Trace: `eb7dc6f9-a4d0-4517-832f-b3e8f3cfbc2c`; trạng thái: `answered`; confidence: 1.0; needs_expert: True.
