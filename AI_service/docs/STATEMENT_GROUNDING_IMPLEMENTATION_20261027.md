# Luồng thử nghiệm kiểm chứng theo nhận định — 27/10/2026

> Đã triển khai phần truy xuất và kiểm tra model thật; xem
> [báo cáo hoàn tất](STATEMENT_GROUNDING_COMPLETION_20261027.md).
> Cấu hình local đã bật luồng mới. Các mục "Chưa hoàn tất" bên dưới ghi lại trạng
> thái của đợt đầu, không phải trạng thái hiện tại.

## Phạm vi

- `TAX_QA_STATEMENT_GROUNDING_ENABLED=true` chọn `rewrite=v15`, `answer=v15`,
  `support=v14`. Cờ mặc định là `false`, để không tự thay luồng đang dùng khi
  chưa kiểm tra tương thích provider và chất lượng với model thật.
- Cờ dùng chung pipeline RAG/JEV và API response hiện có, không đụng Java backend.
  Đầu ra người dùng vẫn là answer Markdown, citations và caveats.
- Không đòi thêm một lượt model ở đường chạy bình thường; schema và prompt của
  các lượt sinh/verify hiện có được thay thế. Retry vẫn có thể phát sinh chi phí.

## Hoạt động

Generator tạo từng statement/caveat cùng label và Q index. Code lấy quote từ nguồn,
ghép nhãn vào chính ý tương ứng, ghi liên kết chỉ số citation và kiểm tra quote.
Checker trả verdict, chỉ số citation cho từng claim và caveat. Code kiểm tra đủ ID,
không trùng, verdict nhất quán với danh sách thất bại, nguồn được dẫn phải thuộc
chính ý đó và verdict đạt phải có nguồn. Source conflicts/conditions tiếp tục qua
các kiểm tra nguyên văn hiện có. Trace ghi verdict và chỉ số nguồn theo từng ý.

Một caveat bị checker đánh sai được loại; kết luận sai hoặc thiếu nguồn được sửa
thông qua retry hiện có. Nếu checker của luồng thử nghiệm không hoạt động, không
trả câu trả lời như đã được kiểm chứng. Các verdict vẫn phụ thuộc mô hình; hợp đồng
chặt không tự bảo đảm checker nhận biết mọi diễn giải pháp lý sai.

`general` được giữ khi đi cùng loại yêu cầu khác. Mỗi mảnh phân loại giữ thêm câu
cha và bằng chứng được neo vào câu cha. Rewrite v15 có `document_effectivity` riêng
cho thông tin hiệu lực/kỳ áp dụng/thay thế, còn `deadline` là hạn thực hiện nghĩa vụ.
Model vẫn quyết định ngữ nghĩa, chưa có kết quả đo model thật cho phiên bản mới.

## Chưa hoàn tất

- Chưa xác nhận provider thật tuân thủ schema mới hoặc cải thiện chất lượng so với
  v14/v13. Test fake chỉ xác minh logic và đường đi, không xác nhận năng lực model.
- Chưa triển khai truy xuất theo quan hệ văn bản gốc/hợp nhất đã kiểm duyệt. Không
  tự ánh xạ `67/2025/QH15` thành `113/VBHN-VPQH`: bản hợp nhất có thể chứa nội dung
  sửa đổi, và mốc áp dụng/phạm vi cần được kiểm tra. Cần xây dữ liệu quan hệ cùng
  điều khoản/mốc thời gian và đánh giá lựa chọn nguồn trước khi bật đường truy xuất.
- Các thay đổi code có hiệu lực sau khi khởi động lại BE. Luồng thử nghiệm cần đặt
  cờ trên trước khi chạy BE; nếu không đặt thì tiếp tục dùng cấu hình hiện tại.

## Kiểm thử

Các test offline gồm liên kết nguồn, quote sai, verdict thiếu/trùng/không đúng nguồn,
loại caveat sai, checker lỗi, hỗn hợp loại yêu cầu, câu cha và chạy graph với fake.
Case caveat 17% dùng verdict giả: chỉ chứng minh code xử lý verdict, không chứng minh
checker thật phát hiện được. Cần chạy các câu đã đóng băng bằng model thật và chấm
độc lập trước khi khẳng định chất lượng hoặc bật mặc định. Không chạy 50 câu cho đến
khi qua lượt đo nhỏ và có ngân sách.
