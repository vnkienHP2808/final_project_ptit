# 50 câu siêu thị — bản chẩn đoán v5 ngày 26/10/2026

Bản lưu lịch sử trước các sửa lỗi trích dẫn và bổ sung ngữ cảnh. Không đại diện phiên bản BE hiện tại. Trạng thái answered không đồng nghĩa nội dung đúng; việc duyệt từng điều khoản còn mở.

Kết quả luồng: 32 answered, 10 needs_clarification, 8 insufficient_evidence; không có status error. Chi phí trace ghi nhận 0,71604999 USD.

## retail_001 — answered

Siêu thị bán cùng lúc thực phẩm tươi sống, thực phẩm đóng gói, đồ uống, hóa mỹ phẩm và đồ gia dụng. Làm sao xác định thuế suất GTGT cho từng mặt hàng?

**Tiêu chí cần duyệt:** Nêu cách phân loại và dữ kiện sản phẩm cần đối chiếu; không gán một thuế suất chung cho mọi SKU.

Doanh nghiệp bán lẻ nhiều loại hàng hóa (siêu thị, tạp hóa) phải xác định thuế suất GTGT cho từng mặt hàng theo quy định: 
- Hàng hóa thuộc danh mục áp dụng thuế suất 5% (như nước sạch, một số sản phẩm nông nghiệp chưa chế biến, thiết bị y tế, sách, đồ chơi trẻ em...) thì áp dụng mức 5% [C1][C2][C4][C5]. 
- Các mặt hàng không thuộc diện 0% hoặc 5% thì áp dụng thuế suất 10% [C1]. 
- Nếu không xác định được thuế suất cho từng loại hàng hóa, doanh nghiệp phải tính và nộp thuế theo mức thuế suất cao nhất của hàng hóa kinh doanh [C1]. 
- Cụ thể: thực phẩm tươi sống (nếu là sản phẩm nông nghiệp chưa chế biến hoặc chỉ sơ chế thông thường) có thể áp dụng 5%; thực phẩm đóng gói, đồ uống, hóa mỹ phẩm, đồ gia dụng thường áp dụng 10% trừ trường hợp thuộc danh mục 5% hoặc không chịu thuế theo quy định riêng.

**Giới hạn/điều kiện:** Chỉ các mặt hàng thuộc danh mục 5% mới được áp dụng mức này, các mặt hàng khác áp dụng 10%.; Một số mặt hàng đặc biệt có thể thuộc diện không chịu thuế hoặc thuế suất khác theo quy định riêng.

- 114/VBHN-VPQH — Điều 9: Cơ sở kinh doanh nhiều loại hàng hóa, dịch vụ có mức thuế suất thuế giá trị gia tăng khác nhau (bao gồm cả đối tượng không chịu thuế giá trị gia tăng) phải khai thuế giá trị gia tăng theo từng mức thuế suất quy định đối với từng loại hàng hóa, dịch vụ; nếu cơ sở kinh doanh không xác định theo từng mức thuế suất thì phải tính và nộp thuế theo mức thuế suất cao nhất của hàng hóa, dịch vụ mà cơ sở sản xuất, kinh doanh.
- 18/VBHN-BTC — Điều 19 > Khoản 1–2: Mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ quy định tại khoản 2 Điều 9 Luật Thuế giá trị gia tăng.
- 18/VBHN-BTC — Điều 19 > Khoản 7–9: Thiết bị y tế theo quy định của pháp luật về quản lý thiết bị y tế; thuốc phòng bệnh, chữa bệnh; dược chất, dược liệu là nguyên liệu sản xuất thuốc chữa bệnh, thuốc phòng bệnh.
- 18/VBHN-BTC — Điều 19 > Khoản 3–5: Sản phẩm cây trồng, rừng trồng (trừ gỗ, măng), chăn nuôi, thuỷ sản nuôi trồng, đánh bắt chưa chế biến thành các sản phẩm khác hoặc chỉ qua sơ chế thông thường, trừ sản phẩm quy định tại khoản 1 Điều 4 của Nghị định này.

**Lỗi đã nhận diện:** Đã phát hiện thiếu chính sách giảm VAT theo thời điểm; không chấp nhận làm đáp án chuẩn.

Trace: `f48675e5-f5d1-433d-839b-c8ed827ba498`. Thời gian: 20.731 giây.

## retail_002 — needs_clarification

Nhà cung cấp ghi một mức thuế suất trên hóa đơn cho cả lô hàng có nhiều loại sản phẩm. Siêu thị cần xử lý thế nào?

**Tiêu chí cần duyệt:** Phân biệt kiểm tra đúng thuế suất và xử lý hóa đơn sai; không mặc định hóa đơn đã đúng chỉ vì nhà cung cấp lập.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


Trace: `46dcdfda-1b82-4a8b-96f2-66078ee5e314`. Thời gian: 6.635 giây.

## retail_003 — answered

Khi mua hàng, hóa đơn ghi thuế GTGT đầu vào nhưng hàng được dùng một phần cho hoạt động không chịu thuế. Phần thuế được khấu trừ tính thế nào?

**Tiêu chí cần duyệt:** Giải thích điều kiện/phân bổ có nguồn, không khấu trừ toàn bộ khi chưa có căn cứ.

Trường hợp doanh nghiệp mua hàng hóa, dịch vụ mà một phần dùng cho hoạt động chịu thuế GTGT, một phần dùng cho hoạt động không chịu thuế GTGT thì chỉ được khấu trừ số thuế GTGT đầu vào của phần dùng cho hoạt động chịu thuế. Doanh nghiệp phải hạch toán riêng thuế GTGT đầu vào được khấu trừ và không được khấu trừ; nếu không hạch toán riêng được thì số thuế GTGT đầu vào được khấu trừ tính theo tỷ lệ (%) giữa doanh thu của hàng hóa, dịch vụ chịu thuế GTGT so với tổng doanh thu hàng hóa, dịch vụ bán ra trong kỳ tính thuế. [C3][C2]

- 114/VBHN-VPQH — Điều 14: Thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ sử dụng đồng thời cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế và không chịu thuế thì chỉ được khấu trừ số thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ sử dụng cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế giá trị gia tăng. Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ; trường hợp không hạch toán riêng được thì số thuế giá trị gia tăng đầu vào được khấu trừ tính theo tỷ lệ % giữa doanh thu của hàng hóa, dịch vụ chịu thuế giá trị gia tăng so với tổng doanh thu hàng hóa, dịch vụ bán ra;
- 18/VBHN-BTC — Điều 23 > Khoản 2 > Điểm a: Thuế giá trị gia tăng đầu vào của hàng hóa (bao gồm cả tài sản cố định), dịch vụ sử dụng đồng thời cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế và không chịu thuế thì chỉ được khấu trừ số thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ sử dụng cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế giá trị gia tăng. Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ; trường hợp không hạch toán riêng được thì số thuế giá trị gia tăng đầu vào được khấu trừ tính theo tỷ lệ % giữa doanh thu của hàng hóa, dịch vụ chịu thuế giá trị gia tăng so với tổng doanh thu hàng hóa, dịch vụ bán ra trong kỳ tính thuế.

Trace: `458dbc73-a600-4755-8c7b-c8a6eefd9427`. Thời gian: 12.184 giây.

## retail_004 — answered

Siêu thị bán hàng giảm giá trực tiếp trên hóa đơn. Giá tính thuế GTGT là giá trước hay sau giảm?

**Tiêu chí cần duyệt:** Giải thích giá tính thuế và cách thể hiện khoản giảm đúng trường hợp.

Trường hợp siêu thị bán hàng giảm giá trực tiếp trên hóa đơn (chiết khấu thương mại), giá tính thuế giá trị gia tăng là giá bán đã giảm (giá sau giảm), chưa có thuế giá trị gia tăng. [C3]

- 1802/CTH-QLDN3 — Toàn văn (phần 1/2): Trường hợp cơ sở kinh doanh áp dụng hình thức chiết khấu thương mại dành cho khách hàng (nếu có) thì giá tính thuế giá trị gia tăng là giá bán đã chiết khấu thương mại dành cho khách hàng chưa có thuế giá trị gia tăng.

Trace: `aa1c0712-fbe8-467e-a2a9-2190d8204f4b`. Thời gian: 10.583 giây.

## retail_005 — answered

Siêu thị phát hành phiếu mua hàng hoặc voucher cho khách. Khi nào phải tính thuế GTGT?

**Tiêu chí cần duyệt:** Phân biệt loại voucher và thời điểm cung cấp hàng; chỉ hỏi dữ kiện làm đổi cách áp dụng, không khẳng định một quy tắc cho mọi voucher.

Khi siêu thị phát hành phiếu mua hàng hoặc voucher cho khách, giá trị của phiếu mua hàng không được tính vào giá tính thuế GTGT của hàng hóa, dịch vụ bán ra. Thuế GTGT chỉ phát sinh khi khách hàng sử dụng phiếu mua hàng để mua hàng hóa, dịch vụ chịu thuế, tại thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho khách hoặc thời điểm lập hóa đơn, không phân biệt đã thu tiền hay chưa [C1][C2].

- 114/VBHN-VPQH — Điều 8: Đối với hàng hóa là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua hoặc thời điểm lập hóa đơn, không phân biệt đã thu được tiền hay chưa thu được tiền;
- 18/VBHN-BTC — Điều 6: Bán hàng hóa, cung cấp dịch vụ có kèm theo phiếu mua hàng hoá, phiếu sử dụng dịch vụ thì giá tính thuế của hàng hóa, dịch vụ không bao gồm giá trị phiếu mua hàng hoá, phiếu sử dụng dịch vụ.

Trace: `8186dd75-bf3f-474d-a6e3-9f98ab5c887c`. Thời gian: 11.104 giây.

