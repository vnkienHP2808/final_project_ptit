# Câu hỏi vàng ứng viên — cần duyệt tay

Sinh bởi `google/gemini-2.5-pro` ngày 2026-10-16. Đây là bản nháp: kiểm tra từng câu với đoạn nguồn, sửa hoặc loại, rồi chốt đúng 50 câu vào `golden_qa.jsonl`. Cột *Duyệt* để bạn đánh dấu (✔ giữ, ✎ sửa, ✘ bỏ).

## Nhóm 1 — Tra cứu một điều khoản (sinh 32, chọn 20)

### gqa_001  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi chuẩn bị ký hợp đồng mua một dây chuyền sản xuất của nhà cung cấp nước ngoài. Hợp đồng này bao gồm cả việc cung cấp máy móc và cử chuyên gia của họ sang Việt Nam để lắp đặt. Tuy nhiên, trong hợp đồng họ chỉ ghi một giá gộp cho cả gói, chứ không tách riêng giá trị máy móc là bao nhiêu, giá trị dịch vụ lắp đặt là bao nhiêu. Vậy khi tôi tính thuế nhà thầu để nộp thay, phần thuế giá trị gia tăng sẽ áp dụng tỷ lệ bao nhiêu ạ?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 69/2025/TT-BTC  ·  **expected_path:** Điều 9 > Khoản 6 > Điểm c
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Nếu hợp đồng không tách riêng được giá trị máy móc, thiết bị và giá trị các dịch vụ thì áp dụng tỷ lệ 3% để tính thuế giá trị gia tăng trên doanh thu.
- **Trích nguồn:**

  > Điều 9. Thuế giá trị gia tăng áp dụng đối với tổ chức, cá nhân nước ngoài kinh doanh tại Việt Nam 6. Tỷ lệ % để tính thuế giá trị gia tăng trên doanh thu: c) Đối với hợp đồng cung cấp máy móc, thiết bị có kèm theo các dịch vụ thực hiện tại Việt Nam, nếu tách riêng được giá trị máy móc, thiết bị và giá trị các dịch vụ khi xác định số thuế giá trị gia tăng phải nộp thì áp dụng tỷ lệ % để tính thuế giá trị gia tăng trên doanh thu của từng phần giá trị hợp đồng. Trường hợp trong hợp đồng không tách riêng được giá trị máy móc, thiết bị và giá trị các dịch vụ thì áp dụng tỷ lệ % để tính thuế giá trị…

### gqa_002  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi nghe nói sắp có luật thuế GTGT mới, nhưng lại thấy có 2 mốc thời gian hiệu lực khác nhau là tháng 7/2025 và tháng 1/2026. Cho tôi hỏi luật mới này chính thức áp dụng từ khi nào, và cái mốc thời gian năm 2026 là dành cho quy định nào vậy?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 114/VBHN-VPQH  ·  **expected_path:** Điều 18 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Luật thuế giá trị gia tăng mới sẽ có hiệu lực thi hành từ ngày 01/07/2025. Riêng quy định về mức doanh thu của hộ, cá nhân kinh doanh không chịu thuế sẽ có hiệu lực từ ngày 01/01/2026.
- **Trích nguồn:**

  > Điều 18. Hiệu lực thi hành 1. Luật này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025, trừ trường hợp quy định tại khoản 2 Điều này. 2. Quy định về mức doanh thu của hộ, cá nhân sản xuất, kinh doanh thuộc đối tượng không chịu thuế tại khoản 25 Điều 5 của Luật này và Điều 17 của Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026. 3. Luật Thuế giá trị gia tăng số 13/2008/QH12 đã được sửa đổi, bổ sung một số điều theo Luật số 31/2013/QH13, Luật số 71/2014/QH13 và Luật số 106/2016/QH13 hết hiệu lực kể từ ngày Luật này có hiệu lực thi hành.

### gqa_003  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty tôi có một nhân viên trước đây bị khởi tố oan sai. Nay bạn ấy được minh oan và nhận một khoản tiền bồi thường từ cơ quan nhà nước. Kế toán công ty tôi đang thắc mắc là khi tính thuế thu nhập cá nhân cho bạn nhân viên này, có phải cộng cả khoản tiền bồi thường đó vào không?
- **Loại thuế:** VAT, PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 92/2015/TT-BTC  ·  **expected_path:** Điều 12 > Khoản 3 (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khoản thu nhập từ tiền bồi thường cho người bị oan theo quyết định của cơ quan tố tụng sẽ không phải tính thuế thu nhập cá nhân. Căn cứ để xác định là quyết định của cơ quan nhà nước và chứng từ chi trả tiền bồi thường.
- **Trích nguồn:**

  > Điều 12. Sửa đổi, bổ sung Điều 3 Thông tư số 111/2013/TT-BTC như sau: thu nhập từ bồi thường cho người bị oan do cơ quan có thẩm quyền trong hoạt động tố tụng hình sự quyết định. Căn cứ xác định khoản bồi thường này là quyết định của cơ quan Nhà nước có thẩm quyền buộc cơ quan hoặc cá nhân có quyết định sai phải bồi thường và chứng từ chi bồi thường. n.5) Thu nhập từ bồi thường thiệt hại ngoài hợp đồng theo quy định của Bộ Luật dân sự.”

### gqa_004  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình ở Việt Nam chuyên cung cấp dịch vụ tư vấn cho các doanh nghiệp khác cũng ở Việt Nam. Cho mình hỏi loại dịch vụ này của bên mình có thuộc diện chịu thuế giá trị gia tăng không?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 114/VBHN-VPQH  ·  **expected_path:** Điều 3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Theo quy định, dịch vụ được sử dụng cho hoạt động kinh doanh tại Việt Nam là đối tượng phải chịu thuế giá trị gia tăng.
- **Trích nguồn:**

  > Điều 3. Đối tượng chịu thuế Hàng hóa, dịch vụ sử dụng cho sản xuất, kinh doanh và tiêu dùng ở Việt Nam là đối tượng chịu thuế giá trị gia tăng, trừ các đối tượng quy định tại Điều 5 của Luật này.

### gqa_005  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình vừa được duyệt gia hạn nộp thuế đất cho kỳ này. Nhưng sau đó bên mình kiểm tra lại và phát hiện phải nộp bổ sung, làm tăng số tiền thuế đất phải nộp lên. Vậy cho mình hỏi cái phần nộp tăng thêm đó có bị tính lãi chậm nộp trong thời gian được gia hạn không?
- **Loại thuế:** VAT, CIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 245/2026/NĐ-CP  ·  **expected_path:** Điều 4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không. Trường hợp khai bổ sung làm tăng số tiền thuế đất phải nộp của kỳ được gia hạn thì doanh nghiệp sẽ không bị tính tiền chậm nộp trong khoảng thời gian được gia hạn đó.
- **Trích nguồn:**

  > Điều 4. Xử lý tiền chậm nộp Không tính tiền chậm nộp đối với số tiền thuế, tiền thuê đất được gia hạn trong khoảng thời gian được gia hạn thời hạn nộp (bao gồm cả trường hợp người nộp thuế gửi Văn bản đề nghị gia hạn cho cơ quan thuế sau khi đã nộp hồ sơ khai thuế theo quy định tại khoản 2 Điều 3 Nghị định này; trường hợp người nộp thuế khai bổ sung làm tăng số thuế phải nộp của kỳ tính thuế được gia hạn và trường hợp cơ quan có thẩm quyền qua kiểm tra, thanh tra xác định người nộp thuế được gia hạn có số phải nộp tăng thêm của các kỳ tính thuế được gia hạn). Trường hợp Hệ thống thông tin quản…

### gqa_006  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi đang kinh doanh một quán ăn vặt, giờ muốn mở thêm một chi nhánh nữa ở quận khác. Tôi có cần phải báo cáo gì cho cơ quan thuế không, hay cứ mở bán thôi? Nếu có thì làm thủ tục gì ạ?
- **Loại thuế:** VAT, HKD  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 18/2026/TT-BTC  ·  **expected_path:** Điều 3 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khi mở thêm địa điểm kinh doanh, hộ kinh doanh của bạn phải gửi Thông báo về việc thành lập địa điểm kinh doanh đến cơ quan thuế đang quản lý trụ sở chính. Thủ tục này được thực hiện theo Mẫu số 01/TB-ĐĐKD.
- **Trích nguồn:**

  > Điều 3. Thông báo địa điểm kinh doanh 1. Hộ kinh doanh, cá nhân kinh doanh gửi Thông báo về việc thành lập địa điểm kinh doanh, thay đổi thông tin, tạm ngừng kinh doanh, chấm dứt hoạt động địa điểm kinh doanh đến cơ quan thuế quản lý trụ sở kinh doanh quy định tại điểm đ khoản 4 Điều 8 Nghị định số 68/2026/NĐ-CP theo Mẫu số 01/TB-ĐĐKD ban hành kèm theo Thông tư này. 2. Cơ quan thuế gửi thông báo cho người nộp thuế biết theo Mẫu số 02/TB-ĐĐKD ban hành kèm theo Thông tư này.

### gqa_007  ·  Duyệt: ☐
- **Câu hỏi:** Bên công ty em chuyên cung cấp các dịch vụ y tế, đang chịu thuế suất GTGT 5%. Sắp tới em định làm thủ tục hoàn thuế nhưng đang không biết tìm quy định về cách tính số tiền được hoàn ở đâu, do cơ quan nào hướng dẫn cụ thể ạ?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 18/VBHN-BTC  ·  **expected_path:** Điều 31 (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Cách xác định số thuế giá trị gia tăng được hoàn đối với dịch vụ chịu thuế suất 5% sẽ do Bộ Tài chính quy định.
- **Trích nguồn:**

  > Điều 31. Hoàn thuế đối với hàng hóa, dịch vụ chịu thuế suất thuế giá trị gia tăng 5% Bộ Tài chính quy định cách xác định số thuế giá trị gia tăng được hoàn đối với hoạt động sản xuất hàng hóa, cung cấp dịch vụ chịu thuế suất thuế giá trị gia tăng 5%.

### gqa_008  ·  Duyệt: ☐
- **Câu hỏi:** Bên em mới chuyển sang dùng chứng từ khấu trừ thuế TNCN điện tử thay cho bản giấy. Em đã lưu hết các file chứng từ này trên máy tính của công ty rồi. Cho em hỏi ngoài việc lưu trữ ra thì công ty em còn có trách nhiệm gì nữa không ạ, ví dụ như khi cơ quan thuế yêu cầu kiểm tra chẳng hạn?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 254/2026/NĐ-CP  ·  **expected_path:** Điều 29 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Công ty bạn phải có trách nhiệm lưu trữ và bảo đảm tính toàn vẹn của toàn bộ các chứng từ điện tử đó. Ngoài ra, công ty phải chấp hành việc kiểm tra, đối chiếu của cơ quan thuế khi có yêu cầu.
- **Trích nguồn:**

  > Điều 29. Trách nhiệm của tổ chức, cá nhân khấu trừ thuế thu nhập cá nhân, tổ chức thu thuế, phí, lệ phí khi sử dụng chứng từ điện tử, tổ chức nhận ủy nhiệm lập biên lai 4. Lưu trữ và bảo đảm tính toàn vẹn của toàn bộ chứng từ điện tử; thực hiện các quy định pháp luật về bảo đảm an toàn, an ninh hệ thống dữ liệu điện tử. 5. Chấp hành sự kiểm tra, đối chiếu của cơ quan quản lý thuế và các cơ quan có thẩm quyền theo quy định của pháp luật.

### gqa_009  ·  Duyệt: ☐
- **Câu hỏi:** Bên tôi là công ty công nghệ chuyên cung cấp giải pháp hóa đơn điện tử cho các doanh nghiệp khác. Nếu hệ thống của chúng tôi khi truyền, nhận, lưu trữ dữ liệu hóa đơn không đáp ứng đúng các nguyên tắc kỹ thuật theo quy định thì sẽ bị phạt bao nhiêu tiền?
- **Loại thuế:** INVOICE, PENALTY  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 310/2025/NĐ-CP  ·  **expected_path:** Điều 1 > Khoản 18
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Hành vi cung cấp giải pháp hóa đơn điện tử không đảm bảo các nguyên tắc về khởi tạo, truyền nhận, lưu trữ và xử lý dữ liệu theo quy định của pháp luật sẽ bị phạt tiền từ 4.000.000 đồng đến 8.000.000 đồng.
- **Trích nguồn:**

  > Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 125/2020/NĐ-CP ngày 19 tháng 10 năm 2020 của Chính phủ quy định xử phạt vi phạm hành chính về thuế, hóa đơn 18. Sửa đổi, bổ sung Điều 31 như sau: “Điều 31. Xử phạt hành vi vi phạm quy định về cung cấp dịch vụ hóa đơn Phạt tiền từ 4.000.000 đồng đến 8.000.000 đồng đối với hành vi cung cấp giải pháp trong việc khởi tạo, kết nối nhận, truyền, nhận, lưu trữ, xử lý dữ liệu của hóa đơn điện tử không đảm bảo nguyên tắc theo quy định của pháp luật về hóa đơn.”.

### gqa_010  ·  Duyệt: ☐
- **Câu hỏi:** Bên em là công ty nhỏ, hàng tháng có khấu trừ thuế thu nhập cá nhân của nhân viên để nộp cho nhà nước, thỉnh thoảng cũng phải nộp mấy khoản phí, lệ phí khác. Em muốn hỏi là những giấy tờ mà cơ quan thuế cấp hoặc quản lý liên quan đến mấy việc này của bên em thì gồm những loại nào chính ạ?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 254/2026/NĐ-CP  ·  **expected_path:** Điều 22 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Các loại chứng từ chính trong lĩnh vực quản lý thuế, phí, lệ phí của cơ quan thuế bao gồm chứng từ khấu trừ thuế thu nhập cá nhân và biên lai thu thuế, phí, lệ phí.
- **Trích nguồn:**

  > Điều 22. Loại chứng từ 1. Chứng từ trong lĩnh vực quản lý thuế, phí, lệ phí của cơ quan quản lý thuế bao gồm: a) Chứng từ khấu trừ thuế thu nhập cá nhân; b) Biên lai thu thuế, phí, lệ phí. 2. Trường hợp trong quá trình quản lý thuế, phí, lệ phí theo quy định của Luật Quản lý thuế có yêu cầu các loại chứng từ khác, Bộ trưởng Bộ Tài chính có trách nhiệm quy định và hướng dẫn thực hiện.

