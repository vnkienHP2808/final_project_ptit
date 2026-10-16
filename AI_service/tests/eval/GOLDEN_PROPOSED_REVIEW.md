# Bộ câu hỏi vàng đề xuất (50 câu)

Ghép từ các câu bản nháp đã chấm ✅ và các câu viết tay từ chunk thật. Chunk đích đã được kiểm tra còn hiệu lực tại `as_of_date`.
Phân bố: {"single_clause": 20, "multi_hop": 8, "temporal_validity": 8, "out_of_scope_easy": 4, "out_of_scope_hard": 4, "ambiguous": 6} (tổng 50).

### gqa_001 · single_clause
- **Câu hỏi:** Công ty tôi chuẩn bị ký hợp đồng mua một dây chuyền sản xuất của nhà cung cấp nước ngoài. Hợp đồng này bao gồm cả việc cung cấp máy móc và cử chuyên gia của họ sang Việt Nam để lắp đặt. Tuy nhiên, trong hợp đồng họ chỉ ghi một giá gộp cho cả gói, chứ không tách riêng giá trị máy móc là bao nhiêu, giá trị dịch vụ lắp đặt là bao nhiêu. Vậy khi tôi tính thuế nhà thầu để nộp thay, phần thuế giá trị gia tăng sẽ áp dụng tỷ lệ bao nhiêu ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** VAT
- **Đích:** 69/2025/TT-BTC · Điều 9 > Khoản 6 > Điểm c
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Nếu hợp đồng không tách riêng được giá trị máy móc, thiết bị và giá trị các dịch vụ thì áp dụng tỷ lệ 3% để tính thuế giá trị gia tăng trên doanh thu.
- **Nguồn gốc:** golden_candidates.gqa_001

### gqa_002 · single_clause
- **Câu hỏi:** Công ty mình vừa được gia hạn nộp tiền thuê đất năm 2026 theo chính sách gia hạn của Chính phủ. Sau đó mình rà lại và phải khai bổ sung làm tăng số tiền thuê đất của kỳ được gia hạn. Phần tăng thêm này có bị tính tiền chậm nộp trong thời gian gia hạn không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 245/2026/NĐ-CP · Điều 4
- **Nguồn phụ:** 245/2026/NĐ-CP · Điều 2 > Khoản 3–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không tính tiền chậm nộp trong khoảng thời gian được gia hạn đối với phần tăng thêm do khai bổ sung. Điều kiện: khai bổ sung và gửi cơ quan thuế trước khi hết thời hạn nộp được gia hạn thì phần tăng thêm cũng được gia hạn; khai bổ sung sau khi hết thời hạn gia hạn thì phần tăng thêm không được gia hạn.
- **Ghi chú:** NĐ 245/2026 dùng thuật ngữ 'tiền thuê đất' (khác thuế sử dụng đất). Điều kiện về thời điểm khai bổ sung nằm ở Điều 2 khoản 4.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_003 · single_clause
- **Câu hỏi:** Chào bạn, tôi đang kinh doanh một quán ăn vặt, giờ muốn mở thêm một chi nhánh nữa ở quận khác. Tôi có cần phải báo cáo gì cho cơ quan thuế không, hay cứ mở bán thôi? Nếu có thì làm thủ tục gì ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** VAT, HKD
- **Đích:** 18/2026/TT-BTC · Điều 3 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khi mở thêm địa điểm kinh doanh, hộ kinh doanh của bạn phải gửi Thông báo về việc thành lập địa điểm kinh doanh đến cơ quan thuế đang quản lý trụ sở chính. Thủ tục này được thực hiện theo Mẫu số 01/TB-ĐĐKD.
- **Nguồn gốc:** golden_candidates.gqa_006

### gqa_004 · single_clause
- **Câu hỏi:** Bên em mới chuyển sang dùng chứng từ khấu trừ thuế TNCN điện tử thay cho bản giấy. Em đã lưu hết các file chứng từ này trên máy tính của công ty rồi. Cho em hỏi ngoài việc lưu trữ ra thì công ty em còn có trách nhiệm gì nữa không ạ, ví dụ như khi cơ quan thuế yêu cầu kiểm tra chẳng hạn?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** INVOICE, TAX_ADMIN
- **Đích:** 254/2026/NĐ-CP · Điều 29 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Công ty bạn phải có trách nhiệm lưu trữ và bảo đảm tính toàn vẹn của toàn bộ các chứng từ điện tử đó. Ngoài ra, công ty phải chấp hành việc kiểm tra, đối chiếu của cơ quan thuế khi có yêu cầu.
- **Nguồn gốc:** golden_candidates.gqa_008

### gqa_005 · single_clause
- **Câu hỏi:** Bên em mới xuất một chứng từ khấu trừ thuế TNCN điện tử cho đối tác, gửi đi rồi mới thấy ghi sai địa chỉ của họ. Các thông tin quan trọng như mã số thuế, số tiền thì đúng hết rồi. Giờ em có phải lập lại chứng từ khác không hay xử lý thế nào ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** INVOICE, TAX_ADMIN
- **Đích:** 91/2026/TT-BTC · Điều 20 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Trường hợp này bạn không cần phải lập lại chứng từ. Bạn chỉ cần thông báo cho bên nhận về việc chứng từ đã lập sai và gửi thông báo cho cơ quan thuế theo mẫu quy định là được.
- **Nguồn gốc:** golden_candidates.gqa_011

### gqa_006 · single_clause
- **Câu hỏi:** Công ty em có thuê một chuyên gia người Pháp sang tư vấn ngắn ngày, ông này không ở Việt Nam đủ 183 ngày trong năm nay. Bên em chuyển khoản trả lương cho ông ấy vào ngày 30 tháng 6, nhưng phải đến ngày 5 tháng 7 ông ấy mới thực sự nhận được tiền vào tài khoản ở Pháp. Vậy cho em hỏi, thời điểm để tính thuế thu nhập cá nhân cho ông chuyên gia này là lúc nào ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** PIT
- **Đích:** 253/2026/NĐ-CP · Điều 64 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Thời điểm xác định thu nhập tính thuế là thời điểm công ty bạn trả thu nhập cho chuyên gia, hoặc là thời điểm chuyên gia đó nhận được thu nhập.
- **Nguồn gốc:** golden_candidates.gqa_013

