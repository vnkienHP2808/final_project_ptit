# Sửa tính năng giải thích sau khi khoanh vùng hồi quy

> Tài liệu này giữ lịch sử bản v10 và lượt thật chưa đạt. Bản sửa v11 được ghi tại
> [kiểm soát diễn giải, các phần trả lời và retry](CIT_RATE_REPAIR_20261026.md).
> Thiết kế hiện tại đã gộp thành [khung theo loại yêu cầu](REQUEST_PROFILES_20261026.md),
> dùng answer v12 khi bật cờ giải thích; v10/v11 giữ để replay lịch sử.

Việc đưa bộ prompt mặc định về bản đã chạy được là biện pháp giữ ổn định.
Bản sửa trong tài liệu này xử lý cách ghép phần giải thích mới, không chỉ đổi lại số phiên bản.
Các lỗi và trace trước đó được giữ nguyên ở
[báo cáo đối chiếu](CIT_REGRESSION_ROOT_CAUSE_20261026.md).

## Thiết kế đã sửa

Khi `TAX_QA_EXPLANATION_ENABLED=true`, cấu hình giờ là:

| Thành phần | Luồng gốc | Phần giải thích đã sửa |
|---|---|---|
| Rewrite | v6, `RewriteResult` | v6, cùng schema |
| Hybrid search/rerank | Truy vấn và ngưỡng hiện có | Cùng luồng, không thêm truy vấn từ kế hoạch giải thích |
| Context gốc | Theo thứ tự truy xuất | Giữ nguyên ID, thứ tự, nội dung và điểm của nguồn gốc |
| Nguồn giải thích | Chưa yêu cầu thêm | Tra thẳng điều đã xác định trong DB, thêm cuối nếu đủ budget |
| Trả lời | v7, `AnswerResult` | v10, cùng schema; thêm hướng dẫn giải thích ngắn |
| Checker | v7, `SupportResult` | v7, cùng schema và quy tắc kiểm chứng |

Các bộ v8/v9 cũ còn được giữ để đối chiếu/replay bằng cấu hình rõ ràng; cờ tính năng không còn chọn chúng.
Schema mới của bộ cũ không được đưa vào luồng giải thích đã sửa. Vì vậy yêu cầu câu trả lời dễ hiểu
không còn tạo thêm hợp đồng `answer_part_checks` có thể làm hỏng kết quả kiểm chứng pháp lý.

Promptv10 kế thừa trực tiếp bảnv7 đã dùng trong lượt thành công và chỉ thêm hướng dẫn:
trả mức có điều kiện, lý do/ngưỡng/kỳ doanh thu, phân biệt chỉ tiêu xét ngưỡng với căn cứ tính tiền thuế khi có nguồn.
Không ép cung cấp chi phí/lợi nhuận cho câu chỉ hỏi mức thuế. Không sinh công thức hay nghĩa vụ khi thiếu căn cứ.

## Bổ sung đúng nguồn với phạm vi nhỏ

Khi nguồn gốc đã có `113/VBHN-VPQH`, Điều10 về thuế suất, đường đọc bổ sung lấy Điều6 của chính văn bản này.
Đây là metadata tham chiếu để tìm nguồn; không chứa ngưỡng, mức thuế hay kết luận được hardcode.
Repository đọc trực tiếp theo số văn bản/đường dẫn, chỉ chọn bài/điều đang active và hợp lệ ở ngày áp dụng.
Không embed lại, không gọi reranker hay model cho bước đọc này.

Nguồn bổ sung chỉ được thêm cùng toàn bộ căn cứ sửa đổi cần thiết của nó và trong phần budget còn lại.
Nếu không đủ budget, không có nguồn, DB lỗi, chuỗi nguồn không hoàn chỉnh hoặc hết2 giây,
context gốc được giữ. Không lấy bớt nguồn gốc để nhường chỗ cho phần giải thích.
JEV và checker vẫn kiểm tra các nhận định mà model viết ra, kể cả phần giải thích mới.

## Bằng chứng đã chạy miễn phí

[Artifact kiểm tra DB local](verification/CIT_EXPLANATION_EXTENSION_OFFLINE_20261026.json):

- Dùng đúng3 chunk và hash của context trong lượt chat thật đầu tiên đã trả lời được.
- Giữ nguyên cả3 chunk theo đúng thứ tự; chỉ thêm1 đoạn,39 token:
  “Căn cứ tính thuế là thu nhập tính thuế và thuế suất.”
- Tra ngày1900 không trả nguồn này; đường lấy nguồn có áp bộ lọc hiệu lực.
- Hash toàn corpus trước/sau không đổi; chỉ có SELECT trong transaction READ ONLY.
- Chặn socket ra ngoài, không khởi tạo embedder/LLM và không phát sinh request trả phí.

Unit kiểm tra prefix/budget, chuỗi sửa đổi đi cùng nguồn bổ sung, lỗi DB/timeout, cờ tắt,
schema thực gửi cho model và cấu hình riêng của từng graph. Bộ capture đánh giá cũng ghi context sau bổ sung.

Đây là kiểm tra đường lấy nguồn và luồng điều khiển. Chưa sinh lại phản hồi thật với promptv10,
không gọi kết quả này là phép đo chất lượng LLM hay replay hoàn chỉnh của chat.
Mặc định vẫn tắt phần giải thích cho đến khi có phép đo thật phù hợp; bản sửa tính năng đã nằm trong code.

Kiểm tra sau sửa: toàn bộ unit659 passed /33,23 giây; Ruff đạt trên các file code/test liên quan.
Không sửa Java Platform, không nạp lại DB và không gọi model trả phí trong bước sửa này.

## Một lượt thật theo yêu cầu sau bản sửa

[Response/trace nguyên trạng](verification/CIT_EXPLANATION_V10_LIVE_20261026_193951.json):
rewritev6/answerv10/supportv7, JEV bật, phần giải thích bật cho lượt thử. Một chat request,
18,695 giây, phí ghi nhận0,025224426USD. Status `answered`, không có lỗi hợp đồng checker.
Context có thêm Điều6 với role`explanation`; quote lỗi0, Gemini/JEV đều cho qua.

**Duyệt tay chưa đạt yêu cầu nội dung:**

- Phản hồi viết “không bao gồm các khoản giảm trừ doanh thu, doanh thu từ hoạt động tài chính và thu nhập khác”.
  Quote được trả về cùng response chỉ loại trừ các khoản giảm trừ doanh thu trong ngoặc,
  còn doanh thu tài chính và thu nhập khác thuộc tổng doanh thu. Câu trả lời làm sai phạm vi phủ định.
- Chưa giải thích doanh thu xét ngưỡng khác thu nhập tính thuế, dù Điều6 đã nằm trong context.

Vì vậy chỉ xác nhận lỗi chặn kỹ thuật đã không tái diễn trong lượt này; không nghiệm thu tính đúng/đầy đủ.
Không sửa đè response, không chạy request thứ hai và không tự nâng cờ tính năng thành mặc định.