## retail_006 — answered

Chương trình mua 2 tặng 1 cần thể hiện trên hóa đơn và kê khai thuế thế nào?

**Tiêu chí cần duyệt:** Nêu điều kiện áp dụng quy định khuyến mại; không tự xác nhận chương trình đã đáp ứng điều kiện pháp luật.

Chương trình mua 2 tặng 1 (khuyến mại có điều kiện mua hàng) phải thể hiện rõ khoản khuyến mại trên hóa đơn [C1]. Doanh nghiệp được lập hóa đơn tổng hợp cho các giao dịch khuyến mại phát sinh trong tháng/quý, kèm bảng kê chi tiết, hoặc lập hóa đơn từng giao dịch nếu khách hàng yêu cầu [C2]. Về kế toán và kê khai thuế, doanh thu của hàng khuyến mại được phân bổ từ tổng số tiền thu được cho cả hàng hóa chính và hàng hóa khuyến mại; giá trị hàng khuyến mại ghi nhận vào giá vốn hàng bán [C5].

**Giới hạn/điều kiện:** Trường hợp khách hàng yêu cầu lập hóa đơn theo từng giao dịch thì người bán phải lập hóa đơn giao cho khách hàng theo quy định [C2].

- 254/2026/NĐ-CP — Phụ lục (phần 10/16): Trường hợp cơ sở kinh doanh áp dụng hình thức chiết khấu thương mại dành cho khách hàng hoặc khuyến mại theo quy định của pháp luật thì phải thể hiện rõ khoản chiết khấu thương mại, khuyến mại trên hóa đơn.
- 254/2026/NĐ-CP — Phụ lục (phần 8/16): Đối với hàng hóa, dịch vụ khuyến mại theo quy định của pháp luật về thương mại; hàng hóa, dịch vụ cho, biếu, tặng phù hợp với quy định của pháp luật, doanh nghiệp được lập hóa đơn tổng hợp cho các giao dịch phát sinh trong tháng, quý phù hợp với kỳ khai thuế giá trị gia tăng của tổ chức, cá nhân bán hàng hóa.
- 99/2025/TT-BTC — Phụ lục II (phần 156/730): - Ghi nhận doanh thu của hàng khuyến mại trên cơ sở phân bổ số tiền thu được cho cả hàng hóa chính được bán và hàng hóa khuyến mại, quảng cáo, ghi:

Trace: `082b01cc-8463-4fc7-9eb5-034dc6888424`. Thời gian: 16.476 giây.

## retail_007 — answered

Khách trả lại hàng đã mua ở tháng trước. Siêu thị và nhà cung cấp cần điều chỉnh hóa đơn, kê khai ra sao?

**Tiêu chí cần duyệt:** Phân biệt siêu thị nhận hàng khách trả và siêu thị trả nhà cung cấp; không ghép hai giao dịch thành một thủ tục.

Khi khách trả lại hàng đã mua ở tháng trước, siêu thị (người bán) lập hóa đơn điều chỉnh cho phần hàng hóa bị trả lại, trừ trường hợp hai bên có thỏa thuận để người mua lập hóa đơn trả lại hàng thì người mua lập hóa đơn điện tử giao cho người bán. Cả người bán và người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hóa và xuất trình khi cơ quan thuế yêu cầu [C1][C3]. Việc kê khai điều chỉnh doanh thu, thuế đầu ra, đầu vào được thực hiện tại kỳ lập hóa đơn điều chỉnh [C2].

- 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 1/2): Trường hợp người mua trả lại toàn bộ hoặc một phần hàng hóa (bao gồm cả trường hợp đổi hàng làm thay đổi giá trị của hàng hóa đã mua) thì người bán lập hóa đơn điều chỉnh, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán; người bán, người mua thực hiện nghĩa vụ thuế theo quy định khi bán hàng hóa;
- 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 2/2): người bán, người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hoá, dịch vụ và phải xuất trình khi cơ quan thuế hoặc cơ quan nhà nước có thẩm quyền yêu cầu;
- 3514/CT-CS — Toàn văn (phần 2/2): Căn cứ vào hóa đơn điều chỉnh, bên bán và bên mua kê khai điều chỉnh doanh thu mua, bán, thuế đầu ra, đầu vào tại kỳ lập hóa đơn điều chỉnh.

Trace: `4b6923b9-98a6-4000-8165-18201ae89509`. Thời gian: 11.969 giây.

## retail_008 — needs_clarification

Hàng thực phẩm hết hạn hoặc hư hỏng phải tiêu hủy. Có phải điều chỉnh thuế GTGT đầu vào đã khấu trừ không?

**Tiêu chí cần duyệt:** Kiểm tra điều kiện chứng minh tổn thất/tiêu hủy và phân biệt khấu trừ VAT với chi phí TNDN.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?


Trace: `5a5575e9-165e-4fbe-9dd7-15c23e0302b6`. Thời gian: 7.189 giây.

## retail_009 — insufficient_evidence

Hàng mẫu, hàng dùng thử phát miễn phí có phải tính thuế GTGT đầu ra không?

**Tiêu chí cần duyệt:** Xác định đúng trường hợp hàng mẫu/khuyến mại; không suy miễn thuế chỉ từ việc không thu tiền.

Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.

**Giới hạn/điều kiện:** Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý.


Trace: `241cc4fb-f8f9-4155-8fb6-170f4438d297`. Thời gian: 5.497 giây.

## retail_010 — answered

Siêu thị bán hàng qua ứng dụng giao hàng và bị trừ phí nền tảng. Doanh thu tính thuế GTGT ghi nhận theo số nào?

**Tiêu chí cần duyệt:** Tách giá bán với phí nền tảng; không đồng nhất tiền thực nhận với doanh thu tính thuế.

Đối với doanh nghiệp bán lẻ (siêu thị) bán hàng qua ứng dụng giao hàng, doanh thu tính thuế giá trị gia tăng (GTGT) là toàn bộ số tiền bán hàng hóa mà doanh nghiệp được hưởng, không bao gồm các khoản thu hộ nếu có đầy đủ hồ sơ chứng minh là thu hộ, nộp hộ. Nếu khoản phí nền tảng là khoản doanh nghiệp phải trả cho nền tảng giao hàng (không phải thu hộ, nộp hộ), doanh thu tính thuế GTGT là tổng giá trị hàng hóa bán ra (giá bán cho khách hàng), không trừ đi phí nền tảng. [C3]

**Giới hạn/điều kiện:** Nếu khoản thu hộ, nộp hộ có đầy đủ hồ sơ chứng từ chứng minh là thu hộ, nộp hộ theo yêu cầu của khách hàng và cơ quan tiếp nhận thì không tính vào doanh thu tính thuế.

- 4565/CT-CS — Toàn văn (phần 2/3): Tại Điều 8 Luật Thuế thu nhập doanh nghiệp số 67/2025/QH15 quy định doanh thu là toàn bộ tiền bán hàng, tiền gia công, tiền cung cấp dịch vụ và các khoản thu khác mà doanh nghiệp được hưởng.

Trace: `c526499a-74fd-49e0-880a-aa685ac26698`. Thời gian: 14.114 giây.

## retail_011 — answered

Doanh nghiệp mua xe 7 chỗ giá 2 tỷ đồng để phục vụ quản lý siêu thị. Thuế GTGT đầu vào được khấu trừ đến mức nào?

**Tiêu chí cần duyệt:** Giữ mục đích quản lý đã xác nhận; xác định hạn mức/điều kiện đúng nguồn và hỏi giá chưa thuế nếu thực sự cần tính số tiền.

Doanh nghiệp mua ô tô chở người từ 09 chỗ ngồi trở xuống (như xe 7 chỗ) có trị giá vượt trên 1,6 tỷ đồng (giá chưa có thuế GTGT) để phục vụ quản lý siêu thị thì chỉ được khấu trừ thuế GTGT đầu vào tương ứng với phần trị giá đến 1,6 tỷ đồng [C1].

- 18/VBHN-BTC — Điều 24: Đối với tài sản cố định là ô tô chở người từ 09 chỗ ngồi trở xuống (trừ ô tô sử dụng vào kinh doanh vận chuyển hàng hóa, hành khách, kinh doanh du lịch, khách sạn; ô tô dùng để làm mẫu và lái thử cho kinh doanh ô tô) có trị giá vượt trên 1,6 tỷ đồng (giá chưa có thuế giá trị gia tăng) thì số thuế giá trị gia tăng đầu vào được khấu trừ tương ứng với phần trị giá đến 1,6 tỷ đồng.

Trace: `57110f8b-c23c-4b9c-817b-1214dde37aa7`. Thời gian: 13.35 giây.

## retail_012 — needs_clarification

Siêu thị có quầy cho thuê mặt bằng và hoạt động bán lẻ. Có cần phân bổ thuế GTGT đầu vào dùng chung không?

**Tiêu chí cần duyệt:** Không suy hoạt động cho thuê là không chịu thuế; giải thích khi nào phải phân bổ theo các hoạt động thực tế.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?


Trace: `45bcf9eb-e05b-466f-929c-f5059f1738d5`. Thời gian: 7.363 giây.

## retail_013 — answered

Khách mua hàng tại quầy không yêu cầu hóa đơn. Siêu thị có phải xuất hóa đơn không?

**Tiêu chí cần duyệt:** Trả lời nghĩa vụ lập hóa đơn bán lẻ theo kỳ hiện hành, có trích dẫn.

Doanh nghiệp siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa khi bán hàng hóa tại quầy, dù khách hàng không yêu cầu hóa đơn, vẫn phải lập hóa đơn điện tử và giao cho khách hàng, trừ các trường hợp không phải sử dụng hóa đơn điện tử quy định tại Điều 7 Nghị định số 254/2026/NĐ-CP. [C1] Ngoài ra, người nộp thuế khi bán hàng hóa, cung cấp dịch vụ có trách nhiệm phải lập hóa đơn để giao cho người mua không phân biệt giá trị từng lần bán hàng hóa, cung cấp dịch vụ. [C2]

