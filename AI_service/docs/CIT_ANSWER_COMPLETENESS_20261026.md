# Giải thích đầy đủ cho câu hỏi thuế suất TNDN — 26/10/2026

> Cập nhật sau đối chiếu hồi quy: phần mở rộng dưới đây đã được đưa về cấu hình thử nghiệm,
> tắt mặc định. Luồng mặc định khôi phục rewritev6/answerv7/supportv7 và schema cũ.
> Xem [nguyên nhân và bản sửa](CIT_REGRESSION_ROOT_CAUSE_20261026.md).
> Bản sửa tính năng tiếp theo dùng rewritev6/answerv10/supportv7, không dùng hợp đồng checklist mới.
> Xem [thiết kế sửa và phép kiểm tra nguồn](CIT_EXPLANATION_REDESIGN_20261026.md).

Lượt chat thật được lưu tại
[response và trace](verification/CIT_RATE_SINGLE_RETRY_20261026_180337.json)
đã trả mức thuế suất và ngoại lệ nhưng chưa phân biệt chỉ tiêu xét ngưỡng doanh thu với căn cứ tính tiền thuế.
Kiểm tra quote/claim đạt không chứng minh câu trả lời đã giải thích đủ.

## Cách triển khai

1. Bước rewrite đang có chọn `answer_requirements` theo ý nghĩa câu hỏi, dưới dạng enum:
   `rate_basis`, `tax_base`, `calculation_formula`, `missing_inputs`.
   Câu hỏi mức thuế theo doanh thu cần hai mục đầu; câu muốn tính/ước lượng tiền thuế cần thêm công thức và dữ kiện.
   Không dùng regex quyết định mức thuế và không lưu mức thuế/công thức pháp luật trong mã.
2. Khi cần căn cứ tính thuế TNDN, dành một trong tối đa hai truy vấn phụ cho căn cứ/phương pháp tính.
   Không tăng số lượt gọi LLM hay nạp lại DB. Candidate pool/context budget/guard vẫn giới hạn như trước.
3. Prompt trả lời yêu cầu kết luận ngắn, lý do, căn cứ tính và giới hạn dữ kiện theo đúng yêu cầu đã chọn.
   Công thức và định nghĩa phải có nguồn; không suy lợi nhuận từ doanh thu, không hỏi chi phí chỉ để tránh trả lời mức thuế.
4. Lượt kiểm chứng đang có trả đánh giá cho từng mục: `covered`, `missing`, `source_missing`.
   `missing` chỉ được chấp nhận khi có label và quote tồn tại trong context; code kiểm tra đủ các mục đã yêu cầu, không trùng.
   Các mục enum hợp lệ được checker trả thêm được bỏ qua và ghi diagnostic, không tự làm hỏng câu trả lời.
   Nếu thiếu ý đã có nguồn, tận dụng tối đa một lần viết lại hiện hữu. Nếu vẫn thiếu hoặc chưa đủ nguồn,
   giữ phần đã xác minh và công khai giới hạn trong caveats, giảm confidence dưới ngưỡng chuyển chuyên gia.
   Các lỗi pháp lý/điều kiện quyết định vẫn xử lý bằng guard sẵn có.

`citation_check` ghi thêm `completeness_checked`, `missing_answer_parts`, `unavailable_answer_parts`.
Đây là kết quả kiểm tra của model, không phải bảo đảm pháp lý tuyệt đối.

## Phiên bản và giới hạn

- Mặc định runtime mới: rewrite `v8`, answer `v9`, support `v9`.
- Prompt mới kế thừa các bản đầy đủ trước đó: query `v7`, answer/support `v8`.
  Các bản cũ được giữ nguyên để replay; không sửa kết quả chat lịch sử.
- Không thay API input/output công khai; metadata được thêm trong dict `citation_check` hiện có.
- Không thêm một lượt model độc lập. Số token tăng và việc sử dụng lần viết lại có thể tăng phí/độ trễ.
- Việc chọn đúng các mục và đánh giá đúng độ đầy đủ phụ thuộc model; truy vấn phụ cũng chưa bảo đảm
  căn cứ tính thuế lọt vào context. Thiếu nguồn được hiển thị, không tự tạo lời giải.
