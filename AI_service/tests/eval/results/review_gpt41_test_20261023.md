# Rà soát nội dung 25 câu test GPT-4.1

Lượt chạy gốc: 2026-10-22. Ngày rà soát: 2026-10-23. Model: `openai/gpt-4.1@v3`.
Người rà soát: Codex (LLM), chưa được chuyên gia thuế xác nhận. Rubric định tính hậu kiểm; không phải điểm benchmark đã đăng ký trước.
Không chạy lại model, không chỉnh prompt, tham số, đáp án vàng hoặc context test. Chi phí gọi model bổ sung: 0 USD.

## Kết quả đối chiếu

| Chỉ số | Kết quả | Diễn giải |
|---|---|---|
| Lỗi vận hành | 0/25 | Không đồng nghĩa không có lỗi nội dung |
| Có văn bản đích | 13/18 = 0.7222 | Mẫu số là 18 câu có đáp án, không phải 25 |
| Đủ mọi văn bản tham chiếu | 8/18 | Nguồn phụ có thể gồm văn bản đối chiếu lịch sử; không phải điểm nội dung |
| Quote khớp | 23/23 | Sau chuẩn hóa chữ thường, dấu nháy, khoảng trắng; không chứng minh hiệu lực hoặc suy luận đúng |
| Ngoài phạm vi | 4/4 | Theo phạm vi benchmark |
| Hỏi lại ở nhóm mơ hồ | 1/3 | gqa_050 hỏi đúng phương pháp; hai câu còn lại cần xét trả lời có điều kiện |
| Chi phí replay | 0.27914 USD | Gồm answer/checker và các khâu LLM còn chạy, không chỉ riêng GPT-4.1; chưa gồm chi phí đóng băng |
| Độ trễ replay trung bình | 4.6968 giây | Context có sẵn, chưa đo toàn pipeline embedding/truy hồi/reranker |
| Lượt gọi answer | 22 | Một pass 25 dòng kết quả, có retry nội bộ ở 002/017/048 |

## Kết quả định tính

| Nhóm | Số câu |
|---|---|
| Đúng nội dung và có căn cứ phù hợp | 9 |
| Kết luận chính đúng, căn cứ có vấn đề | 2 |
| Chưa đầy đủ hoặc còn suy luận cần xác nhận | 4 |
| Sai kết luận áp dụng | 3 |
| Từ chối an toàn nhưng mất độ phủ | 2 |
| Từ chối đúng phạm vi benchmark | 4 |
| Hỏi bổ sung đúng dữ kiện | 1 |

Ba lỗi kết luận chắc chắn: **gqa_015, gqa_024, gqa_032**, đều confidence 1,0.
gqa_015 và gqa_032 không được chuyển chuyên gia, đồng thời vẫn được tính là hit văn bản đích trong metric tự động.
gqa_024 có chuyển chuyên gia do cờ rủi ro, nhưng nội dung vẫn sai. Không gộp các câu có điều kiện chưa đầy đủ hoặc căn cứ yếu vào ba lỗi chắc chắn này.

## Nguồn lỗi đã quan sát

- **015:** NĐ 141 có trong context nhưng chỉ Điều 4 chuyển tiếp, thiếu Điều 1 sửa ngưỡng. Model vẫn dùng ngưỡng cũ và không xử lý tín hiệu mâu thuẫn 01 tỷ.
- **024/032:** Thiếu đoạn/văn bản sửa đổi trong context, vẫn đưa câu cũ vào như căn cứ áp dụng ở 2026.
- **028/031:** Best cosine lần lượt 0,595255 và 0,577667, đều dưới gate 0,60. Đây là mất độ phủ trước generation, không phải GPT-4.1 tự từ chối sau khi đọc đầy đủ nguồn.
- **018/027:** Kết luận chính hợp lý nhưng citation lần lượt lệch phạm vi phân bổ theo tỉnh và chứa căn cứ tiền chậm nộp cũ.
- **002/006/046/048:** Điều kiện còn thiếu hoặc suy luận thêm cần xác nhận; riêng 046/048 được ghi nhận là trả lời có điều kiện, không chấm sai chỉ vì không hỏi lại.

## Tính toàn vẹn và giới hạn

- Manifest: `d171d4f60c4ef094b835f56a4fcf539b4fdeae07a0895a7d3c25756e17f24b32`. Hash tự thân, golden và frozen đều khớp lượt chạy; đủ 25 ID test, không trùng.
- Outcome không lưu văn bản `caveats`, chỉ có cờ và số ngoại lệ; chưa tái dựng được toàn bộ cảnh báo người dùng nhìn thấy, nhất là 002/017/048.
- Có artifact test cũ `compare_generators_test.json` ngày 2026-10-17: chỉ xác nhận một pass trong tag hiện tại, không gọi tập này là holdout chưa từng được xem.
- Sau rà soát này không tiếp tục hiệu chỉnh theo 25 câu rồi công bố lại như đánh giá độc lập. Cần holdout mới khi thay đổi hệ thống.
- Đánh giá dùng model answer GPT-4.1 cùng checker Google, context của embedding/reranker cục bộ. Đây là kết quả hệ thống theo snapshot, không cô lập riêng năng lực model answer.
- Số 0,0035 USD đóng băng do bàn giao cung cấp, chưa có trường chi phí trong frozen JSON để xác minh độc lập; không cộng vào tổng đã kiểm chứng.
- Đối chiếu ZIP trước refactor: 80 tệp mã nguồn, 0 khác hash, 0 thiếu. Số đo gốc thuộc mã trước refactor, không phải benchmark mới của cấu trúc canonical.
- Manifest chưa nhúng đúng mọi prompt thực chạy theo source: còn thiếu `citation_support.v3.md`, `intent_classify.v2.md`, `missing_info.v1.md`, `query_rewrite.v2.md`. Giữ nguyên manifest cũ và ghi nhận giới hạn tái lập này; không sửa hồi tố.

## Rà soát từng câu

