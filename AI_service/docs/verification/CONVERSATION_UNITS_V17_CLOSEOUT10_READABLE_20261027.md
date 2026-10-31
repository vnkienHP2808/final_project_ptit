# Hội thoại kiểm thử — câu hỏi và phản hồi

Dữ liệu gốc: `CONVERSATION_UNITS_V17_CLOSEOUT10_20261027.json`. Session: `multiturn-e4aa659f-a3a0-4926-aae7-73fb2c7aaf26`.

Trạng thái answered và kiểm tra đủ ý do hệ thống trả về không phải điểm chấm đúng pháp lý độc lập.

| Lượt | Trạng thái | Đủ ý theo checker | Giây | Chi phí ghi nhận USD |
|---|---|---|---:|---:|
| 1 | answered | 1/1 | 18.312 | 0.019247666 |
| 2 | answered | 1/1 | 19.174 | 0.019287442 |
| 3 | answered | 2/2 | 20.515 | 0.024972376 |
| 4 | answered | 1/1 | 15.263 | 0.020115692 |
| 5 | answered | 1/1 | 20.961 | 0.021923126 |
| 6 | answered | 1/1 | 14.425 | 0.019014776 |
| 7 | answered | 2/2 | 17.158 | 0.020881106 |
| 8 | insufficient_evidence | chưa có | 15.512 | 0.032167084 |
| 9 | answered | 1/2 | 28.607 | 0.043710222 |
| 10 | answered | 3/4 | 35.088 | 0.051448078 |

Tổng chi phí ghi nhận: 0.272767568 USD.

## Lượt 1: 01_new_location

**Người dùng:** Công ty tôi là doanh nghiệp bán lẻ thực phẩm và hàng tiêu dùng, hiện có một siêu thị ở quận 1. Tôi muốn mở thêm một địa điểm ở quận 3. Cần làm thủ tục gì?

**Chatbot:**

Khi công ty muốn mở thêm một địa điểm kinh doanh ở quận 3, cần thực hiện thủ tục thông báo lập địa điểm kinh doanh với Cơ quan đăng ký kinh doanh cấp tỉnh nơi đặt địa điểm kinh doanh. [C1]

Hồ sơ thông báo lập địa điểm kinh doanh bao gồm thông báo lập địa điểm kinh doanh. [C1]

Doanh nghiệp phải gửi hồ sơ thông báo lập địa điểm kinh doanh trong thời hạn 10 ngày kể từ ngày quyết định lập địa điểm kinh doanh. [C1]

Trong thời hạn 03 ngày làm việc kể từ ngày nhận được hồ sơ hợp lệ, Cơ quan đăng ký kinh doanh cấp tỉnh cập nhật thông tin về địa điểm kinh doanh trong Cơ sở dữ liệu quốc gia về đăng ký doanh nghiệp. [C1]

Trường hợp doanh nghiệp có nhu cầu, Cơ quan đăng ký kinh doanh cấp tỉnh cấp Giấy chứng nhận đăng ký địa điểm kinh doanh cho doanh nghiệp. [C1]

**Giới hạn được trả về:**

- Nguồn chỉ quy định hồ sơ gồm thông báo lập địa điểm kinh doanh, không liệt kê thêm giấy tờ khác; [C1]
- nếu có yêu cầu bổ sung từ văn bản hướng dẫn, cần đối chiếu thêm. [C1]

**Nguồn đã dẫn:**

- 168/2025/NĐ-CP — Điều 30

Trace: `b52bbae2-58d5-4b65-a403-05ecdf41c9f3`; trạng thái: `answered`; confidence: 0.95; needs_expert: False.

## Lượt 2: 02_branch_or_location

**Người dùng:** Địa điểm mới vẫn cùng công ty, chỉ khác địa chỉ. Vậy có cần đăng ký thành chi nhánh không?

**Chatbot:**

Khi công ty mở thêm một địa điểm kinh doanh mới tại quận 3, không bắt buộc phải đăng ký thành chi nhánh mà có thể thực hiện thủ tục thông báo lập địa điểm kinh doanh với Cơ quan đăng ký kinh doanh cấp tỉnh nơi đặt địa điểm kinh doanh. [C1][C3]