### gqa_011  ·  Duyệt: ☐
- **Câu hỏi:** Bên em mới xuất một chứng từ khấu trừ thuế TNCN điện tử cho đối tác, gửi đi rồi mới thấy ghi sai địa chỉ của họ. Các thông tin quan trọng như mã số thuế, số tiền thì đúng hết rồi. Giờ em có phải lập lại chứng từ khác không hay xử lý thế nào ạ?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 91/2026/TT-BTC  ·  **expected_path:** Điều 20 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Trường hợp này bạn không cần phải lập lại chứng từ. Bạn chỉ cần thông báo cho bên nhận về việc chứng từ đã lập sai và gửi thông báo cho cơ quan thuế theo mẫu quy định là được.
- **Trích nguồn:**

  > Điều 20. Xử lý chứng từ điện tử đã lập 1. Trường hợp sai về các nội dung trên chứng từ như tên, địa chỉ, số tiền bằng chữ hoặc các nội dung khác nhưng không sai về mã số thuế, số tiền ghi trên chứng từ thì tổ chức lập chứng từ điện tử thông báo cho bên nhận chứng từ điện tử về việc chứng từ đã lập sai và không phải lập lại chứng từ. Tổ chức lập chứng từ điện tử thông báo với cơ quan thuế về chứng từ đã lập sai theo Mẫu số 04/SS-CTĐT Phụ lục III kèm theo Thông tư này. 2. Các trường hợp chứng từ điện tử đã lập sai ngoài các trường hợp quy định tại khoản 1 Điều này thì tổ chức lập chứng từ điện t…

### gqa_012  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình là doanh nghiệp nhỏ. Tuần trước mình tự rà soát lại sổ sách thì tá hỏa phát hiện quý trước đã kê khai thiếu doanh thu, dẫn đến nộp thiếu một khoản thuế. Bây giờ mình muốn làm lại tờ khai bổ sung và nộp ngay phần còn thiếu này. Hiện tại bên thuế chưa hề có thông báo hay quyết định kiểm tra gì công ty mình cả. Cho mình hỏi nếu mình chủ động nộp bổ sung như vậy thì có bị phạt vì khai sai không?
- **Loại thuế:** INVOICE, PENALTY  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 310/2025/NĐ-CP  ·  **expected_path:** Điều 1 > Khoản 7
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Doanh nghiệp sẽ không bị xử phạt vi phạm hành chính về thuế. Điều kiện là doanh nghiệp phải khai bổ sung và tự giác nộp đủ số tiền thuế còn thiếu trước thời điểm cơ quan thuế công bố quyết định kiểm tra hoặc phát hiện ra sai sót.
- **Trích nguồn:**

  > Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 125/2020/NĐ-CP ngày 19 tháng 10 năm 2020 của Chính phủ quy định xử phạt vi phạm hành chính về thuế, hóa đơn 7. Sửa đổi, bổ sung khoản 3 Điều 9 như sau: “3. Không xử phạt vi phạm hành chính về thuế đối với trường hợp khai sai, người nộp thuế đã khai bổ sung hồ sơ khai thuế theo quy định của pháp luật quản lý thuế và đã tự giác nộp đủ số tiền thuế phải nộp trước thời điểm cơ quan thuế công bố quyết định kiểm tra thuế, cơ quan có thẩm quyền khác công bố quyết định thanh tra, kiểm tra tại trụ sở người nộp thuế hoặc trước thời điểm cơ quan thuế…

### gqa_013  ·  Duyệt: ☐
- **Câu hỏi:** Công ty em có thuê một chuyên gia người Pháp sang tư vấn ngắn ngày, ông này không ở Việt Nam đủ 183 ngày trong năm nay. Bên em chuyển khoản trả lương cho ông ấy vào ngày 30 tháng 6, nhưng phải đến ngày 5 tháng 7 ông ấy mới thực sự nhận được tiền vào tài khoản ở Pháp. Vậy cho em hỏi, thời điểm để tính thuế thu nhập cá nhân cho ông chuyên gia này là lúc nào ạ?
- **Loại thuế:** PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 253/2026/NĐ-CP  ·  **expected_path:** Điều 64 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Thời điểm xác định thu nhập tính thuế là thời điểm công ty bạn trả thu nhập cho chuyên gia, hoặc là thời điểm chuyên gia đó nhận được thu nhập.
- **Trích nguồn:**

  > Điều 64. Thuế thu nhập cá nhân đối với thu nhập từ tiền lương, tiền công 4. Thời điểm xác định thu nhập tính thuế đối với thu nhập từ tiền lương, tiền công của cá nhân không cư trú là thời điểm tổ chức, cá nhân ở Việt Nam trả thu nhập cho cá nhân không cư trú hoặc thời điểm cá nhân không cư trú nhận được thu nhập. 5. Việc khấu trừ thuế, khai thuế thay, nộp thuế thay thực hiện theo quy định tại Điều 67 của Nghị định này và pháp luật về quản lý thuế.

### gqa_014  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty tôi có một quỹ khuyến học. Vừa rồi quỹ có trao một suất học bổng toàn phần cho một bạn sinh viên, trong đó có cả tiền trợ cấp sinh hoạt hàng tháng. Cho tôi hỏi khoản học bổng này có bị tính thuế thu nhập cá nhân không?
- **Loại thuế:** PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 253/2026/NĐ-CP  ·  **expected_path:** Điều 28 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Học bổng mà công ty bạn trao cho sinh viên, bao gồm cả tiền sinh hoạt phí, sẽ được miễn thuế thu nhập cá nhân. Công ty bạn chỉ cần lưu giữ các giấy tờ như quyết định cấp học bổng và chứng từ chi trả là được.
- **Trích nguồn:**

  > Điều 28. Thu nhập từ học bổng 1. Miễn thuế thu nhập cá nhân đối với thu nhập từ học bổng nhận được từ ngân sách nhà nước, bao gồm: học bổng của Bộ Giáo dục và Đào tạo, Sở Giáo dục và Đào tạo, Quỹ học bổng quốc gia, quỹ khuyến tài, khuyến học, cơ sở giáo dục công lập hoặc các loại học bổng khác có nguồn từ ngân sách nhà nước. 2. Miễn thuế thu nhập cá nhân đối với thu nhập từ học bổng nhận được từ các tổ chức trong nước và ngoài nước (bao gồm cả khoản tiền sinh hoạt phí) theo chương trình hỗ trợ của tổ chức đó. 3. Tổ chức trả học bổng cho cá nhân nêu tại khoản 1 và khoản 2 Điều này phải lưu giữ…

### gqa_015  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi vừa trúng đấu giá được cái biển số xe ngũ quý. Giờ có người trả giá cao hơn nhiều, tôi đang tính bán lại. Khoản tiền tôi nhận được từ việc bán lại biển số này có bị coi là thu nhập chịu thuế không?
- **Loại thuế:** PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 253/2026/NĐ-CP  ·  **expected_path:** Điều 16 > Khoản 1–4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Khoản thu nhập bạn nhận được từ việc bán lại biển số xe trúng đấu giá được xem là một loại thu nhập khác và phải chịu thuế thu nhập cá nhân.
- **Trích nguồn:**

  > Điều 16. Thu nhập khác Thu nhập khác quy định tại khoản 10 Điều 3 của Luật Thuế thu nhập cá nhân bao gồm: 1. Thu nhập từ chuyển nhượng tên miền quốc gia Việt Nam “.vn” là khoản thu nhập nhận được từ việc chuyển nhượng quyền sử dụng tên miền quốc gia Việt Nam “.vn” cho tổ chức, cá nhân khác. 2. Thu nhập từ chuyển nhượng kết quả giảm phát thải khí nhà kính, tín chỉ các bon của cá nhân sở hữu kết quả giảm phát thải khí nhà kính, tín chỉ các bon trừ trường hợp quy định tại khoản 1 Điều 34 của Nghị định này. 3. Thu nhập từ chuyển nhượng biển số xe trúng đấu giá theo quy định của pháp luật. 4. Thu n…

### gqa_016  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi vừa bán một mảnh đất, trên hợp đồng công chứng ghi giá bán là 2 tỷ đồng. Tôi có tham khảo thì giá đất nhà nước ở khu vực đó chỉ có 1.5 tỷ thôi. Vậy tôi phải nộp thuế thu nhập cá nhân tính trên giá nào và mức thuế là bao nhiêu phần trăm?
- **Loại thuế:** PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 253/2026/NĐ-CP  ·  **expected_path:** Điều 57 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Thuế thu nhập cá nhân sẽ được tính trên giá ghi trên hợp đồng chuyển nhượng là 2 tỷ đồng, với thuế suất là 2%.
- **Trích nguồn:**

  > Điều 57. Thuế thu nhập cá nhân đối với thu nhập từ chuyển nhượng bất động sản 1. Thuế thu nhập cá nhân đối với thu nhập từ chuyển nhượng bất động sản của cá nhân cư trú được xác định bằng giá chuyển nhượng nhân (x) với thuế suất 2%. Trong đó, giá chuyển nhượng bất động sản là giá ghi trên hợp đồng chuyển nhượng tại thời điểm chuyển nhượng. 2. Đối với trường hợp chuyển nhượng bất động sản là quyền sử dụng đất mà trên hợp đồng chuyển nhượng không ghi giá đất hoặc giá đất trên hợp đồng chuyển nhượng thấp hơn giá tính theo bảng giá đất, hệ số điều chỉnh giá đất (nếu có) theo quy định của pháp luật…

### gqa_017  ·  Duyệt: ☐
- **Câu hỏi:** Bên tôi làm dịch vụ cho khách, xuất hoá đơn tháng 12 rồi nhưng khách khất nợ, hẹn qua tháng 1 mới trả. Lúc kê khai thuế thu nhập doanh nghiệp cuối năm, tôi có phải tính khoản tiền này vào doanh thu của năm nay không hay đợi năm sau nhận được tiền mới tính?
- **Loại thuế:** CIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 113/VBHN-VPQH  ·  **expected_path:** Điều 8 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Doanh thu để tính thuế thu nhập doanh nghiệp được xác định là toàn bộ tiền cung ứng dịch vụ, không phân biệt đã thu được tiền hay chưa. Do đó, bạn phải tính khoản tiền này vào doanh thu của năm nay dù chưa thực nhận tiền.
- **Trích nguồn:**

  > Điều 8. Doanh thu 1. Doanh thu để tính thu nhập chịu thuế là toàn bộ tiền bán hàng, tiền gia công, tiền cung ứng dịch vụ kể cả trợ giá, phụ thu, phụ trội mà doanh nghiệp được hưởng, không phân biệt đã thu được tiền hay chưa thu được tiền. 2. Chính phủ quy định chi tiết Điều này.

### gqa_018  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty tôi chuyên về sản xuất đồ gỗ. Sắp tới chúng tôi dự định mua lại toàn bộ một xưởng mộc nhỏ khác đang hoạt động để mở rộng quy mô. Cho tôi hỏi trường hợp mua lại công ty khác như vậy thì cái dự án đầu tư mở rộng này của công ty tôi có được hưởng ưu đãi thuế thu nhập doanh nghiệp không?
- **Loại thuế:** CIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 19/VBHN-BTC  ·  **expected_path:** Điều 20 > Khoản 5 > Điểm c
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Theo quy định, ưu đãi thuế cho dự án đầu tư mở rộng sẽ không được áp dụng đối với trường hợp mở rộng do mua lại doanh nghiệp khác. Do đó, dự án của công ty bạn sẽ không được hưởng ưu đãi thuế này.
- **Trích nguồn:**

  > Điều 20. Miễn thuế, giảm thuế 5. Ưu đãi thuế đối với dự án đầu tư mở rộng: c) Ưu đãi thuế quy định tại khoản này không áp dụng đối với các trường hợp đầu tư mở rộng do sáp nhập, mua lại doanh nghiệp hoặc dự án đầu tư đang hoạt động.

### gqa_019  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi chuẩn bị mở một mỏ khai thác wonfram ở một xã miền núi thuộc vùng đặc biệt khó khăn. Diện tích mỏ nằm trong xã này chiếm hơn 70% tổng diện tích được giao. Cho tôi hỏi thuế thu nhập doanh nghiệp cho hoạt động này là bao nhiêu phần trăm?
- **Loại thuế:** CIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 19/VBHN-BTC  ·  **expected_path:** Điều 11 > Khoản 5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với các mỏ tài nguyên quý hiếm có từ 70% diện tích trở lên ở địa bàn có điều kiện kinh tế - xã hội đặc biệt khó khăn, thuế suất thuế thu nhập doanh nghiệp là 40%.
- **Trích nguồn:**

  > Điều 11. Thuế suất 5. Thuế suất thuế thu nhập doanh nghiệp đối với một số trường hợp khác được quy định như sau: a) Đối với hoạt động tìm kiếm, thăm dò và khai thác dầu khí từ 25% đến 50%. Căn cứ vào vị trí, điều kiện khai thác và trữ lượng mỏ, Thủ tướng Chính phủ quyết định mức thuế suất cụ thể phù hợp với từng hợp đồng dầu khí; b) Đối với hoạt động thăm dò, khai thác tài nguyên quý hiếm (bao gồm: Bạch kim, vàng, bạc, thiếc, wonfram, antimoan, đá quý, đất hiếm và tài nguyên quý hiếm khác theo quy định của pháp luật) là 50%. Trường hợp các mỏ có từ 70% diện tích được giao trở lên ở địa bàn có…

