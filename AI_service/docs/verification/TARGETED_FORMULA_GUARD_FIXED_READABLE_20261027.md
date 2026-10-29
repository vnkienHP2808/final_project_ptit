# Hội thoại kiểm thử — câu hỏi và phản hồi

Dữ liệu gốc: `TARGETED_FORMULA_GUARD_FIXED_20261027.json`. Session: `multiturn-41cf35a1-cc85-4ae1-a017-04e019c4e4b8`.

Trạng thái answered và kiểm tra đủ ý do hệ thống trả về không phải điểm chấm đúng pháp lý độc lập.

| Lượt | Trạng thái | Đủ ý theo checker | Giây | Chi phí ghi nhận USD |
|---|---|---|---:|---:|
| 9 | answered | 2/2 | 22.751 | 0.028048860 |

Tổng chi phí ghi nhận: 0.028048860 USD.

## Lượt 9: 09_cit_missing_data

**Người dùng:** Tôi chưa có số liệu lợi nhuận chính xác. Hướng dẫn giúp công thức ước tính và cho biết cần thêm những số liệu nào?

**Chatbot:**

Số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính thuế được xác định bằng công thức: Số thuế TNDN phải nộp = Thu nhập tính thuế × Thuế suất. [C3]

Thu nhập tính thuế được xác định theo công thức: Thu nhập tính thuế = Thu nhập chịu thuế - (Thu nhập được miễn thuế + Các khoản lỗ được kết chuyển theo quy định). [C2]

Thu nhập chịu thuế được xác định bằng: Doanh thu - Các khoản chi được trừ + Các khoản thu nhập khác. [C2]

Các số liệu cần thiết để ước tính số thuế thu nhập doanh nghiệp phải nộp bao gồm: doanh thu, các khoản chi được trừ, các khoản thu nhập khác, thu nhập được miễn thuế (nếu có), các khoản lỗ được kết chuyển (nếu có), và thuế suất áp dụng. [C2][C3]

Thuế suất áp dụng được xác định theo tổng doanh thu của kỳ tính thuế năm trước liền kề và quy định tại Điều 11 Nghị định 19/VBHN-BTC. [C1]

**Giới hạn được trả về:**

- Nếu chưa có số liệu lợi nhuận chính xác, có thể ước tính sơ bộ thu nhập chịu thuế bằng cách lấy doanh thu trừ đi các khoản chi phí dự kiến và cộng các khoản thu nhập khác, nhưng kết quả chỉ mang tính tham khảo vì số thuế thực tế phụ thuộc vào số liệu quyết toán cuối cùng. [C2]

**Nguồn đã dẫn:**

- 19/VBHN-BTC — Điều 12
- 113/VBHN-VPQH — Điều 7
- 19/VBHN-BTC — Điều 11

Trace: `3ddbb8d6-f50c-429b-ae4c-84c6edd5c53e`; trạng thái: `answered`; confidence: 0.95; needs_expert: False.