Địa điểm kinh doanh là nơi doanh nghiệp tiến hành hoạt động kinh doanh cụ thể, khác với chi nhánh về chức năng và thủ tục đăng ký. [C2]

**Nguồn đã dẫn:**

- 168/2025/NĐ-CP — Điều 30
- 67/VBHN-VPQH — Điều 45 > Khoản 1–6
- 67/VBHN-VPQH — Điều 44 > Khoản 1–3

Trace: `8040b14a-ed4e-4401-bc86-818008b401a3`; trạng thái: `answered`; confidence: 0.98; needs_expert: False.

## Lượt 3: 03_invoice_at_location

**Người dùng:** Ở địa điểm mới, nhân viên sẽ bán hàng và xuất hóa đơn tại chỗ. Có cần lưu ý gì về hóa đơn và kê khai thuế không?

**Chatbot:**

Khi mở thêm địa điểm kinh doanh ở quận 3, nhân viên bán hàng tại chỗ có thể xuất hóa đơn điện tử tại địa điểm này, nhưng trên hóa đơn phải thể hiện đúng tên, địa chỉ, mã số thuế của công ty theo giấy chứng nhận đăng ký doanh nghiệp. [C2]

Nếu công ty sử dụng chung một hệ thống hóa đơn điện tử cho nhiều địa điểm, hóa đơn phải được lập theo thứ tự liên tục từ số nhỏ đến số lớn theo thời điểm ký số, ký điện tử trên hóa đơn. [C2]

Công ty bán lẻ siêu thị, nếu đáp ứng điều kiện về hạ tầng công nghệ thông tin và không thuộc trường hợp rủi ro cao về thuế, có thể sử dụng hóa đơn điện tử không có mã của cơ quan thuế khi bán hàng tại địa điểm mới. [C4]

Khi bán hàng tại địa điểm mới, công ty phải lập hóa đơn giao cho người mua và đồng thời lập bảng kê hàng hóa bán ra gửi về trụ sở chính để trụ sở chính lập hóa đơn giá trị gia tăng cho hàng hóa thực tế tiêu thụ giao cho địa điểm kinh doanh. [C1]

Địa điểm kinh doanh là cơ sở hạch toán phụ thuộc, nên việc kê khai, nộp thuế giá trị gia tăng đối với số hàng xuất bán cho người mua tại địa điểm này được thực hiện và công ty được kê khai, khấu trừ thuế giá trị gia tăng đầu vào theo hóa đơn giá trị gia tăng của trụ sở chính xuất cho. [C1]

**Giới hạn được trả về:**

- Việc sử dụng hóa đơn điện tử không có mã của cơ quan thuế tại địa điểm mới chỉ áp dụng nếu công ty đáp ứng đầy đủ điều kiện về hệ thống công nghệ thông tin và không thuộc trường hợp rủi ro cao về thuế theo quy định của Bộ trưởng Bộ Tài chính. [C4]

**Nguồn đã dẫn:**

- 254/2026/NĐ-CP — Phụ lục (phần 2/16)
- 254/2026/NĐ-CP — Điều 6 > Khoản 1 > Điểm a–b
- 254/2026/NĐ-CP — Điều 6 > Khoản 3 > Điểm d

Trace: `62583d70-9316-484c-acb1-c4dff1a947dc`; trạng thái: `answered`; confidence: 0.95; needs_expert: False.

## Lượt 4: 04_input_vat_unpaid

**Người dùng:** Bên tôi thường mua hàng từ nhiều nhà cung cấp. Một số hóa đơn đầu vào chưa thanh toán ngay thì có được kê khai khấu trừ thuế GTGT không?

**Chatbot:**

Công ty bán lẻ thực phẩm và hàng tiêu dùng áp dụng phương pháp khấu trừ, khi mua hàng hóa, dịch vụ từ nhiều nhà cung cấp, đối với hóa đơn đầu vào chưa thanh toán ngay (mua trả chậm, trả góp), vẫn được kê khai, khấu trừ thuế giá trị gia tăng đầu vào nếu có hợp đồng mua hàng hóa, dịch vụ bằng văn bản, hóa đơn giá trị gia tăng và chứng từ thanh toán qua ngân hàng của hàng hóa, dịch vụ mua trả chậm, trả góp. [C2]