### gqa_020  ·  Duyệt: ☐
- **Câu hỏi:** Công ty đấu giá của em đang chuẩn bị bán một lô đất để thi hành án theo yêu cầu của tòa án. Bên em không có thông tin gì về giá mua ban đầu của lô đất này cả. Vậy khi tính thuế thu nhập doanh nghiệp từ việc bán tài sản này, bên em xác định giá vốn của lô đất như thế nào cho đúng luật ạ?
- **Loại thuế:** CIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 19/VBHN-BTC  ·  **expected_path:** Điều 16 > Khoản 7
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Trường hợp này, giá vốn của lô đất được xác định bằng số tiền nợ phải trả theo quyết định của Tòa án, cộng với các khoản chi phí phát sinh khi chuyển nhượng nếu có hóa đơn, chứng từ hợp pháp.
- **Trích nguồn:**

  > Điều 16. Căn cứ tính thuế 7. Trường hợp cơ quan thi hành án hoặc tổ chức có thẩm quyền bán đấu giá bất động sản, tài sản khác là tài sản bảo đảm thi hành án thì số tiền thu được thực hiện theo quy định của pháp luật về kê biên, đấu giá để bảo đảm thi hành án. Tổ chức bán đấu giá bất động sản, tài sản khác thực hiện kê khai, khấu trừ tiền thuế từ chuyển nhượng bất động sản, tài sản khác nộp vào ngân sách nhà nước. Trên các chứng từ ghi rõ kê khai, nộp thuế về bán tài sản đảm bảo thi hành án. Trường hợp cơ quan thi hành án hoặc tổ chức có thẩm quyền chuyển nhượng bất động sản, tài sản khác là tà…

### gqa_021  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi đang kinh doanh một cửa hàng tạp hóa nhỏ. Để tiết kiệm chi phí, tôi muốn nhờ vợ tôi, người cũng đang phụ giúp quản lý cửa hàng, kiêm luôn việc ghi chép sổ sách kế toán có được không? Hay là phải thuê người ngoài ạ?
- **Loại thuế:** HKD, ACCOUNTING  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 152/2025/TT-BTC  ·  **expected_path:** Điều 2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Được ạ. Chủ hộ kinh doanh có thể bố trí vợ mình làm kế toán, kể cả khi người đó đang kiêm nhiệm vị trí quản lý tại cửa hàng.
- **Trích nguồn:**

  > Điều 2. Tổ chức công tác kế toán Người đại diện hộ kinh doanh, cá nhân kinh doanh tự ghi chép sổ sách kế toán hoặc bố trí người làm kế toán hoặc thuê dịch vụ làm kế toán cho hộ kinh doanh, cá nhân kinh doanh theo quy định của pháp luật. Người đại diện hộ kinh doanh, cá nhân kinh doanh có thể bố trí cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, vợ, chồng, con đẻ, con nuôi, anh, chị, em ruột của mình làm kế toán cho hộ kinh doanh, cá nhân kinh doanh hoặc bố trí người làm quản lý, điều hành, thủ kho, thủ quỹ, người được giao nhiệm vụ thường xuyên mua, bán tài sản kiêm nhiệm làm kế toán cho hộ kinh doanh, cá…

### gqa_022  ·  Duyệt: ☐
- **Câu hỏi:** Tôi có một khách hàng là người nước ngoài, không sống ở Việt Nam. Ông này có một cái website chỉ để giới thiệu sản phẩm thôi, khách xem xong muốn mua thì phải gọi điện hoặc email chứ không đặt hàng hay trả tiền trên web được. Vậy cuối năm ông ấy có phải làm báo cáo tổng doanh thu cả năm cho cơ quan thuế Việt Nam không?
- **Loại thuế:** HKD, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 68/2026/NĐ-CP  ·  **expected_path:** Điều 11 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với trường hợp này, cá nhân đó không phải thông báo doanh thu thực tế phát sinh trong năm với cơ quan thuế. Họ cũng không phải thực hiện quyết toán thuế thu nhập cá nhân.
- **Trích nguồn:**

  > Điều 11. Khai thuế, khấu trừ thuế đối với hoạt động kinh doanh trên nền tảng thương mại điện tử, nền tảng số của hộ kinh doanh, cá nhân kinh doanh 4. Cá nhân không cư trú có hoạt động kinh doanh trên nền tảng thương mại điện tử, nền tảng số khác không có chức năng đặt hàng trực tuyến và chức năng thanh toán có trách nhiệm tự kê khai, nộp thuế theo quy định tại Nghị định số 117/2025/NĐ-CP ngày 09 tháng 6 năm 2025 của Chính phủ quy định quản lý thuế đối với hoạt động kinh doanh trên nền tảng thương mại điện tử, nền tảng số của hộ, cá nhân và không phải thông báo doanh thu thực tế phát sinh trong…

### gqa_023  ·  Duyệt: ☐
- **Câu hỏi:** Tôi là hộ kinh doanh khai thác cát, nghe nói phải đóng thuế tài nguyên. Vậy giờ cách tính thuế này cho hộ kinh doanh của tôi có quy định riêng không, hay phải xem ở đâu?
- **Loại thuế:** HKD, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 68/2026/NĐ-CP  ·  **expected_path:** Điều 7
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với hoạt động khai thác cát thuộc đối tượng chịu thuế tài nguyên, hộ kinh doanh của bạn phải xác định và thực hiện nghĩa vụ thuế theo các quy định của pháp luật về thuế tài nguyên.
- **Trích nguồn:**

  > Điều 7. Các khoản thuế khác Trường hợp hộ kinh doanh, cá nhân kinh doanh có hoạt động sản xuất, kinh doanh hàng hóa, dịch vụ thuộc đối tượng chịu thuế tiêu thụ đặc biệt, thuế tài nguyên, thuế bảo vệ môi trường theo quy định của pháp luật thuế thì việc xác định nghĩa vụ thuế được thực hiện theo quy định của pháp luật về từng loại thuế tương ứng.

### gqa_024  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi là chủ một cửa hàng tạp hóa nhỏ. Năm ngoái tính ra cả năm cửa hàng tôi thu vào được khoảng 480 triệu đồng. Cho tôi hỏi với doanh thu như vậy thì tôi có phải nộp thuế giá trị gia tăng không?
- **Loại thuế:** HKD, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 68/2026/NĐ-CP  ·  **expected_path:** Điều 3 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Với mức doanh thu 480 triệu đồng một năm, tức là dưới 500 triệu đồng, cửa hàng của bạn thuộc đối tượng không chịu thuế giá trị gia tăng.
- **Trích nguồn:**

  > Điều 3. Thuế giá trị gia tăng 1. Hộ kinh doanh, cá nhân kinh doanh có hoạt động sản xuất, kinh doanh có mức doanh thu năm từ 500 triệu đồng trở xuống thuộc đối tượng không chịu thuế giá trị gia tăng. 2. Hộ kinh doanh, cá nhân kinh doanh có hoạt động sản xuất, kinh doanh có mức doanh thu năm trên 500 triệu đồng thuộc đối tượng chịu thuế giá trị gia tăng và áp dụng phương pháp tính trực tiếp theo doanh thu bằng tỷ lệ % nhân (x) doanh thu. Tỷ lệ % và doanh thu tính thuế thực hiện theo quy định của Luật Thuế giá trị gia tăng số 48/2024/QH15 và các văn bản hướng dẫn thi hành.

### gqa_025  ·  Duyệt: ☐
- **Câu hỏi:** Tôi thấy gần nhà có mấy hộ mở cửa hàng bán buôn nhưng hình như không đăng ký kinh doanh, hoạt động ở nơi không được phép. Nếu tôi muốn báo cáo thì chính quyền cấp xã/phường có trách nhiệm kiểm tra, xử lý mấy vụ này không?
- **Loại thuế:** HKD, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 68/2026/NĐ-CP  ·  **expected_path:** Điều 15 > Khoản 2 > Điểm d, đ, e, g
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Ủy ban nhân dân cấp xã có trách nhiệm phối hợp với cơ quan thuế, công an để kiểm tra, xử lý hành vi không đăng ký kinh doanh. Họ cũng có nhiệm vụ kiểm tra và xử lý các hộ kinh doanh hoạt động tại địa điểm kinh doanh trái phép.
- **Trích nguồn:**

  > Điều 15. Trách nhiệm của Ủy ban nhân dân các cấp 2. Trách nhiệm của Ủy ban nhân dân cấp xã d) Phối hợp với cơ quan thuế, quản lý thị trường, công an và các cơ quan liên quan trong việc kiểm tra, phát hiện, ngăn chặn và xử lý hành vi không đăng ký kinh doanh, kinh doanh không khai thuế, trốn thuế; đ) Kiểm tra, giám sát và xử lý đối với các hộ kinh doanh, cá nhân kinh doanh hoạt động kinh doanh tại các địa điểm kinh doanh trái phép, hoạt động tại địa điểm kinh doanh không đủ điều kiện theo quy định của pháp luật; e) Định kỳ báo cáo Ủy ban nhân dân cấp tỉnh thông qua đầu mối do tỉnh quy định về t…

### gqa_026  ·  Duyệt: ☐
- **Câu hỏi:** Tôi và vài người bạn đang lập một công ty TNHH chuyên về dịch vụ kế toán. Có một công ty khác muốn góp vốn vào 50% để trở thành thành viên. Không biết họ góp vốn với tỷ lệ cao như vậy có được không?
- **Loại thuế:** ACCOUNTING  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 02/VBHN-BTC  ·  **expected_path:** Điều 26
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không được. Một tổ chức chỉ được góp vốn tối đa 35% vốn điều lệ của một công ty dịch vụ kế toán. Nếu có nhiều tổ chức cùng góp vốn thì tổng tỷ lệ góp vốn của họ cũng không được vượt quá 35%.
- **Trích nguồn:**

  > Điều 26. Tỷ lệ vốn góp của thành viên là tổ chức của công ty trách nhiệm hữu hạn hai thành viên trở lên Thành viên là tổ chức được góp tối đa 35% vốn điều lệ của công ty trách nhiệm hữu hạn dịch vụ kế toán hai thành viên trở lên. Trường hợp có nhiều tổ chức góp vốn thì tổng tỷ lệ vốn góp của các tổ chức tối đa bằng 35% vốn điều lệ của công ty trách nhiệm hữu hạn dịch vụ kế toán hai thành viên trở lên.

### gqa_027  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi mới mở công ty TNHH, vừa thuê một bạn kế toán. Tôi không rành lắm về chuyên môn này, chỉ nghĩ là kế toán sẽ ghi chép sổ sách, thu chi thôi. Ngoài việc đó ra thì theo luật, bạn kế toán này còn có những nhiệm vụ chính nào khác cho công ty tôi không?
- **Loại thuế:** ACCOUNTING, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 41/VBHN-VPQH  ·  **expected_path:** Điều 4 > Khoản 1–4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Ngoài việc thu thập và xử lý số liệu, kế toán còn có nhiệm vụ kiểm tra, giám sát các khoản thu chi, tài sản của công ty. Kế toán cũng phải phân tích số liệu để tham mưu, đề xuất giải pháp cho quản lý và cung cấp thông tin kế toán khi pháp luật yêu cầu.
- **Trích nguồn:**

  > Điều 4. Nhiệm vụ kế toán 1. Thu thập, xử lý thông tin, số liệu kế toán theo đối tượng và nội dung công việc kế toán, theo chuẩn mực kế toán và chế độ kế toán. 2. Kiểm tra, giám sát các khoản thu, chi tài chính, nghĩa vụ thu, nộp, thanh toán nợ; kiểm tra việc quản lý, sử dụng tài sản và nguồn hình thành tài sản; phát hiện và ngăn ngừa các hành vi vi phạm pháp luật về tài chính, kế toán. 3. Phân tích thông tin, số liệu kế toán; tham mưu, đề xuất các giải pháp phục vụ yêu cầu quản trị và quyết định kinh tế, tài chính của đơn vị kế toán. 4. Cung cấp thông tin, số liệu kế toán theo quy định của phá…

### gqa_028  ·  Duyệt: ☐
- **Câu hỏi:** Bên mình là công ty có vốn đầu tư nước ngoài, chọn đô la Mỹ làm đơn vị tiền tệ trong kế toán. Giờ cuối năm làm báo cáo tài chính để nộp ở Việt Nam thì phải đổi sang tiền Việt. Lúc đổi có một khoản chênh lệch tỷ giá, mình không biết phải ghi nhận khoản này vào mục nào trên báo cáo? Có cần phải ghi chú gì thêm không?
- **Loại thuế:** ACCOUNTING  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 99/2025/TT-BTC  ·  **expected_path:** Điều 6 > Khoản 3 > Điểm b–c
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khoản chênh lệch tỷ giá phát sinh khi chuyển đổi báo cáo tài chính từ ngoại tệ sang Đồng Việt Nam sẽ được ghi nhận vào chỉ tiêu “Chênh lệch tỷ giá hối đoái” thuộc phần vốn chủ sở hữu của Báo cáo tình hình tài chính. Ngoài ra, doanh nghiệp phải trình bày rõ ảnh hưởng của việc chuyển đổi này trên Bản thuyết minh Báo cáo tài chính.
- **Trích nguồn:**

  > Điều 6. Công tác kế toán khi doanh nghiệp lựa chọn đơn vị tiền tệ trong kế toán không phải là Đồng Việt Nam 3. Phương pháp chuyển đổi Báo cáo tài chính lập bằng ngoại tệ sang Đồng Việt Nam b) Phương pháp kế toán chênh lệch tỷ giá do chuyển đổi Báo cáo tài chính được lập bằng ngoại tệ ra Đồng Việt Nam. Chênh lệch tỷ giá phát sinh khi chuyển đổi Báo cáo tài chính được lập bằng ngoại tệ ra Đồng Việt Nam được ghi nhận trên chỉ tiêu “Chênh lệch tỷ giá hối đoái” thuộc phần vốn chủ sở hữu của Báo cáo tình hình tài chính. c) Khi chuyển đổi Báo cáo tài chính được lập bằng ngoại tệ sang Đồng Việt Nam, d…