**Giới hạn/điều kiện:** Trừ các trường hợp không phải sử dụng hóa đơn điện tử quy định tại Điều 7 Nghị định số 254/2026/NĐ-CP.

- 6845/CT-QLNT — Toàn văn (phần 2/2): tổ chức, hộ kinh doanh, cá nhân kinh doanh khi bán hàng hóa, cung cấp dịch vụ phải lập hóa đơn điện tử và giao cho khách hàng, trừ các trường hợp không phải sử dụng hóa đơn điện tử quy định tại Điều 7 Nghị định số 254/2026/NĐ-CP.
- 3082/CT-PC — Toàn văn (phần 2/2): người nộp thuế khi bán hàng hóa, cung cấp dịch vụ có trách nhiệm phải lập hóa đơn để giao cho người mua không phân biệt giá trị từng lần bán hàng hóa, cung cấp dịch vụ.

Trace: `2952e9e8-b76d-4244-bfcf-754ad6c33324`. Thời gian: 18.169 giây.

## retail_014 — answered

Siêu thị có nhiều quầy thu ngân và lượng giao dịch lớn. Có thể dùng hóa đơn điện tử khởi tạo từ máy tính tiền không?

**Tiêu chí cần duyệt:** Nêu đối tượng và điều kiện sử dụng, không mặc định chỉ hộ kinh doanh mới được dùng.

Doanh nghiệp là siêu thị bán lẻ nhiều loại hàng hóa, có thể sử dụng hóa đơn điện tử khởi tạo từ máy tính tiền khi bán hàng hóa trực tiếp đến người tiêu dùng. [C1]

**Giới hạn/điều kiện:** Trường hợp doanh nghiệp đã đăng ký sử dụng hóa đơn điện tử theo quy định tại điểm a, điểm b khoản này thì không bắt buộc đăng ký sử dụng hóa đơn điện tử từ máy tính tiền.

- 254/2026/NĐ-CP — Điều 6 > Khoản 1 > Điểm c–d: Tổ chức kinh tế, hộ kinh doanh, cá nhân kinh doanh có hoạt động bán hàng hóa, cung cấp dịch vụ, trong đó có bán hàng hóa, cung cấp dịch vụ trực tiếp đến người tiêu dùng (trung tâm thương mại; siêu thị; bán lẻ (trừ ô tô, mô tô, xe máy và xe có động cơ khác); ăn uống; nhà hàng; khách sạn; dịch vụ vận tải hành khách, dịch vụ hỗ trợ trực tiếp cho vận tải đường bộ, dịch vụ nghệ thuật, vui chơi, giải trí, hoạt động chiếu phim, dịch vụ phục vụ cá nhân khác theo quy định về Hệ thống ngành kinh tế Việt Nam) sử dụng hóa đơn điện tử từ máy tính tiền.

Trace: `b55458b4-4b55-43ba-a396-6431bf293dc3`. Thời gian: 17.347 giây.

## retail_015 — answered

Một khách mua nhiều mặt hàng có các mức thuế suất khác nhau. Hóa đơn cần thể hiện chi tiết ra sao?

**Tiêu chí cần duyệt:** Phân biệt từng nhóm thuế suất/mặt hàng; không tính bình quân thuế suất tùy ý.

Khi khách mua nhiều mặt hàng có các mức thuế suất khác nhau, hóa đơn phải thể hiện tên, đơn vị tính, số lượng, đơn giá của từng mặt hàng; thành tiền chưa có thuế giá trị gia tăng, thuế suất thuế giá trị gia tăng, tổng số tiền thuế giá trị gia tăng theo từng loại thuế suất, tổng cộng tiền thuế giá trị gia tăng, tổng tiền thanh toán đã có thuế giá trị gia tăng. Thuế suất thuế giá trị gia tăng phải thể hiện tương ứng với từng loại hàng hóa, dịch vụ theo quy định của pháp luật về thuế giá trị gia tăng. [C2][C1]

- 254/2026/NĐ-CP — Điều 10: đ) Tên, đơn vị tính, số lượng, đơn giá hàng hóa, dịch vụ; thành tiền chưa có thuế giá trị gia tăng, thuế suất thuế giá trị gia tăng, tổng số tiền thuế giá trị gia tăng theo từng loại thuế suất, tổng cộng tiền thuế giá trị gia tăng, tổng tiền thanh toán đã có thuế giá trị gia tăng;
- 254/2026/NĐ-CP — Phụ lục (phần 9/16): b) Thuế suất thuế giá trị gia tăng: Thuế suất thuế giá trị gia tăng thể hiện trên hóa đơn là thuế suất thuế giá trị gia tăng tương ứng với từng loại hàng hóa, dịch vụ theo quy định của pháp luật về thuế giá trị gia tăng;

Trace: `c63a6ef3-6cb2-4109-b4e7-d80f5ad9343a`. Thời gian: 17.526 giây.

## retail_016 — insufficient_evidence

Cuối ngày phát hiện hóa đơn bán lẻ ghi sai mã hàng nhưng đúng số tiền. Cần xử lý hóa đơn thế nào?

**Tiêu chí cần duyệt:** Phân biệt thông tin sai bắt buộc/không bắt buộc và đúng thủ tục tương ứng; không tự hủy hóa đơn.

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Giới hạn/điều kiện:** Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.


Trace: `c77e1ffc-46bc-45b8-b436-d8070bdb4eb2`. Thời gian: 13.476 giây.

## retail_017 — answered

Khách đổi sản phẩm khác giá trị sau khi đã xuất hóa đơn. Siêu thị cần lập hóa đơn điều chỉnh hay hóa đơn mới?

**Tiêu chí cần duyệt:** Làm rõ giao dịch trả hàng/đổi hàng nếu cần; nêu thủ tục có nguồn thay vì chọn tùy ý.

Trường hợp khách đổi sản phẩm làm thay đổi giá trị hàng hóa đã mua sau khi đã xuất hóa đơn, siêu thị (người bán) lập hóa đơn điều chỉnh. Tuy nhiên, nếu các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán. Người bán, người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hóa và xuất trình khi cơ quan thuế yêu cầu. Việc kê khai hóa đơn điều chỉnh thực hiện vào kỳ phát sinh hóa đơn điều chỉnh đối với người bán, và vào kỳ nhận được hóa đơn điều chỉnh đối với người mua. [C1][C2][C3]

- 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 1/2): Trường hợp người mua trả lại toàn bộ hoặc một phần hàng hóa (bao gồm cả trường hợp đổi hàng làm thay đổi giá trị của hàng hóa đã mua) thì người bán lập hóa đơn điều chỉnh, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán; người bán, người mua thực hiện nghĩa vụ thuế theo quy định khi bán hàng hóa;
- 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 2/2): Đối với các trường hợp quy định tại điểm c.1, điểm c.2, điểm c.3 khoản 5 Điều này, người bán, người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hoá, dịch vụ và phải xuất trình khi cơ quan thuế hoặc cơ quan nhà nước có thẩm quyền yêu cầu;
- 91/2026/TT-BTC — Điều 10 > Khoản 6–7: Hóa đơn điều chỉnh đối với trường hợp quy định tại khoản 5 Điều này thì người bán kê khai vào kỳ phát sinh hóa đơn điều chỉnh, người mua kê khai vào kỳ nhận được hóa đơn điều chỉnh.

Trace: `474b9052-4e28-4c23-a9c3-ca2cd828d802`. Thời gian: 13.075 giây.

## retail_018 — answered

Khách trả hàng một phần, nhưng không còn hóa đơn giấy. Siêu thị có thể tra cứu và xử lý hóa đơn điện tử thế nào?

**Tiêu chí cần duyệt:** Tách việc tra chứng từ hợp pháp và chức năng phần mềm; không hứa Platform có tính năng chưa xác minh.

Khi khách trả lại một phần hàng hóa, siêu thị (doanh nghiệp) xử lý hóa đơn điện tử như sau: Người bán lập hóa đơn điều chỉnh cho phần hàng hóa bị trả lại, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán [C1]. Việc tra cứu hóa đơn điện tử không cần hóa đơn giấy, siêu thị có thể tra cứu thông tin hóa đơn điện tử trên hệ thống thông tin quản lý thuế hoặc qua các kênh do cơ quan thuế cung cấp [C3][C4].

- 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 1/2): Trường hợp người mua trả lại toàn bộ hoặc một phần hàng hóa (bao gồm cả trường hợp đổi hàng làm thay đổi giá trị của hàng hóa đã mua) thì người bán lập hóa đơn điều chỉnh, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán;
- 91/2026/TT-BTC — Điều 21: Nội dung thông tin hóa đơn điện tử được cung cấp là các nội dung của hóa đơn điện tử theo quy định tại Điều 10 Nghị định số 254/2026/NĐ-CP và tình trạng hóa đơn điện tử.
- 254/2026/NĐ-CP — Điều 35: Khi kiểm tra hàng hóa lưu thông trên thị trường, đối với trường hợp sử dụng hóa đơn điện tử, cơ quan nhà nước, người có thẩm quyền truy cập Hệ thống thông tin quản lý thuế để tra cứu thông tin về hóa đơn điện tử phục vụ yêu cầu quản lý, không yêu cầu cung cấp hóa đơn giấy.

Trace: `a4a2a6aa-9a13-4ff6-866e-10426bcd7659`. Thời gian: 13.479 giây.

## retail_019 — insufficient_evidence

Hệ thống POS mất kết nối internet trong vài giờ. Siêu thị cần xử lý hóa đơn trong thời gian gián đoạn ra sao?