Trường hợp chưa đến thời điểm thanh toán theo hợp đồng, công ty vẫn được kê khai, khấu trừ thuế giá trị gia tăng đầu vào đối với hóa đơn đầu vào chưa thanh toán ngay. [C2]

**Nguồn đã dẫn:**

- 119/2014/TT-BTC — Điều 3 > Khoản 6 > Điểm a

Trace: `ae52b393-77b1-42bf-9734-d1caa06b9645`; trạng thái: `answered`; confidence: 0.95; needs_expert: False.

## Lượt 5: 05_spoiled_inventory

**Người dùng:** Nếu hàng thực phẩm hết hạn hoặc hư hỏng phải tiêu hủy thì kế toán cần lưu hồ sơ gì để tính vào chi phí?

**Chatbot:**

Để tính vào chi phí được trừ khi tiêu hủy hàng thực phẩm hết hạn hoặc hư hỏng, kế toán cần lưu giữ quyết định của người có thẩm quyền tại doanh nghiệp về việc hủy hàng hóa, nguyên liệu, vật tư, linh kiện. [C1]

Kế toán cần lập và lưu giữ biên bản kiểm kê giá trị hàng hóa, trong đó ghi rõ nguyên nhân, chủng loại, số lượng, giá trị, phương án xử lý đối với hàng hóa tiêu hủy, có xác nhận, chữ ký và chịu trách nhiệm của đại diện hợp pháp doanh nghiệp. [C1]

Cần có quyết định thành lập Hội đồng xử lý việc tiêu hủy hàng hóa, nguyên liệu, vật tư, linh kiện. [C1]

Cần lưu giữ quyết định xử lý của Hội đồng xử lý về việc tiêu hủy hàng hóa, nguyên liệu, vật tư, linh kiện. [C1]

**Nguồn đã dẫn:**

- 20/2026/TT-BTC — Điều 3 > Khoản 9 > Điểm e, g

Trace: `98e41792-4379-4108-8b3d-72a609ca6680`; trạng thái: `answered`; confidence: 0.98; needs_expert: False.

## Lượt 6: 06_cit_rate_30b

**Người dùng:** Doanh thu năm trước của công ty là 30 tỷ đồng. Thuế suất TNDN bên tôi áp dụng là bao nhiêu?

**Chatbot:**

Với doanh thu năm trước là 30 tỷ đồng, công ty áp dụng thuế suất thuế thu nhập doanh nghiệp 17%. [C2]

Tổng doanh thu dùng để xác định mức thuế suất là tổng doanh thu từ hoạt động bán hàng, cung cấp dịch vụ (không bao gồm các khoản giảm trừ doanh thu), doanh thu từ hoạt động tài chính và thu nhập khác trên Phụ lục kết quả hoạt động sản xuất kinh doanh kèm theo tờ khai quyết toán thuế thu nhập doanh nghiệp của kỳ tính thuế năm trước liền kề. [C2]

**Nguồn đã dẫn:**

- 19/VBHN-BTC — Điều 11

Trace: `6d3c9c89-c724-46db-a9b1-cc21e8d2dd57`; trạng thái: `answered`; confidence: 0.98; needs_expert: False.

## Lượt 7: 07_cit_revenue_changes

**Người dùng:** Nếu năm nay doanh thu tăng lên 55 tỷ thì thuế suất có đổi ngay không, hay căn cứ vào doanh thu năm trước?

**Chatbot:**

Nếu năm nay doanh thu của công ty tăng lên 55 tỷ đồng thì thuế suất thuế thu nhập doanh nghiệp không đổi ngay trong năm đó mà vẫn căn cứ vào tổng doanh thu của kỳ tính thuế năm trước liền kề để xác định thuế suất áp dụng. [C2]

Thuế suất thuế thu nhập doanh nghiệp của công ty bán lẻ thực phẩm và hàng tiêu dùng được xác định dựa trên tổng doanh thu của kỳ tính thuế thu nhập doanh nghiệp trước liền kề, không phải doanh thu phát sinh trong năm hiện tại. [C2]

**Nguồn đã dẫn:**

- 113/VBHN-VPQH — Điều 10

Trace: `ca5f6df9-a988-4ee0-9018-2b8a803d32d2`; trạng thái: `answered`; confidence: 0.98; needs_expert: False.

## Lượt 8: 08_cit_calculation