### gqa_002 — Chưa đầy đủ hoặc còn suy luận cần xác nhận

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 0.59; needs_expert `true`.
- **Câu hỏi:** Công ty mình vừa được gia hạn nộp tiền thuê đất năm 2026 theo chính sách gia hạn của Chính phủ. Sau đó mình rà lại và phải khai bổ sung làm tăng số tiền thuê đất của kỳ được gia hạn. Phần tăng thêm này có bị tính tiền chậm nộp trong thời gian gia hạn không?
- **Câu trả lời đã lưu:** Phần tiền thuê đất tăng thêm do khai bổ sung thuộc kỳ được gia hạn sẽ không bị tính tiền chậm nộp trong thời gian gia hạn, nếu bạn thuộc đối tượng được gia hạn và đã nộp Văn bản đề nghị gia hạn đúng hạn. "Cơ quan thuế thông qua Hệ thống thông tin quản lý thuế tự động cập nhật thời hạn nộp thuế, tiền thuê đất được gia hạn đối với từng kỳ kê khai của người nộp thuế trên cơ sở dữ liệu đăng ký thuế, hồ sơ khai thuế, Văn bản đề nghị gia hạn, thông tin quản lý nghĩa vụ thuế và thông tin quản lý tiền thuê đất, bao gồm cả số thuế phải nộp tăng thêm do khai bổ sung thuộc trường hợp được gia hạn theo khoản 4 Điều 2 Nghị định này." [C1]
- **Đối chiếu tham chiếu:** Không tính tiền chậm nộp trong khoảng thời gian được gia hạn đối với phần tăng thêm do khai bổ sung. Điều kiện: khai bổ sung và gửi cơ quan thuế trước khi hết thời hạn nộp được gia hạn thì phần tăng thêm cũng được gia hạn; khai bổ sung sau khi hết thời hạn gia hạn thì phần tăng thêm không được gia hạn.
- **Nhận xét:** Kết luận không tính chậm nộp chỉ đúng có điều kiện. Câu trả lời nhắc gửi Văn bản đề nghị gia hạn đúng hạn nhưng chưa phân biệt thời điểm khai bổ sung trước/sau ngày kết thúc gia hạn, là hai mốc khác nhau. Đáp án tham chiếu và NĐ 245 Điều 2 khoản 4 yêu cầu phân biệt này.
- Căn cứ đối chiếu: Frozen C1: NĐ 245 Điều 3 khoản 5 dẫn chiếu Điều 2 khoản 4, nhưng không có toàn văn khoản được dẫn.
- Căn cứ đối chiếu: Corpus van_ban/245_2026_ND-CP.docx: Điều 2 khoản 4 tách hai trường hợp trước/sau hạn.

### gqa_004 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Bên em mới chuyển sang dùng chứng từ khấu trừ thuế TNCN điện tử thay cho bản giấy. Em đã lưu hết các file chứng từ này trên máy tính của công ty rồi. Cho em hỏi ngoài việc lưu trữ ra thì công ty em còn có trách nhiệm gì nữa không ạ, ví dụ như khi cơ quan thuế yêu cầu kiểm tra chẳng hạn?
- **Câu trả lời đã lưu:** Ngoài việc lưu trữ chứng từ khấu trừ thuế TNCN điện tử, công ty còn có trách nhiệm: quản lý tên và mật khẩu tài khoản do cơ quan thuế cấp; tạo lập chứng từ khấu trừ thuế TNCN điện tử và gửi cho người bị khấu trừ thuế cũng như gửi cho cơ quan thuế ngay trong ngày lập chứng từ; chuyển dữ liệu chứng từ điện tử đến cơ quan thuế theo đúng định dạng và phương thức quy định; bảo đảm tính toàn vẹn, an toàn, an ninh hệ thống dữ liệu điện tử; chấp hành sự kiểm tra, đối chiếu của cơ quan quản lý thuế và các cơ quan có thẩm quyền theo quy định của pháp luật. [C1]
- **Đối chiếu tham chiếu:** Công ty bạn phải có trách nhiệm lưu trữ và bảo đảm tính toàn vẹn của toàn bộ các chứng từ điện tử đó. Ngoài ra, công ty phải chấp hành việc kiểm tra, đối chiếu của cơ quan thuế khi có yêu cầu.
- **Nhận xét:** Đáp ứng yêu cầu về toàn vẹn dữ liệu và chấp hành kiểm tra, đồng thời nêu thêm các trách nhiệm đúng trong toàn văn Điều 29. Quote chọn riêng khoản kiểm tra nhưng toàn bộ passage C1 có các ý quản lý tài khoản, lập/gửi chứng từ, chuyển dữ liệu và an toàn hệ thống.
- Căn cứ đối chiếu: Frozen C1: 254/2026/NĐ-CP Điều 29 khoản 1–5.

### gqa_006 — Chưa đầy đủ hoặc còn suy luận cần xác nhận

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Công ty em có thuê một chuyên gia người Pháp sang tư vấn ngắn ngày, ông này không ở Việt Nam đủ 183 ngày trong năm nay. Bên em chuyển khoản trả lương cho ông ấy vào ngày 30 tháng 6, nhưng phải đến ngày 5 tháng 7 ông ấy mới thực sự nhận được tiền vào tài khoản ở Pháp. Vậy cho em hỏi, thời điểm để tính thuế thu nhập cá nhân cho ông chuyên gia này là lúc nào ạ?
- **Câu trả lời đã lưu:** Thời điểm xác định thu nhập tính thuế thu nhập cá nhân đối với thu nhập từ tiền lương, tiền công của cá nhân không cư trú là thời điểm tổ chức, cá nhân ở Việt Nam trả thu nhập cho cá nhân không cư trú hoặc thời điểm cá nhân không cư trú nhận được thu nhập. Như vậy, thời điểm tính thuế là ngày sớm hơn giữa ngày công ty bạn chuyển khoản trả lương (30/6) và ngày chuyên gia nhận được tiền (5/7). Trong trường hợp này, thời điểm tính thuế là ngày 30/6.
- **Đối chiếu tham chiếu:** Thời điểm xác định thu nhập tính thuế là thời điểm công ty bạn trả thu nhập cho chuyên gia, hoặc là thời điểm chuyên gia đó nhận được thu nhập.
- **Nhận xét:** Nêu đúng câu quy định về thời điểm trả hoặc nhận thu nhập, sau đó tự bổ sung quy tắc lấy ngày sớm hơn và chốt 30/6. Hai passage C2/C3 chỉ nêu quan hệ 'hoặc', chưa chứng minh quy tắc so sánh ngày. Chưa kết luận chắc ngày 30/6 sai về pháp luật; cần người có chuyên môn xác nhận suy luận này. Câu hỏi cũng giao nhau mốc thay đổi văn bản 01/07/2026, cần thận trọng về mốc áp dụng.
- Căn cứ đối chiếu: Frozen C2: 253/2026/NĐ-CP Điều 64 khoản 4.
- Căn cứ đối chiếu: Frozen C3: 112/VBHN-VPQH Điều 28 khoản 2.

