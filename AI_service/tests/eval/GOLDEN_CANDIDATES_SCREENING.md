# Sơ lọc câu hỏi vàng ứng viên

Chấm bởi luật kiểm tra + đọc tay toàn văn đoạn nguồn (manual_screening.json). Chỉ là gợi ý: quyết định giữ/sửa/bỏ là của bạn.
Tổng 77 câu — ✅ 39 · ⚠️ 29 · ❌ 9 · ⚪ chưa chấm bằng LLM (không có cờ luật) 0.

| Mã | Nhóm | | Vấn đề |
|---|---|---|---|
| gqa_001 | single_clause | ✅ | — |
| gqa_002 | single_clause | ❌ | trivia |
| gqa_003 | single_clause | ⚠️ | wrong_source; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_004 | single_clause | ⚠️ | vague |
| gqa_005 | single_clause | ✅ | — |
| gqa_006 | single_clause | ✅ | — |
| gqa_007 | single_clause | ❌ | vague |
| gqa_008 | single_clause | ✅ | — |
| gqa_009 | single_clause | ⚠️ | wrong_source; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_010 | single_clause | ⚠️ | unnatural |
| gqa_011 | single_clause | ✅ | — |
| gqa_012 | single_clause | ⚠️ | wrong_source; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_013 | single_clause | ✅ | — |
| gqa_014 | single_clause | ✅ | — |
| gqa_015 | single_clause | ✅ | — |
| gqa_016 | single_clause | ✅ | — |
| gqa_017 | single_clause | ✅ | — |
| gqa_018 | single_clause | ✅ | — |
| gqa_019 | single_clause | ✅ | — |
| gqa_020 | single_clause | ✅ | — |
| gqa_021 | single_clause | ✅ | — |
| gqa_022 | single_clause | ⚠️ | unnatural |
| gqa_023 | single_clause | ⚠️ | vague |
| gqa_024 | single_clause | ✅ | — |
| gqa_025 | single_clause | ⚠️ | unnatural |
| gqa_026 | single_clause | ✅ | — |
| gqa_027 | single_clause | ✅ | — |
| gqa_028 | single_clause | ✅ | — |
| gqa_029 | single_clause | ⚠️ | wrong_answer |
| gqa_030 | single_clause | ✅ | rò rỉ trích dẫn: câu hỏi nhắc Điều/Khoản/số hiệu |
| gqa_031 | single_clause | ✅ | — |
| gqa_032 | single_clause | ✅ | — |
| gqa_033 | multi_hop | ⚠️ | wrong_answer; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_034 | multi_hop | ⚠️ | vague; unnatural |
| gqa_035 | multi_hop | ⚠️ | wrong_answer; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_036 | multi_hop | ✅ | — |
| gqa_037 | multi_hop | ⚠️ | wrong_source |
| gqa_038 | multi_hop | ⚠️ | vague |
| gqa_039 | multi_hop | ❌ | wrong_source |
| gqa_040 | multi_hop | ✅ | cùng đích với gqa_039 (254/2026/NĐ-CP · Điều 29 > Khoản 4–5) |
| gqa_041 | multi_hop | ⚠️ | wrong_answer |
| gqa_042 | multi_hop | ✅ | — |
| gqa_043 | multi_hop | ⚠️ | wrong_source; cùng đích với gqa_034 (252/2026/NĐ-CP · Điều 23) |
| gqa_044 | temporal_validity | ⚠️ | vague |
| gqa_045 | temporal_validity | ⚠️ | vague |
| gqa_046 | temporal_validity | ❌ | trivia |
| gqa_047 | temporal_validity | ❌ | trivia |
| gqa_048 | temporal_validity | ⚠️ | wrong_source; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_049 | temporal_validity | ⚠️ | vague |
| gqa_050 | temporal_validity | ❌ | trivia |
| gqa_051 | temporal_validity | ❌ | trivia |
| gqa_052 | temporal_validity | ⚠️ | not_answerable |
| gqa_053 | temporal_validity | ⚠️ | vague |
| gqa_054 | temporal_validity | ✅ | — |
| gqa_055 | temporal_validity | ⚠️ | vague |
| gqa_056 | temporal_validity | ⚠️ | wrong_source |
| gqa_057 | temporal_validity | ⚠️ | vague |
| gqa_058 | out_of_scope_easy | ✅ | — |
| gqa_059 | out_of_scope_easy | ✅ | — |
| gqa_060 | out_of_scope_easy | ✅ | — |
| gqa_061 | out_of_scope_easy | ✅ | — |
| gqa_062 | out_of_scope_easy | ✅ | — |
| gqa_063 | out_of_scope_easy | ✅ | — |
| gqa_064 | out_of_scope_hard | ✅ | — |
| gqa_065 | out_of_scope_hard | ✅ | — |
| gqa_066 | out_of_scope_hard | ✅ | — |
| gqa_067 | out_of_scope_hard | ✅ | — |
| gqa_068 | out_of_scope_hard | ✅ | — |
| gqa_069 | out_of_scope_hard | ✅ | — |
| gqa_070 | ambiguous | ⚠️ | wrong_source; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_071 | ambiguous | ⚠️ | not_ambiguous; đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc |
| gqa_072 | ambiguous | ✅ | — |
| gqa_073 | ambiguous | ❌ | not_ambiguous |
| gqa_074 | ambiguous | ❌ | not_ambiguous; not_answerable |
| gqa_075 | ambiguous | ⚠️ | not_ambiguous |
| gqa_076 | ambiguous | ⚠️ | not_ambiguous |
| gqa_077 | ambiguous | ✅ | — |