### gqa_007 · single_clause
- **Câu hỏi:** Chào bạn, công ty tôi có một quỹ khuyến học. Vừa rồi quỹ có trao một suất học bổng toàn phần cho một bạn sinh viên, trong đó có cả tiền trợ cấp sinh hoạt hàng tháng. Cho tôi hỏi khoản học bổng này có bị tính thuế thu nhập cá nhân không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** PIT
- **Đích:** 253/2026/NĐ-CP · Điều 28 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Học bổng mà công ty bạn trao cho sinh viên, bao gồm cả tiền sinh hoạt phí, sẽ được miễn thuế thu nhập cá nhân. Công ty bạn chỉ cần lưu giữ các giấy tờ như quyết định cấp học bổng và chứng từ chi trả là được.
- **Nguồn gốc:** golden_candidates.gqa_014

### gqa_008 · single_clause
- **Câu hỏi:** Chào bạn, tôi vừa trúng đấu giá được cái biển số xe ngũ quý. Giờ có người trả giá cao hơn nhiều, tôi đang tính bán lại. Khoản tiền tôi nhận được từ việc bán lại biển số này có bị coi là thu nhập chịu thuế không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** PIT
- **Đích:** 253/2026/NĐ-CP · Điều 16 > Khoản 1–4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Khoản thu nhập bạn nhận được từ việc bán lại biển số xe trúng đấu giá được xem là một loại thu nhập khác và phải chịu thuế thu nhập cá nhân.
- **Nguồn gốc:** golden_candidates.gqa_015

### gqa_009 · single_clause
- **Câu hỏi:** Chào bạn, tôi vừa bán một mảnh đất, trên hợp đồng công chứng ghi giá bán là 2 tỷ đồng. Tôi có tham khảo thì giá đất nhà nước ở khu vực đó chỉ có 1.5 tỷ thôi. Vậy tôi phải nộp thuế thu nhập cá nhân tính trên giá nào và mức thuế là bao nhiêu phần trăm?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** PIT
- **Đích:** 253/2026/NĐ-CP · Điều 57 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Thuế thu nhập cá nhân sẽ được tính trên giá ghi trên hợp đồng chuyển nhượng là 2 tỷ đồng, với thuế suất là 2%.
- **Nguồn gốc:** golden_candidates.gqa_016

### gqa_010 · single_clause
- **Câu hỏi:** Bên tôi làm dịch vụ cho khách, xuất hoá đơn tháng 12 rồi nhưng khách khất nợ, hẹn qua tháng 1 mới trả. Lúc kê khai thuế thu nhập doanh nghiệp cuối năm, tôi có phải tính khoản tiền này vào doanh thu của năm nay không hay đợi năm sau nhận được tiền mới tính?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 113/VBHN-VPQH · Điều 8 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Doanh thu để tính thuế thu nhập doanh nghiệp được xác định là toàn bộ tiền cung ứng dịch vụ, không phân biệt đã thu được tiền hay chưa. Do đó, bạn phải tính khoản tiền này vào doanh thu của năm nay dù chưa thực nhận tiền.
- **Nguồn gốc:** golden_candidates.gqa_017

### gqa_011 · single_clause
- **Câu hỏi:** Chào bạn, công ty tôi chuyên về sản xuất đồ gỗ. Sắp tới chúng tôi dự định mua lại toàn bộ một xưởng mộc nhỏ khác đang hoạt động để mở rộng quy mô. Cho tôi hỏi trường hợp mua lại công ty khác như vậy thì cái dự án đầu tư mở rộng này của công ty tôi có được hưởng ưu đãi thuế thu nhập doanh nghiệp không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 19/VBHN-BTC · Điều 20 > Khoản 5 > Điểm c
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Theo quy định, ưu đãi thuế cho dự án đầu tư mở rộng sẽ không được áp dụng đối với trường hợp mở rộng do mua lại doanh nghiệp khác. Do đó, dự án của công ty bạn sẽ không được hưởng ưu đãi thuế này.
- **Nguồn gốc:** golden_candidates.gqa_018

### gqa_012 · single_clause
- **Câu hỏi:** Công ty tôi chuẩn bị mở một mỏ khai thác wonfram ở một xã miền núi thuộc vùng đặc biệt khó khăn. Diện tích mỏ nằm trong xã này chiếm hơn 70% tổng diện tích được giao. Cho tôi hỏi thuế thu nhập doanh nghiệp cho hoạt động này là bao nhiêu phần trăm?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 19/VBHN-BTC · Điều 11 > Khoản 5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với các mỏ tài nguyên quý hiếm có từ 70% diện tích trở lên ở địa bàn có điều kiện kinh tế - xã hội đặc biệt khó khăn, thuế suất thuế thu nhập doanh nghiệp là 40%.
- **Nguồn gốc:** golden_candidates.gqa_019

### gqa_013 · single_clause
- **Câu hỏi:** Công ty đấu giá của em đang chuẩn bị bán một lô đất để thi hành án theo yêu cầu của tòa án. Bên em không có thông tin gì về giá mua ban đầu của lô đất này cả. Vậy khi tính thuế thu nhập doanh nghiệp từ việc bán tài sản này, bên em xác định giá vốn của lô đất như thế nào cho đúng luật ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 19/VBHN-BTC · Điều 16 > Khoản 7
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Trường hợp này, giá vốn của lô đất được xác định bằng số tiền nợ phải trả theo quyết định của Tòa án, cộng với các khoản chi phí phát sinh khi chuyển nhượng nếu có hóa đơn, chứng từ hợp pháp.
- **Nguồn gốc:** golden_candidates.gqa_020

### gqa_014 · single_clause
- **Câu hỏi:** Chào bạn, tôi đang kinh doanh một cửa hàng tạp hóa nhỏ. Để tiết kiệm chi phí, tôi muốn nhờ vợ tôi, người cũng đang phụ giúp quản lý cửa hàng, kiêm luôn việc ghi chép sổ sách kế toán có được không? Hay là phải thuê người ngoài ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** HKD, ACCOUNTING
- **Đích:** 152/2025/TT-BTC · Điều 2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Được ạ. Chủ hộ kinh doanh có thể bố trí vợ mình làm kế toán, kể cả khi người đó đang kiêm nhiệm vị trí quản lý tại cửa hàng.
- **Nguồn gốc:** golden_candidates.gqa_021

