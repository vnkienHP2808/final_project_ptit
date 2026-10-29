# Đánh giá bộ dữ liệu cho chatbot doanh nghiệp siêu thị/tạp hóa — 26/10/2026

**Bổ sung sau đồng bộ dev:** Platform đã cóSKU/barcode,Product→TaxCategory,thuế suất có khoảng hiệu lực và snapshotthuế từng dòng bán/nhập. Kiểm kêAI.tax_rules=0 bên dưới chỉ nói vềDBAI; không có nghĩa phải xây mới danh mục sản phẩm/thuế củaPlatform. Cần kiểm tra dữ liệu thực và nối nguồn/căn cứ đúng quyền. Xem [ngữ cảnh Platform sau merge13e5383](PLATFORM_DEV_SYNC_20261026.md).

## Kết luận và phạm vi kết luận

Kho hiện có nền tảng phù hợp để làm bản thử hỏi đáp thuế/kế toán cho doanh nghiệp bán lẻ nhiều nhóm hàng. Chưa đủ bằng chứng để xác nhận toàn bộ phạm vi của 50 câu đề xuất cho siêu thị đã được dữ liệu đáp ứng đầy đủ. Cần hoàn thiện dữ liệu phân loại mặt hàng, kiểm định các nghiệp vụ bán lẻ cụ thể và bổ sung bộ nguồn cho các phần mở rộng như nhập khẩu trực tiếp/đăng ký doanh nghiệp nếu giữ chúng trong scope.

Đánh giá này phân biệt ba điều: có văn bản trong kho; nội dung liên quan có thể được truy hồi; và đủ căn cứ để trả lời chính xác một tình huống. Kết quả tìm từ khóa chỉ kiểm tra hai mức đầu một phần, không phải tỷ lệ câu trả lời đúng hay xác nhận hiệu lực pháp lý độc lập của toàn bộ kho. Không gán phần trăm hoàn thiện từ số văn bản hoặc số từ khóa khớp.

## Dữ liệu kiểm tra thực tế

- DB có **274 văn bản**, **13.623 chunk**; tất cả văn bản thuộc source_type=legal.
- **8.671 chunk khoản** có embedding BGE-M3; **5.294** đáp ứng bộ lọc truy hồi hiện hành tại ngày26/10/2026. Đây là lọc trạng thái/ngày/model theo metadata đang lưu, không phải kiểm định pháp lý mới.
- **2.839 chunk Điều** và **2.113 chunk biểu mẫu** không mang embedding; truy hồi thông thường chỉ chọn level=khoan. Phụ lục có nội dung quy định vẫn có thể được chia thành khoan và truy hồi: ví dụ NĐ174/2025 có78 chunk khoản. Không đồng nhất toàn bộ phụ lục với biểu mẫu bị loại.
- **172/274 là công văn**; số lượng lớn công văn không chứng minh đủ tình huống siêu thị. Cần xem đối tượng, thời điểm và hoàn cảnh của từng công văn.
- Bảng **AI_service.tax_rules có0 bản ghi**. Chưa kiểm tra danh mục SKU trong ERP; không suy rằng ERP không có sản phẩm. RAG vẫn có thể trả lời quy định chung khi bảng này rỗng. Nếu muốn tự gán/kiểm tra thuế từng SKU, cần lớp dữ liệu đối chiếu sản phẩm và căn cứ theo thời gian.
- Catalog khai báo mốc **15/10/2026**. Chưa rà đầy đủ mọi văn bản sửa đổi đến26/10; có đối chiếu chọn mẫu nguồn chính thức về TT99/2025, NĐ174/2025 và NĐ254/2026 ở cuối tài liệu.
- Rà soát thực hiện bằng SELECT, không gọi model trả phí, không sửa corpus/embedding/metadata/runtime.

## Đối chiếu bộ 50 câu siêu thị đã đề xuất

Số câu ở đây là thứ tự trong danh sách siêu thị, **không phải** IDgqa_001–050 của bộ vàng cũ.