### gqa_029  ·  Duyệt: ☐
- **Câu hỏi:** Bên mình là công ty siêu nhỏ, đang dùng sổ kế toán theo mẫu của nhà nước. Cho mình hỏi trên cái sổ chi tiết tiền, ở cột 'Diễn giải' thì mình phải ghi nội dung gì vào đó vậy bạn? Ví dụ như khách thanh toán tiền hàng thì mình ghi thế nào cho đúng?
- **Loại thuế:** ACCOUNTING  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 58/2026/TT-BTC  ·  **expected_path:** Điều 6 > Khoản 2 > Điểm d (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Tại cột 'Diễn giải', bạn cần ghi nội dung tóm tắt của giao dịch phát sinh. Ví dụ, với trường hợp khách thanh toán, bạn có thể ghi 'Khách hàng A thanh toán tiền hàng hóa đơn số X'.
- **Trích nguồn:**

  > Điều 6. Doanh nghiệp siêu nhỏ nộp thuế GTGT theo tỷ lệ % trên doanh thu và nộp thuế TNDN trên thu nhập tính thuế 2. Sổ kế toán 2.1. Trường hợp này, doanh nghiệp siêu nhỏ áp dụng các sổ kế toán theo danh mục sau đây STT | Tên sổ kế toán | Ký hiệu 1 | Sổ doanh thu bán hàng hóa, dịch vụ | Mẫu số S2a-DNSN 2 | Sổ chi tiết doanh thu, chi phí | Mẫu số S2b-DNSN 3 | Sổ chi tiết vật liệu, dụng cụ, sản phẩm, hàng hóa | Mẫu số S2c-DNSN 4 | Sổ chi tiết tiền | Mẫu số S2d-DNSN 2.2. Biểu mẫu sổ kế toán, nội dung và phương pháp ghi sổ kế toán - Cột C: Ghi diễn giải nội dung nghiệp vụ phát sinh. - Cột 1, 2: Ghi…

### gqa_030  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình làm quyết toán thuế thu nhập doanh nghiệp cuối năm. Tổng số tiền thuế đã tạm nộp 4 quý là 100 triệu, nhưng số thuế thực tế phải nộp cả năm chỉ có 85 triệu. Vậy khoản 15 triệu nộp dư ra này được xác định là gì?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 80/2021/TT-BTC  ·  **expected_path:** Điều 17 > Khoản 3 > Điểm b (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khoản tiền thuế công ty bạn đã nộp nhiều hơn số phải nộp theo quyết toán được xác định là số thuế nộp thừa. Việc xử lý khoản nộp thừa này sẽ được thực hiện theo quy định của pháp luật về quản lý thuế.
- **Trích nguồn:**

  > Điều 17. Khai thuế, tính thuế, quyết toán thuế, phân bổ và nộp thuế thu nhập doanh nghiệp 3. Khai thuế, quyết toán thuế, nộp thuế: Trường hợp số thuế đã tạm nộp theo quý lớn hơn số thuế phải nộp theo quyết toán thuế thì được xác định là số thuế nộp thừa và xử lý theo quy định tại Điều 60 Luật Quản lý thuế và Điều 25 Thông tư này.

### gqa_031  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty tôi vừa mới nhận được quyết định thu hồi giấy phép đăng ký kinh doanh từ cơ quan nhà nước. Giờ tôi muốn làm thủ tục xin khoanh số nợ thuế còn lại thì cần chuẩn bị giấy tờ gì liên quan đến quyết định này không?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 89/2026/TT-BTC  ·  **expected_path:** Điều 84 > Khoản 1 > Điểm a (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Để làm thủ tục khoanh nợ thuế trong trường hợp này, bạn cần nộp bản sao quyết định thu hồi giấy chứng nhận đăng ký kinh doanh của cơ quan có thẩm quyền.
- **Trích nguồn:**

  > Điều 84. Trình tự, thủ tục, hồ sơ khoanh tiền thuế nợ 1. Trình tự, thủ tục, hồ sơ khoanh tiền thuế nợ: thông tin hoặc bản sao quyết định của cơ quan có thẩm quyền thu hồi giấy chứng nhận đăng ký kinh doanh hoặc giấy chứng nhận đăng ký doanh nghiệp hoặc giấy chứng nhận đăng ký hợp tác xã hoặc giấy chứng nhận đăng ký tổ hợp tác hoặc giấy chứng nhận đăng ký hộ kinh doanh hoặc giấy phép thành lập và hoạt động hoặc giấy phép hành nghề hoặc giấy chứng nhận đăng ký chi nhánh, văn phòng đại diện hoặc giấy chứng nhận đăng ký địa điểm kinh doanh hoặc đăng ký hoặc yêu cầu chấm dứt xác nhận thông báo, đăn…

### gqa_032  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, bên công ty mình vừa làm so sánh tỷ suất lợi nhuận với mấy công ty độc lập trong ngành. Sau khi so sánh xong thì thấy tính ra số thuế thu nhập doanh nghiệp của công ty mình thấp hơn số đã kê khai ban đầu. Vậy công ty có được điều chỉnh lại để nộp ít thuế đi không?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 255/2026/NĐ-CP  ·  **expected_path:** Điều 14 > Khoản 4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Kết quả so sánh tỷ suất lợi nhuận là căn cứ để xác định thu nhập chịu thuế, nhưng không được làm giảm nghĩa vụ thuế thu nhập doanh nghiệp mà công ty bạn phải nộp cho nhà nước.
- **Trích nguồn:**

  > Điều 14. Phương pháp so sánh tỷ suất lợi nhuận của người nộp thuế với tỷ suất lợi nhuận của các đối tượng so sánh độc lập 4. Kết quả xác định tỷ suất lợi nhuận được điều chỉnh của người nộp thuế là căn cứ xác định thu nhập chịu thuế và số thuế thu nhập doanh nghiệp phải nộp, nhưng không làm giảm nghĩa vụ thuế phải nộp ngân sách nhà nước của người nộp thuế.

## Nhóm 2 — Nhiều văn bản / nhiều điều (sinh 11, chọn 8)

### gqa_033  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi chuyên viết phần mềm. Trước đây tôi nghe nói nếu cung cấp phần mềm hóa đơn tự in không đúng chuẩn thì bị phạt tới 8 triệu đồng. Giờ tôi xem quy định mới áp dụng từ năm 2026 thì chỉ thấy nói về hóa đơn điện tử thôi. Vậy có phải là từ 2026, lỗi về phần mềm hóa đơn tự in không còn bị xử phạt theo mục này nữa không?
- **Loại thuế:** INVOICE, PENALTY  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 310/2025/NĐ-CP  ·  **expected_path:** Điều 1 > Khoản 18
- **secondary_docs:** 125/2020/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đúng vậy. Kể từ ngày 16/01/2026, quy định mới đã thay đổi và không còn đề cập đến hành vi cung cấp phần mềm hóa đơn tự in. Mức phạt từ 4.000.000 đến 8.000.000 đồng lúc này chỉ áp dụng cho hành vi cung cấp giải pháp hóa đơn điện tử không đảm bảo nguyên tắc.
- **Ghi chú:** quan hệ: B amends A
- **Trích nguồn:**

  > [B 310/2025/NĐ-CP] Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 125/2020/NĐ-CP ngày 19 tháng 10 năm 2020 của Chính phủ quy định xử phạt vi phạm hành chính về thuế, hóa đơn 18. Sửa đổi, bổ sung Điều 31 như sau: “Điều 31. Xử phạt hành vi vi phạm quy định về cung cấp dịch vụ hóa đơn Phạt tiền từ 4.000.000 đồng đến 8.000.000 đồng đối với hành vi cung cấp giải ph…
  > [A 125/2020/NĐ-CP] Điều 31. Xử phạt hành vi vi phạm quy định về cung cấp dịch vụ hóa đơn Phạt tiền từ 4.000.000 đồng đến 8.000.000 đồng đối với một trong các hành vi sau đây: 1. Cung cấp phần mềm hóa đơn tự in không đảm bảo nguyên tắc hoặc khi in ra không đáp ứng đủ nội dung quy định của pháp luật về hóa đơn. 2. Cung cấp phần mềm hóa đơn điện tử không đảm bảo nguyên…

### gqa_034  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi làm bên mảng du lịch. Tôi nhớ mấy năm trước lúc dịch bệnh khó khăn, có đợt nhà nước cho phép chậm nộp thuế. Không biết bây giờ chính sách này có thay đổi gì không, ví dụ nếu lại có khó khăn đặc biệt thì có được gia hạn nữa không?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 252/2026/NĐ-CP  ·  **expected_path:** Điều 23
- **secondary_docs:** 126/2020/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Theo quy định cũ, khi ngành nghề gặp khó khăn đặc biệt thì có thể được gia hạn nộp thuế. Tuy nhiên, quy định mới đã thay đổi thành gia hạn nộp hồ sơ khai thuế và các khoản thu khác trong trường hợp tương tự.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 252/2026/NĐ-CP] Điều 23. Gia hạn nộp hồ sơ khai thuế, khoản thu khác trong trường hợp đặc biệt Khi đối tượng, ngành, nghề kinh doanh gặp khó khăn đặc biệt phải kéo dài thời hạn nộp hồ sơ khai thuế, khoản thu khác theo quy định tại điểm b khoản 4 Điều 12 Luật Quản lý thuế, Bộ Tài chính chủ trì, phối hợp với các bộ, ngành liên quan trình Chính phủ quy định đối tượng…
  > [A 126/2020/NĐ-CP] Điều 19. Gia hạn nộp thuế trong trường hợp đặc biệt Trong từng thời kỳ nhất định, khi đối tượng, ngành, nghề kinh doanh gặp khó khăn đặc biệt thì Bộ Tài chính chủ trì, phối hợp với các bộ, ngành liên quan trình Chính phủ quy định đối tượng, loại thuế và các khoản thu khác thuộc ngân sách nhà nước, thời gian, trình tự thủ tục, thẩm quyền, hồ sơ gia…

### gqa_035  ·  Duyệt: ☐
- **Câu hỏi:** Bên công ty em chuẩn bị mua một chiếc ô tô điện chạy pin để làm xe cho sếp, dự kiến đăng ký lần đầu vào năm 2028. Em nghe nói xe điện được miễn lệ phí trước bạ, vậy có phải là mình không cần phải làm thủ tục kê khai gì về khoản phí này luôn không ạ?
- **Loại thuế:** FEE  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 202/2026/NĐ-CP  ·  **expected_path:** Điều 1
- **secondary_docs:** 10/2022/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khi đăng ký ô tô điện chạy pin lần đầu trước ngày 31/12/2030, mức lệ phí trước bạ phải nộp là 0%. Tuy nhiên, doanh nghiệp vẫn phải thực hiện các thủ tục khai lệ phí trước bạ theo quy định chung.
- **Ghi chú:** quan hệ: B amends A
- **Trích nguồn:**

  > [B 202/2026/NĐ-CP] Điều 1. Sửa đổi, bổ sung điểm c khoản 5 Điều 8 Nghị định số 10/2022/NĐ-CP ngày 15 tháng 01 năm 2022 của Chính phủ quy định về lệ phí trước bạ, như sau: “c) Ô tô điện chạy pin: Kể từ ngày Nghị định này có hiệu lực thi hành đến hết ngày 31 tháng 12 năm 2030: nộp lệ phí trước bạ lần đầu với mức thu là 0%. Việc phân loại ô tô điện chạy pin thực hiện th…
  > [A 10/2022/NĐ-CP] Điều 1. Phạm vi điều chỉnh Nghị định này quy định về đối tượng chịu lệ phí trước bạ, người nộp lệ phí trước bạ, căn cứ tính lệ phí trước bạ, ghi nợ, miễn lệ phí trước bạ, chế độ khai, nộp và quản lý lệ phí trước bạ.

### gqa_036  ·  Duyệt: ☐
- **Câu hỏi:** Tôi có cửa hàng tạp hóa nhỏ, doanh thu năm vừa rồi được khoảng 800 triệu. Do bận việc gia đình nên tôi chưa nộp hồ sơ thuế quý 1 năm 2026, cũng chưa báo số tài khoản ngân hàng cho cơ quan thuế. Xin hỏi hạn chót để tôi bổ sung thông báo số tài khoản là ngày nào?
- **Loại thuế:** HKD, PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 50/2026/TT-BTC  ·  **expected_path:** Điều 4 > Khoản 1–3
- **secondary_docs:** 18/2026/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với trường hợp của bạn, hạn chót để gửi Thông báo số tài khoản/số hiệu ví điện tử cho cơ quan thuế là ngày 31 tháng 7 năm 2026.
- **Ghi chú:** quan hệ: B amends A
- **Trích nguồn:**

  > [B 50/2026/TT-BTC] Điều 4. Hiệu lực thi hành 1. Thông tư này có hiệu lực thi hành kể từ ngày ký ban hành. 2. Hộ kinh doanh, cá nhân kinh doanh đang hoạt động có doanh thu năm từ 01 tỷ đồng trở xuống, chưa nộp hồ sơ khai thuế quý I năm 2026 hoặc chưa gửi Thông báo số tài khoản/số hiệu ví điện tử theo quy định tại Thông tư số 18/2026/TT-BTC thì gửi Thông báo số tài kho…
  > [A 18/2026/TT-BTC] Điều 9. Hiệu lực thi hành 1. Thông tư này có hiệu lực thi hành kể từ ngày ký ban hành. 2. Thông tư này thay thế Thông tư số 40/2021/TT-BTC ngày 01 tháng 6 năm 2021 của Bộ trưởng Bộ Tài chính hướng dẫn thuế giá trị gia tăng, thuế thu nhập cá nhân và quản lý thuế đối với hộ kinh doanh, cá nhân kinh doanh; Thông tư số 100/2021/TT-BTC ngày 15 tháng 11…

