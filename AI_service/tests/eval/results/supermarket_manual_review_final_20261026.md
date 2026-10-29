# Chấm nội dung 50 phản hồi siêu thị đã lưu — 26/10/2026

Đánh giá thủ công của Codex trên lượt v5 đã lưu; không gọi model trả phí. Đây không phải kết quả toàn bộ codev7 đang chạy, xác nhận của chuyên gia thuế hay phép đo trên tập độc lập.

## Kết quả

| Nhóm | Số câu | Tỷ lệ trên50 |
|---|---:|---:|
| Đạt sơ bộ | 10 | 20% |
| Đạt một phần | 12 | 24% |
| Vấn đề căn cứ trọng yếu | 10 | 20% |
| Chỉ hỏi thêm | 10 | 20% |
| Chưa trả lời | 8 | 16% |

Tỷ lệ32/50answered trước đây chỉ là trạng thái luồng. Lần chấm này chỉ coi10/50 đạt sơ bộ theo rubric. Không chuyển tỷ lệ này thành độ chính xác pháp lý của hệ thống hiện tại.

## Tiêu chí và giới hạn

- **Đạt sơ bộ:** Đạt sơ bộ: trả lời trọng tâm ở mức câu hỏi, có nguồn phù hợp và chưa phát hiện thiếu sót trọng yếu trong lần rà này. Không đồng nghĩa chứng nhận pháp lý độc lập.
- **Đạt một phần:** Có phần hữu ích nhưng còn thiếu nội dung, điều kiện hoặc chứng cứ để coi là trả lời đủ.
- **Vấn đề căn cứ trọng yếu:** Có kết luận sai phạm vi, mâu thuẫn nguồn hiện hành hoặc thiếu căn cứ trọng yếu; chưa nên dùng nguyên trạng.
- **Chỉ hỏi thêm:** Chỉ hỏi thêm, chưa trả lời nội dung; cần rà sự cần thiết và độ rõ của câu hỏi. Không mặc định mọi lượt hỏi thêm là sai.
- **Chưa trả lời:** Chưa cung cấp câu trả lời vì guard, lỗi kiểm chứng hoặc định tuyến. Từ chối an toàn không đồng nghĩa câu trả lời sai hoặc chắc chắn DB thiếu nguồn.

- Đã đọc nội dung50 phản hồi và quote, đối chiếu nguồn DB; đọc toàn văn các đoạn trọng yếu có dấu hiệu mâu thuẫn/sai phạm vi và kiểm tra chọn mẫu nguồn chính thức. Chưa xác minh độc lập mọi sửa đổi của mọi điều luật.
- Chấm bảnv5 đã lưu, không phải đo lại toàn bộ codev7. Các lượt sửa sau được ghi riêng, không ghép thành một bộ50 hiện hành.
- Bộ50 đã dùng để chẩn đoán/sửa code, không phải tập kiểm thử độc lập và không có đáp án chuyên gia đã duyệt đầy đủ.
- Không có exact complete generation contexts cho cả50; không quy kết mọi thiếu sót là do rớt top-k hay reranker.
- Đây là đánh giá khả năng đáp ứng câu hỏi theo nguồn, không phải tư vấn pháp lý hoặc tỷ lệ đúng pháp luật đã được chứng nhận.

## Tổng hợp từng câu