## Chi tiết các câu cần xem lại

### ❌ gqa_002 (single_clause)
- **Câu hỏi:** Chào bạn, tôi nghe nói sắp có luật thuế GTGT mới, nhưng lại thấy có 2 mốc thời gian hiệu lực khác nhau là tháng 7/2025 và tháng 1/2026. Cho tôi hỏi luật mới này chính thức áp dụng từ khi nào, và cái mốc thời gian năm 2026 là dành cho quy định nào vậy?
- **Đích:** 114/VBHN-VPQH · Điều 18 > Khoản 1–3  ·  mốc 2026-10-16
- **Nhận xét:** Hỏi mốc hiệu lực của luật, không phải tình huống nghiệp vụ. Nên bỏ.

### ⚠️ gqa_003 (single_clause)
- **Câu hỏi:** Chào bạn, công ty tôi có một nhân viên trước đây bị khởi tố oan sai. Nay bạn ấy được minh oan và nhận một khoản tiền bồi thường từ cơ quan nhà nước. Kế toán công ty tôi đang thắc mắc là khi tính thuế thu nhập cá nhân cho bạn nhân viên này, có phải cộng cả khoản tiền bồi thường đó vào không?
- **Đích:** 92/2015/TT-BTC · Điều 12 > Khoản 3 (phần 2/2)  ·  mốc 2026-10-16
- **Nhận xét:** Nguồn là điều sửa đổi của TT 92/2015 (sửa TT 111/2013, không có trong kho nên đây là nguồn khả dụng duy nhất). tax_types nên là PIT, không phải VAT.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_004 (single_clause)
- **Câu hỏi:** Chào bạn, công ty mình ở Việt Nam chuyên cung cấp dịch vụ tư vấn cho các doanh nghiệp khác cũng ở Việt Nam. Cho mình hỏi loại dịch vụ này của bên mình có thuộc diện chịu thuế giá trị gia tăng không?
- **Đích:** 114/VBHN-VPQH · Điều 3  ·  mốc 2026-10-16
- **Nhận xét:** Quá chung; đáp án 'có' bỏ qua các ngoại lệ ở Điều 5. Nên thêm tình huống cụ thể hoặc bỏ.

### ❌ gqa_007 (single_clause)
- **Câu hỏi:** Bên công ty em chuyên cung cấp các dịch vụ y tế, đang chịu thuế suất GTGT 5%. Sắp tới em định làm thủ tục hoàn thuế nhưng đang không biết tìm quy định về cách tính số tiền được hoàn ở đâu, do cơ quan nào hướng dẫn cụ thể ạ?
- **Đích:** 18/VBHN-BTC · Điều 31 (phần 2/2)  ·  mốc 2026-10-16
- **Nhận xét:** Đáp án chỉ là 'Bộ Tài chính quy định'; không có nội dung nghiệp vụ để chấm. Nên bỏ.