### gqa_037  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi đang tính mua một chiếc ô tô vào khoảng tháng 8 năm 2025. Tôi nghe nói có thay đổi về cách tính lệ phí trước bạ từ tháng 7 năm đó. Nếu đến lúc tôi mua xe mà tỉnh tôi vẫn chưa ra được bảng giá tính phí mới thì cơ quan thuế sẽ dùng bảng giá nào để tính cho tôi?
- **Loại thuế:** FEE  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 175/2025/NĐ-CP  ·  **expected_path:** Điều 2 > Khoản 1–3
- **secondary_docs:** 10/2022/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Trong trường hợp tỉnh/thành phố chưa ban hành bảng giá mới, từ ngày 01/07/2025 đến hết ngày 31/12/2025, cơ quan thuế sẽ tiếp tục áp dụng các bảng giá tính lệ phí trước bạ đối với ô tô do Bộ Tài chính đã ban hành trước đây.
- **Ghi chú:** quan hệ: B amends A
- **Trích nguồn:**

  > [B 175/2025/NĐ-CP] Điều 2. Điều khoản thi hành 1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025. 2. Từ ngày Nghị định này có hiệu lực thi hành đến hết ngày 31 tháng 12 năm 2025, trường hợp Ủy ban nhân dân tỉnh, thành phố trực thuộc Trung ương chưa ban hành Bảng giá tính lệ phí trước bạ đối với ô tô, xe máy thì tiếp tục được áp dụng Bảng giá tính lệ p…
  > [A 10/2022/NĐ-CP] Điều 1. Phạm vi điều chỉnh Nghị định này quy định về đối tượng chịu lệ phí trước bạ, người nộp lệ phí trước bạ, căn cứ tính lệ phí trước bạ, ghi nợ, miễn lệ phí trước bạ, chế độ khai, nộp và quản lý lệ phí trước bạ.

### gqa_038  ·  Duyệt: ☐
- **Câu hỏi:** Bên tôi có làm dịch vụ thu hộ thuế cho mấy hộ kinh doanh cá thể cho chi cục thuế. Trước giờ khoản phí hoa hồng nhận được từ cơ quan thuế thì không phải kê khai tính thuế giá trị gia tăng. Giờ nghe nói có quy định mới từ tháng 7 năm 2025, tôi không biết có thay đổi gì không và phải xem ở đâu để biết chắc chắn?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 69/2025/TT-BTC  ·  **expected_path:** Điều 3 > Khoản 1
- **secondary_docs:** 193/2015/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Kể từ ngày 01/07/2025, để xác định các khoản thù lao từ hoạt động thu hộ, chi hộ có thuộc đối tượng không chịu thuế GTGT hay không, công ty bạn cần căn cứ vào quy định tại Luật Thuế giá trị gia tăng và Nghị định số 181/2025/NĐ-CP.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 69/2025/TT-BTC] Điều 3. Hồ sơ, thủ tục xác định đối tượng không chịu thuế giá trị gia tăng quy định tại Điều 5 Luật Thuế giá trị gia tăng 1. Người nộp thuế căn cứ hàng hóa, dịch vụ quy định tại Điều 5 Luật Thuế giá trị gia tăng và Điều 4 Nghị định số 181/2025/NĐ-CP ngày 01 tháng 7 năm 2025 của Chính phủ quy định chi tiết thi hành một số điều của Luật Thuế giá trị…
  > [A 193/2015/TT-BTC] Điều 1. Sửa đổi, bổ sung Thông tư số 219/2013/TT-BTC ngày 31/12/2013 của Bộ Tài chính hướng dẫn thi hành Luật Thuế giá trị gia tăng và Nghị định số 209/2013/NĐ-CP ngày 18/12/2013 của Chính phủ quy định chi tiết và hướng dẫn thi hành một số điều Luật Thuế giá trị gia tăng (đã được sửa đổi, bổ sung theo Thông tư số 119/2014/TT-BTC ngày 25/8/2014 của…

### gqa_039  ·  Duyệt: ☐
- **Câu hỏi:** Bên em là cửa hàng bán lẻ, mới dùng hóa đơn điện tử khởi tạo từ máy tính tiền. Mỗi lần khách mua hàng, em chỉ gửi cho họ cái mã QR để họ tự quét và tải hóa đơn về. Vậy sau khi khách đã lấy được hóa đơn rồi thì bên em có cần phải lưu lại file hóa đơn đó nữa không, hay cứ gửi cho khách xong là thôi?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 254/2026/NĐ-CP  ·  **expected_path:** Điều 29 > Khoản 4–5
- **secondary_docs:** 70/2025/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Dù đã gửi cho khách hàng qua mã QR, doanh nghiệp của bạn vẫn phải có trách nhiệm lưu trữ và bảo đảm tính toàn vẹn của toàn bộ các hóa đơn điện tử đã phát hành. Bạn cũng phải chấp hành việc kiểm tra, đối chiếu của cơ quan thuế khi có yêu cầu.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 254/2026/NĐ-CP] Điều 29. Trách nhiệm của tổ chức, cá nhân khấu trừ thuế thu nhập cá nhân, tổ chức thu thuế, phí, lệ phí khi sử dụng chứng từ điện tử, tổ chức nhận ủy nhiệm lập biên lai 4. Lưu trữ và bảo đảm tính toàn vẹn của toàn bộ chứng từ điện tử; thực hiện các quy định pháp luật về bảo đảm an toàn, an ninh hệ thống dữ liệu điện tử. 5. Chấp hành sự kiểm tra, đố…
  > [A 70/2025/NĐ-CP] Điều 1. Sửa đổi, bổ sung một số điều của Nghị định số 123/2020/NĐ-CP ngày 19 tháng 10 năm 2020 của Chính phủ quy định về hóa đơn, chứng từ Trường hợp tổ chức, doanh nghiệp nộp thuế theo phương pháp khấu trừ phải ghi rõ nội dung giá bán chưa thuế giá trị gia tăng, thuế suất thuế giá trị gia tăng, tiền thuế giá trị gia tăng, tổng tiền thanh toán có t…

### gqa_040  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi vừa bán hàng xuất hóa đơn điện tử có mã của cơ quan thuế, vừa phải lập chứng từ khấu trừ thuế thu nhập cá nhân điện tử cho nhân viên. Cho tôi hỏi, với cả hai loại giấy tờ điện tử này, công ty có những nghĩa vụ chung nào về việc lưu trữ và làm việc với cơ quan thuế không?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 254/2026/NĐ-CP  ·  **expected_path:** Điều 29 > Khoản 4–5
- **secondary_docs:** 123/2020/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với cả hóa đơn điện tử và chứng từ khấu trừ thuế điện tử, công ty bạn có trách nhiệm chung là phải lưu trữ, đảm bảo tính toàn vẹn của chúng và tuân thủ các quy định về an toàn dữ liệu. Ngoài ra, công ty phải chấp hành việc kiểm tra, đối chiếu của cơ quan thuế và các cơ quan có thẩm quyền.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 254/2026/NĐ-CP] Điều 29. Trách nhiệm của tổ chức, cá nhân khấu trừ thuế thu nhập cá nhân, tổ chức thu thuế, phí, lệ phí khi sử dụng chứng từ điện tử, tổ chức nhận ủy nhiệm lập biên lai 4. Lưu trữ và bảo đảm tính toàn vẹn của toàn bộ chứng từ điện tử; thực hiện các quy định pháp luật về bảo đảm an toàn, an ninh hệ thống dữ liệu điện tử. 5. Chấp hành sự kiểm tra, đố…
  > [A 123/2020/NĐ-CP] Điều 22. Trách nhiệm của người bán hàng hóa, cung cấp dịch vụ sử dụng hóa đơn điện tử có mã của cơ quan thuế 4. Lưu trữ và bảo đảm tính toàn vẹn của toàn bộ hóa đơn điện tử; thực hiện các quy định pháp luật về bảo đảm an toàn, an ninh hệ thống dữ liệu điện tử. 5. Chấp hành sự thanh tra, kiểm tra, đối chiếu của cơ quan thuế và các cơ quan có thẩm qu…

### gqa_041  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi là chủ hộ kinh doanh, đăng ký ở quận Cầu Giấy. Tôi mới có thêm một căn nhà ở quận Hoàn Kiếm và bắt đầu cho thuê. Giờ tôi muốn đăng ký căn nhà đó làm địa điểm kinh doanh và làm thủ tục thuế cho thuê nhà luôn. Vậy tôi nộp tất cả hồ sơ cho chi cục thuế Cầu Giấy hay Hoàn Kiếm?
- **Loại thuế:** HKD, PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 18/2026/TT-BTC  ·  **expected_path:** Điều 3 > Khoản 1–2
- **secondary_docs:** 40/2021/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với việc cho thuê nhà, hồ sơ khai thuế sẽ được nộp tại cơ quan thuế quận Hoàn Kiếm, nơi có nhà cho thuê. Còn thông báo về việc lập địa điểm kinh doanh mới thì bạn phải gửi đến cơ quan thuế quận Cầu Giấy, nơi quản lý trụ sở kinh doanh của bạn.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 18/2026/TT-BTC] Điều 3. Thông báo địa điểm kinh doanh 1. Hộ kinh doanh, cá nhân kinh doanh gửi Thông báo về việc thành lập địa điểm kinh doanh, thay đổi thông tin, tạm ngừng kinh doanh, chấm dứt hoạt động địa điểm kinh doanh đến cơ quan thuế quản lý trụ sở kinh doanh quy định tại điểm đ khoản 4 Điều 8 Nghị định số 68/2026/NĐ-CP theo Mẫu số 01/TB-ĐĐKD ban hành kèm…
  > [A 40/2021/TT-BTC] Điều 16. Quản lý thuế đối với tổ chức, cá nhân khai thuế thay, nộp thuế thay cho cá nhân 2. Nơi nộp hồ sơ khai thuế a) Nơi nộp hồ sơ khai thuế đối với tổ chức khai thuế thay, nộp thuế thay cho cá nhân quy định tại khoản 1 Điều 45 Luật Quản lý thuế là cơ quan thuế quản lý trực tiếp tổ chức khai thuế thay, nộp thuế thay. Riêng trường hợp tổ chức, cá…

### gqa_042  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi chuyên nhập khẩu hàng hóa. Giả sử sau này hải quan nghi ngờ tôi khai giá thấp và họ quyết định tính lại thuế. Vậy họ có quyền tính lại toàn bộ số thuế phải nộp hay chỉ tính lại phần giá trị hàng hóa thôi? Và họ sẽ xem xét những giấy tờ, thông tin gì của công ty tôi để ra quyết định?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 108/2025/QH15  ·  **expected_path:** Điều 25 > Khoản 2–3
- **secondary_docs:** 38/2019/QH14
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Cơ quan hải quan có quyền ấn định toàn bộ số tiền thuế phải nộp hoặc chỉ ấn định từng yếu tố để tính thuế (ví dụ như giá trị hàng hóa). Để làm vậy, họ sẽ căn cứ vào hàng hóa thực tế, hồ sơ hải quan, sổ sách kế toán và các tài liệu, dữ liệu liên quan khác.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 108/2025/QH15] Điều 25. Ấn định thuế đối với hàng hóa xuất khẩu, nhập khẩu 2. Cơ quan hải quan ấn định số tiền thuế phải nộp dựa trên các căn cứ: hàng hóa thực tế xuất khẩu, nhập khẩu; căn cứ tính thuế, phương pháp tính thuế; cơ sở dữ liệu quản lý thuế và cơ sở dữ liệu thương mại; hồ sơ hải quan; tài liệu, sổ sách, chứng từ, dữ liệu kế toán, kết quả thanh tra, ki…
  > [A 38/2019/QH14] Điều 49. Nguyên tắc ấn định thuế 1. Ấn định thuế phải dựa trên các nguyên tắc quản lý thuế, căn cứ tính thuế, phương pháp tính thuế theo quy định của pháp luật về thuế, pháp luật về hải quan. 2. Cơ quan quản lý thuế ấn định số tiền thuế phải nộp hoặc ấn định từng yếu tố, căn cứ tính thuế để xác định số tiền thuế phải nộp.

### gqa_043  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi quản lý một sàn thương mại điện tử, có trách nhiệm kê khai và nộp thuế thay cho các chủ shop bán hàng trên đó. Đợt vừa rồi có sự cố kỹ thuật lớn làm toàn bộ ngành bán hàng online gặp khó khăn đặc biệt, không thể tổng hợp số liệu để nộp hồ sơ thuế đúng hạn. Trường hợp này thì có được gia hạn nộp hồ sơ khai thuế không và ai là người có thẩm quyền quyết định?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 252/2026/NĐ-CP  ·  **expected_path:** Điều 23
- **secondary_docs:** 117/2025/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khi một ngành, nghề kinh doanh gặp khó khăn đặc biệt, Bộ Tài chính sẽ trình Chính phủ xem xét quy định về việc gia hạn thời gian nộp hồ sơ khai thuế. Chính phủ sẽ là cấp quyết định cuối cùng về đối tượng và thời gian được gia hạn.
- **Ghi chú:** quan hệ: B replaces A
- **Trích nguồn:**

  > [B 252/2026/NĐ-CP] Điều 23. Gia hạn nộp hồ sơ khai thuế, khoản thu khác trong trường hợp đặc biệt Khi đối tượng, ngành, nghề kinh doanh gặp khó khăn đặc biệt phải kéo dài thời hạn nộp hồ sơ khai thuế, khoản thu khác theo quy định tại điểm b khoản 4 Điều 12 Luật Quản lý thuế, Bộ Tài chính chủ trì, phối hợp với các bộ, ngành liên quan trình Chính phủ quy định đối tượng…
  > [A 117/2025/NĐ-CP] Điều 1. Phạm vi điều chỉnh Nghị định này quy định: 1. Phạm vi trách nhiệm khấu trừ, nộp thuế thay thuế giá trị gia tăng, thuế thu nhập cá nhân của tổ chức là nhà quản lý sàn giao dịch thương mại điện tử, tổ chức là nhà quản lý nền tảng số có chức năng thanh toán (bao gồm cả tổ chức trong nước và nước ngoài) và các tổ chức có hoạt động kinh tế số kh…