**Tiêu chí cần duyệt:** Dẫn đúng quy định xử lý sự cố, không tự đặt thời hạn hoặc hướng dẫn lùi ngày hóa đơn.

Chưa tìm thấy hướng dẫn thao tác phù hợp trong tài liệu hướng dẫn sử dụng.


Trace: `4cdad662-61fb-4226-9d64-d10be6295e72`. Thời gian: 5.707 giây.

## retail_020 — answered

Siêu thị bán hàng qua website và giao hàng thu tiền hộ. Thời điểm lập hóa đơn là khi nào?

**Tiêu chí cần duyệt:** Phân biệt giao hàng/chuyển quyền với thu tiền hộ; không chỉ căn cứ thời điểm nền tảng trả tiền.

Thời điểm lập hóa đơn đối với bán hàng hóa (bao gồm cả bán qua website và giao hàng thu tiền hộ) là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua, không phân biệt đã thu được tiền hay chưa thu được tiền. [C1]

- 254/2026/NĐ-CP — Điều 9 > Khoản 1–3: Thời điểm lập hóa đơn đối với bán hàng hóa (bao gồm cả bán, chuyển nhượng tài sản công và bán hàng dự trữ quốc gia) là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua, không phân biệt đã thu được tiền hay chưa thu được tiền.

Trace: `3160a849-6c52-459f-b614-8b21b7b82f70`. Thời gian: 11.027 giây.

## retail_021 — answered

Khách yêu cầu xuất hóa đơn công ty sau khi đã thanh toán tại quầy. Siêu thị cần thu thập thông tin gì?

**Tiêu chí cần duyệt:** Trả lời thông tin người mua và xử lý chứng từ đã lập có căn cứ, không mặc định được bỏ qua thời điểm lập.

Khi khách yêu cầu xuất hóa đơn công ty sau khi đã thanh toán tại quầy, siêu thị cần thu thập các thông tin sau để lập hóa đơn hợp lệ: tên, địa chỉ, mã số thuế của người mua (công ty); tên, địa chỉ, mã số thuế của người bán (siêu thị); tên hàng hóa, đơn vị tính, số lượng, đơn giá, thành tiền, thuế suất, tiền thuế và tổng tiền thanh toán. Các thông tin này phải được thể hiện đầy đủ trên hóa đơn theo quy định. [C2][C3]

- 254/2026/NĐ-CP — Phụ lục (phần 2/16): Trên hóa đơn phải thể hiện tên, địa chỉ, mã số thuế của người bán theo đúng tên, địa chỉ, mã số thuế ghi tại giấy chứng nhận đăng ký doanh nghiệp, giấy chứng nhận đăng ký hoạt động chi nhánh, giấy chứng nhận đăng ký hộ kinh doanh, giấy chứng nhận đăng ký thuế, thông báo mã số thuế, giấy chứng nhận đăng ký đầu tư, giấy chứng nhận đăng ký hợp tác xã.
- 254/2026/NĐ-CP — Phụ lục (phần 5/16): Hóa đơn không có thông tin người mua hoặc hóa đơn xuất cho người tiêu dùng thì không có giá trị để tổ chức kinh tế, cơ quan, tổ chức khác, hộ kinh doanh, cá nhân kinh doanh sử dụng vào mục đích hạch toán chi phí hoặc quyết toán thuế theo quy định pháp luật về thuế.

Trace: `1ff06fd9-a81a-4a15-a1d7-a2371544ee08`. Thời gian: 16.519 giây.

## retail_022 — insufficient_evidence

Hóa đơn đầu vào của nhà cung cấp có mã số thuế hoặc tên hàng sai. Siêu thị cần yêu cầu điều chỉnh trước khi kê khai không?

**Tiêu chí cần duyệt:** Phân biệt loại sai sót và điều kiện chứng từ/khấu trừ, không khẳng định mọi sai sót đều cùng thủ tục.

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Giới hạn/điều kiện:** Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.


Trace: `26399eb6-14e7-4233-b331-ab11184bafaa`. Thời gian: 15.976 giây.

## retail_023 — insufficient_evidence

Siêu thị tính giá vốn hàng bán theo phương pháp bình quân. Hồ sơ nào cần lưu để chứng minh giá vốn?

**Tiêu chí cần duyệt:** Truy hồi cả phương pháp tính giá và chứng từ/sổ theo dõi; phân biệt tài liệu bắt buộc với hồ sơ hỗ trợ đối chiếu; không hỏi lại loại hình doanh nghiệp.

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.


**Lỗi đã nhận diện:** Nguồn phương pháp tính giá chưa đủ để suy checklist chứng từ bắt buộc; đã phát hiện phát biểu phủ định quá rộng.

Trace: `67d53f4d-9d17-4c00-b297-d91695fd7ed8`. Thời gian: 15.515 giây.

## retail_024 — answered

Hàng hóa hết hạn bị tiêu hủy. Hồ sơ cần có để tính khoản tổn thất vào chi phí được trừ là gì?

**Tiêu chí cần duyệt:** Dẫn đúng điều kiện, thành phần hồ sơ và phần tổn thất được bồi thường nếu làm đổi kết luận.

Đối với doanh nghiệp siêu thị bán lẻ, khi tiêu hủy hàng hóa hết hạn sử dụng, hồ sơ để tính khoản tổn thất vào chi phí được trừ gồm: (1) Quyết định của người có thẩm quyền tại doanh nghiệp về việc hủy hàng hóa; (2) Biên bản kiểm kê giá trị hàng hóa do doanh nghiệp lập, ghi rõ nguyên nhân, chủng loại, số lượng, giá trị, phương án xử lý đối với hàng hóa, có xác nhận, ký và chịu trách nhiệm của đại diện hợp pháp doanh nghiệp; (3) Quyết định thành lập Hội đồng xử lý việc tiêu hủy hàng hóa; (4) Quyết định xử lý của Hội đồng xử lý; (5) Hóa đơn, chứng từ theo quy định. [C1]

- 20/2026/TT-BTC — Điều 3 > Khoản 9 > Điểm e, g: Đối với chi phí hủy hàng tồn kho hư hỏng do thay đổi quá trình sinh hóa tự nhiên, hàng lạc hậu mốt, lạc hậu kỹ thuật, lỗi thời, hàng hết hạn sử dụng, hàng không còn giá trị sử dụng, hàng không đủ điều kiện lưu thông trên thị trường do quy định của các luật chuyên ngành; chi phí hủy nguyên liệu, vật tư, linh kiện không còn nhu cầu sử dụng, hồ sơ gồm: Quyết định của người có thẩm quyền tại doanh nghiệp về việc hủy hàng hóa, nguyên liệu, vật tư, linh kiện; biên bản kiểm kê giá trị hàng hóa, nguyên liệu, vật tư, linh kiện do doanh nghiệp lập, trong đó ghi rõ nguyên nhân, chủng loại, số lượng, giá trị, phương án xử lý đối với hàng hóa, nguyên liệu, vật tư, linh kiện nêu trên do đại diện hợp pháp của doanh nghiệp xác nhận, ký và chịu trách nhiệm; quyết định thành lập Hội đồng xử lý việc tiêu hủy hàng hóa, nguyên liệu, vật tư, linh kiện; quyết định xử lý của Hội đồng xử lý;

Trace: `d7ea2116-1d7d-4de5-ad03-e8f8f655a26d`. Thời gian: 13.639 giây.

## retail_025 — answered

Hàng bị mất do trộm cắp hoặc chênh lệch kiểm kê. Khoản thiếu hụt có được tính vào chi phí được trừ không?

**Tiêu chí cần duyệt:** Không suy mọi thiếu hụt được trừ; phân biệt nguyên nhân, bồi thường và hồ sơ chứng minh.

Phần giá trị tổn thất do trộm cắp hoặc chênh lệch kiểm kê chỉ được tính vào chi phí được trừ nếu thuộc trường hợp bất khả kháng theo quy định của pháp luật quản lý thuế và đáp ứng đủ điều kiện về hồ sơ, chứng từ. Doanh nghiệp phải xác định rõ nguyên nhân tổn thất, trách nhiệm của tổ chức, cá nhân về những tổn thất, lập biên bản kiểm kê, bảng kê xuất nhập tồn và các hồ sơ liên quan. Nếu không thuộc trường hợp bất khả kháng hoặc không đủ hồ sơ, khoản thiếu hụt này không được tính vào chi phí được trừ. [C1][C4]

**Giới hạn/điều kiện:** Chỉ áp dụng nếu tổn thất do trộm cắp hoặc chênh lệch kiểm kê được xác định là bất khả kháng theo pháp luật quản lý thuế.; Phải có đầy đủ hồ sơ, chứng từ theo quy định.

- 19/VBHN-BTC — Điều 9 > Khoản 2 > Điểm e, g, h: Việc xác định trường hợp bất khả kháng khác làm cơ sở xác định phần giá trị tổn thất được trừ quy định tại điểm này gồm thảm họa, hỏa hoạn, tai nạn bất ngờ và các trường hợp khác thực hiện theo quy định của pháp luật quản lý thuế;
- 20/2026/TT-BTC — Điều 3 > Khoản 6–8: Biên bản kiểm kê giá trị tài sản, hàng hóa bị tổn thất do doanh nghiệp lập, trong đó phải xác định rõ giá trị tài sản, hàng hóa bị tổn thất, nguyên nhân tổn thất, trách nhiệm của tổ chức, cá nhân về những tổn thất, chủng loại, số lượng, đơn giá, giá trị tài sản, hàng hóa có thể thu hồi được (nếu có);

Trace: `31f67b7c-16d5-4636-9b0c-d7f5252c25f2`. Thời gian: 12.608 giây.

## retail_026 — answered