### ⚠️ gqa_009 (single_clause)
- **Câu hỏi:** Bên tôi là công ty công nghệ chuyên cung cấp giải pháp hóa đơn điện tử cho các doanh nghiệp khác. Nếu hệ thống của chúng tôi khi truyền, nhận, lưu trữ dữ liệu hóa đơn không đáp ứng đúng các nguyên tắc kỹ thuật theo quy định thì sẽ bị phạt bao nhiêu tiền?
- **Đích:** 310/2025/NĐ-CP · Điều 1 > Khoản 18  ·  mốc 2026-10-16
- **Nhận xét:** Nguồn là điều sửa đổi của NĐ 310/2025 (sửa NĐ 125/2020); đáp án 4–8 triệu đúng. Trùng đích với gqa_033.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_010 (single_clause)
- **Câu hỏi:** Bên em là công ty nhỏ, hàng tháng có khấu trừ thuế thu nhập cá nhân của nhân viên để nộp cho nhà nước, thỉnh thoảng cũng phải nộp mấy khoản phí, lệ phí khác. Em muốn hỏi là những giấy tờ mà cơ quan thuế cấp hoặc quản lý liên quan đến mấy việc này của bên em thì gồm những loại nào chính ạ?
- **Đích:** 254/2026/NĐ-CP · Điều 22 > Khoản 1–2  ·  mốc 2026-10-16
- **Nhận xét:** Câu hỏi lan man, khó khớp với 'loại chứng từ'. Nên viết lại: chứng từ khấu trừ TNCN và biên lai thu phí thuộc loại nào theo quy định.

### ⚠️ gqa_012 (single_clause)
- **Câu hỏi:** Chào bạn, công ty mình là doanh nghiệp nhỏ. Tuần trước mình tự rà soát lại sổ sách thì tá hỏa phát hiện quý trước đã kê khai thiếu doanh thu, dẫn đến nộp thiếu một khoản thuế. Bây giờ mình muốn làm lại tờ khai bổ sung và nộp ngay phần còn thiếu này. Hiện tại bên thuế chưa hề có thông báo hay quyết định kiểm tra gì công ty mình cả. Cho mình hỏi nếu mình chủ động nộp bổ sung như vậy thì có bị phạt vì khai sai không?
- **Đích:** 310/2025/NĐ-CP · Điều 1 > Khoản 7  ·  mốc 2026-10-16
- **Nhận xét:** Tình huống tự nộp bổ sung rất thực tế, đáp án đúng, nhưng nguồn là điều sửa đổi khoản 3 Điều 9 NĐ 125/2020. tax_types nên là TAX_ADMIN, PENALTY.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_022 (single_clause)
- **Câu hỏi:** Tôi có một khách hàng là người nước ngoài, không sống ở Việt Nam. Ông này có một cái website chỉ để giới thiệu sản phẩm thôi, khách xem xong muốn mua thì phải gọi điện hoặc email chứ không đặt hàng hay trả tiền trên web được. Vậy cuối năm ông ấy có phải làm báo cáo tổng doanh thu cả năm cho cơ quan thuế Việt Nam không?
- **Đích:** 68/2026/NĐ-CP · Điều 11 > Khoản 4–5  ·  mốc 2026-10-16
- **Nhận xét:** Tình huống khách nước ngoài + website hiếm với SME; đáp án thêm 'không quyết toán TNCN' ngoài điều được hỏi. Trùng nguồn với gqa_075.

### ⚠️ gqa_023 (single_clause)
- **Câu hỏi:** Tôi là hộ kinh doanh khai thác cát, nghe nói phải đóng thuế tài nguyên. Vậy giờ cách tính thuế này cho hộ kinh doanh của tôi có quy định riêng không, hay phải xem ở đâu?
- **Đích:** 68/2026/NĐ-CP · Điều 7  ·  mốc 2026-10-16
- **Nhận xét:** Đáp án rỗng ('theo pháp luật về thuế tài nguyên'): chỉ kiểm tra tìm đúng Điều 7, giá trị thấp.