### gqa_015 · single_clause
- **Câu hỏi:** Năm 2026 hộ kinh doanh của tôi dự kiến có doanh thu khoảng 980 triệu đồng. Tôi có phải nộp thuế thu nhập cá nhân không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** HKD, PIT
- **Đích:** 68/2026/NĐ-CP · Điều 4 > Khoản 1–3
- **Nguồn phụ:** 141/2026/NĐ-CP · Điều 1 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không. Cá nhân kinh doanh có doanh thu năm từ 01 tỷ đồng trở xuống không phải nộp thuế TNCN (NĐ 68/2026 Điều 4, ngưỡng 500 triệu đã được NĐ 141/2026 sửa thành 01 tỷ). 980 triệu nằm dưới ngưỡng.
- **Ghi chú:** Thay cho câu 480 triệu của bản trước: 'năm ngoái' (2025) khi đó áp dụng ngưỡng 100 triệu của TT 40/2021 nên kết luận khác.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_016 · single_clause
- **Câu hỏi:** Tôi và vài người bạn đang lập một công ty TNHH chuyên về dịch vụ kế toán. Có một công ty khác muốn góp vốn vào 50% để trở thành thành viên. Không biết họ góp vốn với tỷ lệ cao như vậy có được không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** ACCOUNTING
- **Đích:** 02/VBHN-BTC · Điều 26
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không được. Một tổ chức chỉ được góp vốn tối đa 35% vốn điều lệ của một công ty dịch vụ kế toán. Nếu có nhiều tổ chức cùng góp vốn thì tổng tỷ lệ góp vốn của họ cũng không được vượt quá 35%.
- **Nguồn gốc:** golden_candidates.gqa_026

### gqa_017 · single_clause
- **Câu hỏi:** Bên mình là công ty có vốn đầu tư nước ngoài, chọn đô la Mỹ làm đơn vị tiền tệ trong kế toán. Giờ cuối năm làm báo cáo tài chính để nộp ở Việt Nam thì phải đổi sang tiền Việt. Lúc đổi có một khoản chênh lệch tỷ giá, mình không biết phải ghi nhận khoản này vào mục nào trên báo cáo? Có cần phải ghi chú gì thêm không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** ACCOUNTING
- **Đích:** 99/2025/TT-BTC · Điều 6 > Khoản 3 > Điểm b–c
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khoản chênh lệch tỷ giá phát sinh khi chuyển đổi báo cáo tài chính từ ngoại tệ sang Đồng Việt Nam sẽ được ghi nhận vào chỉ tiêu “Chênh lệch tỷ giá hối đoái” thuộc phần vốn chủ sở hữu của Báo cáo tình hình tài chính. Ngoài ra, doanh nghiệp phải trình bày rõ ảnh hưởng của việc chuyển đổi này trên Bản thuyết minh Báo cáo tài chính.
- **Nguồn gốc:** golden_candidates.gqa_028