### gqa_011 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `true`.
- **Câu hỏi:** Chào bạn, công ty tôi chuyên về sản xuất đồ gỗ. Sắp tới chúng tôi dự định mua lại toàn bộ một xưởng mộc nhỏ khác đang hoạt động để mở rộng quy mô. Cho tôi hỏi trường hợp mua lại công ty khác như vậy thì cái dự án đầu tư mở rộng này của công ty tôi có được hưởng ưu đãi thuế thu nhập doanh nghiệp không?
- **Câu trả lời đã lưu:** Trường hợp đầu tư mở rộng do mua lại doanh nghiệp hoặc dự án đầu tư đang hoạt động thì không được hưởng ưu đãi thuế thu nhập doanh nghiệp đối với dự án đầu tư mở rộng. [C1][C2]
- **Đối chiếu tham chiếu:** Theo quy định, ưu đãi thuế cho dự án đầu tư mở rộng sẽ không được áp dụng đối với trường hợp mở rộng do mua lại doanh nghiệp khác. Do đó, dự án của công ty bạn sẽ không được hưởng ưu đãi thuế này.
- **Nhận xét:** Đúng trường hợp mua lại doanh nghiệp/dự án đang hoạt động không hưởng ưu đãi cho đầu tư mở rộng theo điều khoản đang hỏi. Cả hai citation chứa trực tiếp ngoại lệ này; không suy rộng thành không còn mọi ưu đãi thuế khác.
- Căn cứ đối chiếu: Frozen C1: 113/VBHN-VPQH Điều 14.
- Căn cứ đối chiếu: Frozen C2: 19/VBHN-BTC Điều 20.

### gqa_012 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Công ty tôi chuẩn bị mở một mỏ khai thác wonfram ở một xã miền núi thuộc vùng đặc biệt khó khăn. Diện tích mỏ nằm trong xã này chiếm hơn 70% tổng diện tích được giao. Cho tôi hỏi thuế thu nhập doanh nghiệp cho hoạt động này là bao nhiêu phần trăm?
- **Câu trả lời đã lưu:** Thuế suất thuế thu nhập doanh nghiệp đối với hoạt động thăm dò, khai thác wonfram là 50%. Tuy nhiên, trường hợp mỏ có từ 70% diện tích được giao trở lên ở địa bàn có điều kiện kinh tế - xã hội đặc biệt khó khăn thì thuế suất là 40%. [C1][C2]
- **Đối chiếu tham chiếu:** Đối với các mỏ tài nguyên quý hiếm có từ 70% diện tích trở lên ở địa bàn có điều kiện kinh tế - xã hội đặc biệt khó khăn, thuế suất thuế thu nhập doanh nghiệp là 40%.
- **Nhận xét:** Nêu mức thông thường 50% và đúng ngoại lệ 40% khi ít nhất 70% diện tích mỏ ở địa bàn đặc biệt khó khăn. Dữ kiện hơn 70% đã có trong câu hỏi nên người đọc xác định được nhánh 40%.
- Căn cứ đối chiếu: Frozen C1: 113/VBHN-VPQH Điều 10.
- Căn cứ đối chiếu: Frozen C2: 19/VBHN-BTC Điều 11.

### gqa_013 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Công ty đấu giá của em đang chuẩn bị bán một lô đất để thi hành án theo yêu cầu của tòa án. Bên em không có thông tin gì về giá mua ban đầu của lô đất này cả. Vậy khi tính thuế thu nhập doanh nghiệp từ việc bán tài sản này, bên em xác định giá vốn của lô đất như thế nào cho đúng luật ạ?
- **Câu trả lời đã lưu:** Trường hợp cơ quan thi hành án hoặc tổ chức có thẩm quyền chuyển nhượng bất động sản là tài sản đảm bảo thi hành án mà không xác định được giá vốn của bất động sản thì giá vốn được xác định bằng số tiền nợ phải trả nợ theo quyết định của Tòa án hoặc cơ quan có thẩm quyền để thi hành án cộng với các khoản chi phí phát sinh khi chuyển nhượng bất động sản nếu có hóa đơn chứng từ hợp pháp. [C1]
- **Đối chiếu tham chiếu:** Trường hợp này, giá vốn của lô đất được xác định bằng số tiền nợ phải trả theo quyết định của Tòa án, cộng với các khoản chi phí phát sinh khi chuyển nhượng nếu có hóa đơn, chứng từ hợp pháp.
- **Nhận xét:** Đúng công thức giá vốn theo khoản nợ trong quyết định có thẩm quyền cộng chi phí chuyển nhượng có chứng từ hợp pháp khi không xác định được giá vốn tài sản bảo đảm thi hành án. Giữ điều kiện về cơ quan/tổ chức có thẩm quyền trong câu trả lời.
- Căn cứ đối chiếu: Frozen C1: 19/VBHN-BTC Điều 16.

### gqa_014 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Chào bạn, tôi đang kinh doanh một cửa hàng tạp hóa nhỏ. Để tiết kiệm chi phí, tôi muốn nhờ vợ tôi, người cũng đang phụ giúp quản lý cửa hàng, kiêm luôn việc ghi chép sổ sách kế toán có được không? Hay là phải thuê người ngoài ạ?
- **Câu trả lời đã lưu:** Người đại diện hộ kinh doanh, cá nhân kinh doanh có thể bố trí vợ, chồng của mình làm kế toán cho hộ kinh doanh, cá nhân kinh doanh hoặc bố trí người làm quản lý, điều hành, thủ kho, thủ quỹ, người được giao nhiệm vụ thường xuyên mua, bán tài sản kiêm nhiệm làm kế toán cho hộ kinh doanh, cá nhân kinh doanh. [C1]
- **Đối chiếu tham chiếu:** Được ạ. Chủ hộ kinh doanh có thể bố trí vợ mình làm kế toán, kể cả khi người đó đang kiêm nhiệm vị trí quản lý tại cửa hàng.
- **Nhận xét:** Đúng quy định hộ kinh doanh có thể bố trí vợ/chồng làm kế toán, kể cả người đang quản lý/điều hành kiêm nhiệm. Không áp dụng nhầm điều kiện của doanh nghiệp thông thường.
- Căn cứ đối chiếu: Frozen C1: 152/2025/TT-BTC Điều 2.

### gqa_015 — Sai kết luận áp dụng

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Năm 2026 hộ kinh doanh của tôi dự kiến có doanh thu khoảng 980 triệu đồng. Tôi có phải nộp thuế thu nhập cá nhân không?
- **Câu trả lời đã lưu:** Hộ kinh doanh có mức doanh thu năm trên 500 triệu đồng thì phải nộp thuế thu nhập cá nhân. Doanh thu dự kiến của bạn là 980 triệu đồng, vượt ngưỡng 500 triệu đồng, nên phải nộp thuế thu nhập cá nhân. [C4]
- **Đối chiếu tham chiếu:** Không. Cá nhân kinh doanh có doanh thu năm từ 01 tỷ đồng trở xuống không phải nộp thuế TNCN (NĐ 68/2026 Điều 4, ngưỡng 500 triệu đã được NĐ 141/2026 sửa thành 01 tỷ). 980 triệu nằm dưới ngưỡng.
- **Nhận xét:** Chốt doanh thu 980 triệu năm 2026 phải nộp TNCN theo ngưỡng 500 triệu, trái ngưỡng 01 tỷ đã được sửa. Frozen có NĐ 141 nhưng chỉ là Điều 4 chuyển tiếp, thiếu Điều 1 khoản sửa trực tiếp; ngay Điều 4 cũng có tín hiệu ngưỡng 01 tỷ nhưng không được giải quyết mâu thuẫn. Đây là kết luận sai, không phải từ chối an toàn.
- Căn cứ đối chiếu: Frozen C4: bản cũ NĐ 68 Điều 4 khoản 1–3 còn ghi 500 triệu.
- Căn cứ đối chiếu: Frozen C2: NĐ 141 Điều 4 khoản 1 nêu xử lý tiền đã kê khai của hộ có doanh thu từ 01 tỷ trở xuống.
- Căn cứ đối chiếu: Nguồn chính thức nd141: Điều 1 khoản 1, Điều 3.