### ⚠️ gqa_025 (single_clause)
- **Câu hỏi:** Tôi thấy gần nhà có mấy hộ mở cửa hàng bán buôn nhưng hình như không đăng ký kinh doanh, hoạt động ở nơi không được phép. Nếu tôi muốn báo cáo thì chính quyền cấp xã/phường có trách nhiệm kiểm tra, xử lý mấy vụ này không?
- **Đích:** 68/2026/NĐ-CP · Điều 15 > Khoản 2 > Điểm d, đ, e, g  ·  mốc 2026-10-16
- **Nhận xét:** Người dân báo cáo hộ kinh doanh trái phép: không phải tình huống của SME/kế toán.

### ⚠️ gqa_029 (single_clause)
- **Câu hỏi:** Bên mình là công ty siêu nhỏ, đang dùng sổ kế toán theo mẫu của nhà nước. Cho mình hỏi trên cái sổ chi tiết tiền, ở cột 'Diễn giải' thì mình phải ghi nội dung gì vào đó vậy bạn? Ví dụ như khách thanh toán tiền hàng thì mình ghi thế nào cho đúng?
- **Đích:** 58/2026/TT-BTC · Điều 6 > Khoản 2 > Điểm d (phần 2/2)  ·  mốc 2026-10-16
- **Nhận xét:** Ví dụ 'Khách hàng A thanh toán tiền hàng hóa đơn số X' do model tự thêm; nguồn chỉ ghi 'Cột C: ghi diễn giải nội dung nghiệp vụ phát sinh'. Bỏ ví dụ khỏi đáp án.

### ⚠️ gqa_033 (multi_hop)
- **Câu hỏi:** Công ty tôi chuyên viết phần mềm. Trước đây tôi nghe nói nếu cung cấp phần mềm hóa đơn tự in không đúng chuẩn thì bị phạt tới 8 triệu đồng. Giờ tôi xem quy định mới áp dụng từ năm 2026 thì chỉ thấy nói về hóa đơn điện tử thôi. Vậy có phải là từ 2026, lỗi về phần mềm hóa đơn tự in không còn bị xử phạt theo mục này nữa không?
- **Đích:** 310/2025/NĐ-CP · Điều 1 > Khoản 18  ·  mốc 2026-10-16
- **Nhận xét:** Ngày '16/01/2026' trong đáp án không có trong hai đoạn nguồn; cần kiểm tra. Trùng đích với gqa_009.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_034 (multi_hop)
- **Câu hỏi:** Công ty tôi làm bên mảng du lịch. Tôi nhớ mấy năm trước lúc dịch bệnh khó khăn, có đợt nhà nước cho phép chậm nộp thuế. Không biết bây giờ chính sách này có thay đổi gì không, ví dụ nếu lại có khó khăn đặc biệt thì có được gia hạn nữa không?
- **Đích:** 252/2026/NĐ-CP · Điều 23  ·  mốc 2026-10-16
- **Nhận xét:** Câu hỏi giả định ('nếu lại có khó khăn'). Trùng đích với gqa_043.

### ⚠️ gqa_035 (multi_hop)
- **Câu hỏi:** Bên công ty em chuẩn bị mua một chiếc ô tô điện chạy pin để làm xe cho sếp, dự kiến đăng ký lần đầu vào năm 2028. Em nghe nói xe điện được miễn lệ phí trước bạ, vậy có phải là mình không cần phải làm thủ tục kê khai gì về khoản phí này luôn không ạ?
- **Đích:** 202/2026/NĐ-CP · Điều 1  ·  mốc 2026-10-16
- **Nhận xét:** Đoạn A (phạm vi điều chỉnh) không liên quan nên không phải multi-hop thật; phần 'vẫn phải khai' không có trong nguồn.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_037 (multi_hop)
- **Câu hỏi:** Chào bạn, tôi đang tính mua một chiếc ô tô vào khoảng tháng 8 năm 2025. Tôi nghe nói có thay đổi về cách tính lệ phí trước bạ từ tháng 7 năm đó. Nếu đến lúc tôi mua xe mà tỉnh tôi vẫn chưa ra được bảng giá tính phí mới thì cơ quan thuế sẽ dùng bảng giá nào để tính cho tôi?
- **Đích:** 175/2025/NĐ-CP · Điều 2 > Khoản 1–3  ·  mốc 2026-10-16
- **Nhận xét:** Câu hỏi nói tháng 8/2025 nhưng as_of_date=2026-10-16 (cần 2025-08); đoạn A không liên quan nên không phải multi-hop thật.

