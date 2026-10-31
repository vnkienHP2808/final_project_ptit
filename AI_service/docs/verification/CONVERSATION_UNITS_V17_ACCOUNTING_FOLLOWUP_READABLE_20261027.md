# Hội thoại kiểm thử — câu hỏi và phản hồi

Dữ liệu gốc: `CONVERSATION_UNITS_V17_ACCOUNTING_FOLLOWUP_20261027.json`. Session: `multiturn-c313d058-89a3-4cac-8191-170856c1d295`.

Trạng thái answered và kiểm tra đủ ý do hệ thống trả về không phải điểm chấm đúng pháp lý độc lập.

| Lượt | Trạng thái | Đủ ý theo checker | Giây | Chi phí ghi nhận USD |
|---|---|---|---:|---:|
| 1 | answered | 1/2 | 34.175 | 0.050224688 |
| 2 | answered | 1/2 | 34.339 | 0.051734330 |

Tổng chi phí ghi nhận: 0.101959018 USD.

## Lượt 1: 01_location_invoice_filing

**Người dùng:** Công ty tôi bán lẻ thực phẩm và hàng tiêu dùng, muốn mở thêm địa điểm kinh doanh ở địa chỉ khác trong cùng tỉnh. Nhân viên sẽ bán hàng và xuất hóa đơn tại chỗ. Cần lưu ý gì về hóa đơn và kê khai thuế?

**Chatbot:**

Khi mở thêm địa điểm kinh doanh trong cùng tỉnh và xuất hóa đơn tại chỗ, công ty phải đảm bảo hóa đơn điện tử thể hiện đúng tên, địa chỉ, mã số thuế của người bán theo giấy chứng nhận đăng ký doanh nghiệp hoặc giấy chứng nhận đăng ký hoạt động chi nhánh nếu địa điểm đó là chi nhánh. [C3]

Nếu công ty có nhiều cơ sở bán hàng cùng sử dụng một loại hóa đơn điện tử có cùng ký hiệu, hóa đơn phải được lập theo thứ tự liên tục từ số nhỏ đến số lớn theo thời điểm ký số, ký điện tử trên hóa đơn. [C3]

Công ty bán lẻ thực phẩm và hàng tiêu dùng thuộc lĩnh vực kinh doanh siêu thị, nếu đáp ứng điều kiện về hạ tầng công nghệ thông tin và không thuộc trường hợp rủi ro cao về thuế, có thể sử dụng hóa đơn điện tử không có mã của cơ quan thuế khi bán hàng hóa tại địa điểm mới. [C4]

**Giới hạn được trả về:**

- Nếu địa điểm kinh doanh mới là chi nhánh hạch toán độc lập hoặc có đặc thù riêng về hóa đơn, cần đối chiếu thêm hướng dẫn về đăng ký, quản lý hóa đơn và kê khai thuế cho từng loại hình đơn vị phụ thuộc. [C3]
- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.
- Phần trả lời còn thiếu: kê khai thuế?.

**Nguồn đã dẫn:**

- 254/2026/NĐ-CP — Phụ lục (phần 2/16)
- 254/2026/NĐ-CP — Điều 6 > Khoản 1 > Điểm a–b

Trace: `8d949339-519d-42b5-acae-4f7f489403e6`; trạng thái: `answered`; confidence: 0.3; needs_expert: True.

## Lượt 2: 02_confirm_accounting

**Người dùng:** Địa điểm mới hạch toán phụ thuộc, không kê khai thuế riêng và cùng tỉnh với trụ sở chính. Hướng dẫn lại phần hóa đơn và kê khai thuế theo các thông tin này giúp tôi.

**Chatbot:**

Khi mở thêm địa điểm kinh doanh hạch toán phụ thuộc cùng tỉnh với trụ sở chính, công ty phải đảm bảo hóa đơn điện tử thể hiện đúng tên, địa chỉ, mã số thuế của người bán theo giấy chứng nhận đăng ký doanh nghiệp hoặc giấy chứng nhận đăng ký hoạt động chi nhánh nếu địa điểm đó là chi nhánh. [C3]

Nếu nhiều cơ sở bán hàng cùng sử dụng một loại hóa đơn điện tử có cùng ký hiệu, hóa đơn phải được lập theo thứ tự liên tục từ số nhỏ đến số lớn theo thời điểm ký số, ký điện tử trên hóa đơn. [C3]

Doanh nghiệp kinh doanh siêu thị, nếu đáp ứng điều kiện về hạ tầng công nghệ thông tin và không thuộc trường hợp rủi ro cao về thuế, có thể sử dụng hóa đơn điện tử không có mã của cơ quan thuế khi bán hàng hóa tại địa điểm mới. [C5]

Kỳ tính thuế thu nhập doanh nghiệp là tạm nộp theo quý và quyết toán năm, trừ trường hợp khai theo từng lần phát sinh theo quy định. [C6]

**Giới hạn được trả về:**

- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.
- Phần trả lời còn thiếu: kê khai thuế theo các thông tin này giúp tôi..

**Nguồn đã dẫn:**

- 254/2026/NĐ-CP — Phụ lục (phần 2/16)
- 254/2026/NĐ-CP — Điều 6 > Khoản 1 > Điểm a–b
- 89/2026/TT-BTC — Điều 21 > Khoản 1 > Điểm a

Trace: `b625b0b4-86b4-4225-a08e-9489d6a5f095`; trạng thái: `answered`; confidence: 0.3; needs_expert: True.