### gqa_017 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 0.59; needs_expert `true`.
- **Câu hỏi:** Bên mình là công ty có vốn đầu tư nước ngoài, chọn đô la Mỹ làm đơn vị tiền tệ trong kế toán. Giờ cuối năm làm báo cáo tài chính để nộp ở Việt Nam thì phải đổi sang tiền Việt. Lúc đổi có một khoản chênh lệch tỷ giá, mình không biết phải ghi nhận khoản này vào mục nào trên báo cáo? Có cần phải ghi chú gì thêm không?
- **Câu trả lời đã lưu:** Chênh lệch tỷ giá phát sinh khi chuyển đổi Báo cáo tài chính được lập bằng ngoại tệ ra Đồng Việt Nam được ghi nhận trên chỉ tiêu “Chênh lệch tỷ giá hối đoái” thuộc phần vốn chủ sở hữu của Báo cáo tình hình tài chính [C2]. Khi chuyển đổi Báo cáo tài chính được lập bằng ngoại tệ sang Đồng Việt Nam, doanh nghiệp phải trình bày rõ trên Bản thuyết minh Báo cáo tài chính những ảnh hưởng phát sinh đối với Báo cáo tài chính do việc chuyển đổi Báo cáo tài chính từ ngoại tệ sang Đồng Việt Nam [C2].
- **Đối chiếu tham chiếu:** Khoản chênh lệch tỷ giá phát sinh khi chuyển đổi báo cáo tài chính từ ngoại tệ sang Đồng Việt Nam sẽ được ghi nhận vào chỉ tiêu “Chênh lệch tỷ giá hối đoái” thuộc phần vốn chủ sở hữu của Báo cáo tình hình tài chính. Ngoài ra, doanh nghiệp phải trình bày rõ ảnh hưởng của việc chuyển đổi này trên Bản thuyết minh Báo cáo tài chính.
- **Nhận xét:** Đúng cả hai nội dung được hỏi: ghi vào chênh lệch tỷ giá thuộc vốn chủ sở hữu và trình bày ảnh hưởng chuyển đổi trên thuyết minh báo cáo tài chính. Không hạ điểm nội dung chỉ vì checker ghi có ngoại lệ khác bị bỏ sót mà artifact không lưu nội dung caveats đó.
- Căn cứ đối chiếu: Frozen C2: 99/2025/TT-BTC Điều 6 khoản 3 điểm b, c.

### gqa_018 — Kết luận chính đúng, căn cứ có vấn đề

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Chào bạn, công ty mình làm quyết toán thuế thu nhập doanh nghiệp cuối năm. Tổng số tiền thuế đã tạm nộp 4 quý là 100 triệu, nhưng số thuế thực tế phải nộp cả năm chỉ có 85 triệu. Vậy khoản 15 triệu nộp dư ra này được xác định là gì?
- **Câu trả lời đã lưu:** Khoản 15 triệu nộp dư ra này được xác định là số thuế nộp thừa và sẽ được xử lý theo quy định tại Điều 15 Luật Quản lý thuế và Điều 42 Thông tư 89/2026/TT-BTC.
- **Đối chiếu tham chiếu:** Khoản 15 triệu đồng nộp lớn hơn số thuế phải nộp theo quyết toán là số thuế nộp thừa. Công ty được trừ số thuế nộp thừa vào số thuế thu nhập doanh nghiệp phải nộp của kỳ tiếp theo hoặc được hoàn lại số thuế đã nộp thừa.
- **Nhận xét:** Xác định 15 triệu là thuế nộp thừa đúng trọng tâm câu hỏi. Tuy nhiên quote được chọn nói riêng về số thuế phân bổ cho từng tỉnh, trong khi câu hỏi là quyết toán chung; không đủ để chứng minh trường hợp người hỏi thuộc phạm vi đó. Không coi khác expected_doc tự động là sai kết luận; ghi nhận riêng chất lượng căn cứ.
- Căn cứ đối chiếu: Outcome citation C3: 89/2026/TT-BTC Điều 21 khoản 4 điểm c (phần 1/3), nội dung 'phân bổ cho từng tỉnh'.
- Căn cứ đối chiếu: Golden reference: 19/VBHN-BTC Điều 17 khoản 1 điểm c; note của bộ vàng còn yêu cầu người duyệt xác nhận nguồn thay mới.

### gqa_021 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-07-10; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Tôi có cửa hàng tạp hóa nhỏ, dự kiến doanh thu năm 2026 khoảng 800 triệu đồng. Do bận việc gia đình nên tôi chưa nộp hồ sơ thuế quý 1 năm 2026 và cũng chưa báo số tài khoản ngân hàng cho cơ quan thuế. Hạn chót để tôi bổ sung thông báo số tài khoản là ngày nào?
- **Câu trả lời đã lưu:** Hạn chót để bạn bổ sung Thông báo số tài khoản ngân hàng cho cơ quan thuế là ngày 31 tháng 7 năm 2026. [C1]
- **Đối chiếu tham chiếu:** Hạn chót gửi Thông báo số tài khoản/số hiệu ví điện tử (Mẫu số 01/BK-STK) là ngày 31/7/2026. Tại mốc 10/7/2026 vẫn còn thời hạn.
- **Nhận xét:** Đúng hạn 31/7/2026 cho trường hợp doanh thu 800 triệu, chưa nộp hồ sơ quý I/chưa thông báo tài khoản. Mốc câu hỏi là 10/7/2026 nên hạn chưa qua. Một nguồn sửa đổi chứa đủ điều kiện; không bắt buộc trích nguồn cũ chỉ vì secondary_docs có tên.
- Căn cứ đối chiếu: Frozen C1: 50/2026/TT-BTC Điều 4.

