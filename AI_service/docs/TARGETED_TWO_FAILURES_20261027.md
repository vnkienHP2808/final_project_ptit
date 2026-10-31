# Hai ca lỗi cụ thể: phân tích, sửa và kiểm chứng

> Cập nhật: lỗi gọi tên VBHN đã được sửa ở renderer/guard và replay offline trên đúng draft đã lưu; xem [bản sửa tên văn bản và trạng thái hội thoại](DESIGNATION_FIX_AND_CONVERSATION_STATUS_20261027.md). Kết quả live bên dưới giữ nguyên theo đúng phiên bản đã chạy.

Phạm vi theo yêu cầu: dùng dữ liệu cũ để điều tra, sửa từng nguyên nhân rồi chạy lại đúng lượt lỗi. Không chạy lại hội thoại 10 lượt, bộ 50 câu hoặc RAGAS. Lịch sử đầu vào được seed từ các exchange đã lưu; các lượt seed không gọi model. Chỉ sửa AI_service.

## 1. Kê khai địa điểm kinh doanh cùng tỉnh

Ca: người dùng đã xác nhận địa điểm hạch toán phụ thuộc, không khai riêng, cùng tỉnh trụ sở; yêu cầu hướng dẫn hóa đơn và kê khai. Baseline: `CONVERSATION_UNITS_V17_ACCOUNTING_FOLLOWUP_20261027.json`, lượt 2.

### Nguyên nhân có bằng chứng

- DB đã có đoạn `89/2026/TT-BTC`, Điều 19 khoản 2 điểm c, chunk `db1e721d-e558-4801-a584-2c23531d558b`: quy định GTGT cho địa điểm cùng tỉnh và điều kiện khai riêng. Đây không phải tình trạng thiếu văn bản trong corpus.
- Truy xuất cũ đưa nguyên vế người dùng làm một keyword; bộ tìm nguyên văn không tìm được cụm hội thoại đó. Pool 30 và pool bổ sung không có chunk cần thiết.
- Luật diễn đạt “địa bàn tỉnh cùng với...” khác thứ tự “cùng tỉnh” của người dùng. Tìm cụm ngắn vẫn chưa đủ nếu thiếu biến thể này.
- Nháp cũ dùng Điều 21 về TNDN để kết luận chung “không phải phân bổ hoặc khai riêng thuế”. JEV bác claim 4 (0,35 dưới ngưỡng 0,45). Không có cơ sở nới ngưỡng để chấp nhận câu ấy.

### Sửa

- Unit có `keywords` riêng (tối đa 4 cụm), dùng cho tìm nguyên văn; không lấy `request_quote` nguyên câu làm keyword.
- Bổ sung biến thể thứ tự từ cùng/khác tỉnh; không hoán đổi điều kiện cùng thành khác.
- Prompt yêu cầu giữ phạm vi từng sắc thuế và tách nơi nộp hồ sơ khỏi khẳng định miễn phân bổ/khai riêng. Checker cũng kiểm tra giới hạn này.
- Giữ nguyên ngưỡng JEV, model và ngân sách 30 candidate tổng mỗi đợt.

### Kết quả

Replay truy xuất local: chunk đúng từ không có trong 30 kết quả lên hạng 1 với truy vấn/keyword đã chuẩn bị. Đây là thí nghiệm kiểm tra cơ chế, không phải điểm chất lượng của mọi câu hỏi. Trong request thật, rewrite tự sinh keyword mới và chunk đó vẫn được chọn cho context.

Một request thật, seed lượt 1 cũ, chỉ gọi lượt 2: `TARGETED_FILING_REPAIR_20261027.json`; trace `ffe53a04-9e22-4683-9bfb-c01ab55452bd`.

- Trả rõ khai **GTGT chung** cho địa điểm tại cơ quan quản lý trực tiếp trụ sở, dẫn đúng Điều 19 khoản 2 điểm c; giữ phần hóa đơn.
- Không còn khẳng định chung miễn mọi nghĩa vụ thuế từ nguồn TNDN.
- Không retry answer, 3/3 claim qua checker và JEV, 25,783 giây, **0,028413356 USD** ghi nhận.
- Tiêu chí lỗi chính đã đạt ở ca này. Chưa chứng minh đầy đủ mọi nghĩa vụ TNDN/TNCN hoặc tình huống khác tỉnh. Phần đánh số hóa đơn vẫn có thể diễn đạt sát hơn điều kiện dùng chung hệ thống truy xuất ngẫu nhiên trong quote.

[Câu hỏi, phản hồi và nguồn](verification/TARGETED_FILING_REPAIR_READABLE_20261027.md).

## 2. Công thức và số liệu đầu vào TNDN

Ca: “Tôi chưa có số liệu lợi nhuận chính xác. Hướng dẫn giúp công thức ước tính và cho biết cần thêm những số liệu nào?” Baseline: `CONVERSATION_UNITS_V17_CLOSEOUT10_20261027.json`, lượt 9; cùng tám exchange trước được seed cho hai lượt kiểm chứng bên dưới.

### Nguyên nhân có bằng chứng