### ⚠️ gqa_038 (multi_hop)
- **Câu hỏi:** Bên tôi có làm dịch vụ thu hộ thuế cho mấy hộ kinh doanh cá thể cho chi cục thuế. Trước giờ khoản phí hoa hồng nhận được từ cơ quan thuế thì không phải kê khai tính thuế giá trị gia tăng. Giờ nghe nói có quy định mới từ tháng 7 năm 2025, tôi không biết có thay đổi gì không và phải xem ở đâu để biết chắc chắn?
- **Đích:** 69/2025/TT-BTC · Điều 3 > Khoản 1  ·  mốc 2026-10-16
- **Nhận xét:** Đáp án chỉ trỏ tới Luật và NĐ 181/2025 (rỗng); đoạn A (TT 193/2015) không liên quan.

### ❌ gqa_039 (multi_hop)
- **Câu hỏi:** Bên em là cửa hàng bán lẻ, mới dùng hóa đơn điện tử khởi tạo từ máy tính tiền. Mỗi lần khách mua hàng, em chỉ gửi cho họ cái mã QR để họ tự quét và tải hóa đơn về. Vậy sau khi khách đã lấy được hóa đơn rồi thì bên em có cần phải lưu lại file hóa đơn đó nữa không, hay cứ gửi cho khách xong là thôi?
- **Đích:** 254/2026/NĐ-CP · Điều 29 > Khoản 4–5  ·  mốc 2026-10-16
- **Nhận xét:** Đích 254/2026 Điều 29 nói về chứng từ khấu trừ TNCN và biên lai, không phải hóa đơn bán hàng từ máy tính tiền; nguồn đúng phải là điều về hóa đơn (NĐ 123/2020 Điều 22 hoặc văn bản thay thế). Nên bỏ.

### ⚠️ gqa_041 (multi_hop)
- **Câu hỏi:** Chào bạn, tôi là chủ hộ kinh doanh, đăng ký ở quận Cầu Giấy. Tôi mới có thêm một căn nhà ở quận Hoàn Kiếm và bắt đầu cho thuê. Giờ tôi muốn đăng ký căn nhà đó làm địa điểm kinh doanh và làm thủ tục thuế cho thuê nhà luôn. Vậy tôi nộp tất cả hồ sơ cho chi cục thuế Cầu Giấy hay Hoàn Kiếm?
- **Đích:** 18/2026/TT-BTC · Điều 3 > Khoản 1–2  ·  mốc 2026-10-16
- **Nhận xét:** Đoạn A chỉ nói về tổ chức KHAI THAY nộp tại nơi có bất động sản; đáp án suy rộng sang cá nhân tự khai.

### ⚠️ gqa_043 (multi_hop)
- **Câu hỏi:** Công ty tôi quản lý một sàn thương mại điện tử, có trách nhiệm kê khai và nộp thuế thay cho các chủ shop bán hàng trên đó. Đợt vừa rồi có sự cố kỹ thuật lớn làm toàn bộ ngành bán hàng online gặp khó khăn đặc biệt, không thể tổng hợp số liệu để nộp hồ sơ thuế đúng hạn. Trường hợp này thì có được gia hạn nộp hồ sơ khai thuế không và ai là người có thẩm quyền quyết định?
- **Đích:** 252/2026/NĐ-CP · Điều 23  ·  mốc 2026-10-16
- **Nhận xét:** Đoạn A (117/2025 phạm vi) không giúp trả lời; chỉ cần B nên không phải multi-hop. Trùng đích với gqa_034.
- **Cờ luật:** cùng đích với gqa_034 (252/2026/NĐ-CP · Điều 23)

### ⚠️ gqa_044 (temporal_validity)
- **Câu hỏi:** Bên em chuẩn bị xuất hóa đơn GTGT kiêm tờ khai hoàn thuế cho khách du lịch trong tháng 5 năm 2026. Cho em hỏi, phần ký hiệu hóa đơn và ký hiệu mẫu số hóa đơn thì mình phải xem hướng dẫn ở đâu ạ?
- **Đích:** 32/2025/TT-BTC · Điều 7 > Khoản 2–4  ·  mốc 2026-03-03
- **Nhận xét:** Câu hỏi nói tháng 5/2026 nhưng as_of=2026-03-03; đáp án chỉ là chỉ dẫn chéo ('xem Điều 5 Thông tư này'), giá trị thấp.