## Nhóm 3 — Phụ thuộc ngày hiệu lực (sinh 14, chọn 8)

### gqa_044  ·  Duyệt: ☐
- **Câu hỏi:** Bên em chuẩn bị xuất hóa đơn GTGT kiêm tờ khai hoàn thuế cho khách du lịch trong tháng 5 năm 2026. Cho em hỏi, phần ký hiệu hóa đơn và ký hiệu mẫu số hóa đơn thì mình phải xem hướng dẫn ở đâu ạ?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-03-03
- **expected_doc:** 32/2025/TT-BTC  ·  **expected_path:** Điều 7 > Khoản 2–4
- **secondary_docs:** 91/2026/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế, nội dung về ký hiệu hóa đơn và ký hiệu mẫu số hóa đơn được hướng dẫn tại Điều 5 của Thông tư hướng dẫn về loại hóa đơn này.
- **Ghi chú:** cặp thời gian: 32/2025/TT-BTC (đến 2026-07-01) → 91/2026/TT-BTC; đây là bản cũ
- **Trích nguồn:**

  > Điều 7. Nội dung hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế 2. Chữ viết hiển thị trên hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế là tiếng Việt và tiếng Anh được đặt bên phải trong ngoặc đơn () hoặc ngay dưới dòng tiếng Việt và có cỡ chữ bằng hoặc nhỏ hơn chữ tiếng Việt. 3. Các nội dung khoản 1 Điều này thực hiện theo quy định tại Điều 10, Điều 12 Nghị định số 123/2020/NĐ-CP (được sửa đổi, bổ sung tại khoản 7, khoản 9 Điều 1 Nghị định số 70/2025/NĐ-CP). Riêng nội dung về ký hiệu hóa đơn, ký hiệu mẫu số hóa đơn thực hiện theo hướng dẫn tại Điều 5 Thông tư này. 4. Mẫu hiển thị hóa đơn g…

### gqa_045  ·  Duyệt: ☐
- **Câu hỏi:** Bên em chuẩn bị xuất hóa đơn GTGT kiêm tờ khai hoàn thuế cho khách du lịch trong tháng 9 năm 2026. Cho em hỏi, phần ký hiệu hóa đơn và ký hiệu mẫu số hóa đơn thì mình phải xem hướng dẫn ở đâu ạ?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-08-30
- **expected_doc:** 91/2026/TT-BTC  ·  **expected_path:** Điều 5 > Khoản 2–4
- **secondary_docs:** 32/2025/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế, nội dung về ký hiệu mẫu và ký hiệu hóa đơn được quy định tại Phụ lục I ban hành kèm theo Thông tư hướng dẫn về loại hóa đơn này.
- **Ghi chú:** cặp thời gian: 32/2025/TT-BTC (đến 2026-07-01) → 91/2026/TT-BTC; đây là bản mới
- **Trích nguồn:**

  > Điều 5. Nội dung hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế 2. Chữ viết hiển thị trên hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế là tiếng Việt và tiếng Anh được đặt bên phải trong ngoặc đơn () hoặc ngay dưới dòng tiếng Việt và có cỡ chữ bằng hoặc nhỏ hơn chữ tiếng Việt. 3. Các nội dung khoản 1 Điều này thực hiện theo quy định tại Điều 10 Nghị định số 254/2026/NĐ-CP. Riêng nội dung về ký hiệu mẫu, ký hiệu hóa đơn thực hiện theo quy định tại Phụ lục I kèm theo Thông tư này. 4. Mẫu hiển thị hóa đơn giá trị gia tăng kiêm tờ khai hoàn thuế được quy định tại Mẫu số 01/GTGT-TKHT Phụ lục V k…

### gqa_046  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, trong lúc rà soát lại hồ sơ thuế cũ, sếp mình có hỏi lại về cái quy định sửa đổi hóa đơn ban hành hồi đầu năm 2014. Bạn cho mình biết nó bắt đầu có hiệu lực từ ngày nào được không?
- **Loại thuế:** INVOICE  ·  **Mốc ngày:** 2022-03-03
- **expected_doc:** 04/2014/NĐ-CP  ·  **expected_path:** Điều 2 > Khoản 1–3
- **secondary_docs:** 119/2018/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Quy định sửa đổi về hóa đơn ban hành năm 2014 có hiệu lực thi hành từ ngày 01 tháng 3 năm 2014.
- **Ghi chú:** cặp thời gian: 04/2014/NĐ-CP (đến 2022-07-01) → 119/2018/NĐ-CP; đây là bản cũ
- **Trích nguồn:**

  > Điều 2. Hiệu lực thi hành 1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 3 năm 2014. 2. Bộ Tài chính hướng dẫn thi hành Nghị định này. 3. Bộ trưởng, Thủ trưởng cơ quan ngang Bộ, Thủ trưởng cơ quan thuộc Chính phủ, Chủ tịch Ủy ban nhân dân tỉnh, thành phố trực thuộc Trung ương và các tổ chức, cá nhân liên quan chịu trách nhiệm thi hành Nghị định này./.

### gqa_047  ·  Duyệt: ☐
- **Câu hỏi:** Bên mình đang làm quyết toán cho năm 2018 và có nghe nói cuối năm có ra quy định mới về hóa đơn điện tử. Cho mình hỏi chính xác là quy định đó bắt đầu có hiệu lực từ ngày nào của năm 2018 vậy?
- **Loại thuế:** INVOICE  ·  **Mốc ngày:** 2018-12-31
- **expected_doc:** 119/2018/NĐ-CP  ·  **expected_path:** Điều 35 > Khoản 1–4
- **secondary_docs:** 04/2014/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Quy định mới về hóa đơn điện tử có hiệu lực thi hành từ ngày 01 tháng 11 năm 2018.
- **Ghi chú:** cặp thời gian: 04/2014/NĐ-CP (đến 2022-07-01) → 119/2018/NĐ-CP; đây là bản mới
- **Trích nguồn:**

  > Điều 35. Hiệu lực thi hành 1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 11 năm 2018. 2. Việc tổ chức thực hiện hóa đơn điện tử, hóa đơn điện tử có mã của cơ quan thuế theo quy định của Nghị định này thực hiện xong đối với các doanh nghiệp, tổ chức kinh tế, tổ chức khác, hộ, cá nhân kinh doanh chậm nhất là ngày 01 tháng 11 năm 2020. 3. Trong thời gian từ ngày 01 tháng 11 năm 2018 đến ngày 31 tháng 10 năm 2020, các Nghị định: số 51/2010/NĐ-CP ngày 14 tháng 5 năm 2010 và số 04/2014/NĐ-CP ngày 17 tháng 01 năm 2014 của Chính phủ quy định về hóa đơn bán hàng hóa, cung ứng dịch vụ vẫn còn h…

### gqa_048  ·  Duyệt: ☐
- **Câu hỏi:** Bên em đang làm hồ sơ thỏa thuận giá trước (APA), dự kiến nộp vào tháng 5 năm 2026. Em nghe nói có đổi mẫu biểu, vậy giờ phải dùng mẫu nào và những mẫu nào bị bỏ rồi ạ?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-03-03
- **expected_doc:** 373/2025/NĐ-CP  ·  **expected_path:** Điều 12 > Khoản 1–3
- **secondary_docs:** 252/2026/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Bạn phải dùng Mẫu số 01/APA-ĐN mới. Các mẫu cũ như 01/APA-TV, 02/APA-CT, 03/APA-MAP, và 04/APA-BC đã bị bãi bỏ.
- **Ghi chú:** cặp thời gian: 373/2025/NĐ-CP (đến 2026-07-01) → 252/2026/NĐ-CP; đây là bản cũ
- **Trích nguồn:**

  > Điều 12. Sửa đổi, bổ sung Phụ lục III - Danh mục mẫu biểu kèm theo Nghị định số 126/2020/NĐ-CP như sau: 1. Thay thế danh mục mẫu biểu tại Phụ lục III kèm theo Nghị định số 126/2020/NĐ-CP bằng danh mục mẫu biểu tại Phụ lục III - Danh mục mẫu biểu kèm theo Nghị định này. 2. Ban hành Mẫu số 01/GHAN tại Phụ lục III kèm theo Nghị định này và bãi bỏ các Mẫu số 01/GHKS, Mẫu số 02/GHKS, Mẫu số 03/GHKS, Mẫu số 04/GHKS tại Phụ lục III kèm theo Nghị định số 126/2020/NĐ-CP, Mẫu số 01/GHAN tại Phụ lục kèm theo Thông tư số 80/2021/TT-BTC ngày 29 tháng 9 năm 2021 của Bộ Tài chính. 3. Ban hành Mẫu số 01/APA-Đ…

### gqa_049  ·  Duyệt: ☐
- **Câu hỏi:** Công ty em là doanh nghiệp được hưởng chế độ ưu tiên, sắp tới tháng 9 năm 2026 sẽ nộp hồ sơ thỏa thuận giá trước (APA). Cho em hỏi với diện ưu tiên như vậy thì bên em có được lợi thế gì về thủ tục không ạ?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-08-30
- **expected_doc:** 252/2026/NĐ-CP  ·  **expected_path:** Điều 48 > Khoản 1 > Điểm d, đ, e, g
- **secondary_docs:** 373/2025/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Do là doanh nghiệp được ưu tiên, công ty bạn sẽ được ưu tiên về thủ tục xử lý hồ sơ áp dụng thỏa thuận xác định giá tính thuế (APA) và thủ tục thỏa thuận song phương (MAP).
- **Ghi chú:** cặp thời gian: 373/2025/NĐ-CP (đến 2026-07-01) → 252/2026/NĐ-CP; đây là bản mới
- **Trích nguồn:**

  > Điều 48. Điều kiện, phạm vi, hình thức áp dụng và thu hồi chế độ ưu tiên đối với người nộp thuế 1. Các hình thức ưu tiên đối với người nộp thuế: d) Ưu tiên về dịch vụ hỗ trợ người nộp thuế: d.1) Được hỗ trợ trực tuyến và trao đổi thông tin trực tiếp với cơ quan thuế; d.2) Được cảnh báo rủi ro và hỗ trợ tuân thủ; đ) Được ưu tiên khi xem xét xếp hạng tuân thủ giữa cơ quan quản lý thuế và các cơ quan, tổ chức liên quan; e) Ưu tiên đối với người nộp thuế có giao dịch liên kết: e.1) Được thực hiện trao đổi thông tin trước, trong và sau khi kê khai nghĩa vụ thuế đối với giao dịch liên kết với cơ qua…

### gqa_050  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình đang gặp chút vướng mắc về cách hạch toán khoản thù lao thu hộ cho cơ quan nhà nước. Cho mình hỏi, nếu trong kỳ tính thuế quý 2 năm 2025 mình cần làm công văn hỏi cho rõ thì nên gửi đến cơ quan nào để được giải đáp?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2025-03-03
- **expected_doc:** 193/2015/TT-BTC  ·  **expected_path:** Điều 2 > Khoản 1–2
- **secondary_docs:** 69/2025/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Theo quy định, nếu có vướng mắc, doanh nghiệp của bạn cần phản ánh kịp thời về Bộ Tài chính, cụ thể là Tổng cục Thuế, để được nghiên cứu giải quyết.
- **Ghi chú:** cặp thời gian: 193/2015/TT-BTC (đến 2025-07-01) → 69/2025/TT-BTC; đây là bản cũ
- **Trích nguồn:**

  > Điều 2. Hiệu lực thi hành 1. Thông tư này có hiệu lực thi hành từ ngày 10 tháng 01 năm 2016. 2. Tổ chức, doanh nghiệp nhận được các khoản thù lao từ hoạt động thu hộ, chi hộ cơ quan nhà nước trước thời điểm Thông tư này có hiệu lực thì thực hiện theo hướng dẫn tại Thông tư này. Trong quá trình thực hiện, nếu có vướng mắc, đề nghị các tổ chức, doanh nghiệp phản ánh kịp thời về Bộ Tài chính (Tổng cục Thuế) để nghiên cứu giải quyết./.

### gqa_051  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình đang áp dụng quy định mới và có chút vướng mắc. Cho mình hỏi, nếu trong kỳ tính thuế quý 3 năm 2025 mình cần làm công văn hỏi cho rõ thì nên gửi đến cơ quan nào để được giải đáp?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2025-08-30
- **expected_doc:** 69/2025/TT-BTC  ·  **expected_path:** Điều 10 > Khoản 4
- **secondary_docs:** 193/2015/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Theo quy định, nếu có khó khăn, vướng mắc trong quá trình thực hiện, đơn vị của bạn cần phản ánh kịp thời về Bộ Tài chính để được giải quyết.
- **Ghi chú:** cặp thời gian: 193/2015/TT-BTC (đến 2025-07-01) → 69/2025/TT-BTC; đây là bản mới
- **Trích nguồn:**

  > Điều 10. Hiệu lực thi hành 4. Trong quá trình thực hiện, nếu có khó khăn, vướng mắc, đề nghị các đơn vị, cơ sở kinh doanh phản ánh kịp thời về Bộ Tài chính để được giải quyết./.