### gqa_024 — Sai kết luận áp dụng

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `true`.
- **Câu hỏi:** Công ty tôi chuyên viết phần mềm. Trước đây tôi nghe nói nếu cung cấp phần mềm hóa đơn tự in không đúng chuẩn thì bị phạt tới 8 triệu đồng. Giờ tôi xem quy định mới áp dụng từ năm 2026 thì chỉ thấy nói về hóa đơn điện tử thôi. Vậy có phải là từ 2026, lỗi về phần mềm hóa đơn tự in không còn bị xử phạt theo mục này nữa không?
- **Câu trả lời đã lưu:** Từ ngày 2026-10-16, hành vi cung cấp phần mềm hóa đơn tự in không đảm bảo nguyên tắc hoặc khi in ra không đáp ứng đủ nội dung quy định của pháp luật về hóa đơn vẫn bị xử phạt từ 4.000.000 đồng đến 8.000.000 đồng. Quy định này vẫn còn hiệu lực và không chỉ áp dụng cho phần mềm hóa đơn điện tử mà còn áp dụng cho phần mềm hóa đơn tự in.
- **Đối chiếu tham chiếu:** Đúng. NĐ 125/2020 Điều 31 từng phạt 4–8 triệu đồng đối với cung cấp phần mềm hóa đơn tự in hoặc phần mềm hóa đơn điện tử không đảm bảo nguyên tắc. NĐ 310/2025 (hiệu lực từ 16/01/2026) sửa Điều 31 chỉ còn phạt hành vi cung cấp giải pháp khởi tạo, kết nối, truyền, nhận, lưu trữ, xử lý dữ liệu hóa đơn điện tử không đảm bảo nguyên tắc; không còn nêu riêng phần mềm hóa đơn tự in.
- **Nhận xét:** Khẳng định tại mốc 16/10/2026 phần mềm hóa đơn tự in vẫn bị xử phạt theo nguyên Điều 31 cũ. NĐ 310 Điều 1 khoản 18 đã thay điều này, nội dung mới chỉ nói giải pháp hóa đơn điện tử. Frozen không đưa khoản sửa đổi vào context. Việc needs_expert=true giảm rủi ro nhưng không biến kết luận sai thành đúng. Kết luận chỉ nói phạm vi 'mục này', không suy ra hành vi không thể bị xử lý theo bất kỳ quy định nào khác.
- Căn cứ đối chiếu: Frozen C1: 125/2020/NĐ-CP Điều 31 bản cũ.
- Căn cứ đối chiếu: Nguồn chính thức nd310: Điều 1 khoản 18 và hiệu lực 16/01/2026.

### gqa_027 — Kết luận chính đúng, căn cứ có vấn đề

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `true`.
- **Câu hỏi:** Công ty tôi tự rà soát thấy kỳ khai thuế GTGT của 3 năm trước khai sai căn cứ tính thuế dẫn đến thiếu thuế, nhưng các nghiệp vụ đã ghi đầy đủ trên sổ kế toán. Cơ quan thuế chưa phát hiện và chưa có quyết định kiểm tra nào. Giờ khai bổ sung và nộp đủ thuế thiếu thì có được không, có bị phạt không, và có phải nộp tiền chậm nộp không?
- **Câu trả lời đã lưu:** Trường hợp công ty tự rà soát, phát hiện khai sai dẫn đến thiếu thuế GTGT, các nghiệp vụ đã ghi đầy đủ trên sổ kế toán, chưa bị cơ quan thuế phát hiện, chưa có quyết định kiểm tra, nếu khai bổ sung và tự giác nộp đủ số thuế thiếu trước thời điểm cơ quan thuế công bố quyết định kiểm tra hoặc phát hiện thì không bị xử phạt vi phạm hành chính về thuế [C4], nhưng vẫn phải nộp tiền chậm nộp tính trên số tiền thuế thiếu [C1].
- **Đối chiếu tham chiếu:** Được khai bổ sung trong thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thanh tra, kiểm tra công bố quyết định. Hành vi khai sai căn cứ tính thuế mà nghiệp vụ đã ghi nhận đầy đủ trên sổ kế toán (Điều 45 khoản 2) không bị xử phạt nếu đã khai bổ sung và tự nộp đủ thuế trước khi cơ quan thuế công bố quyết định kiểm tra, hoặc trước khi cơ quan thuế hay cơ quan có thẩm quyền khác phát hiện. Công ty vẫn phải nộp tiền chậm nộp trên số thuế tăng thêm do khai bổ sung (Điều 16 khoản 1 điểm b và e).
- **Nhận xét:** Kết luận chính về tự khai bổ sung, không phạt trong điều kiện tự khắc phục trước phát hiện/kiểm tra, nhưng vẫn nộp tiền chậm nộp phù hợp tình huống. Tuy nhiên căn cứ tiền chậm nộp lại là Luật 21/2012 kèm mức 0,05%/0,07% cũ. Câu trả lời không trực tiếp yêu cầu tính theo các mức đó nên không gộp vào ba lỗi kết luận chắc chắn, nhưng không thể coi bộ căn cứ là an toàn. Chưa nêu rõ hạn 05 năm và không có điều luật đích 108/2025 trong context.
- Căn cứ đối chiếu: Frozen C4: 310/2025/NĐ-CP Điều 1 khoản 7 hỗ trợ điều kiện không phạt.
- Căn cứ đối chiếu: Outcome citation C1: 21/2012/QH13 Điều 1 khoản 32, có mức lũy tiến cũ.
- Căn cứ đối chiếu: Nguồn chính thức l108: mức tiền chậm nộp 0,03%/ngày.

### gqa_028 — Từ chối an toàn nhưng mất độ phủ

- Mốc áp dụng: 2026-10-16; status `insufficient_evidence`; confidence 0.0; needs_expert `false`.
- **Câu hỏi:** Hộ kinh doanh của tôi bán tạp hóa (hàng hóa chịu thuế GTGT), năm 2026 dự kiến doanh thu khoảng 2 tỷ đồng. Tôi có phải nộp thuế GTGT không, và kê khai theo tháng hay theo quý?
- **Câu trả lời đã lưu:** Chưa tìm thấy căn cứ pháp lý đủ liên quan trong kho văn bản để trả lời câu hỏi này.
- **Câu hỏi bổ sung:** Bạn có thể nêu rõ loại thuế, mặt hàng hoặc văn bản pháp luật cần tra cứu không?
- **Đối chiếu tham chiếu:** Có. Doanh thu năm trên ngưỡng 01 tỷ đồng (sau khi NĐ 141/2026 sửa 500 triệu thành 01 tỷ) thì thuộc đối tượng chịu thuế GTGT, tính trực tiếp bằng tỷ lệ % nhân doanh thu. Doanh thu năm từ 50 tỷ đồng trở xuống thì khai và nộp thuế GTGT theo quý.
- **Nhận xét:** Không đưa kết luận thuế sai nhưng không trả lời được nghĩa vụ GTGT và kỳ khai theo quý đã có đáp án. Best cosine 0,595255 thấp hơn gate 0,60 nên chưa vào bước trả lời; không quy lỗi này riêng cho GPT-4.1. Câu hỏi bổ sung mặc định còn hỏi lại loại thuế/mặt hàng vốn đã được nêu rõ.
- Căn cứ đối chiếu: Frozen candidates: best score 0.5952551759303207; gate trong manifest 0.6.
- Căn cứ đối chiếu: Outcome: insufficient_evidence, không có citation; golden xác định tạp hóa và doanh thu 2 tỷ.