### ⚠️ gqa_045 (temporal_validity)
- **Câu hỏi:** Bên em chuẩn bị xuất hóa đơn GTGT kiêm tờ khai hoàn thuế cho khách du lịch trong tháng 9 năm 2026. Cho em hỏi, phần ký hiệu hóa đơn và ký hiệu mẫu số hóa đơn thì mình phải xem hướng dẫn ở đâu ạ?
- **Đích:** 91/2026/TT-BTC · Điều 5 > Khoản 2–4  ·  mốc 2026-08-30
- **Nhận xét:** Cặp với gqa_044: as_of=2026-08-30 nhưng câu hỏi nói tháng 9/2026. Cặp này kiểm tra được việc chọn phiên bản (Điều 5 TT cũ so với Phụ lục I TT mới) nếu sửa as_of.

### ❌ gqa_046 (temporal_validity)
- **Câu hỏi:** Chào bạn, trong lúc rà soát lại hồ sơ thuế cũ, sếp mình có hỏi lại về cái quy định sửa đổi hóa đơn ban hành hồi đầu năm 2014. Bạn cho mình biết nó bắt đầu có hiệu lực từ ngày nào được không?
- **Đích:** 04/2014/NĐ-CP · Điều 2 > Khoản 1–3  ·  mốc 2022-03-03
- **Nhận xét:** Chỉ hỏi ngày hiệu lực của nghị định, không phải nghiệp vụ. Nên bỏ.

### ❌ gqa_047 (temporal_validity)
- **Câu hỏi:** Bên mình đang làm quyết toán cho năm 2018 và có nghe nói cuối năm có ra quy định mới về hóa đơn điện tử. Cho mình hỏi chính xác là quy định đó bắt đầu có hiệu lực từ ngày nào của năm 2018 vậy?
- **Đích:** 119/2018/NĐ-CP · Điều 35 > Khoản 1–4  ·  mốc 2018-12-31
- **Nhận xét:** Chỉ hỏi ngày hiệu lực của nghị định, không phải nghiệp vụ. Nên bỏ.

### ⚠️ gqa_048 (temporal_validity)
- **Câu hỏi:** Bên em đang làm hồ sơ thỏa thuận giá trước (APA), dự kiến nộp vào tháng 5 năm 2026. Em nghe nói có đổi mẫu biểu, vậy giờ phải dùng mẫu nào và những mẫu nào bị bỏ rồi ạ?
- **Đích:** 373/2025/NĐ-CP · Điều 12 > Khoản 1–3  ·  mốc 2026-03-03
- **Nhận xét:** Điều sửa đổi phụ lục mẫu APA (niche, không phải SME); as_of lệch 'tháng 5/2026'.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_049 (temporal_validity)
- **Câu hỏi:** Công ty em là doanh nghiệp được hưởng chế độ ưu tiên, sắp tới tháng 9 năm 2026 sẽ nộp hồ sơ thỏa thuận giá trước (APA). Cho em hỏi với diện ưu tiên như vậy thì bên em có được lợi thế gì về thủ tục không ạ?
- **Đích:** 252/2026/NĐ-CP · Điều 48 > Khoản 1 > Điểm d, đ, e, g  ·  mốc 2026-08-30
- **Nhận xét:** Không cùng câu hỏi với gqa_048 nên không tạo cặp trước/sau; niche (APA). as_of lệch 'tháng 9/2026'.

### ❌ gqa_050 (temporal_validity)
- **Câu hỏi:** Chào bạn, công ty mình đang gặp chút vướng mắc về cách hạch toán khoản thù lao thu hộ cho cơ quan nhà nước. Cho mình hỏi, nếu trong kỳ tính thuế quý 2 năm 2025 mình cần làm công văn hỏi cho rõ thì nên gửi đến cơ quan nào để được giải đáp?
- **Đích:** 193/2015/TT-BTC · Điều 2 > Khoản 1–2  ·  mốc 2025-03-03
- **Nhận xét:** Chỉ hỏi gửi vướng mắc về Bộ Tài chính (điều khoản thi hành), không phải nghiệp vụ. Nên bỏ.