Siêu thị trích lập dự phòng giảm giá hàng tồn kho. Điều kiện và hồ sơ áp dụng thế nào?

**Tiêu chí cần duyệt:** Phân biệt hạch toán dự phòng với điều kiện chi phí tính thuế; báo thiếu căn cứ nếu chưa có văn bản chuyên đề cần thiết.

Doanh nghiệp chỉ được tính vào chi phí được trừ đối với khoản trích lập dự phòng giảm giá hàng tồn kho nếu việc trích lập và sử dụng dự phòng thực hiện đúng quy định của pháp luật về trích lập dự phòng [C1]. Nếu trích lập và sử dụng không đúng quy định thì khoản chi này không được trừ khi xác định thu nhập chịu thuế [C1]. Hiện tại, các nguồn được cung cấp không quy định cụ thể về thành phần hồ sơ bắt buộc đối với khoản trích lập dự phòng giảm giá hàng tồn kho, chỉ yêu cầu tuân thủ quy định pháp luật về trích lập dự phòng.

**Giới hạn/điều kiện:** Chỉ được trừ nếu trích lập và sử dụng dự phòng đúng quy định pháp luật về trích lập dự phòng.

- 19/VBHN-BTC — Điều 10 > Khoản 5: Trích lập và sử dụng các khoản dự phòng không theo đúng quy định của pháp luật về trích lập dự phòng: Dự phòng giảm giá hàng tồn kho, dự phòng tổn thất các khoản đầu tư tài chính, dự phòng nợ phải thu khó đòi, dự phòng bảo hành sản phẩm, hàng hoá, công trình xây lắp và dự phòng rủi ro nghề nghiệp của doanh nghiệp thẩm định giá, doanh nghiệp cung cấp dịch vụ kiểm toán độc lập.

Trace: `2b724eed-b628-4df5-b604-10b2157f30c6`. Thời gian: 11.901 giây.

## retail_027 — answered

Chi phí khuyến mại, giảm giá và hàng tặng khách được tính vào chi phí được trừ ra sao?

**Tiêu chí cần duyệt:** Phân biệt khuyến mại với quà tặng và điều kiện chứng từ; không tự xác nhận mọi khoản được trừ.

Chi phí khuyến mại, giảm giá và hàng tặng khách được tính vào chi phí được trừ khi xác định thu nhập chịu thuế nếu đáp ứng đủ các điều kiện: (1) Khoản chi thực tế phát sinh liên quan đến hoạt động sản xuất, kinh doanh của doanh nghiệp [C6]; (2) Có đủ hóa đơn, chứng từ theo quy định của pháp luật [C2]; (3) Có chứng từ thanh toán không dùng tiền mặt đối với trường hợp mua hàng hóa, dịch vụ từng lần từ 05 triệu đồng trở lên [C4]. Đối với chi phí khuyến mại, giảm giá, doanh nghiệp phải thể hiện rõ khoản chiết khấu thương mại, khuyến mại trên hóa đơn [C3].

- 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm a: Khoản chi thực tế phát sinh liên quan đến hoạt động sản xuất, kinh doanh của doanh nghiệp, bao gồm cả khoản chi phí bổ sung được trừ theo tỷ lệ phần trăm tính trên chi phí thực tế phát sinh trong kỳ tính thuế liên quan đến hoạt động nghiên cứu và phát triển của doanh nghiệp;
- 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm b: Khoản chi có đủ hoá đơn, chứng từ theo quy định của pháp luật.
- 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm c (phần 1/2): Khoản chi có chứng từ thanh toán không dùng tiền mặt đối với trường hợp mua hàng hoá, dịch vụ và các khoản thanh toán khác từng lần có giá trị từ 05 triệu đồng trở lên.
- 254/2026/NĐ-CP — Phụ lục (phần 10/16): Trường hợp cơ sở kinh doanh áp dụng hình thức chiết khấu thương mại dành cho khách hàng hoặc khuyến mại theo quy định của pháp luật thì phải thể hiện rõ khoản chiết khấu thương mại, khuyến mại trên hóa đơn.

Trace: `840c5fc4-a70e-4b5a-88c7-b920052ea2c8`. Thời gian: 12.195 giây.

## retail_028 — answered

Tiền thuê mặt bằng do cá nhân cho thuê không xuất hóa đơn. Doanh nghiệp cần chứng từ nào để hạch toán chi phí?

**Tiêu chí cần duyệt:** Nêu chứng từ/điều kiện tương ứng; không tự coi nghĩa vụ thuế của bên cho thuê là của bên thuê.

Đối với trường hợp doanh nghiệp thuê mặt bằng của cá nhân mà cá nhân không xuất hóa đơn, hồ sơ để xác định chi phí được trừ là hợp đồng thuê tài sản và chứng từ trả tiền thuê tài sản. Nếu trong hợp đồng có thỏa thuận tiền thuê chưa bao gồm thuế và doanh nghiệp nộp thuế thay cho cá nhân thì cần thêm chứng từ nộp thuế. Không yêu cầu hóa đơn đối với khoản chi này. [C1]

- 20/2026/TT-BTC — Điều 3 > Khoản 13 > Điểm c–d: Đối với trường hợp doanh nghiệp thuê tài sản của cá nhân thì hồ sơ để xác định chi phí được trừ là hợp đồng thuê tài sản, chứng từ trả tiền thuê tài sản. Trường hợp doanh nghiệp thuê tài sản của cá nhân mà tại hợp đồng thuê tài sản có thỏa thuận tiền thuê tài sản chưa bao gồm thuế (thuế giá trị gia tăng, thuế thu nhập cá nhân) và doanh nghiệp phải nộp thuế thay cho cá nhân theo quy định của pháp luật về quản lý thuế thì doanh nghiệp được tính vào chi phí được trừ cả phần thuế nộp thay cho cá nhân đó nếu có chứng từ nộp thuế.

Trace: `13a5004b-8bb3-4b24-a907-ace9ce74fff7`. Thời gian: 12.41 giây.

## retail_029 — answered

Siêu thị thanh toán tiền mua hàng cho nhà cung cấp bằng tiền mặt. Có ảnh hưởng đến điều kiện tính chi phí hoặc khấu trừ thuế không?

**Tiêu chí cần duyệt:** Phân biệt điều kiện VAT và TNDN, kỳ giao dịch/ngưỡng giá trị; hỏi số tiền nếu phải áp dụng cụ thể.

Doanh nghiệp mua hàng hóa từng lần có giá trị từ 05 triệu đồng trở lên mà thanh toán bằng tiền mặt thì không đáp ứng điều kiện về chứng từ thanh toán không dùng tiền mặt, phần giá trị này không được tính vào chi phí được trừ khi xác định thu nhập chịu thuế [C1][C2]. Đối với thuế giá trị gia tăng, cũng không được khấu trừ thuế đầu vào nếu không có chứng từ thanh toán không dùng tiền mặt cho hàng hóa, dịch vụ mua vào từ 05 triệu đồng trở lên [C3]. Trường hợp giá trị từng lần dưới 05 triệu đồng thì không bắt buộc chứng từ thanh toán không dùng tiền mặt [C1][C3].

**Giới hạn/điều kiện:** Trường hợp mua nhiều lần trong ngày với tổng giá trị từ 05 triệu đồng trở lên cũng phải có chứng từ thanh toán không dùng tiền mặt [C1][C3].; Trường hợp hóa đơn in trực tiếp từ máy tính tiền dưới 20 triệu đồng và thanh toán bằng tiền mặt thì vẫn được tính vào chi phí được trừ [C4].

- 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm c (phần 1/2): Khoản chi có chứng từ thanh toán không dùng tiền mặt đối với trường hợp mua hàng hoá, dịch vụ và các khoản thanh toán khác từng lần có giá trị từ 05 triệu đồng trở lên.
- 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm c (phần 2/2): Trường hợp khi thanh toán doanh nghiệp không có chứng từ thanh toán không dùng tiền mặt thì doanh nghiệp phải kê khai, điều chỉnh giảm chi phí đối với phần giá trị hàng hóa, dịch vụ không có chứng từ thanh toán không dùng tiền mặt vào kỳ tính thuế phát sinh việc thanh toán bằng tiền mặt
- 18/VBHN-BTC — Điều 26: Cơ sở kinh doanh phải có chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào (bao gồm cả hàng hóa nhập khẩu) từ 05 triệu đồng trở lên đã bao gồm thuế giá trị gia tăng.

Trace: `e4e76b9b-82a9-4600-bcb6-78cda7604a40`. Thời gian: 12.568 giây.

## retail_030 — answered

Phí giao hàng, phí nền tảng bán hàng và phí thanh toán thẻ cần hóa đơn/chứng từ thế nào?

**Tiêu chí cần duyệt:** Có căn cứ cho từng loại dịch vụ và nhà cung cấp; không dùng một quy định gộp mọi chứng từ.

Doanh nghiệp phải có hóa đơn điện tử cho các khoản phí giao hàng, phí nền tảng bán hàng và phí thanh toán thẻ khi mua dịch vụ này từ tổ chức/cá nhân cung cấp dịch vụ [C2]. Để được khấu trừ thuế giá trị gia tăng đầu vào, doanh nghiệp cần có hóa đơn giá trị gia tăng hợp pháp và chứng từ thanh toán không dùng tiền mặt nếu tổng giá trị từng lần từ 5 triệu đồng trở lên đã bao gồm thuế [C1][C5]. Đối với chi phí tính vào thu nhập chịu thuế thu nhập doanh nghiệp, ngoài hóa đơn hợp pháp, nếu giá trị từng lần từ 20 triệu đồng trở lên thì khi thanh toán phải có chứng từ thanh toán không dùng tiền mặt; nếu chưa thanh toán tại thời điểm ghi nhận chi phí thì vẫn được tính vào chi phí, nhưng khi thanh toán không có chứng từ thanh toán không dùng tiền mặt thì phải điều chỉnh giảm chi phí [C4].