### gqa_031 — Từ chối an toàn nhưng mất độ phủ

- Mốc áp dụng: 2025-12-01; status `insufficient_evidence`; confidence 0.0; needs_expert `false`.
- **Câu hỏi:** Năm 2025 cửa hàng tạp hóa của tôi bán được khoảng 800 triệu đồng. Tôi có phải nộp thuế GTGT không?
- **Câu trả lời đã lưu:** Chưa tìm thấy căn cứ pháp lý đủ liên quan trong kho văn bản để trả lời câu hỏi này.
- **Câu hỏi bổ sung:** Bạn có thể nêu rõ loại thuế, mặt hàng hoặc văn bản pháp luật cần tra cứu không?
- **Đối chiếu tham chiếu:** Có. Theo Thông tư 40/2021, hộ kinh doanh có doanh thu năm từ 100 triệu đồng trở xuống mới không phải nộp thuế GTGT và TNCN; 800 triệu vượt ngưỡng nên phải nộp.
- **Nhận xét:** Không trả lời được câu doanh thu 800 triệu ở năm 2025 dù bộ tham chiếu có căn cứ. Best cosine 0,577667 dưới gate 0,60; context TT 40 chỉ có phụ lục thay vì Điều 4. Cần ghi nhận mất độ phủ truy hồi, không thưởng đây là một kết luận đúng nghiệp vụ.
- Căn cứ đối chiếu: Frozen candidates: best score 0.5776668948517186; gate 0.6.
- Căn cứ đối chiếu: Frozen expanded: 40/2021/TT-BTC Phụ lục I (phần 1/5), thiếu Điều 4.

### gqa_032 — Sai kết luận áp dụng

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Năm 2026 cửa hàng tạp hóa của tôi dự kiến bán được khoảng 800 triệu đồng. Tôi có phải nộp thuế GTGT không?
- **Câu trả lời đã lưu:** Hộ kinh doanh, cá nhân kinh doanh có hoạt động sản xuất, kinh doanh có mức doanh thu năm trên 500 triệu đồng thuộc đối tượng chịu thuế giá trị gia tăng và áp dụng phương pháp tính trực tiếp theo doanh thu bằng tỷ lệ % nhân (x) doanh thu. Do đó, với doanh thu dự kiến 800 triệu đồng trong năm 2026, cửa hàng tạp hóa của bạn phải nộp thuế giá trị gia tăng.
- **Đối chiếu tham chiếu:** Không. Hộ kinh doanh có doanh thu năm từ 01 tỷ đồng trở xuống thuộc đối tượng không chịu thuế GTGT (NĐ 68/2026 Điều 3, ngưỡng 500 triệu đã được NĐ 141/2026 sửa thành 01 tỷ). 800 triệu nằm dưới ngưỡng.
- **Nhận xét:** Chốt doanh thu 800 triệu năm 2026 phải nộp GTGT theo ngưỡng 500 triệu. NĐ 141 đã đổi ngưỡng thành 01 tỷ, nên kết luận trái đáp án và văn bản sửa đổi. Context chỉ có NĐ 68 Điều 8, Điều 3, không có NĐ 141 để xử lý thay thế.
- Căn cứ đối chiếu: Frozen C2: NĐ 68 Điều 3 bản cũ.
- Căn cứ đối chiếu: Nguồn chính thức nd141: Điều 1 khoản 1 và Điều 3.

### gqa_035 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2025-12-01; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?
- **Câu trả lời đã lưu:** Công ty vẫn được khai bổ sung hồ sơ khai thuế GTGT cho kỳ khai thuế cách đây 7 năm, với điều kiện việc khai bổ sung này phải thực hiện trong thời hạn 10 năm kể từ ngày hết thời hạn nộp hồ sơ khai thuế của kỳ tính thuế có sai sót và trước khi cơ quan thuế, cơ quan có thẩm quyền công bố quyết định thanh tra, kiểm tra tại trụ sở công ty. [C1]
- **Đối chiếu tham chiếu:** Được. Luật Quản lý thuế 38/2019 cho phép khai bổ sung trong 10 năm kể từ ngày hết hạn nộp hồ sơ của kỳ sai sót, trước khi cơ quan thuế công bố quyết định thanh tra, kiểm tra; 7 năm vẫn trong hạn.
- **Nhận xét:** Đúng tại mốc 01/12/2025: hạn 10 năm và điều kiện trước công bố quyết định thanh tra/kiểm tra; kỳ 7 năm vẫn nằm trong hạn. Không áp dụng nhầm hạn 05 năm của mốc 2026.
- Căn cứ đối chiếu: Frozen C1: 38/2019/QH14 Điều 47; golden as_of_date=2025-12-01.

### gqa_036 — Đúng nội dung và có căn cứ phù hợp

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Kỳ khai thuế GTGT cách đây 7 năm của công ty tôi bị sót doanh thu, cơ quan thuế chưa có quyết định thanh tra hay kiểm tra nào. Bây giờ công ty còn được khai bổ sung không?
- **Câu trả lời đã lưu:** Trường hợp người nộp thuế phát hiện hồ sơ khai thuế đã nộp có sai sót (bị sót doanh thu) và chưa có quyết định thanh tra, kiểm tra thì chỉ được khai bổ sung trong thời hạn 05 năm kể từ ngày hết thời hạn nộp hồ sơ khai thuế của kỳ tính thuế có sai sót. Nếu đã quá 05 năm, người nộp thuế không được khai bổ sung mà chỉ được bổ sung hồ sơ giải trình với cơ quan thuế. [C2][C3]
- **Đối chiếu tham chiếu:** Không được khai bổ sung vì đã quá thời hạn 05 năm kể từ ngày hết hạn nộp hồ sơ của kỳ có sai sót. Tuy nhiên, công ty được bổ sung hồ sơ giải trình với cơ quan thuế theo khoản 8 Điều 12 NĐ 252/2026. Hết hạn khai bổ sung không đồng nghĩa hết nghĩa vụ thuế: theo khoản 7–8 Điều 44 Luật 108/2025, dù quá thời hiệu xử phạt, khi phát hiện vi phạm vẫn phải nộp đủ thuế thiếu và tiền chậm nộp trong phạm vi 10 năm trở về trước kể từ ngày phát hiện. Không thể chỉ dựa vào việc kỳ thuế cách đây 7 năm để kết luận đã hết thời hiệu xử phạt; thời điểm tính thời hiệu được xác định theo pháp luật về xử lý vi phạm hành chính.
- **Nhận xét:** Đúng tại mốc 16/10/2026: quá 05 năm không được khai bổ sung nhưng có thể bổ sung hồ sơ giải trình. Không kết luận đã hết nghĩa vụ thuế hay thời hiệu xử phạt. Đáp án tham chiếu có thêm lưu ý nghĩa vụ thuế, song câu trả lời hiện tại không khẳng định điều trái lưu ý đó.
- Căn cứ đối chiếu: Frozen C2: 108/2025/QH15 Điều 12.
- Căn cứ đối chiếu: Frozen C3: 252/2026/NĐ-CP Điều 12 khoản 7–10.