- Unit dùng gateway/retrieval giả xác minh luồng điều khiển. Chưa chạy lại chat thật với bộ prompt mới,
  chưa có bằng chứng chất lượng tăng hoặc chi phí thực tế sau thay đổi. BE đang chạy cần tải lại code mới.
- Đây là phần nền cho giải thích TNDN; chưa phải hoàn tất Task2 tính/ước lượng thuế và chưa nghiệm thu Task1.

## Kiểm tra miễn phí

- Toàn bộ unit: 636 passed / 27,81 giây, gồm luồng sửa câu thiếu ý, nguồn thiếu,
  quote giả, assessment thiếu/trùng, prompt cũ và manifest phiên bản mới.
- Ruff đạt trên các file code/test sửa trong bước này.
- Không gọi lại API trả phí trong bước triển khai này; chưa đo câu trả lời thực tế với prompt mới.

## Lượt chạy thật một câu sau triển khai

Theo yêu cầu người dùng, đã gửi đúng một chat request với GPT-4.1 và JEV bật, rewritev8/answerv9/supportv9.
[Response và trace](verification/CIT_RATE_COMPLETENESS_LIVE_20261026_182953.json): 25,410 giây,
phí ghi nhận0,035225834USD, usage đầy đủ. Phản hồi cuối là `insufficient_evidence`, không phải câu trả lời thành công.

Rewrite đã chọn `tax_base`, `calculation_formula`, `missing_inputs`; checker trả cả ba mục và thêm `rate_basis`.
Bản code tại thời điểm chạy từ chối mọi mục thêm, nên cả hai lượt kiểm chứng bị lỗi hợp đồng output.
Ba quote đã kiểm tra đều khớp, JEV kết nối bình thường. Bản nháp có phần phân biệt căn cứ/công thức,
nhưng không được xuất cho người dùng. Không dùng việc này để kết luận nội dung nháp đã đúng.

Đã sửa xử lý mục thêm: chỉ đánh giá các mục được yêu cầu; mục enum thêm được ghi vào
`ignored_extra_answer_parts`. Vẫn từ chối thiếu/trùng mục cần kiểm tra, quote giả hoặc nhận định thiếu căn cứ.
Thêm hồi quy cục bộ cho ba trạng thái của mục thêm. Không gửi request model thứ hai sau lần sửa này.
Kế hoạch rewrite trong lượt thật còn dài hơn cần thiết cho một câu chỉ hỏi mức thuế; chưa chốt chất lượng cuối.

## Lượt một câu sau sửa mục thêm

[Response và trace](verification/CIT_RATE_COMPLETENESS_POST_FIX_20261026_183603.json): một chat request,
26,030 giây, phí0,035774268USD. Lỗi mục thêm không còn; kết quả cuối vẫn `insufficient_evidence`.
Lần này checker trả `source_conflicts.label` bằng `141/2026/NĐ-CP — Điều 2` thay vì nhãn C trong context,
làm hỏng hợp đồng kiểm chứng. Các quote được kiểm tra đều khớp; việc checker nêu một văn bản sửa đổi
chưa chứng minh văn bản đó làm đổi kết luận cho tình huống cụ thể.

Đã bổ sung bước gắn lại nhãn khi tên văn bản/đường dẫn trùng chính xác metadata và quote nằm trong nguồn.
Nếu nhiều chunk có cùng toàn bộ nội dung thì được coi là cùng căn cứ; nếu còn mơ hồ hoặc quote không có thật,
vẫn từ chối. Nhận định mâu thuẫn được giữ nguyên để xử lý, không tự bỏ qua điều kiện pháp lý.
Đã thêm hồi quy cho tham chiếu duy nhất, nguồn trùng nội dung, nguồn mơ hồ và quote giả.
Chưa có lượt model thật sau bản sửa nhận nhãn này; không kết luận toàn bộ vấn đề đã giải quyết xong.