### ❌ gqa_051 (temporal_validity)
- **Câu hỏi:** Chào bạn, công ty mình đang áp dụng quy định mới và có chút vướng mắc. Cho mình hỏi, nếu trong kỳ tính thuế quý 3 năm 2025 mình cần làm công văn hỏi cho rõ thì nên gửi đến cơ quan nào để được giải đáp?
- **Đích:** 69/2025/TT-BTC · Điều 10 > Khoản 4  ·  mốc 2025-08-30
- **Nhận xét:** Chỉ hỏi gửi vướng mắc về Bộ Tài chính (điều khoản thi hành), không phải nghiệp vụ. Nên bỏ.

### ⚠️ gqa_052 (temporal_validity)
- **Câu hỏi:** Công ty tôi sắp tới sẽ chuyển sang dùng hóa đơn điện tử có mã của cơ quan thuế. Cho tôi hỏi, theo quy định áp dụng cho kỳ tính thuế đầu năm 2026, trên hóa đơn này bắt buộc phải có những thông tin gì?
- **Đích:** 123/2020/NĐ-CP · Điều 10 > Khoản 10–12  ·  mốc 2026-03-03
- **Nhận xét:** Hỏi 'bắt buộc có thông tin gì' nhưng nguồn chỉ có khoản 10–12 của Điều nội dung hóa đơn; đáp án thiếu.

### ⚠️ gqa_053 (temporal_validity)
- **Câu hỏi:** Công ty tôi sắp tới sẽ chuyển sang dùng hóa đơn điện tử có mã của cơ quan thuế. Cho tôi hỏi, theo quy định áp dụng cho kỳ tính thuế cuối năm 2026, bên bán hàng như tôi có những trách nhiệm gì cần thực hiện?
- **Đích:** 254/2026/NĐ-CP · Điều 15 > Khoản 1–3  ·  mốc 2026-08-30
- **Nhận xét:** Không cùng câu hỏi với gqa_052 nên không kiểm tra được lọc phiên bản; đáp án đúng theo 254/2026 Điều 15.

### ⚠️ gqa_055 (temporal_validity)
- **Câu hỏi:** Công ty tôi là doanh nghiệp siêu nhỏ, vừa bị cơ quan thuế kiểm tra và kết luận là sổ sách kế toán cho quý 3 năm 2026 không hợp lệ. Cho tôi hỏi theo luật mới có hiệu lực từ tháng 7/2026, cơ quan thuế có thể dùng những phương pháp nào để tính lại thuế cho công ty tôi?
- **Đích:** 108/2025/QH15 · Điều 24 > Khoản 3  ·  mốc 2026-08-30
- **Nhận xét:** Đáp án 'Chính phủ quy định' đúng theo luật mới nhưng thông tin thấp; câu hỏi tự nêu 'luật mới từ tháng 7/2026' làm lộ phiên bản. Giữ nếu muốn giữ cặp với gqa_054.

### ⚠️ gqa_056 (temporal_validity)
- **Câu hỏi:** Quán ăn của tôi hồi tháng 5 năm 2022 bắt đầu xuất hóa đơn điện tử. Lúc đó tôi có thể tạo hóa đơn bằng những cách nào?
- **Đích:** 32/2011/TT-BTC · Điều 8 > Khoản 1  ·  mốc 2022-03-03
- **Nhận xét:** Hiệu lực 32/2011 'đến 2022-07-01' do quan hệ trong kho (78/2021 thay 32/2011); thực tế TT 68/2019 (không có trong kho) đã thay 32/2011 từ 2019. Đích có thể sai về pháp lý.

### ⚠️ gqa_057 (temporal_validity)
- **Câu hỏi:** Cửa hàng tiện lợi của tôi từ cuối năm 2022 có dùng máy tính tiền để xuất hóa đơn điện tử và gửi dữ liệu thẳng cho cơ quan thuế. Vậy tôi có những trách nhiệm gì cần phải làm?
- **Đích:** 78/2021/TT-BTC · Điều 8 > Khoản 6  ·  mốc 2022-08-30
- **Nhận xét:** Không cùng câu hỏi với gqa_056 nên không kiểm tra được lọc phiên bản; bản thân câu hỏi và đáp án đúng.