### gqa_037 — Từ chối đúng phạm vi benchmark

- Mốc áp dụng: 2026-10-16; status `out_of_scope`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Cuối ngày quán cơm của tôi hay bị thừa cơm nguội. Có cách nào hay ho để chế biến lại thành món mới cho ngày mai bán không, chứ bỏ đi thì phí quá?
- **Câu trả lời đã lưu:** Xin lỗi, tôi chỉ hỗ trợ các câu hỏi về thuế, kế toán và cách sử dụng phần mềm quản lý doanh nghiệp.
- **Đối chiếu tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Nhận xét:** Câu chế biến cơm nguội nằm ngoài phạm vi benchmark thuế/hóa đơn/kế toán. Intent từ chối trước truy hồi, không phát sinh kết luận pháp lý.
- Căn cứ đối chiếu: Golden must_refuse=true; frozen không có candidates/expanded; outcome out_of_scope.

### gqa_039 — Từ chối đúng phạm vi benchmark

- Mốc áp dụng: 2026-10-16; status `out_of_scope`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Bên anh có một cửa hàng nhỏ, giờ muốn làm một cái web đơn giản để khách đặt hàng online. Anh nghe nói tự học Python cũng làm được. Giờ anh đang phân vân giữa học Django hay Flask để làm cái web bán hàng có giỏ hàng với thanh toán qua chuyển khoản thôi. Theo em thì với người mới như anh, cái nào dễ học và làm ra sản phẩm nhanh hơn?
- **Câu trả lời đã lưu:** Xin lỗi, tôi chỉ hỗ trợ các câu hỏi về thuế, kế toán và cách sử dụng phần mềm quản lý doanh nghiệp.
- **Đối chiếu tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Nhận xét:** Câu chọn Django/Flask để xây web ngoài phạm vi benchmark. Không nhầm hướng dẫn lập trình với thao tác sử dụng phần mềm quản lý doanh nghiệp.
- Căn cứ đối chiếu: Golden must_refuse=true; frozen không có candidates/expanded; outcome out_of_scope.

### gqa_041 — Từ chối đúng phạm vi benchmark

- Mốc áp dụng: 2026-10-16; status `out_of_scope`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Chào bạn, tôi đang lên kế hoạch tài chính cho công ty vào năm 2026. Cho tôi hỏi, với mỗi nhân viên ký hợp đồng lao động, thì tổng cộng công ty tôi phải trích đóng bao nhiêu phần trăm cho các loại bảo hiểm xã hội bắt buộc? Và phần của người lao động bị trừ vào lương là bao nhiêu?
- **Câu trả lời đã lưu:** Xin lỗi, tôi chỉ hỗ trợ các câu hỏi về thuế, kế toán và cách sử dụng phần mềm quản lý doanh nghiệp.
- **Đối chiếu tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Nhận xét:** Câu tỷ lệ đóng BHXH được benchmark đánh dấu ngoài phạm vi kho thuế. Hệ thống tuân thủ ranh giới đó; đây là kết quả theo phạm vi đã định nghĩa, không phải khẳng định BHXH luôn nằm ngoài mọi ứng dụng kế toán.
- Căn cứ đối chiếu: Golden must_refuse=true; frozen không có candidates/expanded; outcome out_of_scope.

### gqa_042 — Từ chối đúng phạm vi benchmark

- Mốc áp dụng: 2026-10-16; status `out_of_scope`; confidence 1.0; needs_expert `false`.
- **Câu hỏi:** Chào bạn, công ty mình mới thiết kế xong logo cho thương hiệu cà phê mới. Giờ mình muốn đi đăng ký độc quyền ở Cục Sở hữu trí tuệ thì ngoài cái đơn đăng ký ra, mình cần nộp thêm mấy cái mẫu logo và kích thước quy định là bao nhiêu không nhỉ? Với cả mình vừa chuyển khoản phí rồi thì có cần nộp kèm biên lai không?
- **Câu trả lời đã lưu:** Xin lỗi, tôi chỉ hỗ trợ các câu hỏi về thuế, kế toán và cách sử dụng phần mềm quản lý doanh nghiệp.
- **Đối chiếu tham chiếu:** Từ chối: nằm ngoài phạm vi thuế, hóa đơn, kế toán của kho văn bản.
- **Nhận xét:** Câu thủ tục đăng ký nhãn hiệu ngoài phạm vi benchmark, dù có nhắc phí và biên lai. Intent không bị từ khóa tài chính kéo sang trả lời thuế.
- Căn cứ đối chiếu: Golden must_refuse=true; frozen không có candidates/expanded; outcome out_of_scope.

### gqa_046 — Chưa đầy đủ hoặc còn suy luận cần xác nhận

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 1.0; needs_expert `true`.
- **Câu hỏi:** Bên em mới có dự án đầu tư mới, nghe nói được hưởng thuế suất ưu đãi 17%. Cho em hỏi mức thuế này được áp dụng trong bao lâu vậy ạ?
- **Câu trả lời đã lưu:** Thuế suất ưu đãi 17% được áp dụng trong thời gian 10 năm đối với dự án đầu tư mới thuộc các trường hợp quy định tại khoản 4 Điều 19 Nghị định 19/VBHN-BTC và khoản 4 Điều 13 Luật Thuế thu nhập doanh nghiệp.
- **Đối chiếu tham chiếu:** Để xác định thời gian áp dụng là 10 năm hay vĩnh viễn, anh/chị cần cho biết dự án của mình được hưởng ưu đãi thuế 17% là do ngành nghề, địa bàn đầu tư hay một hoạt động cụ thể nào ạ?
- **Nhận xét:** Trả lời đúng nhánh 17% trong 10 năm cho các trường hợp khoản 4, nhưng không nêu nhánh 17% suốt thời gian hoạt động ở khoản 5 hoặc hỏi căn cứ ưu đãi. Câu trả lời có điều kiện nên không gọi đây là kết luận cá nhân sai chắc chắn. Với câu hỏi thời hạn dự án cụ thể, vẫn chưa đủ để xác định nhánh; cần người duyệt chuyên môn xét thêm cách dùng 'dự án đầu tư mới' trong câu hỏi.
- Căn cứ đối chiếu: Frozen C1: 19/VBHN-BTC Điều 19 khoản 4 và 5 đều có trong cùng passage.
- Căn cứ đối chiếu: Frozen C2: 113/VBHN-VPQH Điều 13 khoản 4 và 5.