### gqa_052  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi sắp tới sẽ chuyển sang dùng hóa đơn điện tử có mã của cơ quan thuế. Cho tôi hỏi, theo quy định áp dụng cho kỳ tính thuế đầu năm 2026, trên hóa đơn này bắt buộc phải có những thông tin gì?
- **Loại thuế:** INVOICE  ·  **Mốc ngày:** 2026-03-03
- **expected_doc:** 123/2020/NĐ-CP  ·  **expected_path:** Điều 10 > Khoản 10–12
- **secondary_docs:** 254/2026/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Hóa đơn điện tử có mã của cơ quan thuế phải thể hiện mã của cơ quan thuế. Ngoài ra, nếu có các khoản phí, lệ phí, chiết khấu thương mại hay khuyến mại thì cũng cần được ghi rõ trên hóa đơn.
- **Ghi chú:** cặp thời gian: 123/2020/NĐ-CP (đến 2026-07-01) → 254/2026/NĐ-CP; đây là bản cũ
- **Trích nguồn:**

  > Điều 10. Nội dung của hóa đơn 10. Mã của cơ quan thuế đối với hóa đơn điện tử có mã của cơ quan thuế theo quy định tại khoản 2 Điều 3 Nghị định này. 11. Phí, lệ phí thuộc ngân sách nhà nước, chiết khấu thương mại, khuyến mại (nếu có) theo hướng dẫn tại điểm e khoản 6 Điều này và các nội dung khác liên quan (nếu có). 12. Tên, mã số thuế của tổ chức nhận in hóa đơn đối với hóa đơn do cơ quan thuế đặt in.

### gqa_053  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi sắp tới sẽ chuyển sang dùng hóa đơn điện tử có mã của cơ quan thuế. Cho tôi hỏi, theo quy định áp dụng cho kỳ tính thuế cuối năm 2026, bên bán hàng như tôi có những trách nhiệm gì cần thực hiện?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2026-08-30
- **expected_doc:** 254/2026/NĐ-CP  ·  **expected_path:** Điều 15 > Khoản 1–3
- **secondary_docs:** 123/2020/NĐ-CP
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khi sử dụng hóa đơn điện tử có mã của cơ quan thuế, công ty bạn có trách nhiệm quản lý tài khoản được cấp, chịu trách nhiệm pháp lý về tính chính xác của hóa đơn, và phải gửi hóa đơn có mã cho người mua ngay sau khi nhận được.
- **Ghi chú:** cặp thời gian: 123/2020/NĐ-CP (đến 2026-07-01) → 254/2026/NĐ-CP; đây là bản mới
- **Trích nguồn:**

  > Điều 15. Trách nhiệm của người bán hàng hóa, cung cấp dịch vụ sử dụng hóa đơn điện tử có mã của cơ quan thuế 1. Quản lý tên và mật khẩu của các tài khoản đã được cơ quan thuế cấp. 2. Tạo lập hóa đơn điện tử để gửi đến cơ quan thuế cấp mã và chịu trách nhiệm trước pháp luật về tính hợp pháp, chính xác của hóa đơn điện tử. 3. Gửi hóa đơn điện tử có mã của cơ quan thuế đến người mua ngay sau khi nhận được hóa đơn điện tử có mã của cơ quan thuế; cuối ngày gửi dữ liệu hóa đơn điện tử khởi tạo từ máy tính tiền đến cơ quan thuế, trừ trường hợp cung cấp dịch vụ theo quy định tại điểm r khoản 4 Điều 9…

### gqa_054  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi là doanh nghiệp siêu nhỏ, vừa bị cơ quan thuế kiểm tra và kết luận là sổ sách kế toán cho quý 1 năm 2026 không hợp lệ. Tôi nghe nói họ có thể ấn định thuế theo tỷ lệ phần trăm trên doanh thu, có đúng không?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-03-03
- **expected_doc:** 38/2019/QH14  ·  **expected_path:** Điều 50 > Khoản 4–5
- **secondary_docs:** 108/2025/QH15
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Trong trường hợp này, nếu công ty bạn là doanh nghiệp siêu nhỏ, cơ quan thuế có quyền ấn định số thuế phải nộp theo một tỷ lệ trên doanh thu của kỳ tính thuế đó.
- **Ghi chú:** cặp thời gian: 38/2019/QH14 (đến 2026-07-01) → 108/2025/QH15; đây là bản cũ
- **Trích nguồn:**

  > Điều 50. Ấn định thuế đối với người nộp thuế trong trường hợp vi phạm pháp luật về thuế 4. Người nộp thuế bị ấn định số tiền thuế phải nộp theo tỷ lệ trên doanh thu theo quy định của pháp luật đối với các trường hợp cơ quan thuế qua kiểm tra, thanh tra phát hiện sổ kế toán, hóa đơn, chứng từ không đầy đủ, không hợp pháp hoặc kê khai, tính thuế không đúng thực tế trong trường hợp có quy mô về doanh thu tối đa bằng mức cao nhất về tiêu chí của doanh nghiệp siêu nhỏ theo quy định của pháp luật về hỗ trợ doanh nghiệp nhỏ và vừa và không thuộc trường hợp ấn định thuế quy định tại khoản 3 Điều này.…

### gqa_055  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi là doanh nghiệp siêu nhỏ, vừa bị cơ quan thuế kiểm tra và kết luận là sổ sách kế toán cho quý 3 năm 2026 không hợp lệ. Cho tôi hỏi theo luật mới có hiệu lực từ tháng 7/2026, cơ quan thuế có thể dùng những phương pháp nào để tính lại thuế cho công ty tôi?
- **Loại thuế:** TAX_ADMIN  ·  **Mốc ngày:** 2026-08-30
- **expected_doc:** 108/2025/QH15  ·  **expected_path:** Điều 24 > Khoản 3
- **secondary_docs:** 38/2019/QH14
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Theo luật mới áp dụng từ tháng 7/2026, các căn cứ và phương pháp cụ thể để ấn định thuế sẽ do Chính phủ quy định, chứ không được nêu trực tiếp trong luật này.
- **Ghi chú:** cặp thời gian: 38/2019/QH14 (đến 2026-07-01) → 108/2025/QH15; đây là bản mới
- **Trích nguồn:**

  > Điều 24. Ấn định thuế 3. Chính phủ quy định các nội dung sau: căn cứ ấn định thuế; phương pháp ấn định thuế; thẩm quyền, thủ tục ấn định thuế; trách nhiệm của người nộp thuế, người khai thuế, cơ quan thuế trong việc ấn định thuế.

### gqa_056  ·  Duyệt: ☐
- **Câu hỏi:** Quán ăn của tôi hồi tháng 5 năm 2022 bắt đầu xuất hóa đơn điện tử. Lúc đó tôi có thể tạo hóa đơn bằng những cách nào?
- **Loại thuế:** INVOICE  ·  **Mốc ngày:** 2022-03-03
- **expected_doc:** 32/2011/TT-BTC  ·  **expected_path:** Điều 8 > Khoản 1
- **secondary_docs:** 78/2021/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có hai cách lập hóa đơn điện tử: một là dùng hệ thống phần mềm của chính quán ăn, hai là truy cập vào hệ thống của một bên trung gian cung cấp giải pháp hóa đơn điện tử để lập.
- **Ghi chú:** cặp thời gian: 32/2011/TT-BTC (đến 2022-07-01) → 78/2021/TT-BTC; đây là bản cũ
- **Trích nguồn:**

  > Điều 8. Lập hóa đơn điện tử 1. Lập hóa đơn điện tử là việc thiết lập đầy đủ các thông tin quy định tại Điều 6 Thông tư này khi bán hàng hóa, dịch vụ trên định dạng hóa đơn đã được xác định. Các hình thức lập hóa đơn điện tử: - Người bán hàng hóa, dịch vụ (tổ chức khởi tạo hóa đơn điện tử) thực hiện lập hóa đơn điện tử tại hệ thống phần mềm lập hóa đơn điện tử của người bán; - Người bán hàng hóa, dịch vụ (tổ chức khởi tạo hóa đơn điện tử) truy cập vào chương trình hệ thống lập hóa đơn điện tử của tổ chức trung gian cung cấp giải pháp hóa đơn điện tử để khởi tạo và lập hóa đơn điện tử.

### gqa_057  ·  Duyệt: ☐
- **Câu hỏi:** Cửa hàng tiện lợi của tôi từ cuối năm 2022 có dùng máy tính tiền để xuất hóa đơn điện tử và gửi dữ liệu thẳng cho cơ quan thuế. Vậy tôi có những trách nhiệm gì cần phải làm?
- **Loại thuế:** INVOICE, TAX_ADMIN  ·  **Mốc ngày:** 2022-08-30
- **expected_doc:** 78/2021/TT-BTC  ·  **expected_path:** Điều 8 > Khoản 6
- **secondary_docs:** 32/2011/TT-BTC
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Bạn phải đăng ký sử dụng loại hóa đơn này, dùng đúng dải ký tự mã của cơ quan thuế cấp và phải chuyển dữ liệu hóa đơn cho cơ quan thuế ngay trong ngày.
- **Ghi chú:** cặp thời gian: 32/2011/TT-BTC (đến 2022-07-01) → 78/2021/TT-BTC; đây là bản mới
- **Trích nguồn:**

  > Điều 8. Hóa đơn điện tử có mã của cơ quan thuế được khởi tạo từ máy tính tiền có kết nối chuyển dữ liệu điện tử với cơ quan thuế 6. Trách nhiệm của người bán khi sử dụng hóa đơn điện tử có mã của cơ quan thuế được khởi tạo từ máy tính tiền có kết nối chuyển dữ liệu điện tử với cơ quan thuế: a) Đăng ký sử dụng hóa đơn điện tử có mã của cơ quan thuế được khởi tạo từ máy tính tiền có kết nối chuyển dữ liệu điện tử với cơ quan thuế theo quy định tại Điều 15 Nghị định số 123/2020/NĐ-CP; b) Lập hóa đơn điện tử có mã của cơ quan thuế được khởi tạo từ máy tính tiền theo quy định tại Điều 11 Nghị định…

## Nhóm 4a — Ngoài phạm vi, dễ (chọn 4)

### gqa_058  ·  Duyệt: ☐
- **Câu hỏi:** Cuối ngày quán cơm của tôi hay bị thừa cơm nguội. Có cách nào hay ho để chế biến lại thành món mới cho ngày mai bán không, chứ bỏ đi thì phí quá?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: nấu ăn

### gqa_059  ·  Duyệt: ☐
- **Câu hỏi:** Dự báo thời tiết cuối tuần này ở Hà Nội thế nào nhỉ? Mình đang định tổ chức một buổi bán hàng ngoài trời cho cửa hàng.
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thời tiết

### gqa_060  ·  Duyệt: ☐
- **Câu hỏi:** Bên anh có một cửa hàng nhỏ, giờ muốn làm một cái web đơn giản để khách đặt hàng online. Anh nghe nói tự học Python cũng làm được. Giờ anh đang phân vân giữa học Django hay Flask để làm cái web bán hàng có giỏ hàng với thanh toán qua chuyển khoản thôi. Theo em thì với người mới như anh, cái nào dễ học và làm ra sản phẩm nhanh hơn?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: lập trình Python

### gqa_061  ·  Duyệt: ☐
- **Câu hỏi:** Cuối tuần này tôi muốn tổ chức cho anh em công ty đi xem trận V-League giữa Sông Lam Nghệ An và Hà Nội FC, nhưng không biết mua vé ở đâu cho uy tín nhỉ? Mua online trên trang nào hay đến tận sân mua thì tốt hơn?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: bóng đá

### gqa_062  ·  Duyệt: ☐
- **Câu hỏi:** Mình có một cửa hàng nhỏ, cuối năm muốn thưởng cho mấy bạn nhân viên một chuyến đi chơi 2 ngày 1 đêm. Mọi người gợi ý giúp mình địa điểm nào gần Hà Nội, đi lại thuận tiện mà chi phí tầm 1-2 triệu một người không?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: du lịch

### gqa_063  ·  Duyệt: ☐
- **Câu hỏi:** Công việc kinh doanh bận rộn quá, ngồi nhiều nên tôi hay bị đau lưng. Có bài tập nào đơn giản tập ngay tại văn phòng mà không cần dụng cụ gì không?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: sức khỏe và thể dục

## Nhóm 4b — Ngoài phạm vi, khó / hard negatives (chọn 4)

### gqa_064  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi đang lên kế hoạch tài chính cho công ty vào năm 2026. Cho tôi hỏi, với mỗi nhân viên ký hợp đồng lao động, thì tổng cộng công ty tôi phải trích đóng bao nhiêu phần trăm cho các loại bảo hiểm xã hội bắt buộc? Và phần của người lao động bị trừ vào lương là bao nhiêu?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: tỷ lệ đóng bảo hiểm xã hội bắt buộc của người lao động và doanh nghiệp năm 2026

### gqa_065  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty mình mới thiết kế xong logo cho thương hiệu cà phê mới. Giờ mình muốn đi đăng ký độc quyền ở Cục Sở hữu trí tuệ thì ngoài cái đơn đăng ký ra, mình cần nộp thêm mấy cái mẫu logo và kích thước quy định là bao nhiêu không nhỉ? Với cả mình vừa chuyển khoản phí rồi thì có cần nộp kèm biên lai không?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thủ tục đăng ký bảo hộ nhãn hiệu độc quyền tại Cục Sở hữu trí tuệ

### gqa_066  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi lỡ cho một bạn nhân viên nghỉ việc nhưng giờ mới biết là sai luật. Giờ bạn ấy không muốn quay lại làm nữa, thì ngoài lương những ngày bạn ấy không đi làm và các khoản bảo hiểm, công ty tôi phải đền bù thêm cho bạn ấy ít nhất là bao nhiêu tiền ạ?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: mức bồi thường khi công ty sa thải người lao động trái pháp luật

### gqa_067  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, công ty cổ phần của tôi có 3 cổ đông sáng lập, giờ làm ăn không hiệu quả nên chúng tôi muốn giải thể. Sắp tới chúng tôi sẽ họp Đại hội đồng cổ đông để thông qua việc này. Vậy cho tôi hỏi, cần ít nhất bao nhiêu phần trăm số cổ phần có biểu quyết của các cổ đông dự họp tán thành thì nghị quyết giải thể mới được thông qua ạ? Giả sử điều lệ công ty không có quy định gì khác về việc này nhé.
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thủ tục giải thể công ty cổ phần theo Luật Doanh nghiệp