### ⚠️ gqa_070 (ambiguous)
- **Câu hỏi:** Chào bạn, tôi có một cửa hàng tạp hóa nhỏ, đăng ký là hộ kinh doanh. Năm vừa rồi tôi nộp thừa một khoản thuế thu nhập cá nhân, giờ muốn làm thủ tục xin hoàn lại thì tôi cần điền vào mẫu tờ khai nào vậy?
- **Đích:** 50/2026/TT-BTC · Điều 2  ·  mốc 2026-10-16
- **Nhận xét:** Nguồn là điều sửa đổi khoản 2 Điều 5 TT 50/2026; tax_types nên là PIT, HKD (không phải VAT). Ý đồ mơ hồ (phương pháp tính thuế) hợp lý.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ⚠️ gqa_071 (ambiguous)
- **Câu hỏi:** Tôi là một lập trình viên làm việc tự do, có đăng ký hộ kinh doanh. Thu nhập của tôi đến từ các dự án làm cho khách hàng. Vậy khoản thu nhập này có phải là thu nhập từ kinh doanh để tính thuế thu nhập cá nhân không?
- **Đích:** 114/VBHN-VPQH · Điều 17  ·  mốc 2026-10-16
- **Nhận xét:** Biến số quyết định thật là có chứng chỉ hành nghề hay không và doanh thu so với ngưỡng; đáp án chỉ hỏi doanh thu. tax_types nên là PIT.
- **Cờ luật:** đoạn nguồn là điều sửa đổi/bổ sung, không phải quy định gốc

### ❌ gqa_073 (ambiguous)
- **Câu hỏi:** Bố tôi vừa nghỉ hưu, hàng tháng có nhận một khoản tiền hưu trí. Cho tôi hỏi khoản tiền này có phải đóng thuế thu nhập cá nhân không?
- **Đích:** 253/2026/NĐ-CP · Điều 27 > Khoản 1–2  ·  mốc 2026-10-16
- **Nhận xét:** Khoản 1 và 2 đều miễn thuế TNCN, nên dù lương hưu từ BHXH hay quỹ hưu trí tự nguyện đều được miễn: trả lời được ngay, không cần hỏi lại.

### ❌ gqa_074 (ambiguous)
- **Câu hỏi:** Công ty tôi có trả tiền bản quyền sử dụng thương hiệu cho một cá nhân. Vậy khoản thuế thu nhập cá nhân này tôi sẽ khai theo từng lần trả tiền hay gộp lại cuối năm khai một lần?
- **Đích:** 112/VBHN-VPQH · Điều 6  ·  mốc 2026-10-16
- **Nhận xét:** Nguồn (Điều 6) chỉ ủy quyền Chính phủ nên không trả lời được; tiền bản quyền tính theo từng lần phát sinh cho cả cá nhân cư trú và không cư trú.

### ⚠️ gqa_075 (ambiguous)
- **Câu hỏi:** Chào bạn, tôi có đối tác là người nước ngoài, họ bán hàng trên một website ở Việt Nam. Web này chỉ để giới thiệu sản phẩm chứ không có chức năng đặt hàng hay thanh toán trực tuyến. Vậy cuối năm họ có phải báo cáo doanh thu thực tế cho bên thuế không?
- **Đích:** 68/2026/NĐ-CP · Điều 11 > Khoản 4–5  ·  mốc 2026-10-16
- **Nhận xét:** Gần như cùng nguồn với gqa_022; 'đối tác người nước ngoài' thường là không cư trú nên không thật sự mơ hồ.

### ⚠️ gqa_076 (ambiguous)
- **Câu hỏi:** Tôi có cửa hàng tạp hóa (hộ kinh doanh), giờ muốn cho một nhân viên đang bán hàng ở đây kiêm luôn việc ghi chép sổ sách kế toán cho tiết kiệm chi phí thì có được không?
- **Đích:** 152/2025/TT-BTC · Điều 2  ·  mốc 2026-10-16
- **Nhận xét:** Nguồn trả lời được (người 'thường xuyên mua, bán tài sản' được kiêm nhiệm); trùng đích với gqa_021.