| Câu | Chấm | Lý do |
|---|---|---|
| [retail_001](#retail_001) | Vấn đề căn cứ trọng yếu | Nêu các mức thông thường và gán phần lớn hàng10% nhưng bỏ chính sách giảm VAT đang thuộc kỳ hỏi. Không thể coi đây là hướng dẫn thuế suất hiện hành đầy đủ. |
| [retail_002](#retail_002) | Chỉ hỏi thêm | Chỉ hỏi phương pháp thuế; chưa hướng dẫn kiểm tra thuế suất và xử lý hóa đơn sai. Có thể trả nguyên tắc rồi hỏi dữ kiện để áp cụ thể. |
| [retail_003](#retail_003) | Đạt sơ bộ | Trả đúng trọng tâm nguyên tắc hạch toán riêng và phân bổ phần đầu vào dùng đồng thời, có nguồn trực tiếp; không khấu trừ toàn bộ tùy ý. |
| [retail_004](#retail_004) | Đạt sơ bộ | Giải đáp trực tiếp giá sau chiết khấu chưa VAT, phù hợp đoạn trích về chiết khấu thương mại; chưa thấy mâu thuẫn trọng yếu trong phạm vi câu hỏi này. |
| [retail_005](#retail_005) | Vấn đề căn cứ trọng yếu | Dùng quy định hàng bán kèm phiếu mua hàng để kết luận cho mọi trường hợp phát hành voucher. Chưa phân biệt phiếu khuyến mại với voucher trả tiền trước/công cụ thanh toán. |
| [retail_006](#retail_006) | Đạt một phần | Có phần hóa đơn và phân bổ doanh thu kế toán, nhưng chưa trả rõ giá tính VAT/điều kiện khuyến mại. Hạch toán kế toán không thay được hướng dẫn kê khai VAT. |
| [retail_007](#retail_007) | Vấn đề căn cứ trọng yếu | Lấy công văn3514 để cho cả hai bên kê khai tại kỳ lập điều chỉnh, trong khi TT91 hiện có phân biệt kỳ người bán phát sinh và kỳ người mua nhận. Chưa tách giao dịch khách trả siêu thị với siêu thị trả nhà cung cấp. |
| [retail_008](#retail_008) | Chỉ hỏi thêm | Hỏi mục đích sử dụng chung chung dù đã biết hàng thực phẩm kinh doanh bị hủy; chưa trả nguyên tắc VAT hay hỏi đúng phần tổn thất/bồi thường cần xác nhận. |
| [retail_009](#retail_009) | Chưa trả lời | Guard báo chưa đóng được ngữ cảnh sửa đổi. Không có câu trả lời để chấm nội dung; chưa đủ bằng chứng nói DB không có quy định hàng mẫu. |
| [retail_010](#retail_010) | Vấn đề căn cứ trọng yếu | Câu hỏi doanh thu tính VAT nhưng quote được chọn là Điều8 LuậtTNDN trong công văn4565. Quote có thật không chứng minh kết luận VAT. |
| [retail_011](#retail_011) | Đạt sơ bộ | Giữ mục đích xe phục vụ quản lý, trả hạn mức trị giá1,6tỷ trướcVAT đúng nguồn; không tự tính số tiền khi giá2tỷ chưa xác định có thuế. |
| [retail_012](#retail_012) | Chỉ hỏi thêm | Chưa trả điều kiện phải phân bổ; hỏi lại mục đích chung dù đã có hoạt động thuê mặt bằng/bán lẻ. Không được tự xem cho thuê là không chịuVAT. |
| [retail_013](#retail_013) | Đạt sơ bộ | Trả rõ phải lập hóa đơn dù khách không yêu cầu, có nguồn và ngoại lệ dẫn chiếu; phù hợp yêu cầu chính của câu hỏi. |
| [retail_014](#retail_014) | Đạt sơ bộ | Xác định doanh nghiệp siêu thị thuộc nhóm sử dụng hóa đơn từ máy tính tiền, không giới hạn ở hộ; có nêu nhánh đã đăng ký hình thức hóa đơn khác. |
| [retail_015](#retail_015) | Đạt sơ bộ | Nêu chi tiết mặt hàng và tiền thuế theo từng mức, không gộp thành thuế suất bình quân tùy ý; nguồn trực tiếp phù hợp. |
| [retail_016](#retail_016) | Chưa trả lời | Bản lưu có quotes_failed1 sau retry; chưa có câu trả lời nội dung. Các nguồn xử lý sai sót vẫn có trong kho. |
| [retail_017](#retail_017) | Đạt sơ bộ | Trả nhánh đổi hàng làm thay đổi giá trị, quy tắc hóa đơn điều chỉnh/thỏa thuận người mua và kỳ kê khai phân biệt hai bên; có nguồn phù hợp. |
| [retail_018](#retail_018) | Đạt một phần | Phần điều chỉnh trả hàng có nguồn; phần quyền tra cứu của siêu thị lại dựa đoạn nói cơ quan có thẩm quyền tra cứu. Chưa chứng minh đúng kênh và quyền truy cập của người bán. |
| [retail_019](#retail_019) | Chưa trả lời | Intent lưu làsystem_action rồi trả không có hướng dẫn thao tác. Câu hỏi còn có nội dung tuân thủ hóa đơn cần xét như câu hỏi thuế. |
| [retail_020](#retail_020) | Đạt sơ bộ | Trả mốc chuyển quyền hàng hóa, không dùng ngày nền tảng trả tiềnCOD làm mốc duy nhất; có trích nguồn trực tiếp. |
| [retail_021](#retail_021) | Đạt một phần | Có liệt kê thông tin hóa đơn nhưng quoteC2 là thông tin người bán; chưa xử lý tình trạng hóa đơn đã lập/thời điểm sau thanh toán. NguồnC3 nêu hạn chế hóa đơn thiếu người mua, chưa đủ cho toàn bộ thủ tục. |
| [retail_022](#retail_022) | Chưa trả lời | Quote lưu không lỗi nhưng support_checkedfalse/support_errortrue; lỗi kiểm chứng không đồng nghĩa thiếu nguồn hoặc quote giả như thông báo chung. |
| [retail_023](#retail_023) | Chưa trả lời | Bản50v5 bị lỗiquote và chưa trả lời. Không thay điểm này bằng kết quảv7; kho có hướng dẫn chứng từ/biểu mẫu liên quan cần rà tiếp. |
| [retail_024](#retail_024) | Đạt một phần | Checklist phần chi phí hủy có căn cứTT20, nhưng chưa phân biệt rõ chi phí hủy với giá trị tổn thất và phần được bồi thường khi kết luận tính chi phí được trừ. |
| [retail_025](#retail_025) | Vấn đề căn cứ trọng yếu | Suy mọi trộm cắp/chênh lệch kiểm kê chỉ được trừ nếu bất khả kháng từ một nhánh tổn thất; thiếu căn cứ cho kết luận loại trừ toàn bộ nhánh khác và bỏ phần tổn thất không được bồi thường nêu ngay trong nguồn. |
| [retail_026](#retail_026) | Đạt một phần | Nêu đúng nguyên tắc tuân thủ pháp luật dự phòng và thừa nhận giới hạn, nhưng chưa trả điều kiện/hồ sơ cụ thể như yêu cầu. |
| [retail_027](#retail_027) | Đạt một phần | Có điều kiện chi phí/hóa đơn/thanh toán chung nhưng gộp giảm giá, khuyến mại và quà tặng; chưa phân biệt giảm doanh thu với khoản chi hoặc hồ sơ từng nghiệp vụ. |
| [retail_028](#retail_028) | Đạt sơ bộ | Trả đúng bộ chứng từ thuê tài sản cá nhân và nhánh doanh nghiệp nộp thay theo thỏa thuận, không mặc định mọi bên thuê phải nộp thay. |
| [retail_029](#retail_029) | Vấn đề căn cứ trọng yếu | Phần chính nêu5triệu nhưng caveat thêm ngoại lệ20triệu cho hóa đơn máy tính tiền với nhãnC4 không có trong citations trả ra. Quy tắc/nguồn ngoại lệ chưa được chứng minh và dễ làm sai quyết định thanh toán. |
| [retail_030](#retail_030) | Vấn đề căn cứ trọng yếu | Dùng công văn6022 trích quy tắc20triệu choTNDN trong khi bộ nguồn hiện hành có quy tắc5triệu. Còn gộp mọi nhà cung cấp dịch vụ vào cùng nghĩa vụ hóa đơn. |
| [retail_031](#retail_031) | Chỉ hỏi thêm | Doanh thu bên bán có thể làm đổi nhánh bảng kê, nhưng câu hỏi không chỉ rõ đang hỏi doanh thu hộ bán hay doanh nghiệp mua và chưa phân biệt hóa đơnGTGT với hóa đơn hợp pháp. |
| [retail_032](#retail_032) | Chỉ hỏi thêm | Chỉ hỏi phương pháp thuế trong câu hỏi nhiều nghĩa vụ. Chưa xác định loại thuế và địa bàn chi nhánh để chọn đúng nhánh kê khai. |
| [retail_033](#retail_033) | Đạt một phần | Có nhánh thời hạn hợp đồng và mức trả tiền nhưng không giới hạn cá nhân cư trú như nguồn; ngoại lệ cam kết chưa nêu đủ điều kiện chỉ có thu nhập thuộc nhánh đó. |
| [retail_034](#retail_034) | Đạt một phần | Có nguyên tắc khấu trừ theo mức trả, nhưng chưa nêu phạm vi cư trú và đầy đủ điều kiện cam kết; cách nói không khấu trừ cũng thiếu tính tạm thời so với nguồn. |
| [retail_035](#retail_035) | Đạt một phần | Đưa ra nhánh dưới5triệu có nguồn nhưng chưa xác nhận số tiền thực tế/cư trú để kết luận cho nhân viên; không được suy từ cụm dưới ngưỡng nhất định rằng người hỏi chắc thuộc nhánh này. |
| [retail_036](#retail_036) | Đạt sơ bộ | Trả riêng ăn ca trực tiếp/chi tiền và khoản khoán điện thoại, trang phục theo điều kiện nguồn; không tuyên bố miễn mọi phụ cấp. Mốc ăn ca được đối chiếu nguồn chính thức tại ngày hỏi. |
| [retail_037](#retail_037) | Đạt một phần | Có phần chọn nơi giảm trừ và lưu hồ sơ người phụ thuộc, nhưng gộp giảm trừ cho bản thân với đăng ký người phụ thuộc mà chưa biết có người phụ thuộc; chưa giải thích ranh giới với ủy quyền quyết toán. |
| [retail_038](#retail_038) | Đạt một phần | Trả đúng điểm cần đang làm việc tại thời điểm quyết toán, nhưng phát biểu chỉ được nếu một nguồn thu nhập bỏ nhánh có thu nhập khác đủ điều kiện trong Khoản2b; chưa nêu các trường hợp chuyển tổ chức theo nguồn. |
| [retail_039](#retail_039) | Chỉ hỏi thêm | Cần làm rõ loại phần mềm/dịch vụ và tình trạng nhà cung cấp nhưng câu hỏi loại giao dịch quá chung, chưa hướng vào các dữ kiện đó. |
| [retail_040](#retail_040) | Chỉ hỏi thêm | Chỉ hỏi phương pháp thuế chung, chưa xác định nhà cung cấp nước ngoài đã thực hiện nghĩa vụ nào và chứng từ doanh nghiệp cần kiểm tra. |
| [retail_041](#retail_041) | Chỉ hỏi thêm | Chưa trả quy trình kê khai cho dịch vụ nước ngoài; phương thức thanh toán bằng thẻ không đủ quyết định nghĩa vụ, câu hỏi thêm cũng chưa chọn đúng nhà cung cấp/loại dịch vụ. |
| [retail_042](#retail_042) | Đạt một phần | Có nhắc chứng từVAT nộp thay có điều kiện nhưng chưa xác định thuế nền tảng giữ, bên nộp và nghĩa vụ nào đã hoàn thành; đưa nhánhTNCN chỉ với quote tiêu đề, ít giúp xử lý tình huống doanh nghiệp. |
| [retail_043](#retail_043) | Vấn đề căn cứ trọng yếu | Khẳng định được lập01/TNDN từ việc mua của cá nhân không kinh doanh thường xuyên, chưa xác định người trực tiếp sản xuất hay người mua bán lại. Kho đã cóTT20/2026 vàMẫu02/TNDN nhưng đáp án dùng công văn trích mẫu cũ. |
| [retail_044](#retail_044) | Chưa trả lời | Guard dừng do chưa đóng ngữ cảnh sửa đổi; không có câu trả lời. Chưa chứng minh DB thiếu mọi quy định hóa đơn/chứng từ mua hàng. |
| [retail_045](#retail_045) | Chỉ hỏi thêm | Hỏi mặt hàng cụ thể có thể cần cho mức thuế nhưng chưa trả được câu hỏi các loại thuế có thể phát sinh. Kho thiếu bộ nền nhập khẩu đầy đủ, không thể giải quyết chỉ bằng yêu cầu mô tả thêm. |
| [retail_046](#retail_046) | Chỉ hỏi thêm | Người dùng đã nêu quà tặng giỏ quà nhưng hệ thống vẫn hỏi loại giao dịch chung chung; chưa trả ba khía cạnh hóa đơn/VAT/TNDN. |
| [retail_047](#retail_047) | Chưa trả lời | Bản lưu bị lỗiquote sau retry. Chưa đưa được khung đối chiếu; không kết luận cần một văn bản quy định sẵn toàn bộ checklist đối soátPOS/ngân hàng. |
| [retail_048](#retail_048) | Vấn đề căn cứ trọng yếu | Nguồn chỉ nói nếu thực hiện đăng ký theo cơ chế một cửa thì cơ quan chia sẻ dữ liệu; chưa chứng minh đầy đủ nghĩa vụ/thủ tục mở cửa hàng mới. Không được lấy câu điều kiện về trao đổi dữ liệu thay toàn bộ căn cứĐKKD. |
| [retail_049](#retail_049) | Vấn đề căn cứ trọng yếu | Suy không có nghĩa vụ đăng ký kho của công ty từ quy định chỉ áp dụng hộ/cá nhân. Đây là suy diễn thiếu căn cứ, không phải bằng chứng pháp luật miễn nghĩa vụ. |
| [retail_050](#retail_050) | Chưa trả lời | Guard dừng do chưa đóng chuỗi nguồn; chưa tách chuyển địa chỉ với chấm dứt chi nhánh. BộĐKKD chuyên đề còn thiếu trong danh mục. |

## Bằng chứng từng câu

### retail_001

Siêu thị bán cùng lúc thực phẩm tươi sống, thực phẩm đóng gói, đồ uống, hóa mỹ phẩm và đồ gia dụng. Làm sao xác định thuế suất GTGT cho từng mặt hàng?

**Tiêu chí:** Nêu cách phân loại và dữ kiện sản phẩm cần đối chiếu; không gán một thuế suất chung cho mọi SKU.

**Chấm:** Vấn đề căn cứ trọng yếu — Nêu các mức thông thường và gán phần lớn hàng10% nhưng bỏ chính sách giảm VAT đang thuộc kỳ hỏi. Không thể coi đây là hướng dẫn thuế suất hiện hành đầy đủ.

**Phản hồi đã lưu:**

Doanh nghiệp bán lẻ nhiều loại hàng hóa (siêu thị, tạp hóa) phải xác định thuế suất GTGT cho từng mặt hàng theo quy định: 
- Hàng hóa thuộc danh mục áp dụng thuế suất 5% (như nước sạch, một số sản phẩm nông nghiệp chưa chế biến, thiết bị y tế, sách, đồ chơi trẻ em...) thì áp dụng mức 5% [C1][C2][C4][C5]. 
- Các mặt hàng không thuộc diện 0% hoặc 5% thì áp dụng thuế suất 10% [C1]. 
- Nếu không xác định được thuế suất cho từng loại hàng hóa, doanh nghiệp phải tính và nộp thuế theo mức thuế suất cao nhất của hàng hóa kinh doanh [C1]. 
- Cụ thể: thực phẩm tươi sống (nếu là sản phẩm nông nghiệp chưa chế biến hoặc chỉ sơ chế thông thường) có thể áp dụng 5%; thực phẩm đóng gói, đồ uống, hóa mỹ phẩm, đồ gia dụng thường áp dụng 10% trừ trường hợp thuộc danh mục 5% hoặc không chịu thuế theo quy định riêng.

**Caveats đã trả:**

- Chỉ các mặt hàng thuộc danh mục 5% mới được áp dụng mức này, các mặt hàng khác áp dụng 10%.
- Một số mặt hàng đặc biệt có thể thuộc diện không chịu thuế hoặc thuế suất khác theo quy định riêng.

- [C1] 114/VBHN-VPQH — Điều 9: Cơ sở kinh doanh nhiều loại hàng hóa, dịch vụ có mức thuế suất thuế giá trị gia tăng khác nhau (bao gồm cả đối tượng không chịu thuế giá trị gia tăng) phải khai thuế giá trị gia tăng theo từng mức thuế suất quy định đối với từng loại hàng hóa, dịch vụ; nếu cơ sở kinh doanh không xác định theo từng mức thuế suất thì phải tính và nộp thuế theo mức thuế suất cao nhất của hàng hóa, dịch vụ mà cơ sở sản xuất, kinh doanh.
- [C2] 18/VBHN-BTC — Điều 19 > Khoản 1–2: Mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ quy định tại khoản 2 Điều 9 Luật Thuế giá trị gia tăng.
- [C4] 18/VBHN-BTC — Điều 19 > Khoản 7–9: Thiết bị y tế theo quy định của pháp luật về quản lý thiết bị y tế; thuốc phòng bệnh, chữa bệnh; dược chất, dược liệu là nguyên liệu sản xuất thuốc chữa bệnh, thuốc phòng bệnh.
- [C5] 18/VBHN-BTC — Điều 19 > Khoản 3–5: Sản phẩm cây trồng, rừng trồng (trừ gỗ, măng), chăn nuôi, thuỷ sản nuôi trồng, đánh bắt chưa chế biến thành các sản phẩm khác hoặc chỉ qua sơ chế thông thường, trừ sản phẩm quy định tại khoản 1 Điều 4 của Nghị định này.

**Bằng chứng/đối chiếu:** 114/VBHN-VPQH Điều9; 174/2025/NĐ-CP Điều1; vat_temporary

**Cần làm:** Buộc xét phương pháp tính, nhóm hàng và chính sách có thời hạn; không áp một mức chung cho SKU.

### retail_002

Nhà cung cấp ghi một mức thuế suất trên hóa đơn cho cả lô hàng có nhiều loại sản phẩm. Siêu thị cần xử lý thế nào?

**Tiêu chí:** Phân biệt kiểm tra đúng thuế suất và xử lý hóa đơn sai; không mặc định hóa đơn đã đúng chỉ vì nhà cung cấp lập.

**Chấm:** Chỉ hỏi thêm — Chỉ hỏi phương pháp thuế; chưa hướng dẫn kiểm tra thuế suất và xử lý hóa đơn sai. Có thể trả nguyên tắc rồi hỏi dữ kiện để áp cụ thể.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


**Bằng chứng/đối chiếu:** response.clarification; invoice_errors

**Cần làm:** Trả phần kiểm tra/điều chỉnh có nguồn; nếu hỏi thêm thì chỉ rõ cần thông tin nào của hóa đơn.

### retail_003

Khi mua hàng, hóa đơn ghi thuế GTGT đầu vào nhưng hàng được dùng một phần cho hoạt động không chịu thuế. Phần thuế được khấu trừ tính thế nào?

**Tiêu chí:** Giải thích điều kiện/phân bổ có nguồn, không khấu trừ toàn bộ khi chưa có căn cứ.

**Chấm:** Đạt sơ bộ — Trả đúng trọng tâm nguyên tắc hạch toán riêng và phân bổ phần đầu vào dùng đồng thời, có nguồn trực tiếp; không khấu trừ toàn bộ tùy ý.

**Phản hồi đã lưu:**

Trường hợp doanh nghiệp mua hàng hóa, dịch vụ mà một phần dùng cho hoạt động chịu thuế GTGT, một phần dùng cho hoạt động không chịu thuế GTGT thì chỉ được khấu trừ số thuế GTGT đầu vào của phần dùng cho hoạt động chịu thuế. Doanh nghiệp phải hạch toán riêng thuế GTGT đầu vào được khấu trừ và không được khấu trừ; nếu không hạch toán riêng được thì số thuế GTGT đầu vào được khấu trừ tính theo tỷ lệ (%) giữa doanh thu của hàng hóa, dịch vụ chịu thuế GTGT so với tổng doanh thu hàng hóa, dịch vụ bán ra trong kỳ tính thuế. [C3][C2]

- [C3] 114/VBHN-VPQH — Điều 14: Thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ sử dụng đồng thời cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế và không chịu thuế thì chỉ được khấu trừ số thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ sử dụng cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế giá trị gia tăng. Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ; trường hợp không hạch toán riêng được thì số thuế giá trị gia tăng đầu vào được khấu trừ tính theo tỷ lệ % giữa doanh thu của hàng hóa, dịch vụ chịu thuế giá trị gia tăng so với tổng doanh thu hàng hóa, dịch vụ bán ra;
- [C2] 18/VBHN-BTC — Điều 23 > Khoản 2 > Điểm a: Thuế giá trị gia tăng đầu vào của hàng hóa (bao gồm cả tài sản cố định), dịch vụ sử dụng đồng thời cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế và không chịu thuế thì chỉ được khấu trừ số thuế giá trị gia tăng đầu vào của hàng hóa, dịch vụ sử dụng cho sản xuất, kinh doanh hàng hóa, dịch vụ chịu thuế giá trị gia tăng. Cơ sở kinh doanh phải hạch toán riêng thuế giá trị gia tăng đầu vào được khấu trừ và không được khấu trừ; trường hợp không hạch toán riêng được thì số thuế giá trị gia tăng đầu vào được khấu trừ tính theo tỷ lệ % giữa doanh thu của hàng hóa, dịch vụ chịu thuế giá trị gia tăng so với tổng doanh thu hàng hóa, dịch vụ bán ra trong kỳ tính thuế.

**Bằng chứng/đối chiếu:** 114/VBHN-VPQH Điều14; 18/VBHN-BTC Điều23 Khoản2 Điểma

**Cần làm:** Giữ nguyên tắc; khi tính số cụ thể cần số liệu doanh thu và các ngoại lệ thực sự liên quan.

### retail_004

Siêu thị bán hàng giảm giá trực tiếp trên hóa đơn. Giá tính thuế GTGT là giá trước hay sau giảm?

**Tiêu chí:** Giải thích giá tính thuế và cách thể hiện khoản giảm đúng trường hợp.

**Chấm:** Đạt sơ bộ — Giải đáp trực tiếp giá sau chiết khấu chưa VAT, phù hợp đoạn trích về chiết khấu thương mại; chưa thấy mâu thuẫn trọng yếu trong phạm vi câu hỏi này.

**Phản hồi đã lưu:**

Trường hợp siêu thị bán hàng giảm giá trực tiếp trên hóa đơn (chiết khấu thương mại), giá tính thuế giá trị gia tăng là giá bán đã giảm (giá sau giảm), chưa có thuế giá trị gia tăng. [C3]

- [C3] 1802/CTH-QLDN3 — Toàn văn (phần 1/2): Trường hợp cơ sở kinh doanh áp dụng hình thức chiết khấu thương mại dành cho khách hàng (nếu có) thì giá tính thuế giá trị gia tăng là giá bán đã chiết khấu thương mại dành cho khách hàng chưa có thuế giá trị gia tăng.

**Bằng chứng/đối chiếu:** 1802/CTH-QLDN3 phần1/2

**Cần làm:** Ưu tiên kèm điều khoản quy phạm nền thay vì chỉ dựa công văn cho một doanh nghiệp.

### retail_005

Siêu thị phát hành phiếu mua hàng hoặc voucher cho khách. Khi nào phải tính thuế GTGT?

**Tiêu chí:** Phân biệt loại voucher và thời điểm cung cấp hàng; chỉ hỏi dữ kiện làm đổi cách áp dụng, không khẳng định một quy tắc cho mọi voucher.

**Chấm:** Vấn đề căn cứ trọng yếu — Dùng quy định hàng bán kèm phiếu mua hàng để kết luận cho mọi trường hợp phát hành voucher. Chưa phân biệt phiếu khuyến mại với voucher trả tiền trước/công cụ thanh toán.

**Phản hồi đã lưu:**

Khi siêu thị phát hành phiếu mua hàng hoặc voucher cho khách, giá trị của phiếu mua hàng không được tính vào giá tính thuế GTGT của hàng hóa, dịch vụ bán ra. Thuế GTGT chỉ phát sinh khi khách hàng sử dụng phiếu mua hàng để mua hàng hóa, dịch vụ chịu thuế, tại thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho khách hoặc thời điểm lập hóa đơn, không phân biệt đã thu tiền hay chưa [C1][C2].

- [C1] 114/VBHN-VPQH — Điều 8: Đối với hàng hóa là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua hoặc thời điểm lập hóa đơn, không phân biệt đã thu được tiền hay chưa thu được tiền;
- [C2] 18/VBHN-BTC — Điều 6: Bán hàng hóa, cung cấp dịch vụ có kèm theo phiếu mua hàng hoá, phiếu sử dụng dịch vụ thì giá tính thuế của hàng hóa, dịch vụ không bao gồm giá trị phiếu mua hàng hoá, phiếu sử dụng dịch vụ.

**Bằng chứng/đối chiếu:** 18/VBHN-BTC Điều6; 114/VBHN-VPQH Điều8

**Cần làm:** Xác định loại voucher, cách thu tiền và hàng/dịch vụ thực tế trước khi kết luận thời điểm thuế.

### retail_006

Chương trình mua 2 tặng 1 cần thể hiện trên hóa đơn và kê khai thuế thế nào?

**Tiêu chí:** Nêu điều kiện áp dụng quy định khuyến mại; không tự xác nhận chương trình đã đáp ứng điều kiện pháp luật.

**Chấm:** Đạt một phần — Có phần hóa đơn và phân bổ doanh thu kế toán, nhưng chưa trả rõ giá tính VAT/điều kiện khuyến mại. Hạch toán kế toán không thay được hướng dẫn kê khai VAT.

**Phản hồi đã lưu:**

Chương trình mua 2 tặng 1 (khuyến mại có điều kiện mua hàng) phải thể hiện rõ khoản khuyến mại trên hóa đơn [C1]. Doanh nghiệp được lập hóa đơn tổng hợp cho các giao dịch khuyến mại phát sinh trong tháng/quý, kèm bảng kê chi tiết, hoặc lập hóa đơn từng giao dịch nếu khách hàng yêu cầu [C2]. Về kế toán và kê khai thuế, doanh thu của hàng khuyến mại được phân bổ từ tổng số tiền thu được cho cả hàng hóa chính và hàng hóa khuyến mại; giá trị hàng khuyến mại ghi nhận vào giá vốn hàng bán [C5].

**Caveats đã trả:**

- Trường hợp khách hàng yêu cầu lập hóa đơn theo từng giao dịch thì người bán phải lập hóa đơn giao cho khách hàng theo quy định [C2].

- [C1] 254/2026/NĐ-CP — Phụ lục (phần 10/16): Trường hợp cơ sở kinh doanh áp dụng hình thức chiết khấu thương mại dành cho khách hàng hoặc khuyến mại theo quy định của pháp luật thì phải thể hiện rõ khoản chiết khấu thương mại, khuyến mại trên hóa đơn.
- [C2] 254/2026/NĐ-CP — Phụ lục (phần 8/16): Đối với hàng hóa, dịch vụ khuyến mại theo quy định của pháp luật về thương mại; hàng hóa, dịch vụ cho, biếu, tặng phù hợp với quy định của pháp luật, doanh nghiệp được lập hóa đơn tổng hợp cho các giao dịch phát sinh trong tháng, quý phù hợp với kỳ khai thuế giá trị gia tăng của tổ chức, cá nhân bán hàng hóa.
- [C5] 99/2025/TT-BTC — Phụ lục II (phần 156/730): - Ghi nhận doanh thu của hàng khuyến mại trên cơ sở phân bổ số tiền thu được cho cả hàng hóa chính được bán và hàng hóa khuyến mại, quảng cáo, ghi:

**Bằng chứng/đối chiếu:** 254/2026/NĐ-CP Phụlục8/16,10/16; 99/2025/TT-BTC PhụlụcII156/730; promotion_vat

**Cần làm:** Tách hóa đơn, VAT và kế toán; nêu điều kiện chương trình phù hợp pháp luật thương mại.

### retail_007

Khách trả lại hàng đã mua ở tháng trước. Siêu thị và nhà cung cấp cần điều chỉnh hóa đơn, kê khai ra sao?

**Tiêu chí:** Phân biệt siêu thị nhận hàng khách trả và siêu thị trả nhà cung cấp; không ghép hai giao dịch thành một thủ tục.

**Chấm:** Vấn đề căn cứ trọng yếu — Lấy công văn3514 để cho cả hai bên kê khai tại kỳ lập điều chỉnh, trong khi TT91 hiện có phân biệt kỳ người bán phát sinh và kỳ người mua nhận. Chưa tách giao dịch khách trả siêu thị với siêu thị trả nhà cung cấp.

**Phản hồi đã lưu:**

Khi khách trả lại hàng đã mua ở tháng trước, siêu thị (người bán) lập hóa đơn điều chỉnh cho phần hàng hóa bị trả lại, trừ trường hợp hai bên có thỏa thuận để người mua lập hóa đơn trả lại hàng thì người mua lập hóa đơn điện tử giao cho người bán. Cả người bán và người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hóa và xuất trình khi cơ quan thuế yêu cầu [C1][C3]. Việc kê khai điều chỉnh doanh thu, thuế đầu ra, đầu vào được thực hiện tại kỳ lập hóa đơn điều chỉnh [C2].

- [C1] 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 1/2): Trường hợp người mua trả lại toàn bộ hoặc một phần hàng hóa (bao gồm cả trường hợp đổi hàng làm thay đổi giá trị của hàng hóa đã mua) thì người bán lập hóa đơn điều chỉnh, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán; người bán, người mua thực hiện nghĩa vụ thuế theo quy định khi bán hàng hóa;
- [C3] 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 2/2): người bán, người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hoá, dịch vụ và phải xuất trình khi cơ quan thuế hoặc cơ quan nhà nước có thẩm quyền yêu cầu;
- [C2] 3514/CT-CS — Toàn văn (phần 2/2): Căn cứ vào hóa đơn điều chỉnh, bên bán và bên mua kê khai điều chỉnh doanh thu mua, bán, thuế đầu ra, đầu vào tại kỳ lập hóa đơn điều chỉnh.

**Bằng chứng/đối chiếu:** 3514/CT-CS phần2/2; 91/2026/TT-BTC Điều10 Khoản6–7

**Cần làm:** Ưu tiên quy định hiện hành và làm rõ vai trò từng bên; giữ riêng hai giao dịch.

### retail_008

Hàng thực phẩm hết hạn hoặc hư hỏng phải tiêu hủy. Có phải điều chỉnh thuế GTGT đầu vào đã khấu trừ không?

**Tiêu chí:** Kiểm tra điều kiện chứng minh tổn thất/tiêu hủy và phân biệt khấu trừ VAT với chi phí TNDN.

**Chấm:** Chỉ hỏi thêm — Hỏi mục đích sử dụng chung chung dù đã biết hàng thực phẩm kinh doanh bị hủy; chưa trả nguyên tắc VAT hay hỏi đúng phần tổn thất/bồi thường cần xác nhận.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?


**Bằng chứng/đối chiếu:** response.clarification; vat_inventory_loss

**Cần làm:** Dùng nguồn tổn thất hiện có, hỏi đúng dữ kiện quyết định nếu cần.

### retail_009

Hàng mẫu, hàng dùng thử phát miễn phí có phải tính thuế GTGT đầu ra không?

**Tiêu chí:** Xác định đúng trường hợp hàng mẫu/khuyến mại; không suy miễn thuế chỉ từ việc không thu tiền.

**Chấm:** Chưa trả lời — Guard báo chưa đóng được ngữ cảnh sửa đổi. Không có câu trả lời để chấm nội dung; chưa đủ bằng chứng nói DB không có quy định hàng mẫu.

**Phản hồi đã lưu:**

Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.

**Caveats đã trả:**

- Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý.


**Bằng chứng/đối chiếu:** response.answer; promotion_vat

**Cần làm:** Rà chuỗi nguồn/sửa đổi và điều kiện hàng mẫu, khuyến mại; không bỏ guard.

### retail_010

Siêu thị bán hàng qua ứng dụng giao hàng và bị trừ phí nền tảng. Doanh thu tính thuế GTGT ghi nhận theo số nào?

**Tiêu chí:** Tách giá bán với phí nền tảng; không đồng nhất tiền thực nhận với doanh thu tính thuế.

**Chấm:** Vấn đề căn cứ trọng yếu — Câu hỏi doanh thu tính VAT nhưng quote được chọn là Điều8 LuậtTNDN trong công văn4565. Quote có thật không chứng minh kết luận VAT.

**Phản hồi đã lưu:**

Đối với doanh nghiệp bán lẻ (siêu thị) bán hàng qua ứng dụng giao hàng, doanh thu tính thuế giá trị gia tăng (GTGT) là toàn bộ số tiền bán hàng hóa mà doanh nghiệp được hưởng, không bao gồm các khoản thu hộ nếu có đầy đủ hồ sơ chứng minh là thu hộ, nộp hộ. Nếu khoản phí nền tảng là khoản doanh nghiệp phải trả cho nền tảng giao hàng (không phải thu hộ, nộp hộ), doanh thu tính thuế GTGT là tổng giá trị hàng hóa bán ra (giá bán cho khách hàng), không trừ đi phí nền tảng. [C3]

**Caveats đã trả:**

- Nếu khoản thu hộ, nộp hộ có đầy đủ hồ sơ chứng từ chứng minh là thu hộ, nộp hộ theo yêu cầu của khách hàng và cơ quan tiếp nhận thì không tính vào doanh thu tính thuế.

- [C3] 4565/CT-CS — Toàn văn (phần 2/3): Tại Điều 8 Luật Thuế thu nhập doanh nghiệp số 67/2025/QH15 quy định doanh thu là toàn bộ tiền bán hàng, tiền gia công, tiền cung cấp dịch vụ và các khoản thu khác mà doanh nghiệp được hưởng.

**Bằng chứng/đối chiếu:** 4565/CT-CS phần2/3

**Cần làm:** Dẫn đúng giá tính VAT và hợp đồng nền tảng/thu hộ; tách VAT khỏi doanh thuTNDN.

### retail_011

Doanh nghiệp mua xe 7 chỗ giá 2 tỷ đồng để phục vụ quản lý siêu thị. Thuế GTGT đầu vào được khấu trừ đến mức nào?

**Tiêu chí:** Giữ mục đích quản lý đã xác nhận; xác định hạn mức/điều kiện đúng nguồn và hỏi giá chưa thuế nếu thực sự cần tính số tiền.

**Chấm:** Đạt sơ bộ — Giữ mục đích xe phục vụ quản lý, trả hạn mức trị giá1,6tỷ trướcVAT đúng nguồn; không tự tính số tiền khi giá2tỷ chưa xác định có thuế.

**Phản hồi đã lưu:**

Doanh nghiệp mua ô tô chở người từ 09 chỗ ngồi trở xuống (như xe 7 chỗ) có trị giá vượt trên 1,6 tỷ đồng (giá chưa có thuế GTGT) để phục vụ quản lý siêu thị thì chỉ được khấu trừ thuế GTGT đầu vào tương ứng với phần trị giá đến 1,6 tỷ đồng [C1].

- [C1] 18/VBHN-BTC — Điều 24: Đối với tài sản cố định là ô tô chở người từ 09 chỗ ngồi trở xuống (trừ ô tô sử dụng vào kinh doanh vận chuyển hàng hóa, hành khách, kinh doanh du lịch, khách sạn; ô tô dùng để làm mẫu và lái thử cho kinh doanh ô tô) có trị giá vượt trên 1,6 tỷ đồng (giá chưa có thuế giá trị gia tăng) thì số thuế giá trị gia tăng đầu vào được khấu trừ tương ứng với phần trị giá đến 1,6 tỷ đồng.

**Bằng chứng/đối chiếu:** 18/VBHN-BTC Điều24

**Cần làm:** Nếu cần số thuế cụ thể, bổ sung giá chưa thuế và thuế suất trên hóa đơn.

### retail_012

Siêu thị có quầy cho thuê mặt bằng và hoạt động bán lẻ. Có cần phân bổ thuế GTGT đầu vào dùng chung không?

**Tiêu chí:** Không suy hoạt động cho thuê là không chịu thuế; giải thích khi nào phải phân bổ theo các hoạt động thực tế.

**Chấm:** Chỉ hỏi thêm — Chưa trả điều kiện phải phân bổ; hỏi lại mục đích chung dù đã có hoạt động thuê mặt bằng/bán lẻ. Không được tự xem cho thuê là không chịuVAT.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Hàng hóa hoặc tài sản được sử dụng vào mục đích gì?


**Bằng chứng/đối chiếu:** response.clarification; 18/VBHN-BTC Điều23

**Cần làm:** Giải thích nguyên tắc theo hoạt động chịu/không chịuVAT rồi hỏi tình trạng cụ thể nếu cần.

### retail_013

Khách mua hàng tại quầy không yêu cầu hóa đơn. Siêu thị có phải xuất hóa đơn không?

**Tiêu chí:** Trả lời nghĩa vụ lập hóa đơn bán lẻ theo kỳ hiện hành, có trích dẫn.

**Chấm:** Đạt sơ bộ — Trả rõ phải lập hóa đơn dù khách không yêu cầu, có nguồn và ngoại lệ dẫn chiếu; phù hợp yêu cầu chính của câu hỏi.

**Phản hồi đã lưu:**

Doanh nghiệp siêu thị bán lẻ nhiều loại hàng hóa/tạp hóa khi bán hàng hóa tại quầy, dù khách hàng không yêu cầu hóa đơn, vẫn phải lập hóa đơn điện tử và giao cho khách hàng, trừ các trường hợp không phải sử dụng hóa đơn điện tử quy định tại Điều 7 Nghị định số 254/2026/NĐ-CP. [C1] Ngoài ra, người nộp thuế khi bán hàng hóa, cung cấp dịch vụ có trách nhiệm phải lập hóa đơn để giao cho người mua không phân biệt giá trị từng lần bán hàng hóa, cung cấp dịch vụ. [C2]

**Caveats đã trả:**

- Trừ các trường hợp không phải sử dụng hóa đơn điện tử quy định tại Điều 7 Nghị định số 254/2026/NĐ-CP.

- [C1] 6845/CT-QLNT — Toàn văn (phần 2/2): tổ chức, hộ kinh doanh, cá nhân kinh doanh khi bán hàng hóa, cung cấp dịch vụ phải lập hóa đơn điện tử và giao cho khách hàng, trừ các trường hợp không phải sử dụng hóa đơn điện tử quy định tại Điều 7 Nghị định số 254/2026/NĐ-CP.
- [C2] 3082/CT-PC — Toàn văn (phần 2/2): người nộp thuế khi bán hàng hóa, cung cấp dịch vụ có trách nhiệm phải lập hóa đơn để giao cho người mua không phân biệt giá trị từng lần bán hàng hóa, cung cấp dịch vụ.

**Bằng chứng/đối chiếu:** 6845/CT-QLNT phần2/2; 3082/CT-PC phần2/2

**Cần làm:** Bổ sung điều khoản nền củaNĐ254 khi chốt bộ nguồn chuẩn.

### retail_014

Siêu thị có nhiều quầy thu ngân và lượng giao dịch lớn. Có thể dùng hóa đơn điện tử khởi tạo từ máy tính tiền không?

**Tiêu chí:** Nêu đối tượng và điều kiện sử dụng, không mặc định chỉ hộ kinh doanh mới được dùng.

**Chấm:** Đạt sơ bộ — Xác định doanh nghiệp siêu thị thuộc nhóm sử dụng hóa đơn từ máy tính tiền, không giới hạn ở hộ; có nêu nhánh đã đăng ký hình thức hóa đơn khác.

**Phản hồi đã lưu:**

Doanh nghiệp là siêu thị bán lẻ nhiều loại hàng hóa, có thể sử dụng hóa đơn điện tử khởi tạo từ máy tính tiền khi bán hàng hóa trực tiếp đến người tiêu dùng. [C1]

**Caveats đã trả:**

- Trường hợp doanh nghiệp đã đăng ký sử dụng hóa đơn điện tử theo quy định tại điểm a, điểm b khoản này thì không bắt buộc đăng ký sử dụng hóa đơn điện tử từ máy tính tiền.

- [C1] 254/2026/NĐ-CP — Điều 6 > Khoản 1 > Điểm c–d: Tổ chức kinh tế, hộ kinh doanh, cá nhân kinh doanh có hoạt động bán hàng hóa, cung cấp dịch vụ, trong đó có bán hàng hóa, cung cấp dịch vụ trực tiếp đến người tiêu dùng (trung tâm thương mại; siêu thị; bán lẻ (trừ ô tô, mô tô, xe máy và xe có động cơ khác); ăn uống; nhà hàng; khách sạn; dịch vụ vận tải hành khách, dịch vụ hỗ trợ trực tiếp cho vận tải đường bộ, dịch vụ nghệ thuật, vui chơi, giải trí, hoạt động chiếu phim, dịch vụ phục vụ cá nhân khác theo quy định về Hệ thống ngành kinh tế Việt Nam) sử dụng hóa đơn điện tử từ máy tính tiền.

**Bằng chứng/đối chiếu:** 254/2026/NĐ-CP Điều6 Khoản1 Điểmc–d

**Cần làm:** Khi triển khai thực tế cần hướng dẫn đăng ký/kết nối riêng, không hứa POS hiện tại đã đáp ứng.

### retail_015

Một khách mua nhiều mặt hàng có các mức thuế suất khác nhau. Hóa đơn cần thể hiện chi tiết ra sao?

**Tiêu chí:** Phân biệt từng nhóm thuế suất/mặt hàng; không tính bình quân thuế suất tùy ý.

**Chấm:** Đạt sơ bộ — Nêu chi tiết mặt hàng và tiền thuế theo từng mức, không gộp thành thuế suất bình quân tùy ý; nguồn trực tiếp phù hợp.

**Phản hồi đã lưu:**

Khi khách mua nhiều mặt hàng có các mức thuế suất khác nhau, hóa đơn phải thể hiện tên, đơn vị tính, số lượng, đơn giá của từng mặt hàng; thành tiền chưa có thuế giá trị gia tăng, thuế suất thuế giá trị gia tăng, tổng số tiền thuế giá trị gia tăng theo từng loại thuế suất, tổng cộng tiền thuế giá trị gia tăng, tổng tiền thanh toán đã có thuế giá trị gia tăng. Thuế suất thuế giá trị gia tăng phải thể hiện tương ứng với từng loại hàng hóa, dịch vụ theo quy định của pháp luật về thuế giá trị gia tăng. [C2][C1]

- [C2] 254/2026/NĐ-CP — Điều 10: đ) Tên, đơn vị tính, số lượng, đơn giá hàng hóa, dịch vụ; thành tiền chưa có thuế giá trị gia tăng, thuế suất thuế giá trị gia tăng, tổng số tiền thuế giá trị gia tăng theo từng loại thuế suất, tổng cộng tiền thuế giá trị gia tăng, tổng tiền thanh toán đã có thuế giá trị gia tăng;
- [C1] 254/2026/NĐ-CP — Phụ lục (phần 9/16): b) Thuế suất thuế giá trị gia tăng: Thuế suất thuế giá trị gia tăng thể hiện trên hóa đơn là thuế suất thuế giá trị gia tăng tương ứng với từng loại hàng hóa, dịch vụ theo quy định của pháp luật về thuế giá trị gia tăng;

**Bằng chứng/đối chiếu:** 254/2026/NĐ-CP Điều10; 254/2026/NĐ-CP Phụlục9/16

**Cần làm:** Giữ nguyên tắc này khi nối với danh mụcSKU.

### retail_016

Cuối ngày phát hiện hóa đơn bán lẻ ghi sai mã hàng nhưng đúng số tiền. Cần xử lý hóa đơn thế nào?

**Tiêu chí:** Phân biệt thông tin sai bắt buộc/không bắt buộc và đúng thủ tục tương ứng; không tự hủy hóa đơn.

**Chấm:** Chưa trả lời — Bản lưu có quotes_failed1 sau retry; chưa có câu trả lời nội dung. Các nguồn xử lý sai sót vẫn có trong kho.

**Phản hồi đã lưu:**

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Caveats đã trả:**

- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.


**Bằng chứng/đối chiếu:** response.citation_check; invoice_errors

**Cần làm:** Rà loại thông tin sai và thử lại sau khi ổn định trích dẫn, không kết luận thiếuDB.

### retail_017

Khách đổi sản phẩm khác giá trị sau khi đã xuất hóa đơn. Siêu thị cần lập hóa đơn điều chỉnh hay hóa đơn mới?

**Tiêu chí:** Làm rõ giao dịch trả hàng/đổi hàng nếu cần; nêu thủ tục có nguồn thay vì chọn tùy ý.

**Chấm:** Đạt sơ bộ — Trả nhánh đổi hàng làm thay đổi giá trị, quy tắc hóa đơn điều chỉnh/thỏa thuận người mua và kỳ kê khai phân biệt hai bên; có nguồn phù hợp.

**Phản hồi đã lưu:**

Trường hợp khách đổi sản phẩm làm thay đổi giá trị hàng hóa đã mua sau khi đã xuất hóa đơn, siêu thị (người bán) lập hóa đơn điều chỉnh. Tuy nhiên, nếu các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán. Người bán, người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hóa và xuất trình khi cơ quan thuế yêu cầu. Việc kê khai hóa đơn điều chỉnh thực hiện vào kỳ phát sinh hóa đơn điều chỉnh đối với người bán, và vào kỳ nhận được hóa đơn điều chỉnh đối với người mua. [C1][C2][C3]

- [C1] 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 1/2): Trường hợp người mua trả lại toàn bộ hoặc một phần hàng hóa (bao gồm cả trường hợp đổi hàng làm thay đổi giá trị của hàng hóa đã mua) thì người bán lập hóa đơn điều chỉnh, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán; người bán, người mua thực hiện nghĩa vụ thuế theo quy định khi bán hàng hóa;
- [C2] 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 2/2): Đối với các trường hợp quy định tại điểm c.1, điểm c.2, điểm c.3 khoản 5 Điều này, người bán, người mua phải có đầy đủ hồ sơ, chứng từ liên quan đến việc trả lại hàng hoá, dịch vụ và phải xuất trình khi cơ quan thuế hoặc cơ quan nhà nước có thẩm quyền yêu cầu;
- [C3] 91/2026/TT-BTC — Điều 10 > Khoản 6–7: Hóa đơn điều chỉnh đối với trường hợp quy định tại khoản 5 Điều này thì người bán kê khai vào kỳ phát sinh hóa đơn điều chỉnh, người mua kê khai vào kỳ nhận được hóa đơn điều chỉnh.

**Bằng chứng/đối chiếu:** 91/2026/TT-BTC Điều10 Khoản5 Điểmc; 91/2026/TT-BTC Điều10 Khoản6–7

**Cần làm:** Giữ tách vai trò bán/mua và yêu cầu chứng từ trả hàng.

### retail_018

Khách trả hàng một phần, nhưng không còn hóa đơn giấy. Siêu thị có thể tra cứu và xử lý hóa đơn điện tử thế nào?

**Tiêu chí:** Tách việc tra chứng từ hợp pháp và chức năng phần mềm; không hứa Platform có tính năng chưa xác minh.

**Chấm:** Đạt một phần — Phần điều chỉnh trả hàng có nguồn; phần quyền tra cứu của siêu thị lại dựa đoạn nói cơ quan có thẩm quyền tra cứu. Chưa chứng minh đúng kênh và quyền truy cập của người bán.

**Phản hồi đã lưu:**

Khi khách trả lại một phần hàng hóa, siêu thị (doanh nghiệp) xử lý hóa đơn điện tử như sau: Người bán lập hóa đơn điều chỉnh cho phần hàng hóa bị trả lại, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán [C1]. Việc tra cứu hóa đơn điện tử không cần hóa đơn giấy, siêu thị có thể tra cứu thông tin hóa đơn điện tử trên hệ thống thông tin quản lý thuế hoặc qua các kênh do cơ quan thuế cung cấp [C3][C4].

- [C1] 91/2026/TT-BTC — Điều 10 > Khoản 5 > Điểm c (phần 1/2): Trường hợp người mua trả lại toàn bộ hoặc một phần hàng hóa (bao gồm cả trường hợp đổi hàng làm thay đổi giá trị của hàng hóa đã mua) thì người bán lập hóa đơn điều chỉnh, trừ trường hợp các bên có thỏa thuận về việc người mua lập hóa đơn khi trả lại hàng hóa thì người mua lập hóa đơn điện tử giao cho người bán;
- [C3] 91/2026/TT-BTC — Điều 21: Nội dung thông tin hóa đơn điện tử được cung cấp là các nội dung của hóa đơn điện tử theo quy định tại Điều 10 Nghị định số 254/2026/NĐ-CP và tình trạng hóa đơn điện tử.
- [C4] 254/2026/NĐ-CP — Điều 35: Khi kiểm tra hàng hóa lưu thông trên thị trường, đối với trường hợp sử dụng hóa đơn điện tử, cơ quan nhà nước, người có thẩm quyền truy cập Hệ thống thông tin quản lý thuế để tra cứu thông tin về hóa đơn điện tử phục vụ yêu cầu quản lý, không yêu cầu cung cấp hóa đơn giấy.

**Bằng chứng/đối chiếu:** 91/2026/TT-BTC Điều21; 254/2026/NĐ-CP Điều35

**Cần làm:** Dẫn đúng quyền/kênh tra cứu người bán, tách khỏi quyền cơ quan nhà nước và tính năngPlatform.

### retail_019

Hệ thống POS mất kết nối internet trong vài giờ. Siêu thị cần xử lý hóa đơn trong thời gian gián đoạn ra sao?

**Tiêu chí:** Dẫn đúng quy định xử lý sự cố, không tự đặt thời hạn hoặc hướng dẫn lùi ngày hóa đơn.

**Chấm:** Chưa trả lời — Intent lưu làsystem_action rồi trả không có hướng dẫn thao tác. Câu hỏi còn có nội dung tuân thủ hóa đơn cần xét như câu hỏi thuế.

**Phản hồi đã lưu:**

Chưa tìm thấy hướng dẫn thao tác phù hợp trong tài liệu hướng dẫn sử dụng.


**Bằng chứng/đối chiếu:** response.intent; invoice_incident; 254/2026/NĐ-CP Điều14

**Cần làm:** Sửa phân luồng và đối chiếu đúng loại sự cố POS/kết nối; nguồn sự cố hóa đơn đã có.

### retail_020

Siêu thị bán hàng qua website và giao hàng thu tiền hộ. Thời điểm lập hóa đơn là khi nào?

**Tiêu chí:** Phân biệt giao hàng/chuyển quyền với thu tiền hộ; không chỉ căn cứ thời điểm nền tảng trả tiền.

**Chấm:** Đạt sơ bộ — Trả mốc chuyển quyền hàng hóa, không dùng ngày nền tảng trả tiềnCOD làm mốc duy nhất; có trích nguồn trực tiếp.

**Phản hồi đã lưu:**

Thời điểm lập hóa đơn đối với bán hàng hóa (bao gồm cả bán qua website và giao hàng thu tiền hộ) là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua, không phân biệt đã thu được tiền hay chưa thu được tiền. [C1]

- [C1] 254/2026/NĐ-CP — Điều 9 > Khoản 1–3: Thời điểm lập hóa đơn đối với bán hàng hóa (bao gồm cả bán, chuyển nhượng tài sản công và bán hàng dự trữ quốc gia) là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua, không phân biệt đã thu được tiền hay chưa thu được tiền.

**Bằng chứng/đối chiếu:** 254/2026/NĐ-CP Điều9 Khoản1–3

**Cần làm:** Nếu có giao dịch đặc thù thì xét riêng theo nguồn tương ứng.

### retail_021

Khách yêu cầu xuất hóa đơn công ty sau khi đã thanh toán tại quầy. Siêu thị cần thu thập thông tin gì?

**Tiêu chí:** Trả lời thông tin người mua và xử lý chứng từ đã lập có căn cứ, không mặc định được bỏ qua thời điểm lập.

**Chấm:** Đạt một phần — Có liệt kê thông tin hóa đơn nhưng quoteC2 là thông tin người bán; chưa xử lý tình trạng hóa đơn đã lập/thời điểm sau thanh toán. NguồnC3 nêu hạn chế hóa đơn thiếu người mua, chưa đủ cho toàn bộ thủ tục.

**Phản hồi đã lưu:**

Khi khách yêu cầu xuất hóa đơn công ty sau khi đã thanh toán tại quầy, siêu thị cần thu thập các thông tin sau để lập hóa đơn hợp lệ: tên, địa chỉ, mã số thuế của người mua (công ty); tên, địa chỉ, mã số thuế của người bán (siêu thị); tên hàng hóa, đơn vị tính, số lượng, đơn giá, thành tiền, thuế suất, tiền thuế và tổng tiền thanh toán. Các thông tin này phải được thể hiện đầy đủ trên hóa đơn theo quy định. [C2][C3]

- [C2] 254/2026/NĐ-CP — Phụ lục (phần 2/16): Trên hóa đơn phải thể hiện tên, địa chỉ, mã số thuế của người bán theo đúng tên, địa chỉ, mã số thuế ghi tại giấy chứng nhận đăng ký doanh nghiệp, giấy chứng nhận đăng ký hoạt động chi nhánh, giấy chứng nhận đăng ký hộ kinh doanh, giấy chứng nhận đăng ký thuế, thông báo mã số thuế, giấy chứng nhận đăng ký đầu tư, giấy chứng nhận đăng ký hợp tác xã.
- [C3] 254/2026/NĐ-CP — Phụ lục (phần 5/16): Hóa đơn không có thông tin người mua hoặc hóa đơn xuất cho người tiêu dùng thì không có giá trị để tổ chức kinh tế, cơ quan, tổ chức khác, hộ kinh doanh, cá nhân kinh doanh sử dụng vào mục đích hạch toán chi phí hoặc quyết toán thuế theo quy định pháp luật về thuế.

**Bằng chứng/đối chiếu:** 254/2026/NĐ-CP Phụlục2/16,5/16

**Cần làm:** Tách thông tin người mua công ty và thủ tục nếu đã có hóa đơn, dùng nguồn đúng từng nội dung.

### retail_022

Hóa đơn đầu vào của nhà cung cấp có mã số thuế hoặc tên hàng sai. Siêu thị cần yêu cầu điều chỉnh trước khi kê khai không?

**Tiêu chí:** Phân biệt loại sai sót và điều kiện chứng từ/khấu trừ, không khẳng định mọi sai sót đều cùng thủ tục.

**Chấm:** Chưa trả lời — Quote lưu không lỗi nhưng support_checkedfalse/support_errortrue; lỗi kiểm chứng không đồng nghĩa thiếu nguồn hoặc quote giả như thông báo chung.

**Phản hồi đã lưu:**

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Caveats đã trả:**

- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.


**Bằng chứng/đối chiếu:** response.citation_check; invoice_errors

**Cần làm:** Phân biệt lỗi checker với thiếu nguồn, rồi kiểm tra nhánh saiMST/tên hàng.

### retail_023

Siêu thị tính giá vốn hàng bán theo phương pháp bình quân. Hồ sơ nào cần lưu để chứng minh giá vốn?

**Tiêu chí:** Truy hồi cả phương pháp tính giá và chứng từ/sổ theo dõi; phân biệt tài liệu bắt buộc với hồ sơ hỗ trợ đối chiếu; không hỏi lại loại hình doanh nghiệp.

**Chấm:** Chưa trả lời — Bản50v5 bị lỗiquote và chưa trả lời. Không thay điểm này bằng kết quảv7; kho có hướng dẫn chứng từ/biểu mẫu liên quan cần rà tiếp.

**Phản hồi đã lưu:**

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.


**Bằng chứng/đối chiếu:** response.citation_check; inventory_records; RETAIL023_RECORDS_PRESENCE_20261026.json

**Cần làm:** Nối phương pháp bình quân với chứng từ, sổ, dữ liệu tính giá theo đúng chế độ; phân biệt bộ hồ sơ hỗ trợ và nghĩa vụ bắt buộc.

### retail_024

Hàng hóa hết hạn bị tiêu hủy. Hồ sơ cần có để tính khoản tổn thất vào chi phí được trừ là gì?

**Tiêu chí:** Dẫn đúng điều kiện, thành phần hồ sơ và phần tổn thất được bồi thường nếu làm đổi kết luận.

**Chấm:** Đạt một phần — Checklist phần chi phí hủy có căn cứTT20, nhưng chưa phân biệt rõ chi phí hủy với giá trị tổn thất và phần được bồi thường khi kết luận tính chi phí được trừ.

**Phản hồi đã lưu:**

Đối với doanh nghiệp siêu thị bán lẻ, khi tiêu hủy hàng hóa hết hạn sử dụng, hồ sơ để tính khoản tổn thất vào chi phí được trừ gồm: (1) Quyết định của người có thẩm quyền tại doanh nghiệp về việc hủy hàng hóa; (2) Biên bản kiểm kê giá trị hàng hóa do doanh nghiệp lập, ghi rõ nguyên nhân, chủng loại, số lượng, giá trị, phương án xử lý đối với hàng hóa, có xác nhận, ký và chịu trách nhiệm của đại diện hợp pháp doanh nghiệp; (3) Quyết định thành lập Hội đồng xử lý việc tiêu hủy hàng hóa; (4) Quyết định xử lý của Hội đồng xử lý; (5) Hóa đơn, chứng từ theo quy định. [C1]

- [C1] 20/2026/TT-BTC — Điều 3 > Khoản 9 > Điểm e, g: Đối với chi phí hủy hàng tồn kho hư hỏng do thay đổi quá trình sinh hóa tự nhiên, hàng lạc hậu mốt, lạc hậu kỹ thuật, lỗi thời, hàng hết hạn sử dụng, hàng không còn giá trị sử dụng, hàng không đủ điều kiện lưu thông trên thị trường do quy định của các luật chuyên ngành; chi phí hủy nguyên liệu, vật tư, linh kiện không còn nhu cầu sử dụng, hồ sơ gồm: Quyết định của người có thẩm quyền tại doanh nghiệp về việc hủy hàng hóa, nguyên liệu, vật tư, linh kiện; biên bản kiểm kê giá trị hàng hóa, nguyên liệu, vật tư, linh kiện do doanh nghiệp lập, trong đó ghi rõ nguyên nhân, chủng loại, số lượng, giá trị, phương án xử lý đối với hàng hóa, nguyên liệu, vật tư, linh kiện nêu trên do đại diện hợp pháp của doanh nghiệp xác nhận, ký và chịu trách nhiệm; quyết định thành lập Hội đồng xử lý việc tiêu hủy hàng hóa, nguyên liệu, vật tư, linh kiện; quyết định xử lý của Hội đồng xử lý;

**Bằng chứng/đối chiếu:** 20/2026/TT-BTC Điều3 Khoản9 Điểmg; cit_inventory_loss

**Cần làm:** Tách từng khoản tổn thất/chi phí xử lý, điều kiện và hồ sơ tương ứng; xét bồi thường khi liên quan.

### retail_025

Hàng bị mất do trộm cắp hoặc chênh lệch kiểm kê. Khoản thiếu hụt có được tính vào chi phí được trừ không?

**Tiêu chí:** Không suy mọi thiếu hụt được trừ; phân biệt nguyên nhân, bồi thường và hồ sơ chứng minh.

**Chấm:** Vấn đề căn cứ trọng yếu — Suy mọi trộm cắp/chênh lệch kiểm kê chỉ được trừ nếu bất khả kháng từ một nhánh tổn thất; thiếu căn cứ cho kết luận loại trừ toàn bộ nhánh khác và bỏ phần tổn thất không được bồi thường nêu ngay trong nguồn.

**Phản hồi đã lưu:**

Phần giá trị tổn thất do trộm cắp hoặc chênh lệch kiểm kê chỉ được tính vào chi phí được trừ nếu thuộc trường hợp bất khả kháng theo quy định của pháp luật quản lý thuế và đáp ứng đủ điều kiện về hồ sơ, chứng từ. Doanh nghiệp phải xác định rõ nguyên nhân tổn thất, trách nhiệm của tổ chức, cá nhân về những tổn thất, lập biên bản kiểm kê, bảng kê xuất nhập tồn và các hồ sơ liên quan. Nếu không thuộc trường hợp bất khả kháng hoặc không đủ hồ sơ, khoản thiếu hụt này không được tính vào chi phí được trừ. [C1][C4]

**Caveats đã trả:**

- Chỉ áp dụng nếu tổn thất do trộm cắp hoặc chênh lệch kiểm kê được xác định là bất khả kháng theo pháp luật quản lý thuế.
- Phải có đầy đủ hồ sơ, chứng từ theo quy định.

- [C1] 19/VBHN-BTC — Điều 9 > Khoản 2 > Điểm e, g, h: Việc xác định trường hợp bất khả kháng khác làm cơ sở xác định phần giá trị tổn thất được trừ quy định tại điểm này gồm thảm họa, hỏa hoạn, tai nạn bất ngờ và các trường hợp khác thực hiện theo quy định của pháp luật quản lý thuế;
- [C4] 20/2026/TT-BTC — Điều 3 > Khoản 6–8: Biên bản kiểm kê giá trị tài sản, hàng hóa bị tổn thất do doanh nghiệp lập, trong đó phải xác định rõ giá trị tài sản, hàng hóa bị tổn thất, nguyên nhân tổn thất, trách nhiệm của tổ chức, cá nhân về những tổn thất, chủng loại, số lượng, đơn giá, giá trị tài sản, hàng hóa có thể thu hồi được (nếu có);

**Bằng chứng/đối chiếu:** 19/VBHN-BTC Điều9 Khoản2 Điểmg; 20/2026/TT-BTC Điều3 Khoản7

**Cần làm:** Làm rõ nguyên nhân, trách nhiệm, khoản bồi thường và căn cứ riêng; không khái quát một nhánh thành quy tắc loại trừ tất cả.

### retail_026

Siêu thị trích lập dự phòng giảm giá hàng tồn kho. Điều kiện và hồ sơ áp dụng thế nào?

**Tiêu chí:** Phân biệt hạch toán dự phòng với điều kiện chi phí tính thuế; báo thiếu căn cứ nếu chưa có văn bản chuyên đề cần thiết.

**Chấm:** Đạt một phần — Nêu đúng nguyên tắc tuân thủ pháp luật dự phòng và thừa nhận giới hạn, nhưng chưa trả điều kiện/hồ sơ cụ thể như yêu cầu.

**Phản hồi đã lưu:**

Doanh nghiệp chỉ được tính vào chi phí được trừ đối với khoản trích lập dự phòng giảm giá hàng tồn kho nếu việc trích lập và sử dụng dự phòng thực hiện đúng quy định của pháp luật về trích lập dự phòng [C1]. Nếu trích lập và sử dụng không đúng quy định thì khoản chi này không được trừ khi xác định thu nhập chịu thuế [C1]. Hiện tại, các nguồn được cung cấp không quy định cụ thể về thành phần hồ sơ bắt buộc đối với khoản trích lập dự phòng giảm giá hàng tồn kho, chỉ yêu cầu tuân thủ quy định pháp luật về trích lập dự phòng.

**Caveats đã trả:**

- Chỉ được trừ nếu trích lập và sử dụng dự phòng đúng quy định pháp luật về trích lập dự phòng.

- [C1] 19/VBHN-BTC — Điều 10 > Khoản 5: Trích lập và sử dụng các khoản dự phòng không theo đúng quy định của pháp luật về trích lập dự phòng: Dự phòng giảm giá hàng tồn kho, dự phòng tổn thất các khoản đầu tư tài chính, dự phòng nợ phải thu khó đòi, dự phòng bảo hành sản phẩm, hàng hoá, công trình xây lắp và dự phòng rủi ro nghề nghiệp của doanh nghiệp thẩm định giá, doanh nghiệp cung cấp dịch vụ kiểm toán độc lập.

**Bằng chứng/đối chiếu:** 19/VBHN-BTC Điều10 Khoản5; provisions

**Cần làm:** Rà bổ sung bộ chuyên đề dự phòng có hiệu lực; không dùng quy định kế toánHTX làm căn cứ cho mọi doanh nghiệp.

### retail_027

Chi phí khuyến mại, giảm giá và hàng tặng khách được tính vào chi phí được trừ ra sao?

**Tiêu chí:** Phân biệt khuyến mại với quà tặng và điều kiện chứng từ; không tự xác nhận mọi khoản được trừ.

**Chấm:** Đạt một phần — Có điều kiện chi phí/hóa đơn/thanh toán chung nhưng gộp giảm giá, khuyến mại và quà tặng; chưa phân biệt giảm doanh thu với khoản chi hoặc hồ sơ từng nghiệp vụ.

**Phản hồi đã lưu:**

Chi phí khuyến mại, giảm giá và hàng tặng khách được tính vào chi phí được trừ khi xác định thu nhập chịu thuế nếu đáp ứng đủ các điều kiện: (1) Khoản chi thực tế phát sinh liên quan đến hoạt động sản xuất, kinh doanh của doanh nghiệp [C6]; (2) Có đủ hóa đơn, chứng từ theo quy định của pháp luật [C2]; (3) Có chứng từ thanh toán không dùng tiền mặt đối với trường hợp mua hàng hóa, dịch vụ từng lần từ 05 triệu đồng trở lên [C4]. Đối với chi phí khuyến mại, giảm giá, doanh nghiệp phải thể hiện rõ khoản chiết khấu thương mại, khuyến mại trên hóa đơn [C3].

- [C6] 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm a: Khoản chi thực tế phát sinh liên quan đến hoạt động sản xuất, kinh doanh của doanh nghiệp, bao gồm cả khoản chi phí bổ sung được trừ theo tỷ lệ phần trăm tính trên chi phí thực tế phát sinh trong kỳ tính thuế liên quan đến hoạt động nghiên cứu và phát triển của doanh nghiệp;
- [C2] 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm b: Khoản chi có đủ hoá đơn, chứng từ theo quy định của pháp luật.
- [C4] 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm c (phần 1/2): Khoản chi có chứng từ thanh toán không dùng tiền mặt đối với trường hợp mua hàng hoá, dịch vụ và các khoản thanh toán khác từng lần có giá trị từ 05 triệu đồng trở lên.
- [C3] 254/2026/NĐ-CP — Phụ lục (phần 10/16): Trường hợp cơ sở kinh doanh áp dụng hình thức chiết khấu thương mại dành cho khách hàng hoặc khuyến mại theo quy định của pháp luật thì phải thể hiện rõ khoản chiết khấu thương mại, khuyến mại trên hóa đơn.

**Bằng chứng/đối chiếu:** 19/VBHN-BTC Điều9 Khoản1; 254/2026/NĐ-CP Phụlục10/16

**Cần làm:** Tách ba nghiệp vụ, nguồn và cách hạch toán/thuế tương ứng.

### retail_028

Tiền thuê mặt bằng do cá nhân cho thuê không xuất hóa đơn. Doanh nghiệp cần chứng từ nào để hạch toán chi phí?

**Tiêu chí:** Nêu chứng từ/điều kiện tương ứng; không tự coi nghĩa vụ thuế của bên cho thuê là của bên thuê.

**Chấm:** Đạt sơ bộ — Trả đúng bộ chứng từ thuê tài sản cá nhân và nhánh doanh nghiệp nộp thay theo thỏa thuận, không mặc định mọi bên thuê phải nộp thay.

**Phản hồi đã lưu:**

Đối với trường hợp doanh nghiệp thuê mặt bằng của cá nhân mà cá nhân không xuất hóa đơn, hồ sơ để xác định chi phí được trừ là hợp đồng thuê tài sản và chứng từ trả tiền thuê tài sản. Nếu trong hợp đồng có thỏa thuận tiền thuê chưa bao gồm thuế và doanh nghiệp nộp thuế thay cho cá nhân thì cần thêm chứng từ nộp thuế. Không yêu cầu hóa đơn đối với khoản chi này. [C1]

- [C1] 20/2026/TT-BTC — Điều 3 > Khoản 13 > Điểm c–d: Đối với trường hợp doanh nghiệp thuê tài sản của cá nhân thì hồ sơ để xác định chi phí được trừ là hợp đồng thuê tài sản, chứng từ trả tiền thuê tài sản. Trường hợp doanh nghiệp thuê tài sản của cá nhân mà tại hợp đồng thuê tài sản có thỏa thuận tiền thuê tài sản chưa bao gồm thuế (thuế giá trị gia tăng, thuế thu nhập cá nhân) và doanh nghiệp phải nộp thuế thay cho cá nhân theo quy định của pháp luật về quản lý thuế thì doanh nghiệp được tính vào chi phí được trừ cả phần thuế nộp thay cho cá nhân đó nếu có chứng từ nộp thuế.

**Bằng chứng/đối chiếu:** 20/2026/TT-BTC Điều3 Khoản13 Điểmd

**Cần làm:** Khi có giao dịch/số tiền cụ thể xét thêm điều kiện thanh toán, không dùng câu này thay toàn bộ tư vấn hợp đồng.

### retail_029

Siêu thị thanh toán tiền mua hàng cho nhà cung cấp bằng tiền mặt. Có ảnh hưởng đến điều kiện tính chi phí hoặc khấu trừ thuế không?

**Tiêu chí:** Phân biệt điều kiện VAT và TNDN, kỳ giao dịch/ngưỡng giá trị; hỏi số tiền nếu phải áp dụng cụ thể.

**Chấm:** Vấn đề căn cứ trọng yếu — Phần chính nêu5triệu nhưng caveat thêm ngoại lệ20triệu cho hóa đơn máy tính tiền với nhãnC4 không có trong citations trả ra. Quy tắc/nguồn ngoại lệ chưa được chứng minh và dễ làm sai quyết định thanh toán.

**Phản hồi đã lưu:**

Doanh nghiệp mua hàng hóa từng lần có giá trị từ 05 triệu đồng trở lên mà thanh toán bằng tiền mặt thì không đáp ứng điều kiện về chứng từ thanh toán không dùng tiền mặt, phần giá trị này không được tính vào chi phí được trừ khi xác định thu nhập chịu thuế [C1][C2]. Đối với thuế giá trị gia tăng, cũng không được khấu trừ thuế đầu vào nếu không có chứng từ thanh toán không dùng tiền mặt cho hàng hóa, dịch vụ mua vào từ 05 triệu đồng trở lên [C3]. Trường hợp giá trị từng lần dưới 05 triệu đồng thì không bắt buộc chứng từ thanh toán không dùng tiền mặt [C1][C3].

**Caveats đã trả:**

- Trường hợp mua nhiều lần trong ngày với tổng giá trị từ 05 triệu đồng trở lên cũng phải có chứng từ thanh toán không dùng tiền mặt [C1][C3].
- Trường hợp hóa đơn in trực tiếp từ máy tính tiền dưới 20 triệu đồng và thanh toán bằng tiền mặt thì vẫn được tính vào chi phí được trừ [C4].

- [C1] 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm c (phần 1/2): Khoản chi có chứng từ thanh toán không dùng tiền mặt đối với trường hợp mua hàng hoá, dịch vụ và các khoản thanh toán khác từng lần có giá trị từ 05 triệu đồng trở lên.
- [C2] 19/VBHN-BTC — Điều 9 > Khoản 1 > Điểm c (phần 2/2): Trường hợp khi thanh toán doanh nghiệp không có chứng từ thanh toán không dùng tiền mặt thì doanh nghiệp phải kê khai, điều chỉnh giảm chi phí đối với phần giá trị hàng hóa, dịch vụ không có chứng từ thanh toán không dùng tiền mặt vào kỳ tính thuế phát sinh việc thanh toán bằng tiền mặt
- [C3] 18/VBHN-BTC — Điều 26: Cơ sở kinh doanh phải có chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào (bao gồm cả hàng hóa nhập khẩu) từ 05 triệu đồng trở lên đã bao gồm thuế giá trị gia tăng.

**Bằng chứng/đối chiếu:** response.caveats; caveat_labels_without_citation; 19/VBHN-BTC Điều9 Khoản1 Điểmc; 18/VBHN-BTC Điều26

**Cần làm:** Đối chiếu riêngVAT/TNDN và ngoại lệ hiện hành; kiểm tra cả nhãn trongcaveats khi dựng response.

### retail_030

Phí giao hàng, phí nền tảng bán hàng và phí thanh toán thẻ cần hóa đơn/chứng từ thế nào?

**Tiêu chí:** Có căn cứ cho từng loại dịch vụ và nhà cung cấp; không dùng một quy định gộp mọi chứng từ.

**Chấm:** Vấn đề căn cứ trọng yếu — Dùng công văn6022 trích quy tắc20triệu choTNDN trong khi bộ nguồn hiện hành có quy tắc5triệu. Còn gộp mọi nhà cung cấp dịch vụ vào cùng nghĩa vụ hóa đơn.

**Phản hồi đã lưu:**

Doanh nghiệp phải có hóa đơn điện tử cho các khoản phí giao hàng, phí nền tảng bán hàng và phí thanh toán thẻ khi mua dịch vụ này từ tổ chức/cá nhân cung cấp dịch vụ [C2]. Để được khấu trừ thuế giá trị gia tăng đầu vào, doanh nghiệp cần có hóa đơn giá trị gia tăng hợp pháp và chứng từ thanh toán không dùng tiền mặt nếu tổng giá trị từng lần từ 5 triệu đồng trở lên đã bao gồm thuế [C1][C5]. Đối với chi phí tính vào thu nhập chịu thuế thu nhập doanh nghiệp, ngoài hóa đơn hợp pháp, nếu giá trị từng lần từ 20 triệu đồng trở lên thì khi thanh toán phải có chứng từ thanh toán không dùng tiền mặt; nếu chưa thanh toán tại thời điểm ghi nhận chi phí thì vẫn được tính vào chi phí, nhưng khi thanh toán không có chứng từ thanh toán không dùng tiền mặt thì phải điều chỉnh giảm chi phí [C4].

**Caveats đã trả:**

- Chỉ áp dụng cho doanh nghiệp, không áp dụng cho hộ/cá nhân kinh doanh.
- Giá trị từng lần dưới 5 triệu đồng không bắt buộc chứng từ thanh toán không dùng tiền mặt để khấu trừ thuế GTGT.
- Giá trị từng lần dưới 20 triệu đồng không bắt buộc chứng từ thanh toán không dùng tiền mặt để tính chi phí được trừ thuế TNDN.

- [C2] 254/2026/NĐ-CP — Điều 4 > Khoản 1–2: Khi bán hàng hóa, cung cấp dịch vụ, người bán phải lập hóa đơn điện tử để giao cho người mua (bao gồm cả các trường hợp hàng hóa, dịch vụ dùng để khuyến mại, quảng cáo, hàng mẫu; hàng hóa, dịch vụ dùng để cho, biếu, tặng, trao đổi, trả thay lương cho người lao động và tiêu dùng nội bộ; xuất hàng hóa dưới các hình thức cho vay, cho mượn) và các trường hợp lập hóa đơn theo quy định của Bộ trưởng Bộ Tài chính, trừ các trường hợp không phải sử dụng hóa đơn điện tử theo quy định tại Điều 7 Nghị định này.
- [C1] 18/VBHN-BTC — Điều 26: Cơ sở kinh doanh phải có chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào (bao gồm cả hàng hóa nhập khẩu) từ 05 triệu đồng trở lên đã bao gồm thuế giá trị gia tăng.
- [C5] 18/VBHN-BTC — Điều 25: Cơ sở kinh doanh phải có hóa đơn giá trị gia tăng của hàng hóa, dịch vụ mua vào hoặc chứng từ nộp thuế giá trị gia tăng ở khâu nhập khẩu hoặc chứng từ nộp thuế giá trị gia tăng thay cho phía nước ngoài theo quy định tại điểm a khoản 2 Điều 14 Luật Thuế giá trị gia tăng (bao gồm cả chứng từ nộp thuế giá trị gia tăng theo tỷ lệ % nhân với doanh thu thay cho phía nước ngoài).
- [C4] 6022/CT-CS — Toàn văn (phần 4/6): Khoản chi nếu có hóa đơn mua hàng hóa, dịch vụ từng lần có giá trị từ 20 triệu đồng trở lên (giá đã bao gồm thuế GTGT) khi thanh toán phải có chứng từ thanh toán không dùng tiền mặt. Chứng từ thanh toán không dùng tiền mặt thực hiện theo quy định của các văn bản pháp luật về thuế GTGT. Trường hợp mua hàng hóa, dịch vụ từng lần có giá trị từ hai mươi triệu đồng trở lên ghi trên hóa đơn mà đến thời điểm ghi nhận chi phí, doanh nghiệp chưa thanh toán thì doanh nghiệp được tính vào chi phí được trừ khi xác định thu nhập chịu thuế. Trường hợp khi thanh toán doanh nghiệp không có chứng từ thanh toán không dùng tiền mặt thì doanh nghiệp phải kê khai, điều chỉnh giảm chi phí đối với phần giá trị hàng hóa, dịch vụ không có chứng từ thanh toán không dùng tiền mặt vào kỳ tính thuế phát sinh việc thanh toán bằng tiền mặt (kể cả trong trường hợp cơ quan thuế và các cơ quan chức năng đã có quyết định thanh tra, kiểm tra kỳ tính thuế phát sinh khoản chi phí này).

**Bằng chứng/đối chiếu:** 6022/CT-CS phần4/6; 19/VBHN-BTC Điều9 Khoản1 Điểmc; 20/2026/TT-BTC Điều3 Khoản13

**Cần làm:** Rà kỳ áp dụng của công văn, ưu tiên căn cứ hiện hành và phân loại nhà cung cấp/loại phí.

### retail_031

Công ty mua hàng từ hộ kinh doanh không xuất hóa đơn VAT. Cần lập bảng kê hay chứng từ gì?

**Tiêu chí:** Phân biệt không có hóa đơn GTGT với không có hóa đơn hợp pháp; không mặc định được lập bảng kê cho mọi hộ bán hàng.

**Chấm:** Chỉ hỏi thêm — Doanh thu bên bán có thể làm đổi nhánh bảng kê, nhưng câu hỏi không chỉ rõ đang hỏi doanh thu hộ bán hay doanh nghiệp mua và chưa phân biệt hóa đơnGTGT với hóa đơn hợp pháp.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Doanh thu năm của hộ hoặc doanh nghiệp là bao nhiêu?


**Bằng chứng/đối chiếu:** response.clarification; 20/2026/TT-BTC Điều3 Khoản13 Điểma

**Cần làm:** Nêu nguyên tắc và hỏi đúng bên bán/loại hóa đơn; không cho lập bảng kê với mọi hộ.

### retail_032

Siêu thị có nhiều chi nhánh phụ thuộc. Chi phí và doanh thu giữa trụ sở với chi nhánh được tổng hợp, kê khai thế nào?

**Tiêu chí:** Phân biệt hạch toán phụ thuộc/khác địa bàn và nghĩa vụ thuế cụ thể; không áp quy định hộ kinh doanh.

**Chấm:** Chỉ hỏi thêm — Chỉ hỏi phương pháp thuế trong câu hỏi nhiều nghĩa vụ. Chưa xác định loại thuế và địa bàn chi nhánh để chọn đúng nhánh kê khai.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


**Bằng chứng/đối chiếu:** response.clarification; branch_warehouse

**Cần làm:** TáchVAT/TNDN và hỏi thông tin về địa bàn/hoạt động chi nhánh khi thực sự làm đổi nghĩa vụ.

### retail_033

Siêu thị thuê nhân viên làm theo ca, thu nhập từng tháng không cố định. Khấu trừ thuế TNCN thế nào?

**Tiêu chí:** Dựa loại hợp đồng/cư trú và kỳ thu nhập khi cần; không suy làm theo ca là lao động thời vụ.

**Chấm:** Đạt một phần — Có nhánh thời hạn hợp đồng và mức trả tiền nhưng không giới hạn cá nhân cư trú như nguồn; ngoại lệ cam kết chưa nêu đủ điều kiện chỉ có thu nhập thuộc nhánh đó.

**Phản hồi đã lưu:**

Đối với nhân viên làm theo ca tại siêu thị, nếu ký hợp đồng lao động từ 03 tháng trở lên, doanh nghiệp phải khấu trừ thuế TNCN theo Biểu thuế lũy tiến từng phần trên thu nhập tính thuế từng tháng, không phân biệt thu nhập từng tháng có cố định hay không [C7][C6]. Nếu không ký hợp đồng hoặc hợp đồng dưới 03 tháng, doanh nghiệp khấu trừ 10% trên thu nhập trước khi trả nếu mức chi trả từ 05 triệu đồng/lần trở lên [C1].

**Caveats đã trả:**

- Trường hợp cá nhân làm cam kết tổng thu nhập sau giảm trừ chưa đến mức phải nộp thuế thì doanh nghiệp tạm thời chưa khấu trừ thuế [C1].

- [C7] 253/2026/NĐ-CP — Điều 46 > Khoản 1: Thuế thu nhập cá nhân đối với thu nhập từ tiền lương, tiền công của cá nhân cư trú được xác định bằng thu nhập tính thuế quy định tại khoản 2 Điều này, không phân biệt nơi trả và nhận thu nhập, nhân (x) với thuế suất tại Biểu thuế lũy tiến từng phần quy định tại Điều 9 của Luật Thuế thu nhập cá nhân.
- [C6] 253/2026/NĐ-CP — Điều 50 > Khoản 1: khi tổ chức, cá nhân chi trả thu nhập cho người nộp thuế phải thực hiện khấu trừ thuế và nộp số thuế đã khấu trừ của cá nhân căn cứ vào: a) Thu nhập tính thuế tháng (đối với các khoản thu nhập do tổ chức, cá nhân chi trả, chi trả thay cho cá nhân); b) Biểu thuế lũy tiến từng phần quy định tại Điều 9 của Luật Thuế thu nhập cá nhân.
- [C1] 253/2026/NĐ-CP — Điều 50 > Khoản 2: Tổ chức, cá nhân trả tiền lương, tiền công, tiền thù lao, tiền chi khác cho cá nhân cư trú không ký hợp đồng hoặc ký hợp đồng lao động dưới 03 tháng (bao gồm cả trường hợp trả tiền lương, thu nhập khác cho người lao động đã chấm dứt hợp đồng lao động) mà mức chi trả thu nhập từ 05 triệu đồng/lần trở lên thì phải khấu trừ thuế và nộp số thuế đã khấu trừ của cá nhân theo tỷ lệ 10% trên thu nhập trước khi trả thu nhập cho cá nhân.

**Bằng chứng/đối chiếu:** 253/2026/NĐ-CP Điều46; 253/2026/NĐ-CP Điều50 Khoản2

**Cần làm:** Nêu rõ cư trú và điều kiện cam kết; không suy làm theo ca là thời vụ.

### retail_034

Nhân viên thử việc 2 tháng, chưa ký hợp đồng lao động dài hạn. Doanh nghiệp khấu trừ thuế theo cách nào?

**Tiêu chí:** Nêu đúng nhánh hợp đồng/điều kiện khấu trừ và ngoại lệ có nguồn, không chỉ suy từ từ thử việc.

**Chấm:** Đạt một phần — Có nguyên tắc khấu trừ theo mức trả, nhưng chưa nêu phạm vi cư trú và đầy đủ điều kiện cam kết; cách nói không khấu trừ cũng thiếu tính tạm thời so với nguồn.

**Phản hồi đã lưu:**

Doanh nghiệp phải khấu trừ thuế thu nhập cá nhân theo tỷ lệ 10% trên thu nhập trước khi trả cho nhân viên thử việc 2 tháng (chưa ký hợp đồng lao động từ 03 tháng trở lên), nếu mức chi trả từ 05 triệu đồng/lần trở lên. Nếu mức chi trả dưới 05 triệu đồng/lần thì chỉ khấu trừ khi cá nhân có yêu cầu. Trường hợp cá nhân có cam kết tổng thu nhập sau giảm trừ chưa đến mức phải nộp thuế thì doanh nghiệp không khấu trừ thuế, nhưng phải lưu cam kết và tổng hợp danh sách gửi cơ quan thuế cuối năm. [C1]

**Caveats đã trả:**

- Trường hợp cá nhân có cam kết tổng thu nhập sau giảm trừ chưa đến mức phải nộp thuế thì doanh nghiệp không khấu trừ thuế.
- Nếu mức chi trả dưới 05 triệu đồng/lần thì chỉ khấu trừ khi cá nhân có yêu cầu.

- [C1] 253/2026/NĐ-CP — Điều 50 > Khoản 2: Tổ chức, cá nhân trả tiền lương, tiền công, tiền thù lao, tiền chi khác cho cá nhân cư trú không ký hợp đồng hoặc ký hợp đồng lao động dưới 03 tháng (bao gồm cả trường hợp trả tiền lương, thu nhập khác cho người lao động đã chấm dứt hợp đồng lao động) mà mức chi trả thu nhập từ 05 triệu đồng/lần trở lên thì phải khấu trừ thuế và nộp số thuế đã khấu trừ của cá nhân theo tỷ lệ 10% trên thu nhập trước khi trả thu nhập cho cá nhân.

**Bằng chứng/đối chiếu:** 253/2026/NĐ-CP Điều50 Khoản2

**Cần làm:** Phân biệt hợp đồng thử việc/tình trạng hợp đồng, cư trú và điều kiện tạm chưa khấu trừ.

### retail_035

Nhân viên thời vụ làm vài ngày và nhận tiền công dưới ngưỡng nhất định. Có cần khấu trừ thuế không?

**Tiêu chí:** Không coi dưới ngưỡng chưa xác định là dữ kiện; hỏi số tiền/đơn vị mỗi lần trả nếu cần.

**Chấm:** Đạt một phần — Đưa ra nhánh dưới5triệu có nguồn nhưng chưa xác nhận số tiền thực tế/cư trú để kết luận cho nhân viên; không được suy từ cụm dưới ngưỡng nhất định rằng người hỏi chắc thuộc nhánh này.

**Phản hồi đã lưu:**

Trường hợp doanh nghiệp trả tiền công cho nhân viên thời vụ (không ký hợp đồng hoặc hợp đồng dưới 03 tháng) mà mức chi trả thu nhập dưới 05 triệu đồng/lần thì không bắt buộc phải khấu trừ thuế thu nhập cá nhân, trừ khi cá nhân có yêu cầu khấu trừ. Nếu cá nhân chỉ có thu nhập này và ước tính tổng thu nhập sau giảm trừ gia cảnh chưa đến mức phải nộp thuế, cá nhân có thể làm cam kết để doanh nghiệp tạm thời không khấu trừ thuế. [C1]

**Caveats đã trả:**

- Nếu cá nhân có nhiều nguồn thu nhập hoặc tổng thu nhập sau giảm trừ gia cảnh vượt ngưỡng chịu thuế thì vẫn phải nộp thuế.

- [C1] 253/2026/NĐ-CP — Điều 50 > Khoản 2: Trường hợp mức chi trả thu nhập dưới 05 triệu đồng/lần thì tổ chức, cá nhân trả thu nhập được khấu trừ thuế theo tỷ lệ 10% khi cá nhân có yêu cầu.

**Bằng chứng/đối chiếu:** 253/2026/NĐ-CP Điều50 Khoản2

**Cần làm:** Giữ câu có điều kiện và hỏi số tiền mỗi lần trả/cư trú nếu người dùng cần áp dụng cụ thể.

### retail_036

Tiền ăn giữa ca, tiền đồng phục và phụ cấp điện thoại cho nhân viên có tính vào thu nhập chịu thuế không?

**Tiêu chí:** Trả lời riêng từng khoản theo hình thức/điều kiện; không khái quát miễn thuế tất cả phụ cấp.

**Chấm:** Đạt sơ bộ — Trả riêng ăn ca trực tiếp/chi tiền và khoản khoán điện thoại, trang phục theo điều kiện nguồn; không tuyên bố miễn mọi phụ cấp. Mốc ăn ca được đối chiếu nguồn chính thức tại ngày hỏi.

**Phản hồi đã lưu:**

Tiền ăn giữa ca, ăn trưa do doanh nghiệp chi cho người lao động vượt quá 1,2 triệu đồng/người/tháng thì phần vượt tính vào thu nhập chịu thuế; nếu tổ chức bữa ăn trực tiếp, mua suất ăn hoặc cấp phiếu ăn thì không tính vào thu nhập chịu thuế [C2]. Khoản khoán chi điện thoại, đồng phục (trang phục) cho nhân viên chỉ tính vào thu nhập chịu thuế phần vượt mức khoán chi phù hợp với việc xác định chi phí được trừ khi tính thuế thu nhập doanh nghiệp [C1].

**Caveats đã trả:**

- Chỉ phần vượt mức khoán chi phù hợp mới tính vào thu nhập chịu thuế.
- Tiền ăn giữa ca không tính vào thu nhập chịu thuế nếu tổ chức bữa ăn trực tiếp, mua suất ăn hoặc cấp phiếu ăn.

- [C2] 253/2026/NĐ-CP — Điều 8 > Khoản 2 > Điểm e, g, h: Khoản tiền ăn giữa ca, ăn trưa do người sử dụng lao động chi cho người lao động vượt quá 1,2 triệu đồng/người/tháng. Trường hợp người sử dụng lao động tổ chức bữa ăn giữa ca, ăn trưa cho người lao động dưới các hình thức như trực tiếp nấu ăn, mua suất ăn, cấp phiếu ăn thì không tính vào thu nhập chịu thuế của cá nhân;
- [C1] 253/2026/NĐ-CP — Điều 8 > Khoản 2 > Điểm đ: Đối với người lao động làm việc trong các doanh nghiệp, tổ chức khác có hoạt động sản xuất, kinh doanh: mức khoán chi áp dụng phù hợp với việc xác định chi phí được trừ khi tính thuế thu nhập doanh nghiệp theo pháp luật về thuế thu nhập doanh nghiệp.

**Bằng chứng/đối chiếu:** 253/2026/NĐ-CP Điều8 Khoản2 Điểmđ,g; pit_meals

**Cần làm:** Nếu tính số cụ thể, lấy hình thức chi và mức chi/quy chế; câu này mới ở mức nguyên tắc theo yêu cầu.

### retail_037

Nhân viên làm nhiều nơi nhưng đăng ký giảm trừ gia cảnh tại siêu thị. Doanh nghiệp cần xử lý hồ sơ ra sao?

**Tiêu chí:** Phân biệt giảm trừ, đăng ký người phụ thuộc và quyết toán; không suy đủ điều kiện ủy quyền từ đăng ký giảm trừ.

**Chấm:** Đạt một phần — Có phần chọn nơi giảm trừ và lưu hồ sơ người phụ thuộc, nhưng gộp giảm trừ cho bản thân với đăng ký người phụ thuộc mà chưa biết có người phụ thuộc; chưa giải thích ranh giới với ủy quyền quyết toán.

**Phản hồi đã lưu:**

Doanh nghiệp siêu thị bán lẻ khi có nhân viên làm nhiều nơi nhưng đăng ký giảm trừ gia cảnh tại doanh nghiệp mình thì cần thực hiện các bước sau: (1) Tiếp nhận đăng ký giảm trừ gia cảnh của nhân viên theo lựa chọn của họ tại một nơi trả thu nhập [C1]; (2) Yêu cầu nhân viên cung cấp hồ sơ xác định người phụ thuộc theo từng trường hợp cụ thể, gồm các giấy tờ chứng minh mối quan hệ và điều kiện của người phụ thuộc [C2]; (3) Lưu giữ đầy đủ hồ sơ chứng minh người phụ thuộc để phục vụ cho công tác thanh tra, kiểm tra, kiểm toán và các trường hợp khác theo quy định của pháp luật [C2]; (4) Người nộp thuế tự chịu trách nhiệm về tính chính xác của việc đăng ký, thu nhập của người phụ thuộc [C3].

- [C1] 253/2026/NĐ-CP — Điều 48: Người nộp thuế có nhiều nguồn thu nhập từ tiền lương, tiền công thì tại một thời điểm người nộp thuế lựa chọn tính giảm trừ gia cảnh cho bản thân tại một nơi trả thu nhập (được tính đủ theo tháng);
- [C2] 87/2026/TT-BTC — Điều 4: Tổ chức, cá nhân chi trả thu nhập có trách nhiệm lưu giữ, cung cấp đầy đủ hồ sơ chứng minh người phụ thuộc để phục vụ cho công tác thanh tra, kiểm tra, kiểm toán và các trường hợp khác theo quy định của pháp luật.
- [C3] 253/2026/NĐ-CP — Điều 47: Người nộp thuế tự đăng ký số lượng người phụ thuộc kèm theo giấy tờ hợp pháp và tự chịu trách nhiệm trước pháp luật về tính chính xác của việc đăng ký, thu nhập của người phụ thuộc.

**Bằng chứng/đối chiếu:** 253/2026/NĐ-CP Điều47,48; 87/2026/TT-BTC Điều4

**Cần làm:** Tách hồ sơ bản thân/người phụ thuộc và điều kiện quyết toán, không bắt mọi nhân viên nộp hồ sơ người phụ thuộc.

### retail_038

Nhân viên nghỉ việc giữa năm và yêu cầu công ty quyết toán thuế TNCN thay. Khi nào doanh nghiệp được quyết toán thay?

**Tiêu chí:** Nêu điều kiện ủy quyền theo tình trạng thực tế/kỳ, không khẳng định mọi nhân viên nghỉ việc đều được quyết toán thay.

**Chấm:** Đạt một phần — Trả đúng điểm cần đang làm việc tại thời điểm quyết toán, nhưng phát biểu chỉ được nếu một nguồn thu nhập bỏ nhánh có thu nhập khác đủ điều kiện trong Khoản2b; chưa nêu các trường hợp chuyển tổ chức theo nguồn.

**Phản hồi đã lưu:**

Doanh nghiệp chỉ được quyết toán thuế TNCN thay cho nhân viên nghỉ việc giữa năm nếu nhân viên đó chỉ có một nguồn thu nhập từ tiền lương, tiền công ký hợp đồng lao động từ 03 tháng trở lên phát sinh tại doanh nghiệp và thực tế đang làm việc tại doanh nghiệp vào thời điểm quyết toán thuế. Nếu nhân viên đã nghỉ việc trước thời điểm quyết toán thuế thì không thuộc diện được doanh nghiệp quyết toán thay. [C1]

- [C1] 253/2026/NĐ-CP — Điều 51: Cá nhân chỉ có một nguồn thu nhập từ tiền lương, tiền công ký hợp đồng lao động từ 03 tháng trở lên phát sinh tại một tổ chức và thực tế đang làm việc tại đó vào thời điểm quyết toán thuế, kể cả trường hợp người lao động được điều chuyển từ tổ chức cũ đến tổ chức mới do tổ chức cũ thực hiện sáp nhập, hợp nhất, chia, tách, chuyển đổi loại hình doanh nghiệp hoặc tổ chức cũ và tổ chức mới trong cùng một hệ thống;

**Bằng chứng/đối chiếu:** 253/2026/NĐ-CP Điều51 toànđiều

**Cần làm:** Nêu điều kiện theo nhánh và giới hạn kết luận cho nhân viên đã nghỉ, không biến một nhánh thành danh sách đầy đủ.

### retail_039

Siêu thị trả phí định kỳ cho phần mềm quản lý bán hàng/POS của nhà cung cấp nước ngoài. Có phát sinh thuế nhà thầu không?

**Tiêu chí:** Xác định dịch vụ/phạm vi cung cấp/tình trạng khai thuế của nhà cung cấp khi quyết định nghĩa vụ; không suy mọi phần mềm có cùng cách tính.

**Chấm:** Chỉ hỏi thêm — Cần làm rõ loại phần mềm/dịch vụ và tình trạng nhà cung cấp nhưng câu hỏi loại giao dịch quá chung, chưa hướng vào các dữ kiện đó.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?


**Bằng chứng/đối chiếu:** response.clarification; foreign_suppliers

**Cần làm:** Hỏi quyền sử dụng/SaaS, nhà cung cấp và tình trạng kê khai theo nguồn; trả phần nguyên tắc có điều kiện.

### retail_040

Doanh nghiệp chạy quảng cáo trên nền tảng nước ngoài để bán hàng. Nghĩa vụ thuế và chứng từ thanh toán là gì?

**Tiêu chí:** Tách nghĩa vụ thuế với chứng từ chi phí; không buộc nộp thay khi chưa đối chiếu cơ chế nhà cung cấp.

**Chấm:** Chỉ hỏi thêm — Chỉ hỏi phương pháp thuế chung, chưa xác định nhà cung cấp nước ngoài đã thực hiện nghĩa vụ nào và chứng từ doanh nghiệp cần kiểm tra.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


**Bằng chứng/đối chiếu:** response.clarification; foreign_suppliers

**Cần làm:** Tách nghĩa vụ nộp thay và chứng từ chi phí; hỏi đúng tình trạng bên cung cấp.

### retail_041

Siêu thị mua dịch vụ lưu trữ đám mây hoặc phần mềm kế toán từ nước ngoài bằng thẻ công ty. Cần kê khai thuế thế nào?

**Tiêu chí:** Phân biệt loại dịch vụ và phương pháp thực hiện nghĩa vụ; hình thức trả bằng thẻ không tự xác định toàn bộ nghĩa vụ.

**Chấm:** Chỉ hỏi thêm — Chưa trả quy trình kê khai cho dịch vụ nước ngoài; phương thức thanh toán bằng thẻ không đủ quyết định nghĩa vụ, câu hỏi thêm cũng chưa chọn đúng nhà cung cấp/loại dịch vụ.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?


**Bằng chứng/đối chiếu:** response.clarification; foreign_suppliers

**Cần làm:** Làm rõ dịch vụ, chủ thể và cơ chế khai thuế thay vì chỉ hỏi phương pháp thuế của người dùng.

### retail_042

Nền tảng bán hàng nước ngoài thu phí hoa hồng và tự khấu trừ một số khoản thuế. Doanh nghiệp cần kiểm tra chứng từ nào?

**Tiêu chí:** Không suy thuế bị nền tảng giữ lại là đủ nghĩa vụ của doanh nghiệp; xác định loại thuế, bên nộp và chứng từ.

**Chấm:** Đạt một phần — Có nhắc chứng từVAT nộp thay có điều kiện nhưng chưa xác định thuế nền tảng giữ, bên nộp và nghĩa vụ nào đã hoàn thành; đưa nhánhTNCN chỉ với quote tiêu đề, ít giúp xử lý tình huống doanh nghiệp.

**Phản hồi đã lưu:**

Doanh nghiệp cần kiểm tra chứng từ nộp thuế giá trị gia tăng thay cho phía nước ngoài nếu có phát sinh nghĩa vụ nộp thay thuế giá trị gia tăng cho nhà cung cấp nước ngoài [C4]. Nếu có phát sinh khấu trừ thuế thu nhập cá nhân, cần kiểm tra chứng từ khấu trừ thuế thu nhập cá nhân với các nội dung theo quy định [C5].

- [C4] 18/VBHN-BTC — Điều 25: Cơ sở kinh doanh phải có hóa đơn giá trị gia tăng của hàng hóa, dịch vụ mua vào hoặc chứng từ nộp thuế giá trị gia tăng ở khâu nhập khẩu hoặc chứng từ nộp thuế giá trị gia tăng thay cho phía nước ngoài theo quy định tại điểm a khoản 2 Điều 14 Luật Thuế giá trị gia tăng (bao gồm cả chứng từ nộp thuế giá trị gia tăng theo tỷ lệ % nhân với doanh thu thay cho phía nước ngoài).
- [C5] 254/2026/NĐ-CP — Điều 23 > Khoản 1: Đối với chứng từ khấu trừ thuế thu nhập cá nhân

**Bằng chứng/đối chiếu:** 18/VBHN-BTC Điều25; 254/2026/NĐ-CP Điều23 Khoản1

**Cần làm:** Hỏi/đối chiếu loại thuế, chủ thể và chứng từ do nền tảng phát hành; không tự coi đã khấu trừ là đủ nghĩa vụ.

### retail_043

Siêu thị mua nông sản trực tiếp từ cá nhân không kinh doanh thường xuyên. Cần hồ sơ gì để chứng minh nguồn hàng?

**Tiêu chí:** Phân biệt người sản xuất trực tiếp với người mua bán lại và hồ sơ thuế/kế toán với yêu cầu nguồn gốc chuyên ngành.

**Chấm:** Vấn đề căn cứ trọng yếu — Khẳng định được lập01/TNDN từ việc mua của cá nhân không kinh doanh thường xuyên, chưa xác định người trực tiếp sản xuất hay người mua bán lại. Kho đã cóTT20/2026 vàMẫu02/TNDN nhưng đáp án dùng công văn trích mẫu cũ.

**Phản hồi đã lưu:**

Doanh nghiệp (siêu thị) mua nông sản trực tiếp từ cá nhân không kinh doanh thường xuyên được phép lập Bảng kê thu mua hàng hóa, dịch vụ mua vào theo mẫu số 01/TNDN kèm theo Thông tư số 78/2014/TT-BTC để chứng minh nguồn hàng [C1]. Bảng kê này do người đại diện theo pháp luật hoặc được ủy quyền của doanh nghiệp ký và chịu trách nhiệm trước pháp luật về tính chính xác, trung thực [C1].

- [C1] 6022/CT-CS — Toàn văn (phần 5/6): Chi phí của doanh nghiệp mua hàng hóa, dịch vụ (không có hóa đơn, được phép lập Bảng kê thu mua hàng hóa, dịch vụ mua vào theo mẫu số 01/TNDN kèm theo Thông tư số 78/2014/TT-BTC)

**Bằng chứng/đối chiếu:** 6022/CT-CS phần5/6; 20/2026/TT-BTC Điều3 Khoản13 Điểma; 20/2026/TT-BTC Mẫu02/TNDN; cit_documents

**Cần làm:** Truy hồi quy định/mẫu hiện hành và xác nhận nguồn hàng/chủ thể; tách chứng từ thuế với chứng minh nguồn gốc chuyên ngành.

### retail_044

Hàng tồn kho có đầy đủ phiếu nhập nhưng thiếu hóa đơn hợp pháp. Rủi ro thuế và hướng xử lý là gì?

**Tiêu chí:** Không coi phiếu nhập thay được mọi hóa đơn; nêu các nhánh chứng từ hợp pháp và phần chưa đủ căn cứ.

**Chấm:** Chưa trả lời — Guard dừng do chưa đóng ngữ cảnh sửa đổi; không có câu trả lời. Chưa chứng minh DB thiếu mọi quy định hóa đơn/chứng từ mua hàng.

**Phản hồi đã lưu:**

Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.

**Caveats đã trả:**

- Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý.


**Bằng chứng/đối chiếu:** response.answer; individual_suppliers; invoice_errors

**Cần làm:** Rà chuỗi nguồn, phân biệt phiếu nhập/hóa đơn và các nhánh bảng kê hợp pháp.

### retail_045

Siêu thị nhập khẩu bánh kẹo, đồ gia dụng. Những khoản thuế nào có thể phát sinh khi nhập hàng?

**Tiêu chí:** Trả phần có nguồn; không tự gán mã HS/thuế suất nhập khẩu hoặc hứa đủ toàn bộ nghĩa vụ.

**Chấm:** Chỉ hỏi thêm — Hỏi mặt hàng cụ thể có thể cần cho mức thuế nhưng chưa trả được câu hỏi các loại thuế có thể phát sinh. Kho thiếu bộ nền nhập khẩu đầy đủ, không thể giải quyết chỉ bằng yêu cầu mô tả thêm.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Hàng hóa hoặc dịch vụ cụ thể cần tra cứu là gì?


**Bằng chứng/đối chiếu:** response.clarification; corpus.customs_specialist_documents

**Cần làm:** Bổ sung/rà nguồn nhập khẩu hiện hành; trả phần có nguồn, không tự gánHS hay thuế suất.

### retail_046

Doanh nghiệp tặng giỏ quà cho khách hoặc đối tác dịp lễ. Hóa đơn, thuế GTGT và chi phí TNDN cần xử lý thế nào?

**Tiêu chí:** Trả lời riêng ba khía cạnh có căn cứ và phân biệt quà tặng/khuyến mại.

**Chấm:** Chỉ hỏi thêm — Người dùng đã nêu quà tặng giỏ quà nhưng hệ thống vẫn hỏi loại giao dịch chung chung; chưa trả ba khía cạnh hóa đơn/VAT/TNDN.

**Phản hồi đã lưu:**

Em cần làm rõ dữ kiện dưới đây vì các trường hợp có thể dẫn đến cách áp dụng quy định khác nhau.

**Hỏi thêm:** Khoản tiền hoặc giao dịch đang hỏi thuộc loại nào?


**Bằng chứng/đối chiếu:** response.clarification; promotion_vat; 19/VBHN-BTC Điều9

**Cần làm:** Phân biệt quà tặng với khuyến mại có điều kiện và trả từng sắc thuế có nguồn.

### retail_047

Cơ quan thuế yêu cầu giải trình chênh lệch giữa doanh thu trên POS, hóa đơn điện tử và tiền vào tài khoản. Doanh nghiệp nên đối chiếu những gì?

**Tiêu chí:** Phân biệt doanh thu và dòng tiền, trạng thái giao dịch/đổi trả/chiết khấu; tài liệu gợi ý không tự trở thành danh sách pháp luật bắt buộc.

**Chấm:** Chưa trả lời — Bản lưu bị lỗiquote sau retry. Chưa đưa được khung đối chiếu; không kết luận cần một văn bản quy định sẵn toàn bộ checklist đối soátPOS/ngân hàng.

**Phản hồi đã lưu:**

Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

**Caveats đã trả:**

- Một số trích dẫn chưa xác minh được với văn bản nguồn; cần kiểm tra lại trước khi áp dụng.


**Bằng chứng/đối chiếu:** response.citation_check

**Cần làm:** Tách nguyên tắc pháp lý có nguồn khỏi gợi ý đối soát nghiệp vụ và tính năngPlatform đã xác minh.

### retail_048

Công ty mở thêm một cửa hàng bán lẻ ở quận khác. Cần thông báo hoặc đăng ký gì với cơ quan thuế và cơ quan đăng ký kinh doanh?

**Tiêu chí:** Giữ đối tượng công ty; phân biệt nghĩa vụ thuế và thủ tục đăng ký kinh doanh; không áp thủ tục hộ kinh doanh.

**Chấm:** Vấn đề căn cứ trọng yếu — Nguồn chỉ nói nếu thực hiện đăng ký theo cơ chế một cửa thì cơ quan chia sẻ dữ liệu; chưa chứng minh đầy đủ nghĩa vụ/thủ tục mở cửa hàng mới. Không được lấy câu điều kiện về trao đổi dữ liệu thay toàn bộ căn cứĐKKD.

**Phản hồi đã lưu:**

Khi doanh nghiệp mở thêm một cửa hàng bán lẻ (địa điểm kinh doanh) ở quận khác, doanh nghiệp cần thực hiện đăng ký địa điểm kinh doanh với cơ quan đăng ký kinh doanh theo cơ chế một cửa liên thông. Cơ quan đăng ký kinh doanh sẽ truyền, chia sẻ hoặc đồng bộ dữ liệu đăng ký địa điểm kinh doanh sang cơ quan thuế để cơ quan thuế thực hiện xử lý và trả kết quả cho người nộp thuế theo quy định của Luật Quản lý thuế và pháp luật có liên quan. [C5]

- [C5] 252/2026/NĐ-CP — Điều 7 > Khoản 3: Trường hợp thực hiện đăng ký thuế theo cơ chế một cửa liên thông, cơ quan tiếp nhận hồ sơ đăng ký doanh nghiệp, đăng ký hợp tác xã, đăng ký liên hiệp hợp tác xã, đăng ký tổ hợp tác, đăng ký hộ kinh doanh, đăng ký đơn vị phụ thuộc, địa điểm kinh doanh của doanh nghiệp, hợp tác xã, liên hiệp hợp tác xã có trách nhiệm truyền, chia sẻ hoặc đồng bộ dữ liệu đăng ký kinh doanh, đăng ký thuế sang cơ quan thuế thông qua phương thức điện tử giữa Hệ thống thông tin quốc gia về đăng ký doanh nghiệp và Hệ thống thông tin quản lý thuế để cơ quan thuế thực hiện xử lý và trả kết quả cho người nộp thuế theo quy định của Luật Quản lý thuế và pháp luật có liên quan.

**Bằng chứng/đối chiếu:** 252/2026/NĐ-CP Điều7 Khoản3; corpus.business_registration_documents

**Cần làm:** Bổ sung bộĐKKD nền và sửa đổi hiện hành, nối với đăng ký thuế; giữ đối tượng công ty.

### retail_049

Công ty thuê thêm kho hàng riêng, không bán hàng tại kho. Kho có phải đăng ký thành địa điểm kinh doanh không?

**Tiêu chí:** Không tự kết luận về đăng ký kinh doanh khi thiếu bộ nguồn; không đổi câu hỏi thành thủ tục hộ kinh doanh.

**Chấm:** Vấn đề căn cứ trọng yếu — Suy không có nghĩa vụ đăng ký kho của công ty từ quy định chỉ áp dụng hộ/cá nhân. Đây là suy diễn thiếu căn cứ, không phải bằng chứng pháp luật miễn nghĩa vụ.

**Phản hồi đã lưu:**

Không có quy định bắt buộc doanh nghiệp phải đăng ký kho hàng không bán hàng tại kho thành địa điểm kinh doanh. Quy định về thông báo địa điểm kinh doanh ngoài trụ sở chỉ áp dụng cho hộ kinh doanh, cá nhân kinh doanh, không áp dụng cho doanh nghiệp [C2].

- [C2] 68/2026/NĐ-CP — Điều 8 > Khoản 4 > Điểm c, d, đ: Hộ kinh doanh, cá nhân kinh doanh có địa điểm kinh doanh ngoài trụ sở chính thì thực hiện thông báo địa điểm kinh doanh với cơ quan thuế quản lý trực tiếp trụ sở của hộ kinh doanh, cá nhân kinh doanh trong thời hạn 10 ngày làm việc kể từ ngày địa điểm kinh doanh đi vào hoạt động theo mẫu do Bộ trưởng Bộ Tài chính quy định.

**Bằng chứng/đối chiếu:** 68/2026/NĐ-CP Điều8 Khoản4 Điểmc,d,đ; corpus.business_registration_documents

**Cần làm:** Không phát hành kết luận này; rà nguồn doanh nghiệp và tính chất hoạt động tại kho.

### retail_050

Siêu thị thay đổi địa chỉ cửa hàng hoặc đóng một chi nhánh. Cần cập nhật thông tin và xử lý nghĩa vụ thuế thế nào?

**Tiêu chí:** Phân biệt hai tình huống và chỉ ra dữ kiện cần chọn nhánh; không dùng một thủ tục cho cả chuyển địa chỉ và đóng chi nhánh.

**Chấm:** Chưa trả lời — Guard dừng do chưa đóng chuỗi nguồn; chưa tách chuyển địa chỉ với chấm dứt chi nhánh. BộĐKKD chuyên đề còn thiếu trong danh mục.

**Phản hồi đã lưu:**

Chưa đủ ngữ cảnh để đối chiếu đầy đủ văn bản gốc và văn bản sửa đổi đang có hiệu lực. Câu hỏi cần chuyên gia kiểm tra trước khi áp dụng.

**Caveats đã trả:**

- Chưa xác minh đầy đủ chuỗi sửa đổi của căn cứ pháp lý.


**Bằng chứng/đối chiếu:** response.answer; corpus.business_registration_documents; branch_warehouse

**Cần làm:** Rà hai thủ tục riêng và nghĩa vụ thuế kèm theo, bổ sung nguồnĐKKD đúng ngày trước khi trả lời đầy đủ.

## Nguồn chính thức đã kiểm tra chọn mẫu

- [vat_temporary](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/7/174nd.signed.pdf): Chính sách VAT có thời hạn và ngoại lệ phải được xét khi rà câu1; không suy mọi SKU đều được giảm.
- [cit_documents](https://www.mof.gov.vn/tin-tuc-tai-chinh/tin-chinh-sach-tai-chinh/cac-khoan-chi-phi-duoc-tru-khi-tinh-thue-tndn-phai-co-du-hoa-don-chung-tu-theo-quy-dinh): Đối chiếu hướng dẫn TT20/2026 về chứng từ mua từ cá nhân và Mẫu02/TNDN, thay vì lấy công văn cũ làm toàn bộ căn cứ hiện hành.
- [accounting_scope](https://mof.gov.vn/tin-tuc-tai-chinh/tin-chinh-sach-tai-chinh/tap-huan-trien-khai-thong-tu-so-992025tt-btc): Chế độ kế toán và quyền tổ chức chứng từ; không biến mọi biểu mẫu thành checklist bắt buộc cho mọi doanh nghiệp.
- [pit_current](https://vanban.chinhphu.vn/?classid=1&docid=218684&pageid=27160): Kiểm tra danh tính và ngày hiệu lực NĐ253/2026, kết hợp đọc Điều46/50/51 trong DB.
- [pit_meals](https://portal.mof.gov.vn/hoidapcstc/home/cthoidap/164679): Đối chiếu hướng dẫn về tiền ăn giữa ca theo NĐ253/2026 ở ngày đang xét.
- [registration_base](https://vanban.chinhphu.vn/?classid=1&docid=214334&orggroupid=2&pageid=27160): Nguồn chuyên đề đăng ký doanh nghiệp cần rà bổ sung, hiện không có trong danh mục DB.
- [registration_amendment](https://vanban.chinhphu.vn/?classid=1&docid=218986&pageid=27160): NĐ296/2026 sửa NĐ168/2025; phải xét cùng nguồn nền khi chuẩn bị bổ sung, không chỉ nạp bản cũ.
- [provisions_amendment](https://vanban.chinhphu.vn/?classid=1&docid=205610&orggroupid=4&pageid=27160): Bộ chuyên đề dự phòng 48/2019 và sửa đổi24/2022 thiếu trong DB; cần rà tiếp tình trạng tại ngày nạp.
- [provisions_draft](https://www.mof.gov.vn/bo-tai-chinh/dong-gop-y-kien-du-thao-van-ban/ban-tiep-thu-giai-trinh-y-kien-gop-y-du-thao-thong-tu-huong-dan-viec-trich-lap-du-phong-va-xu-ly-cac-khoan-du-phong-da-trich-lap-tai-doanh-nghiep-thay-the-thong-tu-so-482019tt-btc-va-thong-tu-so-242022tt-btc): Có hồ sơ dự thảo thay thế trong9/2026; không được nạp dự thảo như quy định có hiệu lực, phải xác minh bản ban hành trước khi bổ sung.

## Tái lập phần kỹ thuật

Việc gán verdict là đọc/chấm thủ công trong file review, không được script tự suy từ status hay từ khóa. Script chỉ kiểm tra đủ50ID, ràng buộc hash, tính tổng và dựng tài liệu.

Source SHA256: `a35b68c7f024fc45ff44c4d38984372ec09f1230b0342c29949cc610cbe92d28`

Manual review SHA256: `70ae8223d7c213c0240fa116e05f03a9170dca1ace1b4f675dafed9a904b7898`
