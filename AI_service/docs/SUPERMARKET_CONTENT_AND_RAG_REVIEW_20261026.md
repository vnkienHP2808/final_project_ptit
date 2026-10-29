# Chấm50 phản hồi và rà RAG cho scope siêu thị — 26/10/2026

## Kết luận hiện tại

Đã đọc/chấm nội dung đủ50 phản hồi **của lượt v5 đã lưu**, đối chiếu63 trích dẫn trả ra
với54 chunk gốc trong DB và rà các nhóm nguồn liên quan. Không gọi API model/giám khảo,
không sửa DB, metadata, corpus, prompt, runtime hay BE Java. Có kiểm tra chọn mẫu nguồn
chính thức qua web, không tạo lượt chat mới.

**Chỉ10/50 câu đạt sơ bộ theo tiêu chí nội dung trong lần rà này.**12 câu có phần hữu ích
nhưng thiếu,10 có vấn đề căn cứ trọng yếu;18 chỉ hỏi thêm hoặc chưa trả lời. Tỷ lệ32/50answered
trước đây không phải tỷ lệ đúng. Đây cũng **không phải tỷ lệ của toàn bộ codev7 hiện tại**:
chưa có lượt50 v7 và không được ghép các subset khác phiên bản thành một mẫu mới.

RAG có nền thuế/kế toán nhưng **chưa đủ điều kiện nghiệm thu toàn bộ scope50**. Cần cả
rà chất lượng/phạm vi nguồn, cải thiện cách lấy và dùng dữ liệu đã có, và bổ sung một số
bộ nguồn chuyên đề còn thiếu. Chỉ tăng số văn bản hoặc top_k không xử lý hết các lỗi này.

## Cách chấm và giới hạn

Chấm trực tiếp bằng Codex, không gọi RAGAS hoặc một LLM judge qua API. Đọc50 câu hỏi,
tiêu chí và phản hồi/caveats/quote; đối chiếu nguồnDB, đọc toàn văn các đoạn trọng yếu có
dấu hiệu sai phạm vi/mâu thuẫn và kiểm tra chọn mẫu nguồn chính thức. Chưa có người
thứ hai/chuyên gia thuế duyệt, chưa xác minh độc lập toàn bộ sửa đổi của mọi điều luật.

“Đạt sơ bộ” nghĩa là đáp ứng trọng tâm ở mức câu hỏi và chưa phát hiện thiếu sót trọng yếu
trong lần rà này, không phải chứng nhận đúng pháp lý hoặc đầy đủ mọi tình huống.
“Vấn đề căn cứ trọng yếu” gồm cả kết luận chưa được nguồn chứng minh, không chỉ câu đã
chứng minh sai luật. Hỏi thêm hoặc từ chối an toàn không tự động bị coi là trả lời sai.

| Nhóm | Số câu | Tỷ lệ trên50 | ID |
|---|---:|---:|---|
| Đạt sơ bộ | 10 | 20% | 003,004,011,013,014,015,017,020,028,036 |
| Đạt một phần | 12 | 24% | 006,018,021,024,026,027,033,034,035,037,038,042 |
| Vấn đề căn cứ trọng yếu | 10 | 20% | 001,005,007,010,025,029,030,043,048,049 |
| Chỉ hỏi thêm, chưa giải quyết nội dung | 10 | 20% | 002,008,012,031,032,039,040,041,045,046 |
| Chưa trả lời do guard/kiểm chứng/định tuyến | 8 | 16% | 009,016,019,022,023,044,047,050 |

Các ID trên đều có tiền tố`retail_`. Không cộng nửa điểm cho câu partial hoặc biến
nhãn từ khóa/metadata thành điểm chất lượng. Các câu nguyên tắc được chấm theo yêu cầu
nguyên tắc, không yêu cầu phải tính ra số khi người dùng chưa cho số liệu.

Nguồn đầu vào/đáp án cũ được giữ nguyên; verdict/reason/action viết riêng. Script chỉ
kiểm tra đủ50ID, ràng buộc hash, tính tổng và dựng tài liệu; không tự suy verdict từ status.

- [Bảng chấm đầy đủ50, có phản hồi và lý do từng câu](../tests/eval/results/supermarket_manual_review_final_20261026.md).
- [Kết quả có cấu trúc và hash](../tests/eval/results/supermarket_manual_review_final_20261026.json).
- [Các nhận xét thủ công gốc](../tests/eval/reviews/supermarket_v5_manual_20261026.json).
- [NguồnDB và phép kiểm tra chỉ đọc](verification/SUPERMARKET_SAVED_SOURCE_AUDIT_V2_20261026.json).

## Những lỗi cần ưu tiên