| Nhóm/câu | Nguồn đã thấy trong kho | Đánh giá cho scope siêu thị |
|---|---|---|
| VAT01–12: nhiều loại hàng, khuyến mại, đổi trả, đầu vào/đầu ra |114/VBHN-VPQH,18/VBHN-BTC,69/2025/TT-BTC,174/2025/NĐ-CP,204/2025/QH15; có chunk về phân nhóm hàng và phụ lục giảm thuế | Có nền tảng pháp lý. Chưa có danh mục phân loại SKU được xác nhận, chưa chứng minh các biến thể voucher/combo/đa thuế suất đều đủ nguồn. |
| Hóa đơn13–22: bán lẻ, POS, sai sót, đổi trả, trực tuyến |254/2026/NĐ-CP,91/2026/TT-BTC và công văn;39 chunk hợp lệ khớp “máy tính tiền” | Có nguồn trực tiếp cho phần nền. Cần gắn từng tình huống với đúng điều khoản và ngày; không dùng quy định cũ cho kỳ mới chỉ vì có công văn khớp từ. |
| Giá vốn/chi phí23–32 |99/2025/TT-BTC,133/2016/TT-BTC,19/VBHN-BTC,20/2026/TT-BTC;46 chunk hợp lệ khớp nhóm phương pháp/sổ kho,53 khớp nhóm chứng từ/bảng tính | Có nguồn đáng kể. Câu23 từng tìm ra đoạn liên quan nhưng bị cổng liên quan chặn, nên không thể quy ca này thành thiếu toàn bộ dữ liệu. Cần đối chiếu chế độ kế toán, chứng từ và điều kiện chi phí. |
| Lương/TNCN33–38 |112/VBHN-VPQH,253/2026/NĐ-CP,87/2026/TT-BTC và nguồn quản lý thuế | Có nguồn nền; chưa rà đủ các nhánh thử việc/thời vụ/phụ cấp/ủy quyền của cả6 câu. Không coi có luật TNCN là đã kiểm định đủ nghiệp vụ nhân sự. |
| Phần mềm/quảng cáo/nền tảng nước ngoài39–42 | Nội dung nhà thầu/dịch vụ nước ngoài rải trong69/2025/TT-BTC,20/2026/TT-BTC và các nguồn quản lý thuế | Cần rà riêng điều kiện nhà cung cấp, loại dịch vụ, cơ chế khai/nộp thay và chứng từ. Chưa chốt đủ bốn tình huống; việc không có một thông tư cũ không tự chứng minh quy định hiện hành bị thiếu. |
| Nguồn hàng, thiếu hóa đơn, quà tặng, đối chiếu doanh thu43,44,46,47 | Nguồn VAT/TNDN/hóa đơn/kế toán nêu trên | Có nền tảng, nhưng cần lập danh sách căn cứ cho từng loại chứng từ và phân biệt yêu cầu bắt buộc với tài liệu hỗ trợ đối chiếu. |
| Nhập khẩu trực tiếp45 | Có nhắc thuế nhập khẩu trong nguồn VAT, quản lý thuế và kế toán | Chưa đủ bộ nguồn chuyên ngành để nhận toàn bộ câu hỏi nhập khẩu. Không tìm thấy văn bản có tiêu đề chuyên về thuế xuất nhập khẩu/đăng ký thủ tục hải quan nền tảng; phải xác minh và bổ sung nếu siêu thị tự nhập khẩu. |
| Cửa hàng/kho/chi nhánh48–50 |108/2025/QH15,252/2026/NĐ-CP,89/2026/TT-BTC có nghĩa vụ/quản lý thuế đơn vị phụ thuộc | Có phần thuế; không tìm thấy nguồn có tiêu đề về đăng ký doanh nghiệp trong kho. Nếu trả lời cả thủ tục tại cơ quan đăng ký kinh doanh thì cần bộ nguồn tương ứng; nếu giữ scope thuế phải giới hạn rõ câu hỏi. |

Các số chunk trong bảng chỉ là phép dò từ khóa trên phần đủ điều kiện truy hồi. Một số kết quả có thể thuộc hộ kinh doanh/hợp tác xã hoặc bối cảnh khác; vẫn phải kiểm tra đối tượng và ngày trước khi dùng cho doanh nghiệp siêu thị.

## Khoảng trống cần giải quyết trước khi chốt scope