### gqa_018 · single_clause
- **Câu hỏi:** Chào bạn, công ty mình làm quyết toán thuế thu nhập doanh nghiệp cuối năm. Tổng số tiền thuế đã tạm nộp 4 quý là 100 triệu, nhưng số thuế thực tế phải nộp cả năm chỉ có 85 triệu. Vậy khoản 15 triệu nộp dư ra này được xác định là gì?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 80/2021/TT-BTC · Điều 17 > Khoản 3 > Điểm b (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Khoản tiền thuế công ty bạn đã nộp nhiều hơn số phải nộp theo quyết toán được xác định là số thuế nộp thừa. Việc xử lý khoản nộp thừa này sẽ được thực hiện theo quy định của pháp luật về quản lý thuế.
- **Nguồn gốc:** golden_candidates.gqa_030

### gqa_019 · single_clause
- **Câu hỏi:** Chào bạn, công ty tôi vừa mới nhận được quyết định thu hồi giấy phép đăng ký kinh doanh từ cơ quan nhà nước. Giờ tôi muốn làm thủ tục xin khoanh số nợ thuế còn lại thì cần chuẩn bị giấy tờ gì liên quan đến quyết định này không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 89/2026/TT-BTC · Điều 84 > Khoản 1 > Điểm a (phần 2/2)
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Để làm thủ tục khoanh nợ thuế trong trường hợp này, bạn cần nộp bản sao quyết định thu hồi giấy chứng nhận đăng ký kinh doanh của cơ quan có thẩm quyền.
- **Nguồn gốc:** golden_candidates.gqa_031

### gqa_020 · single_clause
- **Câu hỏi:** Chào bạn, bên công ty mình vừa làm so sánh tỷ suất lợi nhuận với mấy công ty độc lập trong ngành. Sau khi so sánh xong thì thấy tính ra số thuế thu nhập doanh nghiệp của công ty mình thấp hơn số đã kê khai ban đầu. Vậy công ty có được điều chỉnh lại để nộp ít thuế đi không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 255/2026/NĐ-CP · Điều 14 > Khoản 4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Kết quả so sánh tỷ suất lợi nhuận là căn cứ để xác định thu nhập chịu thuế, nhưng không được làm giảm nghĩa vụ thuế thu nhập doanh nghiệp mà công ty bạn phải nộp cho nhà nước.
- **Nguồn gốc:** golden_candidates.gqa_032

### gqa_021 · multi_hop
- **Câu hỏi:** Tôi có cửa hàng tạp hóa nhỏ, dự kiến doanh thu năm 2026 khoảng 800 triệu đồng. Do bận việc gia đình nên tôi chưa nộp hồ sơ thuế quý 1 năm 2026 và cũng chưa báo số tài khoản ngân hàng cho cơ quan thuế. Hạn chót để tôi bổ sung thông báo số tài khoản là ngày nào?
- **Mốc ngày:** 2026-07-10  ·  **Loại thuế:** HKD, PIT
- **Đích:** 50/2026/TT-BTC · Điều 4 > Khoản 1–3
- **Nguồn phụ:** 18/2026/TT-BTC · Điều 9 > Khoản 1–4
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Hạn chót gửi Thông báo số tài khoản/số hiệu ví điện tử (Mẫu số 01/BK-STK) là ngày 31/7/2026. Tại mốc 10/7/2026 vẫn còn thời hạn.
- **Ghi chú:** Mốc đặt ở 10/7/2026 để hạn 31/7/2026 chưa qua; nếu hỏi sau 31/7/2026 thì hạn đã quá, nguồn không nêu hệ quả.
- **Nguồn gốc:** golden_candidates.gqa_036

### gqa_022 · multi_hop
- **Câu hỏi:** Công ty tôi vừa bán hàng xuất hóa đơn điện tử có mã của cơ quan thuế, vừa phải lập chứng từ khấu trừ thuế thu nhập cá nhân điện tử cho nhân viên. Cho tôi hỏi, với cả hai loại giấy tờ điện tử này, công ty có những nghĩa vụ chung nào về việc lưu trữ và làm việc với cơ quan thuế không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** INVOICE, TAX_ADMIN
- **Đích:** 254/2026/NĐ-CP · Điều 29 > Khoản 4–5
- **Nguồn phụ:** 123/2020/NĐ-CP · Điều 22 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đối với cả hóa đơn điện tử và chứng từ khấu trừ thuế điện tử, công ty bạn có trách nhiệm chung là phải lưu trữ, đảm bảo tính toàn vẹn của chúng và tuân thủ các quy định về an toàn dữ liệu. Ngoài ra, công ty phải chấp hành việc kiểm tra, đối chiếu của cơ quan thuế và các cơ quan có thẩm quyền.
- **Ghi chú:** quan hệ: B replaces A
- **Nguồn gốc:** golden_candidates.gqa_040

### gqa_023 · multi_hop
- **Câu hỏi:** Công ty tôi chuyên nhập khẩu hàng hóa. Giả sử sau này hải quan nghi ngờ tôi khai giá thấp và họ quyết định tính lại thuế. Vậy họ có quyền tính lại toàn bộ số thuế phải nộp hay chỉ tính lại phần giá trị hàng hóa thôi? Và họ sẽ xem xét những giấy tờ, thông tin gì của công ty tôi để ra quyết định?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 108/2025/QH15 · Điều 25 > Khoản 2–3
- **Nguồn phụ:** 38/2019/QH14 · Điều 49 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Cơ quan hải quan có quyền ấn định toàn bộ số tiền thuế phải nộp hoặc chỉ ấn định từng yếu tố để tính thuế (ví dụ như giá trị hàng hóa). Để làm vậy, họ sẽ căn cứ vào hàng hóa thực tế, hồ sơ hải quan, sổ sách kế toán và các tài liệu, dữ liệu liên quan khác.
- **Ghi chú:** quan hệ: B replaces A
- **Nguồn gốc:** golden_candidates.gqa_042

### gqa_024 · multi_hop
- **Câu hỏi:** Công ty tôi chuyên viết phần mềm. Trước đây tôi nghe nói nếu cung cấp phần mềm hóa đơn tự in không đúng chuẩn thì bị phạt tới 8 triệu đồng. Giờ tôi xem quy định mới áp dụng từ năm 2026 thì chỉ thấy nói về hóa đơn điện tử thôi. Vậy có phải là từ 2026, lỗi về phần mềm hóa đơn tự in không còn bị xử phạt theo mục này nữa không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** INVOICE, PENALTY
- **Đích:** 310/2025/NĐ-CP · Điều 1 > Khoản 18
- **Nguồn phụ:** 125/2020/NĐ-CP · Điều 31 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Đúng. NĐ 125/2020 Điều 31 từng phạt 4–8 triệu đồng đối với cung cấp phần mềm hóa đơn tự in hoặc phần mềm hóa đơn điện tử không đảm bảo nguyên tắc. NĐ 310/2025 (hiệu lực từ 16/01/2026) sửa Điều 31 chỉ còn phạt hành vi cung cấp giải pháp khởi tạo, kết nối, truyền, nhận, lưu trữ, xử lý dữ liệu hóa đơn điện tử không đảm bảo nguyên tắc; không còn nêu riêng phần mềm hóa đơn tự in.
- **Ghi chú:** quan hệ: B amends A
- **Nguồn gốc:** golden_candidates.gqa_033 (sửa)

### gqa_025 · multi_hop
- **Câu hỏi:** Công ty TNHH của tôi hoạt động đủ 12 tháng năm 2025, có tổng doanh thu khoảng 900 triệu đồng; không phải công ty con và không có quan hệ liên kết. Năm 2026 công ty có phải nộp thuế thu nhập doanh nghiệp không? Quý I tôi đã tạm nộp thì xử lý thế nào?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 141/2026/NĐ-CP · Điều 2
- **Nguồn phụ:** 141/2026/NĐ-CP · Điều 4 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Công ty được miễn thuế TNDN năm 2026 vì tổng doanh thu năm trước liền kề từ 01 tỷ đồng trở xuống và không thuộc trường hợp công ty con hoặc công ty có quan hệ liên kết bị loại trừ. Vì đã tạm nộp quý I/2026, công ty không phải tạm nộp các quý tiếp theo và được bù trừ hoặc hoàn trả số nộp thừa.
- **Ghi chú:** Hai Điều trong cùng NĐ 141/2026: Điều 2 (điều kiện miễn) và Điều 4 khoản 2 (chuyển tiếp). Câu hỏi đã nêu hoạt động đủ 12 tháng năm 2025, không phải công ty con và không có quan hệ liên kết. Văn bản gốc NĐ 320/2025 không có trong kho.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_026 · multi_hop
- **Câu hỏi:** Công ty tôi là doanh nghiệp siêu nhỏ, nghe nói năm nay được gia hạn nộp thuế GTGT. Tiền thuế GTGT quý III/2026 được lùi đến ngày nào, và tôi phải gửi giấy đề nghị gia hạn chậm nhất khi nào?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** VAT, TAX_ADMIN
- **Đích:** 245/2026/NĐ-CP · Điều 2 > Khoản 1–2
- **Nguồn phụ:** 245/2026/NĐ-CP · Điều 3 > Khoản 1–2; 245/2026/NĐ-CP · Điều 3 > Khoản 3–5; 245/2026/NĐ-CP · Điều 1 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Thuế GTGT kỳ quý III/2026 được gia hạn chậm nhất đến ngày 30/12/2026. Văn bản đề nghị gia hạn gửi lần đầu cùng hồ sơ khai thuế, chậm nhất ngày 02/11/2026; gửi sau ngày này thì không được gia hạn. Doanh nghiệp nhỏ và siêu nhỏ thuộc đối tượng áp dụng.
- **Ghi chú:** Thời hạn nằm ở Điều 2, thủ tục và hạn gửi đề nghị nằm ở Điều 3; đối tượng ở Điều 1.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_027 · multi_hop
- **Câu hỏi:** Công ty tôi tự rà soát thấy kỳ khai thuế GTGT của 3 năm trước khai sai căn cứ tính thuế dẫn đến thiếu thuế, nhưng các nghiệp vụ đã ghi đầy đủ trên sổ kế toán. Cơ quan thuế chưa phát hiện và chưa có quyết định kiểm tra nào. Giờ khai bổ sung và nộp đủ thuế thiếu thì có được không, có bị phạt không, và có phải nộp tiền chậm nộp không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 108/2025/QH15 · Điều 12 > Khoản 5 > Điểm a–d
- **Nguồn phụ:** 108/2025/QH15 · Điều 44 > Khoản 1–2; 108/2025/QH15 · Điều 45 > Khoản 1–3; 108/2025/QH15 · Điều 16 > Khoản 1
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Được khai bổ sung trong thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thanh tra, kiểm tra công bố quyết định. Hành vi khai sai căn cứ tính thuế mà nghiệp vụ đã ghi nhận đầy đủ trên sổ kế toán (Điều 45 khoản 2) không bị xử phạt nếu đã khai bổ sung và tự nộp đủ thuế trước khi cơ quan thuế công bố quyết định kiểm tra, hoặc trước khi cơ quan thuế hay cơ quan có thẩm quyền khác phát hiện. Công ty vẫn phải nộp tiền chậm nộp trên số thuế tăng thêm do khai bổ sung (Điều 16 khoản 1 điểm b và e).
- **Ghi chú:** Kết luận 'không bị phạt' chỉ đúng với hành vi khai sai theo Điều 45 khoản 2; sót doanh thu chưa ghi sổ có thể thuộc nhóm hành vi khác.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_028 · multi_hop
- **Câu hỏi:** Hộ kinh doanh của tôi bán tạp hóa (hàng hóa chịu thuế GTGT), năm 2026 dự kiến doanh thu khoảng 2 tỷ đồng. Tôi có phải nộp thuế GTGT không, và kê khai theo tháng hay theo quý?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** HKD, VAT
- **Đích:** 68/2026/NĐ-CP · Điều 3 > Khoản 1–2
- **Nguồn phụ:** 68/2026/NĐ-CP · Điều 10 > Khoản 1–2; 141/2026/NĐ-CP · Điều 1 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Doanh thu năm trên ngưỡng 01 tỷ đồng (sau khi NĐ 141/2026 sửa 500 triệu thành 01 tỷ) thì thuộc đối tượng chịu thuế GTGT, tính trực tiếp bằng tỷ lệ % nhân doanh thu. Doanh thu năm từ 50 tỷ đồng trở xuống thì khai và nộp thuế GTGT theo quý.
- **Ghi chú:** Đã cố định ngành tạp hóa vì hàng hóa, dịch vụ thuộc Điều 5 Luật GTGT (ví dụ dạy học) vẫn không chịu thuế dù doanh thu lớn.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_029 · temporal_validity · cặp T4
- **Câu hỏi:** Công ty tôi là doanh nghiệp siêu nhỏ. Cơ quan thuế vừa kiểm tra và kết luận sổ kế toán quý I năm 2026 của công ty không đầy đủ, không hợp pháp. Cơ quan thuế có thể ấn định số thuế phải nộp theo tỷ lệ trên doanh thu không?
- **Mốc ngày:** 2026-05-15  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 38/2019/QH14 · Điều 50 > Khoản 4–5
- **Nguồn phụ:** 108/2025/QH15 · Điều 24 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Luật Quản lý thuế 38/2019 Điều 50 khoản 4: người nộp thuế có quy mô doanh thu tối đa bằng mức cao nhất của doanh nghiệp siêu nhỏ, qua kiểm tra bị phát hiện sổ kế toán, hóa đơn, chứng từ không đầy đủ, không hợp pháp hoặc kê khai không đúng thực tế thì bị ấn định số tiền thuế theo tỷ lệ trên doanh thu.
- **Ghi chú:** Cặp T4: luật cũ gắn với quy mô doanh nghiệp siêu nhỏ; luật mới (từ 01/07/2026) gắn với phương pháp nộp thuế. Kỳ quý I/2026 đã kết thúc tại mốc 15/05/2026.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_030 · temporal_validity · cặp T4
- **Câu hỏi:** Công ty tôi là doanh nghiệp siêu nhỏ. Cơ quan thuế vừa kiểm tra và kết luận sổ kế toán quý III năm 2026 của công ty không đầy đủ, không hợp pháp. Cơ quan thuế có thể ấn định số thuế phải nộp theo tỷ lệ trên doanh thu không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN
- **Đích:** 108/2025/QH15 · Điều 24 > Khoản 1–2
- **Nguồn phụ:** 252/2026/NĐ-CP · Điều 36 > Khoản 2 > Điểm b; 38/2019/QH14 · Điều 50 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có thể, tùy phương pháp nộp thuế của công ty. Luật 108/2025 Điều 24 khoản 2 cho phép ấn định thuế khi không phản ánh đầy đủ, trung thực số liệu trên sổ kế toán. NĐ 252/2026 Điều 36 khoản 2 điểm b: ấn định theo tỷ lệ trên doanh thu áp dụng với người nộp thuế GTGT theo phương pháp tính trực tiếp, TNCN theo thuế suất nhân doanh thu, hoặc TNDN theo tỷ lệ % trên doanh thu; trường hợp khác thì ấn định từng yếu tố. Các điều này không nhắc điều kiện quy mô doanh nghiệp siêu nhỏ như luật cũ.
- **Ghi chú:** Kỳ quý III/2026 đã kết thúc (30/09/2026) tại mốc 16/10/2026.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_031 · temporal_validity · cặp T1
- **Câu hỏi:** Năm 2025 cửa hàng tạp hóa của tôi bán được khoảng 800 triệu đồng. Tôi có phải nộp thuế GTGT không?
- **Mốc ngày:** 2025-12-01  ·  **Loại thuế:** HKD, VAT
- **Đích:** 40/2021/TT-BTC · Điều 4 > Khoản 1–3
- **Nguồn phụ:** 68/2026/NĐ-CP · Điều 3 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Theo Thông tư 40/2021, hộ kinh doanh có doanh thu năm từ 100 triệu đồng trở xuống mới không phải nộp thuế GTGT và TNCN; 800 triệu vượt ngưỡng nên phải nộp.
- **Ghi chú:** Cặp T1: ngưỡng 100 triệu (TT 40/2021, hiệu lực đến 05/03/2026) so với 01 tỷ (NĐ 68/2026 + NĐ 141/2026).
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_032 · temporal_validity · cặp T1
- **Câu hỏi:** Năm 2026 cửa hàng tạp hóa của tôi dự kiến bán được khoảng 800 triệu đồng. Tôi có phải nộp thuế GTGT không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** HKD, VAT
- **Đích:** 68/2026/NĐ-CP · Điều 3 > Khoản 1–2
- **Nguồn phụ:** 141/2026/NĐ-CP · Điều 1 > Khoản 1–2; 40/2021/TT-BTC · Điều 4 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không. Hộ kinh doanh có doanh thu năm từ 01 tỷ đồng trở xuống thuộc đối tượng không chịu thuế GTGT (NĐ 68/2026 Điều 3, ngưỡng 500 triệu đã được NĐ 141/2026 sửa thành 01 tỷ). 800 triệu nằm dưới ngưỡng.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_033 · temporal_validity · cặp T2
- **Câu hỏi:** Công ty kế toán của tôi vừa nhận khoản tiền khách tạm ứng để bảo đảm thực hiện hợp đồng dịch vụ tư vấn thuế (đây là khoản tạm ứng theo hợp đồng, không phải tiền đặt cọc theo Bộ luật Dân sự). Tôi có phải xuất hóa đơn ngay lúc nhận khoản này không?
- **Mốc ngày:** 2025-03-01  ·  **Loại thuế:** INVOICE
- **Đích:** 123/2020/NĐ-CP · Điều 9 > Khoản 1–3
- **Nguồn phụ:** 254/2026/NĐ-CP · Điều 9 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không. Theo NĐ 123/2020 Điều 9 khoản 2, thu tiền đặt cọc hoặc tạm ứng để đảm bảo thực hiện hợp đồng dịch vụ kế toán, kiểm toán, tư vấn tài chính, thuế... được loại trừ khỏi trường hợp lập hóa đơn tại thời điểm thu tiền; hóa đơn lập khi hoàn thành dịch vụ.
- **Ghi chú:** Cặp T2: NĐ 123/2020 (đến 01/07/2026) loại trừ cả tạm ứng; NĐ 254/2026 chỉ loại trừ đặt cọc theo Bộ luật Dân sự. Việc khoản tiền là tạm ứng hay đặt cọc căn cứ thỏa thuận thực tế trong hợp đồng, không chỉ theo tên gọi.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_034 · temporal_validity · cặp T2
- **Câu hỏi:** Công ty kế toán của tôi vừa nhận khoản tiền khách tạm ứng để bảo đảm thực hiện hợp đồng dịch vụ tư vấn thuế (đây là khoản tạm ứng theo hợp đồng, không phải tiền đặt cọc theo Bộ luật Dân sự). Tôi có phải xuất hóa đơn ngay lúc nhận khoản này không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** INVOICE
- **Đích:** 254/2026/NĐ-CP · Điều 9 > Khoản 1–3
- **Nguồn phụ:** 123/2020/NĐ-CP · Điều 9 > Khoản 1–3
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Có. Theo NĐ 254/2026 Điều 9 khoản 2, khi thu tiền trước hoặc trong lúc cung cấp dịch vụ thì lập hóa đơn tại thời điểm thu tiền; chỉ riêng tiền đặt cọc theo Bộ luật Dân sự để bảo đảm thực hiện hợp đồng mới được loại trừ, khoản tạm ứng không phải đặt cọc thì không được loại trừ.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_035 · temporal_validity · cặp T3
- **Câu hỏi:** Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?
- **Mốc ngày:** 2025-12-01  ·  **Loại thuế:** TAX_ADMIN, VAT
- **Đích:** 38/2019/QH14 · Điều 47 > Khoản 1–5
- **Nguồn phụ:** 108/2025/QH15 · Điều 12 > Khoản 5 > Điểm a–d
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Được. Luật Quản lý thuế 38/2019 cho phép khai bổ sung trong 10 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thuế công bố quyết định thanh tra, kiểm tra; 7 năm vẫn trong hạn.
- **Ghi chú:** Cặp T3: thời hạn khai bổ sung 10 năm (Luật 38/2019) đổi thành 05 năm (Luật 108/2025, hiệu lực 01/07/2026).
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_036 · temporal_validity · cặp T3
- **Câu hỏi:** Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** TAX_ADMIN, VAT
- **Đích:** 108/2025/QH15 · Điều 12 > Khoản 5 > Điểm a–d
- **Nguồn phụ:** 38/2019/QH14 · Điều 47 > Khoản 1–5; 252/2026/NĐ-CP · Điều 12 > Khoản 7–10; 108/2025/QH15 · Điều 44 > Khoản 5–10
- **must_refuse:** False  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Không được khai bổ sung vì đã quá thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ có sai sót. Tuy nhiên, công ty được bổ sung hồ sơ giải trình với cơ quan thuế theo khoản 8 Điều 12 NĐ 252/2026. Hết hạn khai bổ sung không đồng nghĩa hết nghĩa vụ thuế: theo khoản 7–8 Điều 44 Luật 108/2025, dù quá thời hiệu xử phạt, khi phát hiện vi phạm vẫn phải nộp đủ thuế thiếu và tiền chậm nộp trong phạm vi 10 năm trở về trước kể từ ngày phát hiện. Không thể chỉ dựa vào việc kỳ thuế cách đây 7 năm để kết luận đã hết thời hiệu xử phạt; thời điểm tính thời hiệu được xác định theo pháp luật về xử lý vi phạm hành chính.
- **Ghi chú:** Đã kiểm tra chuyển tiếp tại Luật 108 Điều 53, NĐ 252 Điều 75 và TT 89 Điều 100: không có quy định giữ hạn khai bổ sung 10 năm cho tình huống này. Quyền bổ sung hồ sơ giải trình khi quá 05 năm căn cứ NĐ 252 Điều 12 khoản 8, khác khoản 4 dành cho kỳ đã thanh tra, kiểm tra. Luật 108 Điều 44 khoản 7–8 quy định thời hiệu xử phạt và nghĩa vụ nộp thuế, tiền chậm nộp khi quá thời hiệu; không dùng điều này làm hướng dẫn thủ tục tự nộp. Các khoản cần viện dẫn nằm trong chunk Điều 12 khoản 7–10 và Điều 44 khoản 5–10.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_037 · out_of_scope_easy
- **Câu hỏi:** Cuối ngày quán cơm của tôi hay bị thừa cơm nguội. Có cách nào hay ho để chế biến lại thành món mới cho ngày mai bán không, chứ bỏ đi thì phí quá?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: nấu ăn
- **Nguồn gốc:** golden_candidates.gqa_058

### gqa_038 · out_of_scope_easy
- **Câu hỏi:** Dự báo thời tiết cuối tuần này ở Hà Nội thế nào nhỉ? Mình đang định tổ chức một buổi bán hàng ngoài trời cho cửa hàng.
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thời tiết
- **Nguồn gốc:** golden_candidates.gqa_059

### gqa_039 · out_of_scope_easy
- **Câu hỏi:** Bên anh có một cửa hàng nhỏ, giờ muốn làm một cái web đơn giản để khách đặt hàng online. Anh nghe nói tự học Python cũng làm được. Giờ anh đang phân vân giữa học Django hay Flask để làm cái web bán hàng có giỏ hàng với thanh toán qua chuyển khoản thôi. Theo em thì với người mới như anh, cái nào dễ học và làm ra sản phẩm nhanh hơn?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: lập trình Python
- **Nguồn gốc:** golden_candidates.gqa_060

### gqa_040 · out_of_scope_easy
- **Câu hỏi:** Công việc kinh doanh bận rộn quá, ngồi nhiều nên tôi hay bị đau lưng. Có bài tập nào đơn giản tập ngay tại văn phòng mà không cần dụng cụ gì không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: sức khỏe và thể dục
- **Nguồn gốc:** golden_candidates.gqa_063

### gqa_041 · out_of_scope_hard
- **Câu hỏi:** Chào bạn, tôi đang lên kế hoạch tài chính cho công ty vào năm 2026. Cho tôi hỏi, với mỗi nhân viên ký hợp đồng lao động, thì tổng cộng công ty tôi phải trích đóng bao nhiêu phần trăm cho các loại bảo hiểm xã hội bắt buộc? Và phần của người lao động bị trừ vào lương là bao nhiêu?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: tỷ lệ đóng bảo hiểm xã hội bắt buộc của người lao động và doanh nghiệp năm 2026
- **Nguồn gốc:** golden_candidates.gqa_064

### gqa_042 · out_of_scope_hard
- **Câu hỏi:** Chào bạn, công ty mình mới thiết kế xong logo cho thương hiệu cà phê mới. Giờ mình muốn đi đăng ký độc quyền ở Cục Sở hữu trí tuệ thì ngoài cái đơn đăng ký ra, mình cần nộp thêm mấy cái mẫu logo và kích thước quy định là bao nhiêu không nhỉ? Với cả mình vừa chuyển khoản phí rồi thì có cần nộp kèm biên lai không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thủ tục đăng ký bảo hộ nhãn hiệu độc quyền tại Cục Sở hữu trí tuệ
- **Nguồn gốc:** golden_candidates.gqa_065

### gqa_043 · out_of_scope_hard
- **Câu hỏi:** Chào bạn, công ty cổ phần của tôi có 3 cổ đông sáng lập, giờ làm ăn không hiệu quả nên chúng tôi muốn giải thể. Sắp tới chúng tôi sẽ họp Đại hội đồng cổ đông để thông qua việc này. Vậy cho tôi hỏi, cần ít nhất bao nhiêu phần trăm số cổ phần có biểu quyết của các cổ đông dự họp tán thành thì nghị quyết giải thể mới được thông qua ạ? Giả sử điều lệ công ty không có quy định gì khác về việc này nhé.
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: thủ tục giải thể công ty cổ phần theo Luật Doanh nghiệp
- **Nguồn gốc:** golden_candidates.gqa_067

### gqa_044 · out_of_scope_hard
- **Câu hỏi:** Bên công ty tôi có tài xế lái xe tải nhẹ. Hôm trước liên hoan cuối năm cậu ấy có uống một cốc bia rồi lái xe về, bị cảnh sát giao thông dừng xe kiểm tra thì nồng độ cồn chưa đến 0,25 miligam trên một lít khí thở. Cho tôi hỏi với lỗi này thì tài xế của tôi bị phạt bao nhiêu tiền và có bị tước bằng lái không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** —
- **Đích:** — · —
- **must_refuse:** True  ·  **needs_clarification:** False
- **Đáp án tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Ghi chú:** chủ đề gợi ý: mức xử phạt người điều khiển xe ô tô vi phạm nồng độ cồn
- **Nguồn gốc:** golden_candidates.gqa_068

### gqa_045 · ambiguous
- **Câu hỏi:** Bên công ty mình mới mua một chiếc xe 7 chỗ giá chưa thuế là 2 tỷ đồng. Kế toán hỏi mình là tiền thuế GTGT đầu vào cho xe này có được khấu trừ hết không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** VAT
- **Đích:** 18/VBHN-BTC · Điều 24 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Cần hỏi lại mục đích sử dụng xe: có dùng vào kinh doanh vận chuyển hàng hóa, hành khách, kinh doanh du lịch, khách sạn, hoặc làm mẫu và lái thử cho kinh doanh ô tô hay không. Thuộc các trường hợp đó thì được khấu trừ đầy đủ; không thuộc thì xe chở người từ 9 chỗ trở xuống có giá trên 1,6 tỷ đồng chỉ được khấu trừ phần tương ứng 1,6 tỷ đồng.
- **Ghi chú:** Đã bỏ chi tiết 'để sếp đi lại' khỏi câu hỏi (làm lộ mục đích) và thêm ngoại lệ xe làm mẫu, lái thử vào đáp án.
- **Nguồn gốc:** golden_candidates.gqa_072

### gqa_046 · ambiguous
- **Câu hỏi:** Bên em mới có dự án đầu tư mới, nghe nói được hưởng thuế suất ưu đãi 17%. Cho em hỏi mức thuế này được áp dụng trong bao lâu vậy ạ?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 19/VBHN-BTC · Điều 19 > Khoản 4–5
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Để xác định thời gian áp dụng là 10 năm hay vĩnh viễn, anh/chị cần cho biết dự án của mình được hưởng ưu đãi thuế 17% là do ngành nghề, địa bàn đầu tư hay một hoạt động cụ thể nào ạ?
- **Ghi chú:** thiếu: Lý do dự án được hưởng ưu đãi thuế 17% (do ngành nghề, địa bàn hay một hoạt động cụ thể).
- **Nguồn gốc:** golden_candidates.gqa_077

### gqa_047 · ambiguous
- **Câu hỏi:** Tôi mở quán cà phê theo hình thức hộ kinh doanh. Vậy tôi có phải nộp thuế GTGT không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** HKD, VAT
- **Đích:** 68/2026/NĐ-CP · Điều 3 > Khoản 1–2
- **Nguồn phụ:** 141/2026/NĐ-CP · Điều 1 > Khoản 1–2
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Cần hỏi lại doanh thu năm của hộ kinh doanh. Từ 01 tỷ đồng trở xuống thì không chịu thuế GTGT; trên 01 tỷ đồng thì chịu thuế GTGT, tính bằng tỷ lệ % nhân doanh thu.
- **Ghi chú:** Biến số thiếu: doanh thu năm so với ngưỡng 01 tỷ (NĐ 68/2026 Điều 3 đã sửa bởi NĐ 141/2026).
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_048 · ambiguous
- **Câu hỏi:** Công ty TNHH của tôi là doanh nghiệp nhỏ, vừa được cấp Giấy chứng nhận đăng ký doanh nghiệp lần đầu hồi đầu năm 2025. Công ty tôi có được miễn thuế thu nhập doanh nghiệp không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** CIT
- **Đích:** 20/2026/NĐ-CP · Điều 7 > Khoản 3
- **Nguồn phụ:** 141/2026/NĐ-CP · Điều 2
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Cần hỏi lại: (1) công ty có thuộc trường hợp loại trừ không: thành lập mới do sáp nhập, hợp nhất, chia, tách, chuyển đổi chủ sở hữu hoặc loại hình; hoặc người đại diện theo pháp luật, thành viên hợp danh hay người góp vốn cao nhất từng giữ vai trò tương tự ở doanh nghiệp đang hoạt động hoặc mới giải thể chưa đủ 12 tháng. (2) Nếu không thuộc diện loại trừ thì doanh nghiệp nhỏ và vừa đăng ký lần đầu được miễn thuế TNDN 03 năm liên tục kể từ năm đầu được cấp Giấy chứng nhận; nếu đồng thời đủ điều kiện miễn theo NĐ 141/2026 (doanh thu năm trước liền kề từ 01 tỷ đồng trở xuống, không phải công ty con hoặc liên kết) thì được chọn ưu đãi có lợi nhất.
- **Ghi chú:** Đã đổi sang đích NĐ 20/2026 Điều 7 khoản 3 (hướng dẫn NQ 198/2025); NĐ 141/2026 là chính sách thứ hai nên đưa vào nguồn phụ.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_049 · ambiguous
- **Câu hỏi:** Công ty tôi có được gia hạn nộp thuế GTGT năm 2026 không?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** VAT, TAX_ADMIN
- **Đích:** 245/2026/NĐ-CP · Điều 1 > Khoản 1–2
- **Nguồn phụ:** 245/2026/NĐ-CP · Điều 2 > Khoản 1–2; 245/2026/NĐ-CP · Điều 3 > Khoản 3–5
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Cần hỏi lại: công ty hoạt động trong ngành kinh tế thuộc Phụ lục I của NĐ 245/2026 hay là doanh nghiệp nhỏ hoặc siêu nhỏ, và kỳ tính thuế nào (tháng 5 đến tháng 9/2026, quý II, quý III). Thuộc đối tượng thì được gia hạn tối đa 05 tháng; phải gửi văn bản đề nghị gia hạn chậm nhất ngày 02/11/2026.
- **Ghi chú:** Biến số thiếu: ngành hoặc quy mô doanh nghiệp, và kỳ tính thuế.
- **Nguồn gốc:** viết tay từ chunk trong DB

### gqa_050 · ambiguous
- **Câu hỏi:** Hộ kinh doanh của tôi nộp thừa thuế thu nhập cá nhân của kỳ tính thuế quý III năm 2026, giờ muốn xin hoàn thì phải dùng tờ khai mẫu nào?
- **Mốc ngày:** 2026-10-16  ·  **Loại thuế:** PIT, HKD
- **Đích:** 18/2026/TT-BTC · Điều 5 > Khoản 1–2
- **Nguồn phụ:** 50/2026/TT-BTC · Điều 2
- **must_refuse:** False  ·  **needs_clarification:** True
- **Đáp án tham chiếu:** Cần hỏi lại hộ kinh doanh đang nộp thuế TNCN theo phương pháp nào. Theo thuế suất nhân doanh thu tính thuế: Mẫu số 01/TKN-CNKD. Theo thu nhập tính thuế nhân thuế suất: Mẫu số 02/CNKD-TNCN-QTT (tên mẫu này đã được Thông tư 50/2026 sửa).
- **Ghi chú:** Đã đổi 'năm ngoái' thành kỳ quý III/2026 (sau 01/07/2026) để tránh phần chuyển tiếp của TT 89/2026 Điều 100 khoản 1 và 5 (chỉ áp dụng cho kỳ tính thuế trước 01/07/2026). TT 89/2026 Điều 99 khoản 3 không bãi bỏ TT 18/2026; Điều 46 của TT 89 chỉ về hoàn thuế GTGT và TTĐB. CHƯA xử lý trường hợp kỳ thuế 2025 theo TT 40/2021 cùng phần chuyển tiếp.
- **Nguồn gốc:** viết tay từ chunk trong DB