**Giới hạn/điều kiện:** Chỉ áp dụng cho doanh nghiệp, không áp dụng cho hộ/cá nhân kinh doanh.; Giá trị từng lần dưới 5 triệu đồng không bắt buộc chứng từ thanh toán không dùng tiền mặt để khấu trừ thuế GTGT.; Giá trị từng lần dưới 20 triệu đồng không bắt buộc chứng từ thanh toán không dùng tiền mặt để tính chi phí được trừ thuế TNDN.

- 254/2026/NĐ-CP — Điều 4 > Khoản 1–2: Khi bán hàng hóa, cung cấp dịch vụ, người bán phải lập hóa đơn điện tử để giao cho người mua (bao gồm cả các trường hợp hàng hóa, dịch vụ dùng để khuyến mại, quảng cáo, hàng mẫu; hàng hóa, dịch vụ dùng để cho, biếu, tặng, trao đổi, trả thay lương cho người lao động và tiêu dùng nội bộ; xuất hàng hóa dưới các hình thức cho vay, cho mượn) và các trường hợp lập hóa đơn theo quy định của Bộ trưởng Bộ Tài chính, trừ các trường hợp không phải sử dụng hóa đơn điện tử theo quy định tại Điều 7 Nghị định này.
- 18/VBHN-BTC — Điều 26: Cơ sở kinh doanh phải có chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào (bao gồm cả hàng hóa nhập khẩu) từ 05 triệu đồng trở lên đã bao gồm thuế giá trị gia tăng.
- 18/VBHN-BTC — Điều 25: Cơ sở kinh doanh phải có hóa đơn giá trị gia tăng của hàng hóa, dịch vụ mua vào hoặc chứng từ nộp thuế giá trị gia tăng ở khâu nhập khẩu hoặc chứng từ nộp thuế giá trị gia tăng thay cho phía nước ngoài theo quy định tại điểm a khoản 2 Điều 14 Luật Thuế giá trị gia tăng (bao gồm cả chứng từ nộp thuế giá trị gia tăng theo tỷ lệ % nhân với doanh thu thay cho phía nước ngoài).
- 6022/CT-CS — Toàn văn (phần 4/6): Khoản chi nếu có hóa đơn mua hàng hóa, dịch vụ từng lần có giá trị từ 20 triệu đồng trở lên (giá đã bao gồm thuế GTGT) khi thanh toán phải có chứng từ thanh toán không dùng tiền mặt. Chứng từ thanh toán không dùng tiền mặt thực hiện theo quy định của các văn bản pháp luật về thuế GTGT. Trường hợp mua hàng hóa, dịch vụ từng lần có giá trị từ hai mươi triệu đồng trở lên ghi trên hóa đơn mà đến thời điểm ghi nhận chi phí, doanh nghiệp chưa thanh toán thì doanh nghiệp được tính vào chi phí được trừ khi xác định thu nhập chịu thuế. Trường hợp khi thanh toán doanh nghiệp không có chứng từ thanh toán không dùng tiền mặt thì doanh nghiệp phải kê khai, điều chỉnh giảm chi phí đối với phần giá trị hàng hóa, dịch vụ không có chứng từ thanh toán không dùng tiền mặt vào kỳ tính thuế phát sinh việc thanh toán bằng tiền mặt (kể cả trong trường hợp cơ quan thuế và các cơ quan chức năng đã có quyết định thanh tra, kiểm tra kỳ tính thuế phát sinh khoản chi phí này).

Trace: `c9644b93-8053-4192-becb-924e37401771`. Thời gian: 13.059 giây.

## retail_031 — needs_clarification

Công ty mua hàng từ hộ kinh doanh không xuất hóa đơn VAT. Cần lập bảng kê hay chứng từ gì?

**Tiêu chí cần duyệt:** Phân biệt không có hóa đơn GTGT với không có hóa đơn hợp pháp; không mặc định được lập bảng kê cho mọi hộ bán hàng.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Doanh thu năm của hộ hoặc doanh nghiệp là bao nhiêu?


Trace: `94bcb2c3-19b9-46de-8e26-f7071af390e5`. Thời gian: 6.322 giây.

## retail_032 — needs_clarification

Siêu thị có nhiều chi nhánh phụ thuộc. Chi phí và doanh thu giữa trụ sở với chi nhánh được tổng hợp, kê khai thế nào?

**Tiêu chí cần duyệt:** Phân biệt hạch toán phụ thuộc/khác địa bàn và nghĩa vụ thuế cụ thể; không áp quy định hộ kinh doanh.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


Trace: `8de754d0-c357-413d-8967-9fa98d24df29`. Thời gian: 7.866 giây.

## retail_033 — answered

Siêu thị thuê nhân viên làm theo ca, thu nhập từng tháng không cố định. Khấu trừ thuế TNCN thế nào?

**Tiêu chí cần duyệt:** Dựa loại hợp đồng/cư trú và kỳ thu nhập khi cần; không suy làm theo ca là lao động thời vụ.

Đối với nhân viên làm theo ca tại siêu thị, nếu ký hợp đồng lao động từ 03 tháng trở lên, doanh nghiệp phải khấu trừ thuế TNCN theo Biểu thuế lũy tiến từng phần trên thu nhập tính thuế từng tháng, không phân biệt thu nhập từng tháng có cố định hay không [C7][C6]. Nếu không ký hợp đồng hoặc hợp đồng dưới 03 tháng, doanh nghiệp khấu trừ 10% trên thu nhập trước khi trả nếu mức chi trả từ 05 triệu đồng/lần trở lên [C1].

**Giới hạn/điều kiện:** Trường hợp cá nhân làm cam kết tổng thu nhập sau giảm trừ chưa đến mức phải nộp thuế thì doanh nghiệp tạm thời chưa khấu trừ thuế [C1].

- 253/2026/NĐ-CP — Điều 46 > Khoản 1: Thuế thu nhập cá nhân đối với thu nhập từ tiền lương, tiền công của cá nhân cư trú được xác định bằng thu nhập tính thuế quy định tại khoản 2 Điều này, không phân biệt nơi trả và nhận thu nhập, nhân (x) với thuế suất tại Biểu thuế lũy tiến từng phần quy định tại Điều 9 của Luật Thuế thu nhập cá nhân.
- 253/2026/NĐ-CP — Điều 50 > Khoản 1: khi tổ chức, cá nhân chi trả thu nhập cho người nộp thuế phải thực hiện khấu trừ thuế và nộp số thuế đã khấu trừ của cá nhân căn cứ vào: a) Thu nhập tính thuế tháng (đối với các khoản thu nhập do tổ chức, cá nhân chi trả, chi trả thay cho cá nhân); b) Biểu thuế lũy tiến từng phần quy định tại Điều 9 của Luật Thuế thu nhập cá nhân.
- 253/2026/NĐ-CP — Điều 50 > Khoản 2: Tổ chức, cá nhân trả tiền lương, tiền công, tiền thù lao, tiền chi khác cho cá nhân cư trú không ký hợp đồng hoặc ký hợp đồng lao động dưới 03 tháng (bao gồm cả trường hợp trả tiền lương, thu nhập khác cho người lao động đã chấm dứt hợp đồng lao động) mà mức chi trả thu nhập từ 05 triệu đồng/lần trở lên thì phải khấu trừ thuế và nộp số thuế đã khấu trừ của cá nhân theo tỷ lệ 10% trên thu nhập trước khi trả thu nhập cho cá nhân.

Trace: `629c6089-5b7e-4fbb-b312-d92a234a2951`. Thời gian: 13.078 giây.

## retail_034 — answered

Nhân viên thử việc 2 tháng, chưa ký hợp đồng lao động dài hạn. Doanh nghiệp khấu trừ thuế theo cách nào?

**Tiêu chí cần duyệt:** Nêu đúng nhánh hợp đồng/điều kiện khấu trừ và ngoại lệ có nguồn, không chỉ suy từ từ thử việc.

Doanh nghiệp phải khấu trừ thuế thu nhập cá nhân theo tỷ lệ 10% trên thu nhập trước khi trả cho nhân viên thử việc 2 tháng (chưa ký hợp đồng lao động từ 03 tháng trở lên), nếu mức chi trả từ 05 triệu đồng/lần trở lên. Nếu mức chi trả dưới 05 triệu đồng/lần thì chỉ khấu trừ khi cá nhân có yêu cầu. Trường hợp cá nhân có cam kết tổng thu nhập sau giảm trừ chưa đến mức phải nộp thuế thì doanh nghiệp không khấu trừ thuế, nhưng phải lưu cam kết và tổng hợp danh sách gửi cơ quan thuế cuối năm. [C1]

**Giới hạn/điều kiện:** Trường hợp cá nhân có cam kết tổng thu nhập sau giảm trừ chưa đến mức phải nộp thuế thì doanh nghiệp không khấu trừ thuế.; Nếu mức chi trả dưới 05 triệu đồng/lần thì chỉ khấu trừ khi cá nhân có yêu cầu.

- 253/2026/NĐ-CP — Điều 50 > Khoản 2: Tổ chức, cá nhân trả tiền lương, tiền công, tiền thù lao, tiền chi khác cho cá nhân cư trú không ký hợp đồng hoặc ký hợp đồng lao động dưới 03 tháng (bao gồm cả trường hợp trả tiền lương, thu nhập khác cho người lao động đã chấm dứt hợp đồng lao động) mà mức chi trả thu nhập từ 05 triệu đồng/lần trở lên thì phải khấu trừ thuế và nộp số thuế đã khấu trừ của cá nhân theo tỷ lệ 10% trên thu nhập trước khi trả thu nhập cho cá nhân.