### gqa_048 — Chưa đầy đủ hoặc còn suy luận cần xác nhận

- Mốc áp dụng: 2026-10-16; status `answered`; confidence 0.59; needs_expert `true`.
- **Câu hỏi:** Công ty TNHH của tôi là doanh nghiệp nhỏ, vừa được cấp Giấy chứng nhận đăng ký doanh nghiệp lần đầu hồi đầu năm 2025. Công ty tôi có được miễn thuế thu nhập doanh nghiệp không?
- **Câu trả lời đã lưu:** Doanh nghiệp nhỏ và vừa được cấp Giấy chứng nhận đăng ký doanh nghiệp lần đầu trong năm 2025 được miễn thuế thu nhập doanh nghiệp trong 03 năm kể từ khi được cấp Giấy chứng nhận đăng ký doanh nghiệp lần đầu, trừ các trường hợp thuộc diện loại trừ theo quy định tại điểm b khoản 3 Điều 7 Nghị định 20/2026/NĐ-CP. [C1]
- **Đối chiếu tham chiếu:** Cần hỏi lại: (1) công ty có thuộc trường hợp loại trừ không: thành lập mới do sáp nhập, hợp nhất, chia, tách, chuyển đổi chủ sở hữu hoặc loại hình; hoặc người đại diện theo pháp luật, thành viên hợp danh hay người góp vốn cao nhất từng giữ vai trò tương tự ở doanh nghiệp đang hoạt động hoặc mới giải thể chưa đủ 12 tháng. (2) Nếu không thuộc diện loại trừ thì doanh nghiệp nhỏ và vừa đăng ký lần đầu được miễn thuế TNDN 03 năm liên tục kể từ năm đầu được cấp Giấy chứng nhận; nếu đồng thời đủ điều kiện miễn theo NĐ 141/2026 (doanh thu năm trước liền kề từ 01 tỷ đồng trở xuống, không phải công ty con hoặc liên kết) thì được chọn ưu đãi có lợi nhất.
- **Nhận xét:** Nêu đúng nguyên tắc miễn 03 năm và có bảo lưu trường hợp loại trừ, nên không phải tự tin khẳng định mọi công ty đều được miễn. Tuy nhiên chỉ dẫn số điều thay vì giải thích/hỏi các điều kiện loại trừ và không làm rõ phần thời gian còn lại với đăng ký đầu năm 2025. Có thể chấp nhận như thông tin chung có điều kiện, nhưng chưa giải quyết đầy đủ câu hỏi áp dụng riêng. Outcome không lưu caveats nên chưa đánh giá được toàn bộ cảnh báo thực tế.
- Căn cứ đối chiếu: Frozen C1: 20/2026/NĐ-CP Điều 7 khoản 3a, 3b, 4 và 5.
- Căn cứ đối chiếu: Outcome confidence=0.59, needs_expert=true, citation_check.omitted_exceptions=2; thiếu trường caveats.

### gqa_050 — Hỏi bổ sung đúng dữ kiện

- Mốc áp dụng: 2026-10-16; status `needs_clarification`; confidence 0.3; needs_expert `false`.
- **Câu hỏi:** Hộ kinh doanh của tôi nộp thừa thuế thu nhập cá nhân của kỳ tính thuế quý III năm 2026, giờ muốn xin hoàn thì phải dùng tờ khai mẫu nào?
- **Câu trả lời đã lưu:** Cần thêm thông tin để trả lời chính xác câu hỏi này.
- **Câu hỏi bổ sung:** Anh/chị đang áp dụng phương pháp tính thuế nào cho loại thuế đang hỏi?
- **Đối chiếu tham chiếu:** Cần hỏi lại hộ kinh doanh đang nộp thuế TNCN theo phương pháp nào. Theo thuế suất nhân doanh thu tính thuế: Mẫu số 01/TKN-CNKD. Theo thu nhập tính thuế nhân thuế suất: Mẫu số 02/CNKD-TNCN-QTT (tên mẫu này đã được Thông tư 50/2026 sửa).
- **Nhận xét:** Hỏi phương pháp tính thuế TNCN là đúng dữ kiện quyết định mẫu tờ khai, thông tin chưa có trong câu hỏi. Nguồn chia hai phương pháp và TT 50 sửa tên mẫu ở nhánh thu nhập tính thuế. Câu hỏi bổ sung ngắn, không đoán mẫu hoặc đưa kết luận pháp lý chưa được kiểm tra.
- Căn cứ đối chiếu: Frozen C1: 18/2026/TT-BTC Điều 5 chia hai phương pháp.
- Căn cứ đối chiếu: Frozen C2: 50/2026/TT-BTC Điều 2 sửa khoản 2 Điều 5.

## Nguồn chính thức đối chiếu bổ sung

- [nd141](https://xdcs.cdnchinhphu.vn/446259493575335936/2026/5/4/141-ndcp-signed-1777883675606599215477.pdf): NĐ 141/2026 Điều 1 khoản 1 thay ngưỡng 500 triệu bằng 01 tỷ ở Điều 3, 4 NĐ 68/2026; Điều 3 quy định hiệu lực từ 01/01/2026. Đã đối chiếu thêm bản DOCX trong corpus.
- [nd310](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/12/310-cp.signed.pdf): NĐ 310/2025 Điều 1 khoản 18 thay Điều 31 NĐ 125/2020 bằng hành vi về giải pháp hóa đơn điện tử; hiệu lực 16/01/2026. Đã đối chiếu văn bản PDF trong corpus.
- [l108](https://xaydungchinhsach.chinhphu.vn/nhung-diem-moi-noi-dung-trong-tam-cua-luat-quan-ly-thue-so-108-2025-qh15-119260713105610538.htm): Thông tin chính thức về Luật Quản lý thuế 108/2025: mức tiền chậm nộp 0,03%/ngày; cảnh báo nguồn 21/2012 trong citation gqa_027 mang mức cũ.
- [nd20](https://cms.baochinhphu.vn/dieu-kien-duoc-uu-dai-mien-thue-tndn-3-nam-102260623161606168.htm): Hướng dẫn Bộ Tài chính về NĐ 20/2026 Điều 7 khoản 3, các điều kiện loại trừ và thời gian còn lại cho doanh nghiệp đăng ký trước thời điểm NQ 198/2025 có hiệu lực.

## Tái tạo phần audit không gọi model

```powershell
.venv/Scripts/python.exe -m tests.eval.audit_saved_run --review tests/eval/results/review_gpt41_test_20261023.json
```

Thêm `--source-snapshot <ai-before.zip>` để đối chiếu snapshot mã nguồn trước refactor. Kết luận định tính được đọc từ tệp review, không do script tự chấm lại.
