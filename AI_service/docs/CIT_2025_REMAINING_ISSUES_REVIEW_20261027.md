# Rà soát tồn đọng sau lượt TNDN 2025 — 27/10/2026

## Phạm vi và kết luận

Rà soát lại code, response, trace và bản chụp corpus đã lưu của runtime
`rewrite=v14`, `answer=v14`, `support=v13`. Lượt rà soát này không gọi API mô hình,
không thay đổi runtime, dữ liệu RAG hoặc Java backend.

**4/4 khớp ý chính không đồng nghĩa 4/4 câu trả lời đạt đầy đủ về pháp lý.**
Phát hiện thêm diễn giải ngoại lệ quá rộng trong câu 30 tỷ, dù support checker và
JEV đều chấp nhận. Cần sửa hợp đồng liên kết nhận định với căn cứ, điều kiện và
phạm vi; sau đó sửa phân loại và chọn nguồn theo văn bản được hỏi.

## 1. Ưu tiên cao nhất: điều kiện pháp lý bị diễn giải quá rộng

Response `cit25_rate_30bn` trả đúng mức 17% và kỳ doanh thu trước liền kề nhưng
phần caveat nói: “Thuế suất 17% không áp dụng nếu doanh nghiệp thuộc đối tượng
ưu đãi thuế suất ...”. Kết luận bao quát này không được hai quote đã chọn hỗ trợ.
Điều 13 trong chính ngữ cảnh truy xuất có trường hợp ưu đãi cũng áp dụng 17%.
[Bài giải thích trên Cổng Chính phủ](https://xaydungchinhsach.chinhphu.vn/nhung-diem-moi-cua-luat-thue-thu-nhap-doanh-nghiep-so-67-2025-qh15-119250807100408769.htm)
cũng xác nhận có thu nhập hưởng ưu đãi 17% theo khoản 4 Điều 13.

Đã xác minh: câu cảnh báo khái quát quá mức và cả hai lớp kiểm tra đều bỏ lọt.
Suy luận từ cấu trúc nguồn: mô hình có thể đã chuyển ngoại lệ của mức chung 20%
sang quy tắc 17%; chưa có thí nghiệm tách biến để kết luận cơ chế sinh lỗi này.

Hướng sửa: biểu diễn mỗi nhận định pháp lý, kể cả caveat, bằng ID, nội dung và
evidence refs; kiểm tra cả đối tượng, điều kiện, phạm vi, phủ định và con số.
Phân biệt mức theo doanh thu với chế độ ưu đãi riêng; không suy ra “có ưu đãi thì
không thể là 17%”. Không bắt câu hỏi tra cứu quy tắc phải liệt kê mọi ngoại lệ;
các điều kiện thêm vào vẫn phải chính xác và có căn cứ.

## 2. Citation còn được kiểm tra theo toàn bài, thiếu liên kết từng nhận định

`workflows/schemas.py`: `AnswerResult` chứa văn bản tự do và danh sách citation;
`CitationOut` không có `claim_id`. `workflows/nodes/verification.py` kiểm tra quote
và các tập nhãn được dùng trên toàn answer/caveats. `workflows/support_contract.py`
bắt checker duyệt đủ ID nhưng không yêu cầu kết quả có căn cứ cho từng claim đạt.
Đủ ID và quote khớp nguyên văn chưa chứng minh kết luận được nguồn hỗ trợ.

Kiểm tra offline bằng chính `split_claims` trên answer cuối:

| Câu | Số claim parser tách | Claim chưa có nhãn inline |
|---|---:|---|
| 30 tỷ | 2 | Không |
| Quỹ KH&CN | 2 | 1 |
| R&D | 4 | 1, 2, 3 |
| Hiệu lực | 2 | 1 |

Tổng 5/10 claim trong 3/4 answer thiếu liên kết inline riêng. Đây là thiếu khả năng
truy vết từng nhận định, không phải kết luận 5 claim sai hoặc không có nguồn.

Hướng sửa: dùng các statement có `id`, `text`, `evidence` nội bộ; render Markdown
và citation bằng code, kiểm chứng đúng nội dung sẽ trả ra. Giữ public ChatResponse
và kiến trúc request profiles hiện có. Cả kết luận lẫn caveat đi qua cùng hợp đồng.
Checker trả verdict và evidence refs theo claim; schema chỉ bảo đảm cấu trúc,
kiểm tra ngữ nghĩa vẫn cần mô hình. Tận dụng lượt checker hiện có, không mặc định
thêm lượt API. Không tự chép nhãn cuối đoạn lên mọi câu trước đó.

## 3. Phân loại và chuẩn hóa đang làm mất ý định

Trace câu hiệu lực chọn hai output `deadline` và một `explanation`, sau chuẩn hóa
chỉ còn `request_types=[procedure]`. Prompt v14 đã nói hiệu lực/kỳ áp dụng/thay thế
là giải thích, nên tiếp tục thêm một câu nhắc prompt chưa xử lý hết nguyên nhân.

Lỗi code xác minh được: `domain/request_profiles.py:normalize_request_types`
loại `general` khi có loại khác. Gọi offline với `[procedure, general]` trả
`[procedure]`. `general` đang dùng đồng thời cho yêu cầu giải thích thật và fallback.

Ngoài ra, `domain/query.py:_request_clauses` tách mọi từ “và”, làm vỡ các cụm
“nghiên cứu và phát triển”, “khoa học và công nghệ”. Source ID vẫn hợp lệ dù mảnh
được neo không chứa đầy đủ yêu cầu. Việc này góp phần bao nhiêu vào sai nhãn cần
đo tách biến; hiện mới xác minh được hành vi tách và thiếu ngữ cảnh của mảnh.

Hướng sửa: giữ yêu cầu giải thích tường minh khi có nhiều mục tiêu; phân biệt nó
với fallback. Phân biệt thông tin hiệu lực văn bản với hạn thực hiện nghĩa vụ,
ánh xạ vào các profile hiện có. Neo vào câu đầy đủ hoặc giữ câu cha khi chia mảnh;
không làm mất câu hỏi nhiều ý. Loại chưa nhận rõ vẫn đi vào hỏi đáp tổng quát,
không tự biến thành ngoài phạm vi. Chưa đủ bằng chứng để quy toàn bộ lỗi cho model.

## 4. Truy xuất chưa thể hiện rõ quan hệ văn bản gốc và hợp nhất

Bản chụp corpus có nội dung cần cho bốn câu trong `113/VBHN-VPQH` và nguồn hướng
dẫn, nhưng chưa có riêng document `67/2025/QH15`. Các lượt cuối đã tìm được Điều 9,
10, 17, 19; chưa có căn cứ yêu cầu chunk/nạp lại toàn bộ corpus để sửa các lỗi này.
Ngữ cảnh còn trộn nguồn hướng dẫn và chế độ khác khi người dùng hỏi cụ thể một luật.

Hướng sửa tiếp theo: metadata quan hệ hợp nhất/sửa đổi/hướng dẫn có kiểm duyệt,
điều khoản và mốc thời gian; ưu tiên candidate theo số văn bản + điều khoản được
hỏi rồi bổ sung nguồn áp dụng liên quan. Phân biệt tra cứu nội dung luật với áp dụng
cho tình huống hiện tại. Không đổi nhãn citation của bản hợp nhất thành số luật gốc,
không khóa cứng một văn bản làm rơi sửa đổi hoặc hướng dẫn có hiệu lực.

## Thứ tự triển khai và tiêu chí kiểm chứng

1. **Hợp đồng nhận định–căn cứ–điều kiện:** thêm case hồi quy caveat 17%, tỷ lệ tổng
   và phần bổ sung, diễn đạt tương đương đúng. Mỗi nhận định pháp lý và caveat có
   liên kết nguồn hợp lệ; checker phát hiện diễn giải ngoại lệ sai và chấp nhận
   diễn đạt đúng. Sửa có mục tiêu và kiểm tra lại toàn bộ câu trả lời sau sửa.
2. **Phân loại:** sửa mất explanation và neo câu; thử cặp đối chứng hiệu lực/hạn
   nộp, cụm danh từ có “và”/hai yêu cầu thật, hỏi tiếp có lịch sử. Chấm đủ mục tiêu
   được yêu cầu, không chỉ nhãn chính; giữ fallback trong phạm vi thuế/kế toán.
3. **Nguồn theo văn bản:** thêm metadata quan hệ đã kiểm duyệt, thử luật gốc/bản
   hợp nhất/sửa đổi và mốc áp dụng. Đo khả năng lấy đúng điều khoản và giảm nhiễu.
4. **Đo đối chứng:** chạy offline trước; sau đó tập nhỏ mới được đóng băng, lưu
   response/trace và chấm tay độc lập. Tách đúng ý chính, đúng điều kiện, bao phủ
   citation, sai phân loại và từ chối không cần thiết. Bốn câu đã dùng chỉnh prompt
   là dev regression, không phải holdout. 844 unit test của lượt trước kiểm chứng
   hành vi code, không phải chứng nhận độ chính xác pháp lý.

Không chạy lại 50 câu sau mỗi lần chỉnh. Chỉ chạy đánh giá rộng khi các lỗi đã có
test hồi quy và lượt đo nhỏ đạt yêu cầu. Lưu verdict/refs theo claim vào trace để
tránh phụ thuộc đoạn output 500 ký tự có thể bị cắt giữa JSON.

## Bằng chứng

- `verification/CIT_2025_FINAL_LIVE_20261027.json`: bốn response cuối.
- `verification/CIT_2025_FINAL_TRACE_20261027.json`: prompt, routing, nguồn, checker.
- `verification/CIT_2025_CORPUS_AUDIT_20261027.json`: nội dung nguồn đã đối chiếu.
- `verification/CIT_2025_NUMERIC_CHECKER_REGRESSION_20261027.json`: checker cũ từng
  bỏ lọt caveat nhầm tỷ lệ; không dùng làm bằng chứng checker cuối đã giải quyết hết.
- `CIT_2025_FAILURE_ANALYSIS_20261027.md`: lịch sử sửa trước lượt rà soát này.