- Các query chung chỉ đưa Điều 11/phép nhân cuối cùng vào context; câu liệt kê đầu vào lại trích đúng nguồn chỉ nói phép nhân. Tìm bổ sung bằng cách diễn đạt tương đương không tìm thêm định nghĩa căn cứ tính thuế.
- Điều 7 trong `113/VBHN-VPQH` đã có trong DB nhưng dòng bảng trích xuất từ DOCX mất cặp ngoặc. Bản PDF gốc (trang 8) và Luật 67 bản PDF (trang 7) có ngoặc nhóm hai khoản được trừ. Dòng lỗi đã được cách ly từ trước, chưa được phục hồi.
- Sau sửa nguồn, lượt kiểm chứng đầu tìm được Điều 7 và sinh đúng công thức. Guard `formula_subject_failures` đọc cả heading “...được xác định như sau:” thành vế trái, loại nhầm claim 2 và 3 ở cả hai lần sinh. Artifact giữ nguyên: `TARGETED_FORMULA_REPAIR_20261027.json`; **insufficient_evidence**, 22,934 giây, **0,045229822 USD**.

### Sửa

- Tìm bằng cụm pháp lý của thành phần công thức; bổ sung quan hệ đọc Điều 11 → Điều 7 cho hai văn bản đã xác định, dùng ngày áp dụng/budget/chuỗi sửa đổi hiện có. Quan hệ này chỉ lấy nguồn, không mã hóa mức thuế hay câu trả lời.
- Script `repair_reviewed_formula.py` yêu cầu đúng hash PDF và đúng hai passage Điều 7. Tạo version 2 của `113/VBHN-VPQH`, giữ 65 chunk cũ archived để truy vết, 65 chunk version mới active; chỉ hai passage thay nội dung (parent/child), chỉ một child cần tính lại vector local. Không thay công thức bằng kiến thức của model.
- Metadata phiên bản mới lưu hash review, PDF, trang và lý do. Artifact `FORMULA_SOURCE_REPAIR_20261027.json` có mapping ID và nội dung trước/sau. Phiên bản mới: `ddefba91-0d80-46df-8811-91fbc17dd02c`.
- Manifest `app/data/extraction_repairs.v1.json` áp dụng bản chép đã đối chiếu cho đúng hash DOCX để tái nạp không làm mất ngoặc lần nữa. File khác không bị áp sửa; extractor thay đổi không còn khớp điều kiện thì yêu cầu rà soát.
- Guard chỉ đọc cell ngay trước `| = |`, tách khỏi heading. Replay đúng source/quote hash của cả hai draft cũ: trước loại [2,3], sau không loại; vẫn có kiểm thử bác khi thực sự đổi “thu nhập chịu thuế” thành “thu nhập tính thuế”. Không gọi model cho replay này.

### Kết quả sau sửa guard

Một request thật: `TARGETED_FORMULA_GUARD_FIXED_20261027.json`; trace `3ddbb8d6-f50c-429b-ae4c-84c6edd5c53e`.

- Giữ đủ phép nhân tính thuế, công thức thu nhập tính thuế có ngoặc, công thức thu nhập chịu thuế, và danh sách doanh thu/chi được trừ/thu nhập khác/miễn thuế/lỗ kết chuyển/thuế suất.
- 5/5 claim qua checker và JEV, hai unit được đánh answered, không retry answer; 22,751 giây, **0,028048860 USD**.
- Đọc tay: lỗi thiếu công thức/đầu vào và loại nhầm công thức đã được giải quyết trong ca này. Còn lỗi phụ gọi `19/VBHN-BTC` là “Nghị định”; đoạn chọn thuế suất cũng nên nói rõ phạm vi mức 15%/17%, và caveat nên dùng “chi phí dự kiến đủ điều kiện được trừ”. Vì thế không gọi toàn bộ câu trả lời là hoàn hảo hay dùng trạng thái answered làm điểm đúng pháp lý độc lập.

[Câu hỏi, phản hồi và nguồn](verification/TARGETED_FORMULA_GUARD_FIXED_READABLE_20261027.md).

## Chi phí và giới hạn kết luận

Kiểm tra cuối: **982 passed in 44,71 giây** (unit suite và hai file integration hội thoại/lưu trữ); Ruff tất cả file Python thay đổi đạt. Backend local đã restart với code mới và `/ready` báo embedding đã warm. Đây là kiểm tra code, không phải 982 câu thuế được chấm nội dung.

Đợt này có **3 request chat thật trên 2 ca**: một kê khai, hai công thức; tổng trace **0,101692038 USD**, gồm cả lượt công thức thất bại giúp phát hiện guard lỗi. Không cộng phí cho lịch sử seed, đọc DB, BGE local, replay offline hoặc pytest.

Các artifact trước/sau, source hash và model được giữ nguyên. Không ghi đè kết quả lỗi để biến thành pass. Đây là hồi quy có chủ đích trên hai ca đã dùng để sửa, không phải phép đo khả năng tổng quát của chatbot, không phải holdout hay so sánh RAGAS.

Nguồn đối chiếu chính thức: [Thông tư 89/2026/TT-BTC và bản đính chính](https://chinhphu.vn/?docid=218974&pageid=27160), [Luật 67/2025/QH15](https://chinhphu.vn/?docid=214607&pageid=27160), [VBHN 113](https://chinhphu.vn/?classid=0&docid=218265&pageid=27160). Bản TT89 PDF tải về là ảnh quét, không dùng text extraction rỗng làm bằng chứng không có quy định; chưa thực hiện kiểm toán pháp lý toàn bộ văn bản.