| Ca | Phát hiện | Ý nghĩa xử lý |
|---|---|---|
| 001 | Bản cũ bỏ chính sách VAT tạm thời, mặc dù quy định nền trích đúng | Phải đối chiếu chính sách có thời hạn với hướng dẫn thuế suất. NĐ174 có chính sách và loại trừ; không áp mặc định cho mọiSKU. [Nguồn Chính phủ](https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/7/174nd.signed.pdf). |
| 007 | Dùng công văn cũ cho kỳ kê khai cả hai bên, trong khiTT91 ởDB phân biệt kỳ người bán phát sinh/người mua nhận | Cần ưu tiên quy phạm đúng thời điểm, không coi công văn đangactive là đủ áp dụng cho hiện tại. |
| 010 | HỏiVAT nhưng quote doanh thuTNDN trong công văn4565 | Cần kiểm tra sắc thuế của từng nhận định, không chỉ văn bản có từVAT. |
| 019 | Lưu intent`system_action`, trả không có hướng dẫn thao tác | Phân luồng sai. DB có nguồn xử lý sự cố hóa đơn; vẫn phải xét đúng loại sự cốPOS/mạng, không suy mọi sự cố giống nhau. |
| 023 | Bản50v5 không trả lời; bảnv7 chỉ nêu nguyên tắc chứng từ/sổ | Đã có tài liệu nhập/xuất/thẻ kho và biểu mẫu. Cần lấy đúng chế độ và các phần hồ sơ/tính giá, chưa đủ căn cứ nói phải nạp thêm toàn bộ. |
| 029 | Caveat chứa nhãnC4 không có citations trả ra và thêm ngoại lệ ngưỡng chưa được chứng minh | Phải kiểm chứng cảcaveats và giữ nguồn của chúng trong response, không chỉ nguồn xuất hiện ởanswer. |
| 030 | Lấy công văn6022 trích ngưỡng20triệu trong khi nguồn hiện hành ởDB đã có quy định5triệu | Cần theo dõi kỳ/tình huống và căn cứ được trích của công văn; bộ lọc ngày ban hành/active hiện chưa đủ. |
| 043 | Nêu01/TNDN từ công văn cũ, thiếu phân biệt người sản xuất/người mua bán lại;DB đã cóMẫu02/TNDN | Nguồn/mẫu cần dùng đã có. [Bộ Tài chính hướng dẫnTT20/2026](https://www.mof.gov.vn/tin-tuc-tai-chinh/tin-chinh-sach-tai-chinh/cac-khoan-chi-phi-duoc-tru-khi-tinh-thue-tndn-phai-co-du-hoa-don-chung-tu-theo-quy-dinh). |
| 048–049 | Dùng điều kiện chia sẻ dữ liệu hoặc quy định hộ để suy nghĩa vụ của công ty | Thiếu bộĐKKD chuyên đề và có suy diễn sai chủ thể/phạm vi; thêm dữ liệu phải đi cùng sửa cách kiểm chứng. |

Các câu33–35/38 còn bỏ phạm vi cư trú, điều kiện cam kết hoặc một số nhánhủyquyền;
nguồn chi tiết đã có trongNĐ253. Đây không phải bằng chứng phải nạp lại khoTNCN.

## Rà kho dữ liệu hiện có

| Hạng mục | Kết quả đọcDB |
|---|---:|
| Văn bản / chunk | 274 /13.623 |
| Công văn | 172 văn bản |
| Khoản gắn modelbge-m3 | 8.671 |
| Khoản qua bộ lọc ngày26/10/2026/legal/model hiện có | 5.294 |
| Chunk biểu mẫu không cóembedding | 2.113 |
| Chunk điều không cóembedding | 2.839 |
| Bản ghi gắn model nhưng vectorNULL | 0 |
| Quan hệ văn bản | 27 |
| Chunk trích dẫn tìm thấy /uniquechunkđãdẫn | 54/54 |
| Quote trả ra khớp theo bộ kiểmquote hiện có | 63/63 |
| Trích dẫn qua bộ lọc metadata ngày/status | 63/63 |

63/63 chỉ xét citations đã trả ra, không gồm các quote nháp bị guard loại. Khớp quote
theo chuẩn hóa và qua bộ lọcmetadata **không chứng minh đúng sắc thuế, chủ thể hoặc kỳ
áp dụng**. Các ca010/030/049 là ví dụ nguồn có thật nhưng kết luận chưa dùng được.

### Đã có dữ liệu, cần lấy/dùng đúng hơn

- **Chứng từ giá vốn — câu23:** probe phiếu nhập/xuất/thẻ kho/sổ chi tiết trongTT133/TT99
  có19+16 khoản qua bộ lọc và10 biểu mẫuTT99 liên quan. Đây là hit từ khóa, không phải
  35 nguồn đều dùng được: có cả đoạnBCC/kiểm kê định kỳ không mặc nhiên hợp tình huống.
  Đã thấy danh mục01-VT/02-VT ởTT133 Phụlục3, phiếu nhập/xuất ởTT99 PhụlụcI, và
  hướng dẫn sổ/chứng từ chung. Cần chọn chế độ kế toán và phương pháp theo dõi hàng tồn,
  rồi nối dữ liệu nhập/xuất, tính giá bình quân, sổ chi tiết và nguồn mua/bán thích hợp.
  Không biến mọi biểu mẫu thành danh sách bắt buộc; phần gợi ý hồ sơ đối chiếu phải ghi rõ
  tính chất thực hành. [Hướng dẫn Bộ Tài chính vềTT99](https://mof.gov.vn/tin-tuc-tai-chinh/tin-chinh-sach-tai-chinh/tap-huan-trien-khai-thong-tu-so-992025tt-btc).
- **Sai sót/sự cố hóa đơn:** probe sai sót có4+13 khoảnNĐ254/TT91; probe sự cố có7+4.
  CóNĐ254 Điều14 về sự cố, không thể lấy câu019 làm bằng chứng kho không có quy định.
  Từng loạiPOS/mất mạng/hệ thống cấp mã phải được đối chiếu riêng.
- **Thuê cá nhân/mua nguồn hàng/bảng kê:** cóTT20 Điều3 Khoản13 Điểma/d và
  Mẫu02/TNDN trongDB; nguồn mới đang có cùng công văn cũ tríchMẫu01/TNDN.
- **Hàng hủy/tổn thất:** có nguồnVAT vàTNDN riêng; cần phân biệt giá trị tổn thất,
  chi phí xử lý, bồi thường và điều kiện từng nhánh.
- **Dịch vụ nước ngoài vàTNCN:** có nguồn nền và nhiều khoản phù hợp từ khóa, nhưng
  cần xác định đúng bên cung cấp/bên trả thu nhập, cư trú, hợp đồng và điều kiện.

### Khoảng trống/bộ nguồn cần rà bổ sung

1. **Dự phòng tồn kho — câu26:** có kế toán và điều kiệnTNDN chung, nhưng chưa thấy
   tài liệu chuyên đề theo tiêu đề; exactlookup48/2019,24/2022,16/VBHN-BTC đều vắng.
   Có nguồn chính thức về bộ này và tài liệu dự thảo thay thế8–9/2026: cần xác minh
   bản ban hành/hiệu lực mới nhất trước khi chuẩn bị nạp; không lấy dự thảo làm luật.
   [VBHN trên Công báo](https://congbao.chinhphu.vn/tai-ve-van-ban-so-16-vbhn-btc-37548-41269?format=pdf).
2. **Đăng ký doanh nghiệp — câu48–50:** có quản lý/đăng kýthuế, chưa có bộĐKKD;
   NĐ168/2025 và sửa đổiNĐ296/2026 đều không có trong danh mụcDB. Cần rà luật nền,
   thủ tục/mẫu và sửa đổi cùng nhau. [NĐ168](https://vanban.chinhphu.vn/?classid=1&docid=214334&orggroupid=2&pageid=27160),
   [NĐ296](https://vanban.chinhphu.vn/?classid=1&docid=218986&pageid=27160).
3. **Nhập khẩu trực tiếp — câu45:** hai văn bản có tiêu đề liên quan chỉ nói xử phạt
   hoặc hóa đơn hoàn thuế, chưa tạo bộ nền nhập khẩu. Exactlookup107/2016/QH13 và
   134/2016/NĐ-CP đều vắng. Cần rà bộ luật/nghị định/sửa đổi và dữ kiện sản phẩm/xuất xứ,
   không tự điềnHS/mức thuế. [Luật nền](https://vanban.chinhphu.vn/?docid=184599&pageid=27160),
   [một sửa đổi đã xác định](https://vanban.chinhphu.vn/?docid=214329&pageid=27160).
4. **Các loại voucher — câu5:** probe chỉ có1 khoản về hàng bánkèmphiếu. Chưa chứng minh
   có đủ căn cứ cho trả trước, tặng kèm, thẻquàtặng và nghĩa vụ khi sử dụng/hết hạn.
   Đây là phần cần rà sâu, không kết luận không có bất kỳ nguyên tắc liên quan nào.

Danh mục ứng viên và cổng kiểm tra trước khi nạp:
[SUPERMARKET_SOURCE_GAPS_20261026.json](verification/SUPERMARKET_SOURCE_GAPS_20261026.json).
Chưa tải/nạp nguồn hoặc cập nhậtmetadata. Không chốt “45/50 đã đủDB” chỉ từ5 ca có tag
thiếu bộ nguồn; từ khóa không thay đánh giá toàn bộ căn cứ cho từng câu.

## Thứ tự xử lý đề xuất sau lần rà

| Ưu tiên | Việc cụ thể | Ca nghiệm thu | Điều kiện hoàn tất |
|---|---|---|---|
| P0 | Rà công văn theo kỳ/tình huống, căn cứ được trích; đối chiếu quy phạm nền và chính sách hiện hành | 001,007,030,043 | Không dùng quy tắc/mẫu cũ cho ngày hiện tại khi nguồn mới đã có; không tự đánh hết hiệu lực mọi công văn cũ |
| P0 | Kiểm chứng đúng sắc thuế/chủ thể/nhánh và nguồn củacaveats | 010,025,029,049 | Không lấyTNDN chứng minhVAT, nguồn hộ suy nghĩa vụcôngty, nguồn còn thiếu điều kiện vẫn cho qua |
| P1 | Đường tìm biểu mẫu bằng tên/mã/alias, ngày và chế độ kế toán; liên kết nguồn phương pháp–chứngtừ–sổ | 023,031,043 | Trả checklist có giới hạn, nguồn tương ứng; phân biệt nghĩa vụ với tài liệu gợi ý. Không cần embed/rechunk cả2.113mẫu |
| P1 | Sửa intent và câu hỏi làm rõ có tên chủ thể/dữ kiện cụ thể | 002,008,012,019,031,039–041,046 | Không vòng lặp hỏi dữ kiện đã có; sự cố hóa đơn không bị đẩy thuần sang hướng dẫnUI |
| P1 | Rà nguồn chuyên đề và chuẩn bị bổ sung đúng thiếu sót | 026,045,048–050,005 | Xác minh bản gốc/hiệu lực/sửa đổi, audit/dryrun vàbackup trước thayDB; không nạp dự thảo |
| P2 | GhiID/hashchunk vào trace ngữ cảnh và ghi nguyên nhân guard riêng | 009,016,022,044,047,050 | Phân biệt thiếu nguồn, thiếu chuỗi/budget, quote hỏng và checker lỗi; tái lập được truy hồi |
| P2 | Chốt lại căn cứ và rubric cho50 rồi kiểm tra cùng phiên bản | Toàn bộ50 | Một cohort có cùngsource/model/prompt; không ghép subset và không dùng bộ đã chỉnh làm holdoutđộc lập |

Không đề xuất hạ ngưỡng tiếp hoặc tăngtop_k một cách mù. Nguồn đầy đủ hơn vẫn không sửa
được việc lấy nhầm sắc thuế/đối tượng. Chưa chốt thời gian hay tỷ lệ hoàn thành sau sửa.

## Những sửa sau lượt50 được giữ riêng

Codev7 đã có sửa cổng điểm, tín hiệumissing yếu, facet, nguồn bổ sung và quoteindex.
Các subset đã có phản hồi mới cho008/012, chuyển049 sang ngoài phạm vi,023 trả phần
nguyên tắc và001 bị chặn khi thiếu ngoại lệ. Không dùng các quan sát này để đổi điểm
trong bảng50v5 hoặc kết luận toàn bộv7 chỉ đạt20%. Chi tiết lịch sử ở
[Task1 progress](TASK1_SUPERMARKET_PROGRESS_20261026.md).

## Tái lập không gọi model

```powershell
cd C:\Đồ_án\final_project_ptit\AI_service
# ChỉSELECT, output mới; không ghi đè artifact đã lưu
.\.venv\Scripts\python.exe -m scripts.audit_supermarket_saved_answers --output docs/verification/NEW_SOURCE_AUDIT.json
# Chỉ đọc file, giữ nhận xét thủ công và hash đúng nguồn
.\.venv\Scripts\python.exe -m scripts.render_supermarket_review --audit docs/verification/NEW_SOURCE_AUDIT.json --output tests/eval/results/NEW_MANUAL_REVIEW
.\.venv\Scripts\python.exe -m ruff check scripts/audit_supermarket_saved_answers.py scripts/render_supermarket_review.py
```

Script kiểm tra dataset đúng hash của lượt cũ, đủ50ID không trùng, nguồn tồn tại,
quote/metadata, nhãn bị thiếu và xuất snapshot phục vụ duyệt. Đã chạy thành công trênDB
thật trong transaction`READ ONLY`; renderer chạy thành công, Ruffđạt. Không chạy lại
unit/runtime vì chỉ thêm công cụ kiểm kê và tài liệu; không thay code ứng dụng.