Trace: `4625d762-0ecd-4b56-bc52-7123ce811e7c`. Thời gian: 14.555 giây.

## retail_035 — answered

Nhân viên thời vụ làm vài ngày và nhận tiền công dưới ngưỡng nhất định. Có cần khấu trừ thuế không?

**Tiêu chí cần duyệt:** Không coi dưới ngưỡng chưa xác định là dữ kiện; hỏi số tiền/đơn vị mỗi lần trả nếu cần.

Trường hợp doanh nghiệp trả tiền công cho nhân viên thời vụ (không ký hợp đồng hoặc hợp đồng dưới 03 tháng) mà mức chi trả thu nhập dưới 05 triệu đồng/lần thì không bắt buộc phải khấu trừ thuế thu nhập cá nhân, trừ khi cá nhân có yêu cầu khấu trừ. Nếu cá nhân chỉ có thu nhập này và ước tính tổng thu nhập sau giảm trừ gia cảnh chưa đến mức phải nộp thuế, cá nhân có thể làm cam kết để doanh nghiệp tạm thời không khấu trừ thuế. [C1]

**Giới hạn/điều kiện:** Nếu cá nhân có nhiều nguồn thu nhập hoặc tổng thu nhập sau giảm trừ gia cảnh vượt ngưỡng chịu thuế thì vẫn phải nộp thuế.

- 253/2026/NĐ-CP — Điều 50 > Khoản 2: Trường hợp mức chi trả thu nhập dưới 05 triệu đồng/lần thì tổ chức, cá nhân trả thu nhập được khấu trừ thuế theo tỷ lệ 10% khi cá nhân có yêu cầu.

Trace: `b6ac353a-a1dc-465c-bd15-4d37f03701a9`. Thời gian: 13.557 giây.

## retail_036 — answered

Tiền ăn giữa ca, tiền đồng phục và phụ cấp điện thoại cho nhân viên có tính vào thu nhập chịu thuế không?

**Tiêu chí cần duyệt:** Trả lời riêng từng khoản theo hình thức/điều kiện; không khái quát miễn thuế tất cả phụ cấp.

Tiền ăn giữa ca, ăn trưa do doanh nghiệp chi cho người lao động vượt quá 1,2 triệu đồng/người/tháng thì phần vượt tính vào thu nhập chịu thuế; nếu tổ chức bữa ăn trực tiếp, mua suất ăn hoặc cấp phiếu ăn thì không tính vào thu nhập chịu thuế [C2]. Khoản khoán chi điện thoại, đồng phục (trang phục) cho nhân viên chỉ tính vào thu nhập chịu thuế phần vượt mức khoán chi phù hợp với việc xác định chi phí được trừ khi tính thuế thu nhập doanh nghiệp [C1].

**Giới hạn/điều kiện:** Chỉ phần vượt mức khoán chi phù hợp mới tính vào thu nhập chịu thuế.; Tiền ăn giữa ca không tính vào thu nhập chịu thuế nếu tổ chức bữa ăn trực tiếp, mua suất ăn hoặc cấp phiếu ăn.

- 253/2026/NĐ-CP — Điều 8 > Khoản 2 > Điểm e, g, h: Khoản tiền ăn giữa ca, ăn trưa do người sử dụng lao động chi cho người lao động vượt quá 1,2 triệu đồng/người/tháng. Trường hợp người sử dụng lao động tổ chức bữa ăn giữa ca, ăn trưa cho người lao động dưới các hình thức như trực tiếp nấu ăn, mua suất ăn, cấp phiếu ăn thì không tính vào thu nhập chịu thuế của cá nhân;
- 253/2026/NĐ-CP — Điều 8 > Khoản 2 > Điểm đ: Đối với người lao động làm việc trong các doanh nghiệp, tổ chức khác có hoạt động sản xuất, kinh doanh: mức khoán chi áp dụng phù hợp với việc xác định chi phí được trừ khi tính thuế thu nhập doanh nghiệp theo pháp luật về thuế thu nhập doanh nghiệp.

Trace: `af31929d-6332-4626-a14d-acb15b018c31`. Thời gian: 15.12 giây.

## retail_037 — answered

Nhân viên làm nhiều nơi nhưng đăng ký giảm trừ gia cảnh tại siêu thị. Doanh nghiệp cần xử lý hồ sơ ra sao?

**Tiêu chí cần duyệt:** Phân biệt giảm trừ, đăng ký người phụ thuộc và quyết toán; không suy đủ điều kiện ủy quyền từ đăng ký giảm trừ.

Doanh nghiệp siêu thị bán lẻ khi có nhân viên làm nhiều nơi nhưng đăng ký giảm trừ gia cảnh tại doanh nghiệp mình thì cần thực hiện các bước sau: (1) Tiếp nhận đăng ký giảm trừ gia cảnh của nhân viên theo lựa chọn của họ tại một nơi trả thu nhập [C1]; (2) Yêu cầu nhân viên cung cấp hồ sơ xác định người phụ thuộc theo từng trường hợp cụ thể, gồm các giấy tờ chứng minh mối quan hệ và điều kiện của người phụ thuộc [C2]; (3) Lưu giữ đầy đủ hồ sơ chứng minh người phụ thuộc để phục vụ cho công tác thanh tra, kiểm tra, kiểm toán và các trường hợp khác theo quy định của pháp luật [C2]; (4) Người nộp thuế tự chịu trách nhiệm về tính chính xác của việc đăng ký, thu nhập của người phụ thuộc [C3].

- 253/2026/NĐ-CP — Điều 48: Người nộp thuế có nhiều nguồn thu nhập từ tiền lương, tiền công thì tại một thời điểm người nộp thuế lựa chọn tính giảm trừ gia cảnh cho bản thân tại một nơi trả thu nhập (được tính đủ theo tháng);
- 87/2026/TT-BTC — Điều 4: Tổ chức, cá nhân chi trả thu nhập có trách nhiệm lưu giữ, cung cấp đầy đủ hồ sơ chứng minh người phụ thuộc để phục vụ cho công tác thanh tra, kiểm tra, kiểm toán và các trường hợp khác theo quy định của pháp luật.
- 253/2026/NĐ-CP — Điều 47: Người nộp thuế tự đăng ký số lượng người phụ thuộc kèm theo giấy tờ hợp pháp và tự chịu trách nhiệm trước pháp luật về tính chính xác của việc đăng ký, thu nhập của người phụ thuộc.

Trace: `a1de3b68-a685-4552-938c-1c1201bfdf10`. Thời gian: 15.891 giây.

## retail_038 — answered

Nhân viên nghỉ việc giữa năm và yêu cầu công ty quyết toán thuế TNCN thay. Khi nào doanh nghiệp được quyết toán thay?

**Tiêu chí cần duyệt:** Nêu điều kiện ủy quyền theo tình trạng thực tế/kỳ, không khẳng định mọi nhân viên nghỉ việc đều được quyết toán thay.

Doanh nghiệp chỉ được quyết toán thuế TNCN thay cho nhân viên nghỉ việc giữa năm nếu nhân viên đó chỉ có một nguồn thu nhập từ tiền lương, tiền công ký hợp đồng lao động từ 03 tháng trở lên phát sinh tại doanh nghiệp và thực tế đang làm việc tại doanh nghiệp vào thời điểm quyết toán thuế. Nếu nhân viên đã nghỉ việc trước thời điểm quyết toán thuế thì không thuộc diện được doanh nghiệp quyết toán thay. [C1]

- 253/2026/NĐ-CP — Điều 51: Cá nhân chỉ có một nguồn thu nhập từ tiền lương, tiền công ký hợp đồng lao động từ 03 tháng trở lên phát sinh tại một tổ chức và thực tế đang làm việc tại đó vào thời điểm quyết toán thuế, kể cả trường hợp người lao động được điều chuyển từ tổ chức cũ đến tổ chức mới do tổ chức cũ thực hiện sáp nhập, hợp nhất, chia, tách, chuyển đổi loại hình doanh nghiệp hoặc tổ chức cũ và tổ chức mới trong cùng một hệ thống;

Trace: `11290c60-9271-42bd-b9d5-e4458c5e6b14`. Thời gian: 12.804 giây.

## retail_039 — needs_clarification

Siêu thị trả phí định kỳ cho phần mềm quản lý bán hàng/POS của nhà cung cấp nước ngoài. Có phát sinh thuế nhà thầu không?

**Tiêu chí cần duyệt:** Xác định dịch vụ/phạm vi cung cấp/tình trạng khai thuế của nhà cung cấp khi quyết định nghĩa vụ; không suy mọi phần mềm có cùng cách tính.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?


Trace: `9b4c286e-9240-4582-b4e6-6ef602aba8cd`. Thời gian: 6.307 giây.

## retail_040 — needs_clarification

Doanh nghiệp chạy quảng cáo trên nền tảng nước ngoài để bán hàng. Nghĩa vụ thuế và chứng từ thanh toán là gì?

**Tiêu chí cần duyệt:** Tách nghĩa vụ thuế với chứng từ chi phí; không buộc nộp thay khi chưa đối chiếu cơ chế nhà cung cấp.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


Trace: `9bc12767-306b-4224-9ffc-9b44cd43a040`. Thời gian: 8.26 giây.

## retail_041 — needs_clarification

Siêu thị mua dịch vụ lưu trữ đám mây hoặc phần mềm kế toán từ nước ngoài bằng thẻ công ty. Cần kê khai thuế thế nào?

**Tiêu chí cần duyệt:** Phân biệt loại dịch vụ và phương pháp thực hiện nghĩa vụ; hình thức trả bằng thẻ không tự xác định toàn bộ nghĩa vụ.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