**Người dùng:** Vậy muốn ước tính số thuế TNDN phải nộp thì tôi lấy doanh thu nhân với thuế suất đó đúng không?

**Chatbot:**

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Giới hạn được trả về:**

- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.

Trace: `488341b1-0cbe-4d2d-92af-a9e3ec897df9`; trạng thái: `insufficient_evidence`; confidence: 0.3; needs_expert: True.

## Lượt 9: 09_cit_missing_data

**Người dùng:** Tôi chưa có số liệu lợi nhuận chính xác. Hướng dẫn giúp công thức ước tính và cho biết cần thêm những số liệu nào?

**Chatbot:**

Công thức tính số thuế thu nhập doanh nghiệp phải nộp trong kỳ tính thuế là: Số thuế TNDN phải nộp = Thu nhập tính thuế × Thuế suất, trừ trường hợp quy định tại các khoản riêng về tính thuế trên doanh thu. [C1][C2]

**Giới hạn được trả về:**

- Nếu chỉ lấy doanh thu nhân với thuế suất sẽ không đúng với phương pháp tính thuế thu nhập doanh nghiệp thông thường, vì cần xác định thu nhập tính thuế (doanh thu trừ chi phí hợp lý, hợp lệ và các khoản điều chỉnh khác) trước khi áp dụng thuế suất. [C1][C2]
- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.
- Chưa đủ nguồn để trả lời phần: cho biết cần thêm những số liệu nào?.

**Nguồn đã dẫn:**

- 113/VBHN-VPQH — Điều 11
- 19/VBHN-BTC — Điều 12

Trace: `bb290198-fad2-45f7-bb30-6f4796949906`; trạng thái: `answered`; confidence: 0.3; needs_expert: True.

## Lượt 10: 10_summary

**Người dùng:** Tóm tắt giúp tôi các việc kế toán nên chuẩn bị trước khi mở địa điểm mới, kèm căn cứ pháp lý cho từng việc.

**Chatbot:**

Kế toán cần chuẩn bị hồ sơ thông báo lập địa điểm kinh doanh mới tại quận 3 và gửi đến Cơ quan đăng ký kinh doanh cấp tỉnh nơi đặt địa điểm kinh doanh trong thời hạn 10 ngày kể từ ngày quyết định lập địa điểm. [C1]

Hồ sơ thông báo lập địa điểm kinh doanh bao gồm thông báo lập địa điểm kinh doanh. [C1]

Khi xuất hóa đơn tại địa điểm mới, hóa đơn phải thể hiện đúng tên, địa chỉ, mã số thuế của công ty theo giấy chứng nhận đăng ký doanh nghiệp. [C3]

Nếu sử dụng chung một hệ thống hóa đơn điện tử cho nhiều địa điểm, hóa đơn phải được lập theo thứ tự liên tục từ số nhỏ đến số lớn theo thời điểm ký số, ký điện tử trên hóa đơn. [C3]

Khi bán hàng tại địa điểm mới, kế toán phải lập hóa đơn giao cho người mua và đồng thời lập bảng kê hàng hóa bán ra gửi về trụ sở chính để trụ sở chính lập hóa đơn giá trị gia tăng cho hàng hóa thực tế tiêu thụ giao cho địa điểm kinh doanh. [C2]

Địa điểm kinh doanh là cơ sở hạch toán phụ thuộc, nên việc kê khai, nộp thuế giá trị gia tăng đối với số hàng xuất bán cho người mua tại địa điểm này được thực hiện và công ty được kê khai, khấu trừ thuế giá trị gia tăng đầu vào theo hóa đơn giá trị gia tăng của trụ sở chính xuất cho. [C2]

**Giới hạn được trả về:**

- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.
- Phần trả lời còn thiếu: chỉ khác địa chỉ. Vậy có cần đăng ký thành chi nhánh không?.

**Nguồn đã dẫn:**

- 168/2025/NĐ-CP — Điều 30
- 254/2026/NĐ-CP — Phụ lục (phần 2/16)
- 254/2026/NĐ-CP — Điều 6 > Khoản 3 > Điểm d

Trace: `bb526ed2-f0ed-448d-a839-964f80beaf83`; trạng thái: `answered`; confidence: 0.3; needs_expert: True.
