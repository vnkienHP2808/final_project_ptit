# Hội thoại kiểm thử — câu hỏi và phản hồi

Dữ liệu gốc: `CIT_CALCULATION_SINGLE_LIVE_20261028.json`. Session: `multiturn-86e413ab-4b8e-4fda-90ff-cf09257adf62`.

Trạng thái answered và kiểm tra đủ ý do hệ thống trả về không phải điểm chấm đúng pháp lý độc lập.

| Lượt | Trạng thái | Đủ ý theo checker | Giây | Chi phí ghi nhận USD |
|---|---|---|---:|---:|
| 1 | answered | 3/3 | 31.895 | 0.048107568 |

Tổng chi phí ghi nhận: 0.048107568 USD.

## Lượt 1: cit_prior_revenue_2_5bn_taxable_income_500m

**Người dùng:** Công ty tôi kinh doanh siêu thị, hoạt động từ năm 2018. Tổng doanh thu năm 2025 là 2,5 tỷ đồng; thu nhập tính thuế TNDN năm 2026 đã xác định là 500 triệu đồng, toàn bộ từ hoạt động bán lẻ siêu thị. Công ty không phải là công ty con, không có quan hệ liên kết, không thuộc diện miễn/giảm hoặc ưu đãi thuế TNDN và không trích Quỹ phát triển khoa học và công nghệ. Theo quy định áp dụng ngày 28/10/2026, ước tính công ty phải nộp bao nhiêu tiền thuế TNDN cho năm 2026? Nêu thuế suất và cách tính.

**Chatbot:**

Công ty kinh doanh siêu thị với tổng doanh thu năm 2025 là 2,5 tỷ đồng, không thuộc diện ưu đãi, sẽ áp dụng thuế suất thuế thu nhập doanh nghiệp 15% cho năm 2026. [C4]

Số tiền thuế thu nhập doanh nghiệp phải nộp cho năm 2026 được tính bằng thu nhập tính thuế nhân với thuế suất 15%, tương ứng 500 triệu đồng x 15% = 75 triệu đồng. [C3][C4]

Công thức tính số thuế thu nhập doanh nghiệp phải nộp là: Số thuế TNDN phải nộp = Thu nhập tính thuế x Thuế suất. [C3]

**Nguồn đã dẫn:**

- 113/VBHN-VPQH — Điều 10
- 113/VBHN-VPQH — Điều 11

Trace: `04032245-aeb5-48ab-a151-3c15c76e5712`; trạng thái: `answered`; confidence: 1.0; needs_expert: True.