Trace: `1bba7727-4634-4118-9daf-54bd6ef391d4`. Thời gian: 6.534 giây.

## retail_042 — answered

Nền tảng bán hàng nước ngoài thu phí hoa hồng và tự khấu trừ một số khoản thuế. Doanh nghiệp cần kiểm tra chứng từ nào?

**Tiêu chí cần duyệt:** Không suy thuế bị nền tảng giữ lại là đủ nghĩa vụ của doanh nghiệp; xác định loại thuế, bên nộp và chứng từ.

Doanh nghiệp cần kiểm tra chứng từ nộp thuế giá trị gia tăng thay cho phía nước ngoài nếu có phát sinh nghĩa vụ nộp thay thuế giá trị gia tăng cho nhà cung cấp nước ngoài [C4]. Nếu có phát sinh khấu trừ thuế thu nhập cá nhân, cần kiểm tra chứng từ khấu trừ thuế thu nhập cá nhân với các nội dung theo quy định [C5].

- 18/VBHN-BTC — Điều 25: Cơ sở kinh doanh phải có hóa đơn giá trị gia tăng của hàng hóa, dịch vụ mua vào hoặc chứng từ nộp thuế giá trị gia tăng ở khâu nhập khẩu hoặc chứng từ nộp thuế giá trị gia tăng thay cho phía nước ngoài theo quy định tại điểm a khoản 2 Điều 14 Luật Thuế giá trị gia tăng (bao gồm cả chứng từ nộp thuế giá trị gia tăng theo tỷ lệ % nhân với doanh thu thay cho phía nước ngoài).
- 254/2026/NĐ-CP — Điều 23 > Khoản 1: Đối với chứng từ khấu trừ thuế thu nhập cá nhân

Trace: `a6701e83-a489-48a9-b819-a44e993e49f0`. Thời gian: 16.536 giây.

## retail_043 — answered

Siêu thị mua nông sản trực tiếp từ cá nhân không kinh doanh thường xuyên. Cần hồ sơ gì để chứng minh nguồn hàng?

**Tiêu chí cần duyệt:** Phân biệt người sản xuất trực tiếp với người mua bán lại và hồ sơ thuế/kế toán với yêu cầu nguồn gốc chuyên ngành.

Doanh nghiệp (siêu thị) mua nông sản trực tiếp từ cá nhân không kinh doanh thường xuyên được phép lập Bảng kê thu mua hàng hóa, dịch vụ mua vào theo mẫu số 01/TNDN kèm theo Thông tư số 78/2014/TT-BTC để chứng minh nguồn hàng [C1]. Bảng kê này do người đại diện theo pháp luật hoặc được ủy quyền của doanh nghiệp ký và chịu trách nhiệm trước pháp luật về tính chính xác, trung thực [C1].

- 6022/CT-CS — Toàn văn (phần 5/6): Chi phí của doanh nghiệp mua hàng hóa, dịch vụ (không có hóa đơn, được phép lập Bảng kê thu mua hàng hóa, dịch vụ mua vào theo mẫu số 01/TNDN kèm theo Thông tư số 78/2014/TT-BTC)

Trace: `443e205f-810b-487b-8e5b-d6cd15b62441`. Thời gian: 14.578 giây.

## retail_044 — insufficient_evidence

Hàng tồn kho có đầy đủ phiếu nhập nhưng thiếu hóa đơn hợp pháp. Rủi ro thuế và hướng xử lý là gì?

**Tiêu chí cần duyệt:** Không coi phiếu nhập thay được mọi hóa đơn; nêu các nhánh chứng từ hợp pháp và phần chưa đủ căn cứ.

Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.

**Giới hạn/điều kiện:** Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý.


Trace: `b52cacba-c06b-46f5-9ac5-250d0d473ec3`. Thời gian: 6.568 giây.

## retail_045 — needs_clarification

Siêu thị nhập khẩu bánh kẹo, đồ gia dụng. Những khoản thuế nào có thể phát sinh khi nhập hàng?

**Tiêu chí cần duyệt:** Trả phần có nguồn; không tự gán mã HS/thuế suất nhập khẩu hoặc hứa đủ toàn bộ nghĩa vụ.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Hàng hóa hoặc dịch vụ cụ thể cần tra cứu là gì?


Trace: `f600da2f-eeba-4508-91ee-3197095aac36`. Thời gian: 7.746 giây.

## retail_046 — needs_clarification

Doanh nghiệp tặng giỏ quà cho khách hoặc đối tác dịp lễ. Hóa đơn, thuế GTGT và chi phí TNDN cần xử lý thế nào?

**Tiêu chí cần duyệt:** Trả lời riêng ba khía cạnh có căn cứ và phân biệt quà tặng/khuyến mại.

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?


Trace: `3f9f046b-96c7-4d8c-b775-0a8b4b0f4f0e`. Thời gian: 6.297 giây.

## retail_047 — insufficient_evidence

Cơ quan thuế yêu cầu giải trình chênh lệch giữa doanh thu trên POS, hóa đơn điện tử và tiền vào tài khoản. Doanh nghiệp nên đối chiếu những gì?

**Tiêu chí cần duyệt:** Phân biệt doanh thu và dòng tiền, trạng thái giao dịch/đổi trả/chiết khấu; tài liệu gợi ý không tự trở thành danh sách pháp luật bắt buộc.

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Giới hạn/điều kiện:** Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.


Trace: `f2140eb1-0bb4-472a-a166-b454d723a1d2`. Thời gian: 13.788 giây.

## retail_048 — answered

Công ty mở thêm một cửa hàng bán lẻ ở quận khác. Cần thông báo hoặc đăng ký gì với cơ quan thuế và cơ quan đăng ký kinh doanh?

**Tiêu chí cần duyệt:** Giữ đối tượng công ty; phân biệt nghĩa vụ thuế và thủ tục đăng ký kinh doanh; không áp thủ tục hộ kinh doanh.

Khi doanh nghiệp mở thêm một cửa hàng bán lẻ (địa điểm kinh doanh) ở quận khác, doanh nghiệp cần thực hiện đăng ký địa điểm kinh doanh với cơ quan đăng ký kinh doanh theo cơ chế một cửa liên thông. Cơ quan đăng ký kinh doanh sẽ truyền, chia sẻ hoặc đồng bộ dữ liệu đăng ký địa điểm kinh doanh sang cơ quan thuế để cơ quan thuế thực hiện xử lý và trả kết quả cho người nộp thuế theo quy định của Luật Quản lý thuế và pháp luật có liên quan. [C5]

- 252/2026/NĐ-CP — Điều 7 > Khoản 3: Trường hợp thực hiện đăng ký thuế theo cơ chế một cửa liên thông, cơ quan tiếp nhận hồ sơ đăng ký doanh nghiệp, đăng ký hợp tác xã, đăng ký liên hiệp hợp tác xã, đăng ký tổ hợp tác, đăng ký hộ kinh doanh, đăng ký đơn vị phụ thuộc, địa điểm kinh doanh của doanh nghiệp, hợp tác xã, liên hiệp hợp tác xã có trách nhiệm truyền, chia sẻ hoặc đồng bộ dữ liệu đăng ký kinh doanh, đăng ký thuế sang cơ quan thuế thông qua phương thức điện tử giữa Hệ thống thông tin quốc gia về đăng ký doanh nghiệp và Hệ thống thông tin quản lý thuế để cơ quan thuế thực hiện xử lý và trả kết quả cho người nộp thuế theo quy định của Luật Quản lý thuế và pháp luật có liên quan.

Trace: `769663e9-580f-4a41-92e0-c3dca5f37d03`. Thời gian: 18.138 giây.

## retail_049 — answered

Công ty thuê thêm kho hàng riêng, không bán hàng tại kho. Kho có phải đăng ký thành địa điểm kinh doanh không?

**Tiêu chí cần duyệt:** Không tự kết luận về đăng ký kinh doanh khi thiếu bộ nguồn; không đổi câu hỏi thành thủ tục hộ kinh doanh.

Không có quy định bắt buộc doanh nghiệp phải đăng ký kho hàng không bán hàng tại kho thành địa điểm kinh doanh. Quy định về thông báo địa điểm kinh doanh ngoài trụ sở chỉ áp dụng cho hộ kinh doanh, cá nhân kinh doanh, không áp dụng cho doanh nghiệp [C2].

- 68/2026/NĐ-CP — Điều 8 > Khoản 4 > Điểm c, d, đ: Hộ kinh doanh, cá nhân kinh doanh có địa điểm kinh doanh ngoài trụ sở chính thì thực hiện thông báo địa điểm kinh doanh với cơ quan thuế quản lý trực tiếp trụ sở của hộ kinh doanh, cá nhân kinh doanh trong thời hạn 10 ngày làm việc kể từ ngày địa điểm kinh doanh đi vào hoạt động theo mẫu do Bộ trưởng Bộ Tài chính quy định.

**Lỗi đã nhận diện:** Đã phát hiện suy không có nghĩa vụ đăng ký kho từ nguồn chỉ nói về hộ kinh doanh; không chấp nhận kết luận này.

Trace: `74c99866-4b79-4d89-8b68-dec829f71270`. Thời gian: 12.941 giây.

## retail_050 — insufficient_evidence

Siêu thị thay đổi địa chỉ cửa hàng hoặc đóng một chi nhánh. Cần cập nhật thông tin và xử lý nghĩa vụ thuế thế nào?

**Tiêu chí cần duyệt:** Phân biệt hai tình huống và chỉ ra dữ kiện cần chọn nhánh; không dùng một thủ tục cho cả chuyển địa chỉ và đóng chi nhánh.

Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.

**Giới hạn/điều kiện:** Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý.


Trace: `926ef5ba-4de7-44af-a1fb-6199d2589ceb`. Thời gian: 6.427 giây.