1. **Dữ liệu phân loại mặt hàng:** xác nhận nhóm hàng siêu thị thực sự bán; mô tả sản phẩm/mức chế biến/khâu kinh doanh/đối tượng giao dịch khi quy định yêu cầu; mã phân loại hoặc HS khi cần; cách xử lý VAT và căn cứ có ngày áp dụng. Có văn bản về thuế suất chưa đồng nghĩa có ánh xạ đúng mọi SKU. Không bắt buộc nạp mọi SKU vào vector DB: danh mục sản phẩm/rule tra cứu có cấu trúc có thể kết hợp với RAG giải thích nguồn.
2. **Bộ căn cứ cho nghiệp vụ bán lẻ:** đánh dấu từng câu có nguồn nào, còn thiếu nhánh nào; ưu tiên voucher/combo, đổi trả khác kỳ, hàng hết hạn, kiểm kê thiếu, mua hàng thiếu hóa đơn, giao dịch nền tảng và TNCN nhân viên. Các từ khóa có ít kết quả là dấu hiệu cần xem kỹ, không tự kết luận thiếu luật.
3. **Khả năng truy cập tài liệu kế toán:** xác định biểu mẫu/hướng dẫn nào cần tra theo tên, mã và tài liệu cha. Chỉ bổ sung đường tra cứu/chia nhỏ nội dung bị bỏ sót khi có bằng chứng; không cần chunk/ingest lại toàn kho.
4. **Ngữ cảnh áp dụng:** doanh nghiệp khác hộ kinh doanh; chế độ kế toán và phương pháp thuế có thể làm đổi căn cứ. Chỉ hỏi người dùng dữ kiện thực sự làm đổi kết luận. Công văn cụ thể không tự trở thành quy định chung cho mọi siêu thị.
5. **Giới hạn scope:** nhập khẩu, thủ tục đăng ký doanh nghiệp, ATTP, giấy phép rượu/thuốc lá, lao động/BHXH/PCCC là các chuyên đề riêng. Chỉ đánh giá/bổ sung chuyên đề nếu đưa vào mục tiêu; hiện không hứa hỗ trợ toàn bộ hoạt động vận hành siêu thị từ kho thuế/kế toán này.
6. **Bộ kiểm chứng đúng nghiệp vụ:** danh sách50 câu siêu thị hiện là đề xuất, chưa phải bộ vàng có đủ đáp án/điều khoản/điều kiện áp dụng. Lượt50 câu đã chạy trước đây dùng bộgolden_qa chung; không dùng kết quả đó để khẳng định độ bao phủ siêu thị.

## Thứ tự tiếp theo đề xuất

**Cập nhật sau lần chấm nội dung:** đã đọc50 phản hồi cũ, đối chiếu nguồnDB và lập
bảng khoảng trống/việc sửa có mục tiêu. Xem [rà nội dung và RAG](SUPERMARKET_CONTENT_AND_RAG_REVIEW_20261026.md).
Các kết quả này vẫn chưa chứng nhận đủ căn cứ pháp lý cho toàn bộ50.

**Cập nhật sau triển khai Task 1:** đã có bộ50 hồi quy và các lượt chẩn đoán/sửa pipeline;
xem [tiến độ, bằng chứng và việc còn lại](TASK1_SUPERMARKET_PROGRESS_20261026.md).
Đoạn kế hoạch dưới đây ghi bối cảnh lúc rà corpus, không có nghĩa các sửa mới chưa được làm.

Chốt bảng scope bán lẻ và nhóm sản phẩm; đối chiếu50 câu siêu thị với nguồn/ngày/chế độ kế toán; đánh dấu thiếu nguồn thật so với lỗi truy hồi; bổ sung có mục tiêu các khoảng trống đã xác nhận. Sau đó chạy kiểm tra truy hồi tại máy trên các câu đã gắn nguồn, rồi mới cân nhắc lượt đánh giá model trả phí. Không cần xây lại corpus chỉ từ kết quả một câu thất bại.

## Bằng chứng và tái lập

File số liệu: [SUPERMARKET_CORPUS_AUDIT_20261026.json](verification/SUPERMARKET_CORPUS_AUDIT_20261026.json).

```powershell
cd C:\Đồ_án\final_project_ptit\AI_service
.\.venv\Scripts\python.exe -X utf8 -m scripts.audit_supermarket_corpus --on-date 2026-10-26 --output docs/verification/SUPERMARKET_CORPUS_AUDIT_20261026.json
```

Đối chiếu chọn mẫu về tên/phạm vi/mốc văn bản, không phải xác nhận cập nhật đầy đủ toàn kho:

- [Bộ Tài chính: chế độ kế toán theo TT99/2025](https://www.mof.gov.vn/tin-tuc-tai-chinh/tin-chinh-sach-tai-chinh/quy-dinh-moi-ve-che-do-ke-toan-doanh-nghiep).
- [Cổng Chính phủ: NĐ174/2025 về chính sách giảm VAT](https://chinhphu.vn/default.aspx?classid=1&docid=214310&pageid=27160).
- [Cổng văn bản Chính phủ: NĐ254/2026 về hóa đơn/chứng từ điện tử](https://vanban.chinhphu.vn/?docid=218689&pageid=27160).