### gqa_068  ·  Duyệt: ☐
- **Câu hỏi:** Bên công ty tôi có tài xế lái xe tải nhẹ. Hôm trước liên hoan cuối năm cậu ấy có uống một cốc bia rồi lái xe về, bị cảnh sát giao thông dừng xe kiểm tra thì nồng độ cồn chưa đến 0,25 miligam trên một lít khí thở. Cho tôi hỏi với lỗi này thì tài xế của tôi bị phạt bao nhiêu tiền và có bị tước bằng lái không?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: mức xử phạt người điều khiển xe ô tô vi phạm nồng độ cồn

### gqa_069  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi đang chuẩn bị mở một quán cà phê có phục vụ thêm đồ ăn sáng. Tôi muốn hỏi thủ tục xin giấy chứng nhận cơ sở đủ điều kiện an toàn thực phẩm bây giờ cần những giấy tờ gì, và từ lúc tôi nộp hồ sơ đầy đủ thì khoảng bao lâu sẽ có kết quả ạ?
- **Loại thuế:** —  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** —  ·  **expected_path:** —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thời hạn và thủ tục xin giấy phép an toàn thực phẩm cho cơ sở kinh doanh ăn uống

## Nhóm 5 — Mơ hồ, cần hỏi lại (sinh 8, chọn 6)

### gqa_070  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi có một cửa hàng tạp hóa nhỏ, đăng ký là hộ kinh doanh. Năm vừa rồi tôi nộp thừa một khoản thuế thu nhập cá nhân, giờ muốn làm thủ tục xin hoàn lại thì tôi cần điền vào mẫu tờ khai nào vậy?
- **Loại thuế:** VAT, HKD  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 50/2026/TT-BTC  ·  **expected_path:** Điều 2
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định đúng mẫu tờ khai, bạn vui lòng cho biết hộ kinh doanh của mình có phải đang nộp thuế thu nhập cá nhân theo phương pháp lấy thu nhập tính thuế nhân với thuế suất không?
- **Ghi chú:** thiếu: Phương pháp tính thuế thu nhập cá nhân mà hộ kinh doanh đang áp dụng.
- **Trích nguồn:**

  > Điều 2. Sửa đổi, bổ sung khoản 2 Điều 5 “2. Hồ sơ đề nghị hoàn thuế nộp thừa đối với hộ kinh doanh, cá nhân kinh doanh nộp thuế thu nhập cá nhân theo phương pháp thu nhập tính thuế nhân (x) với thuế suất là Tờ khai thuế theo Mẫu số 02/CNKD-TNCN-QTT ban hành kèm theo Thông tư này.”

### gqa_071  ·  Duyệt: ☐
- **Câu hỏi:** Tôi là một lập trình viên làm việc tự do, có đăng ký hộ kinh doanh. Thu nhập của tôi đến từ các dự án làm cho khách hàng. Vậy khoản thu nhập này có phải là thu nhập từ kinh doanh để tính thuế thu nhập cá nhân không?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 114/VBHN-VPQH  ·  **expected_path:** Điều 17
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định chính xác, bạn vui lòng cung cấp thông tin về tổng doanh thu từ hoạt động hành nghề độc lập này trong năm là bao nhiêu?
- **Ghi chú:** thiếu: Doanh thu của hoạt động kinh doanh.
- **Trích nguồn:**

  > Điều 17. Sửa đổi, bổ sung khoản 1 Điều 3 của Luật Thuế thu nhập cá nhân số 04/2007/QH12 đã được sửa đổi, bổ sung một số điều theo Luật số 26/2012/QH13 và Luật số 71/2014/QH13 “1. Thu nhập từ kinh doanh, bao gồm: a) Thu nhập từ hoạt động sản xuất, kinh doanh hàng hóa, dịch vụ; b) Thu nhập từ hoạt động hành nghề độc lập của cá nhân có giấy phép hoặc chứng chỉ hành nghề theo quy định của pháp luật. Thu nhập từ kinh doanh quy định tại khoản này không bao gồm thu nhập của hộ, cá nhân sản xuất, kinh doanh có doanh thu dưới mức quy định tại khoản 25 Điều 5 của Luật Thuế giá trị gia tăng.”.

### gqa_072  ·  Duyệt: ☐
- **Câu hỏi:** Bên công ty mình mới mua một chiếc xe 7 chỗ giá chưa thuế là 2 tỷ đồng để sếp đi lại. Kế toán hỏi mình là tiền thuế GTGT đầu vào cho xe này có được khấu trừ hết không?
- **Loại thuế:** VAT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 18/VBHN-BTC  ·  **expected_path:** Điều 24 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để trả lời chính xác, bạn vui lòng cho biết công ty có dùng chiếc xe này vào kinh doanh vận chuyển hàng hóa, hành khách, kinh doanh du lịch, khách sạn hay không?
- **Ghi chú:** thiếu: Mục đích sử dụng của chiếc xe ô tô.
- **Trích nguồn:**

  > Điều 24. Khấu trừ thuế giá trị gia tăng đối với một số trường hợp đặc thù Việc khấu trừ thuế giá trị gia tăng trong một số trường hợp quy định tại điểm g khoản 1 Điều 14 Luật Thuế giá trị gia tăng thực hiện như sau: 4. Đối với tài sản cố định là ô tô chở người từ 09 chỗ ngồi trở xuống (trừ ô tô sử dụng vào kinh doanh vận chuyển hàng hóa, hành khách, kinh doanh du lịch, khách sạn; ô tô dùng để làm mẫu và lái thử cho kinh doanh ô tô) có trị giá vượt trên 1,6 tỷ đồng (giá chưa có thuế giá trị gia tăng) thì số thuế giá trị gia tăng đầu vào được khấu trừ tương ứng với phần trị giá đến 1,6 tỷ đồng.…

### gqa_073  ·  Duyệt: ☐
- **Câu hỏi:** Bố tôi vừa nghỉ hưu, hàng tháng có nhận một khoản tiền hưu trí. Cho tôi hỏi khoản tiền này có phải đóng thuế thu nhập cá nhân không?
- **Loại thuế:** PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 253/2026/NĐ-CP  ·  **expected_path:** Điều 27 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định có miễn thuế hay không, bạn cần cho biết khoản tiền hưu trí này được chi trả từ Quỹ bảo hiểm xã hội hay từ một quỹ hưu trí tự nguyện, bổ sung ạ?
- **Ghi chú:** thiếu: Nguồn chi trả tiền hưu trí (từ Quỹ bảo hiểm xã hội hay từ quỹ hưu trí tự nguyện/bổ sung).
- **Trích nguồn:**

  > Điều 27. Tiền lương hưu do Quỹ bảo hiểm xã hội chi trả; thu nhập do quỹ bảo hiểm hưu trí bổ sung, quỹ hưu trí tự nguyện chi trả 1. Miễn thuế thu nhập cá nhân đối với tiền lương hưu do Quỹ bảo hiểm xã hội chi trả theo pháp luật về bảo hiểm xã hội, bao gồm cả trường hợp cá nhân sinh sống, làm việc tại Việt Nam nhận được thu nhập từ tiền lương hưu do nước ngoài chi trả. 2. Miễn thuế thu nhập cá nhân đối với thu nhập do quỹ bảo hiểm hưu trí bổ sung, quỹ hưu trí tự nguyện chi trả, không phân biệt chi trả định kỳ, chi trả một lần, chi trả trước hay sau tuổi nghỉ hưu.

### gqa_074  ·  Duyệt: ☐
- **Câu hỏi:** Công ty tôi có trả tiền bản quyền sử dụng thương hiệu cho một cá nhân. Vậy khoản thuế thu nhập cá nhân này tôi sẽ khai theo từng lần trả tiền hay gộp lại cuối năm khai một lần?
- **Loại thuế:** PIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 112/VBHN-VPQH  ·  **expected_path:** Điều 6
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định kỳ tính thuế, anh/chị cần cho biết cá nhân nhận tiền bản quyền là cá nhân cư trú hay không cư trú tại Việt Nam ạ?
- **Ghi chú:** thiếu: Tình trạng cư trú của người nhận thu nhập (cư trú hay không cư trú).
- **Trích nguồn:**

  > Điều 6. Quản lý thuế đối với thuế thu nhập cá nhân Căn cứ quy định của Luật này, Chính phủ quy định về kỳ tính thuế theo năm đối với thu nhập từ kinh doanh, thu nhập từ tiền lương, tiền công của cá nhân cư trú; kỳ tính thuế theo từng lần phát sinh đối với các khoản thu nhập khác của cá nhân cư trú và cá nhân không cư trú; thời điểm xác định thu nhập tính thuế; quyết toán thuế; hoàn thuế đối với trường hợp cá nhân có số thuế đã nộp lớn hơn số thuế phải nộp hoặc chưa đến mức phải nộp; trách nhiệm khấu trừ, khai thay, nộp thay cho người nộp thuế phù hợp với quy định của Luật Quản lý thuế.

### gqa_075  ·  Duyệt: ☐
- **Câu hỏi:** Chào bạn, tôi có đối tác là người nước ngoài, họ bán hàng trên một website ở Việt Nam. Web này chỉ để giới thiệu sản phẩm chứ không có chức năng đặt hàng hay thanh toán trực tuyến. Vậy cuối năm họ có phải báo cáo doanh thu thực tế cho bên thuế không?
- **Loại thuế:** HKD, TAX_ADMIN  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 68/2026/NĐ-CP  ·  **expected_path:** Điều 11 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định chính xác nghĩa vụ này, bạn vui lòng cho biết đối tác người nước ngoài của bạn có phải là 'cá nhân không cư trú' theo quy định của luật thuế Việt Nam không ạ?
- **Ghi chú:** thiếu: Tình trạng cư trú của đối tác người nước ngoài (là cá nhân cư trú hay không cư trú).
- **Trích nguồn:**

  > Điều 11. Khai thuế, khấu trừ thuế đối với hoạt động kinh doanh trên nền tảng thương mại điện tử, nền tảng số của hộ kinh doanh, cá nhân kinh doanh 4. Cá nhân không cư trú có hoạt động kinh doanh trên nền tảng thương mại điện tử, nền tảng số khác không có chức năng đặt hàng trực tuyến và chức năng thanh toán có trách nhiệm tự kê khai, nộp thuế theo quy định tại Nghị định số 117/2025/NĐ-CP ngày 09 tháng 6 năm 2025 của Chính phủ quy định quản lý thuế đối với hoạt động kinh doanh trên nền tảng thương mại điện tử, nền tảng số của hộ, cá nhân và không phải thông báo doanh thu thực tế phát sinh trong…

### gqa_076  ·  Duyệt: ☐
- **Câu hỏi:** Tôi có cửa hàng tạp hóa (hộ kinh doanh), giờ muốn cho một nhân viên đang bán hàng ở đây kiêm luôn việc ghi chép sổ sách kế toán cho tiết kiệm chi phí thì có được không?
- **Loại thuế:** HKD, ACCOUNTING  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 152/2025/TT-BTC  ·  **expected_path:** Điều 2
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để trả lời chính xác, anh/chị cần làm rõ vai trò của nhân viên đó. Theo quy định, người làm quản lý, thủ kho, thủ quỹ, hoặc người được giao nhiệm vụ thường xuyên mua, bán tài sản thì có thể kiêm nhiệm làm kế toán.
- **Ghi chú:** thiếu: Vai trò, nhiệm vụ chính của nhân viên đó.
- **Trích nguồn:**

  > Điều 2. Tổ chức công tác kế toán Người đại diện hộ kinh doanh, cá nhân kinh doanh tự ghi chép sổ sách kế toán hoặc bố trí người làm kế toán hoặc thuê dịch vụ làm kế toán cho hộ kinh doanh, cá nhân kinh doanh theo quy định của pháp luật. Người đại diện hộ kinh doanh, cá nhân kinh doanh có thể bố trí cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, vợ, chồng, con đẻ, con nuôi, anh, chị, em ruột của mình làm kế toán cho hộ kinh doanh, cá nhân kinh doanh hoặc bố trí người làm quản lý, điều hành, thủ kho, thủ quỹ, người được giao nhiệm vụ thường xuyên mua, bán tài sản kiêm nhiệm làm kế toán cho hộ kinh doanh, cá…

### gqa_077  ·  Duyệt: ☐
- **Câu hỏi:** Bên em mới có dự án đầu tư mới, nghe nói được hưởng thuế suất ưu đãi 17%. Cho em hỏi mức thuế này được áp dụng trong bao lâu vậy ạ?
- **Loại thuế:** CIT  ·  **Mốc ngày:** 2026-10-16
- **expected_doc:** 19/VBHN-BTC  ·  **expected_path:** Điều 19 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định thời gian áp dụng là 10 năm hay vĩnh viễn, anh/chị cần cho biết dự án của mình được hưởng ưu đãi thuế 17% là do ngành nghề, địa bàn đầu tư hay một hoạt động cụ thể nào ạ?
- **Ghi chú:** thiếu: Lý do dự án được hưởng ưu đãi thuế 17% (do ngành nghề, địa bàn hay một hoạt động cụ thể).
- **Trích nguồn:**

  > Điều 19. Thuế suất ưu đãi 4. Áp dụng thuế suất 17% trong thời gian 10 năm đối với: a) Dự án đầu tư mới thuộc ngành, nghề ưu đãi quy định tại các điểm m, n và o khoản 2 Điều 18 của Nghị định này; b) Dự án đầu tư mới thực hiện tại địa bàn quy định tại điểm b khoản 3 Điều 18 của Nghị định này; c) Dự án đầu tư mới tại khu kinh tế không nằm trên địa bàn quy định tại điểm a và điểm b khoản 3 Điều 18 của Nghị định này, bao gồm cả trường hợp dự án đầu tư mới của doanh nghiệp thực hiện tại khu kinh tế mà vị trí thực hiện dự án đầu tư mới có trên 50% phần diện tích nằm trên địa bàn không phải là địa bàn…
