# Phân tích lỗi và sửa luồng hỏi đáp TNDN 2025 — 27/10/2026

> Rà soát bổ sung: [Tồn đọng và hướng cải thiện](CIT_2025_REMAINING_ISSUES_REVIEW_20261027.md)
> phát hiện caveat câu 30 tỷ diễn giải ngoại lệ quá rộng. Kết quả 4/4 dưới đây chỉ
> là khớp ý chính, không phải xác nhận toàn bộ câu trả lời đạt về pháp lý.

## Kết quả hiện tại

Runtime đang dùng `rewrite=v14`, `answer=v14`, `support=v13` khi bật
`TAX_QA_EXPLANATION_ENABLED`. Bốn câu phát triển do người dùng cung cấp đã được chạy
qua API thật, mỗi câu trong phiên riêng. Đáp án chuẩn chỉ dùng chấm sau khi chạy,
không được đưa vào request hoặc prompt.

| Câu | Bản cũ với đầu vào đúng dấu | Bản cuối | Chấm tay ý chính |
|---|---|---|---|
| Doanh thu 30 tỷ/năm | `insufficient_evidence` | `answered` | Nêu 17%, khoảng trên 3 đến 50 tỷ và kỳ doanh thu trước liền kề |
| Quỹ KH&CN | `error`, checker sai số ID | `answered` | Nêu tối đa 20% thu nhập tính thuế hàng năm; dẫn Điều 17 và điều kiện không trích đồng thời hai quỹ |
| Chi R&D theo Điều 9 | `insufficient_evidence` | `answered` | Nêu chi phí thực tế và phần chi bổ sung được trừ theo tỷ lệ, Chính phủ quy định chi tiết; không gọi tổng mức là phần bổ sung |
| Hiệu lực/kỳ áp dụng/thay thế | `answered`, phải retry để thêm thông tin không cần thiết | `answered`, không retry | Đủ 01/10/2025, kỳ tính thuế 2025, Luật 14/2008 và các luật sửa đổi được hỏi |

Đây là **4/4 khớp các ý chính của tập dev này**, không phải tỷ lệ chính xác toàn
chatbot hay phép đánh giá độc lập trên holdout. Cả 4 request cuối khớp nguyên văn
message phía server; hash các đoạn nguồn trong trace cũng khớp nội dung DB khi
đối chiếu. Cả 4 đã qua bước kiểm chứng và JEV trong lượt đo, không có lỗi quote;
chỉ câu Quỹ KH&CN cần sinh lại một lần.

## Nguyên nhân đã xác minh

1. **Bộ chạy test làm hỏng câu hỏi.** File `CIT_2025_SPOTCHECK_20261027.json` trước
   đó chứa `Lu?t`, `doanh nghi?p`, v.v. Câu hỏi bị đổi dấu thành `?` khi truyền
   mã Python chứa tiếng Việt qua pipe PowerShell. Sửa stdout UTF-8 chỉ giúp đọc
   kết quả, không khôi phục input đã hỏng. Kết quả cũ không được dùng chấm chất
   lượng cho câu hỏi đúng dấu; giữ nguyên file để truy nguyên.
2. **Không phải thiếu các điều khoản đang được hỏi.** DB có bản hợp nhất
   `113/VBHN-VPQH`: Điều 10 chứa mức 17%, Điều 17 chứa 20%, Điều 19 chứa đủ hiệu
   lực/kỳ áp dụng/thay thế. DB không có riêng document number `67/2025/QH15` trong
   lần kiểm tra này. Cần phân biệt việc thiếu một bản gốc riêng với thiếu nội dung
   quy định. Không nạp lại hoặc chunk lại corpus trong đợt sửa này.
3. **Nhãn trình bày tạo nhận định giả.** Đầu ra `[C1][Q4]` được tách thành một
   nhận định riêng vì parser chỉ hiểu `[C1]`. Tương tự số thứ tự Markdown `1.`
   bị tính thành một nhận định. Checker đếm khác parser, dẫn tới lỗi kỹ thuật;
   trước đó hệ thống còn yêu cầu generator sửa lại khi lỗi đến từ checker.
4. **Kiểm chứng vượt phạm vi kết luận.** Ví dụ câu hỏi ngày hiệu lực bị yêu cầu
   bổ sung quy định về quyền đánh thuế của tổ chức quốc tế. Với R&D, bộ kiểm tra
   từng ép thêm mức chi tiết dù câu hỏi chỉ hỏi nguyên tắc của điều luật, rồi
   bỏ lọt cách gọi “mức chi bổ sung 200%”. Một đoạn nguồn còn bị lặp toàn bộ
   nhiều lần nếu có nhiều quote được chọn từ đoạn đó.
5. **Phân loại vẫn có lỗi ngữ nghĩa.** “Được trích tối đa bao nhiêu %” từng bị
   chọn `eligibility`; câu hiệu lực cũng bị chọn `eligibility`. Schema đúng và
   source_id có thật không chứng minh nhãn loại đúng nghĩa.

## Thay đổi đã thực hiện

- Bộ chạy `tests.eval.chat_spotcheck` đọc fixture UTF-8 từ file, kiểm tra dấu
  hỏng, hash câu hỏi, lưu từng response trước khi in ra màn hình, không tự retry
  POST. Mặc định chuẩn bị offline; gọi thật cần `--live` và danh sách ID rõ ràng.
- Chuẩn hóa `[C#][Q#]` về `[C#]` trước kiểm chứng, giữ nhãn C và việc kiểm tra
  quote/source. Loại dấu đánh số Markdown khỏi danh sách nhận định, không thay
  nội dung câu trả lời để giả lập đáp án.
- Checker dùng schema chặt với đúng các ID được cung cấp. ID thiếu/trùng/không
  tồn tại bị chặn và đi qua cơ chế sửa schema có giới hạn của gateway. Không
  tự điền kết quả “đã kiểm chứng”.
- Mỗi lỗi bỏ sót phải gắn với `claim_id`, nhãn nguồn, quote và lý do kết luận bị
  ảnh hưởng. Quote giả hoặc sai ID vẫn bị từ chối. Workflow chuyển kết quả này
  về contract nội bộ cũ; public API không đổi.
- Prompt kiểm chứng cuối được rút gọn, phân biệt thông tin bổ sung với điều kiện
  làm đổi kết luận, không suy văn bản cũ hết hiệu lực chỉ theo ngày. Toàn bộ
  nội dung mỗi đoạn chỉ xuất hiện một lần trong prompt checker; phần citations
  riêng chỉ liệt kê các quote đã chọn.
- Prompt sinh yêu cầu giữ phạm vi điều/văn bản được hỏi, phân biệt ngày tra cứu
  với ngày hiệu lực, tỷ lệ tổng với tỷ lệ phần bổ sung, mức trần với mức cố định.
- Prompt rewrite bổ sung các ranh giới trên. Đây vẫn là phân loại bằng LLM,
  không mã hóa đáp án 17%, 20% hoặc ngày hiệu lực vào luồng chat.

Các mức JEV không thay đổi. Java Platform không được chỉnh sửa. Các phiên bản
prompt cũ vẫn giữ để replay; các bản trung gian của lần sửa này cũng được lưu.

## Đo lường và kiểm tra

| Lượt | Số câu | Chi phí ghi nhận trong trace (USD) | Trung bình giây/câu |
|---|---:|---:|---:|
| Baseline đúng dấu | 4 | 0,124979 | 16,929 |
| Bản sửa trung gian | 4 | 0,105741 | 15,624 |
| Bản cuối | 4 | 0,081043 | 11,871 |
| Kiểm tra lại một đáp án R&D đã lưu bằng checker | 1 lần checker | 0,005672 | Không phải lượt chat |
| **Tổng đợt chẩn đoán/sửa** | **12 lượt chat + 1 checker** | **0,317436** | |

Chi phí là số ghi nhận trong trace, chưa phải đối soát hóa đơn. Bảng không cộng
lượt thử input hỏng của trao đổi trước. Lượt checker riêng phát hiện vấn đề ở
claim nhưng còn đưa lý do suy diễn hiệu lực và không bắt đúng caveat; vì vậy
không được xem lượt đó là bằng chứng checker đã xử lý tốt lỗi tỷ lệ. Đây là lý
do rút gọn lại prompt trước lượt cuối.

Bản trung gian tuy trả `answered` cho cả 4 câu nhưng chấm tay phát hiện R&D chưa
đạt; không sử dụng nó làm kết quả hoàn thành. Mọi kết quả, kể cả lỗi và trung gian,
được giữ nguyên.

Kiểm tra mã: **844 unit test passed** trên bản cuối. Ruff qua các file code mới
và thay đổi của đợt này. Các unit test dùng fixture/mock; chỉ các lượt API trong
bảng là đo model thật.

## Phần còn lại và giới hạn

- Kết luận thuế suất vẫn nên gắn trực tiếp “30 tỷ nằm trong khoảng ...”; câu hiện
  tại chủ yếu nêu quy tắc chung và ngoại lệ còn rộng.
- Một số câu đặt nhãn trích dẫn cuối đoạn nhiều câu. Checker đã xác minh nội dung
  nhưng cách gắn nhãn chưa đạt mục tiêu dẫn nguồn cạnh từng nhận định.
- Câu hỏi hiệu lực bị chọn `eligibility` ở bản trung gian, còn bản cuối chọn
  `procedure` qua `deadline`, thay vì `general/explanation` theo hướng dẫn đã
  định. Cần đưa vào tập kiểm tra phân loại mở rộng. Không coi câu trả lời đúng
  là bằng chứng mọi field phân loại đúng.
- Chưa chạy lại toàn bộ tập 24/36/50 câu hoặc RAGAS. Tập bốn câu đã được dùng
  trong vòng sửa nên chỉ là kiểm tra dev, không đánh giá khả năng khái quát.
- Chưa xây ánh xạ tổng quát giữa luật gốc, bản hợp nhất và từng chế độ ở các
  nghị định khác nhau. Cần đánh giá phạm vi văn bản cho các câu hỏi sâu hơn về
  điều kiện R&D và chính sách liên quan trước khi khẳng định đủ toàn scope TNDN.

Tài liệu chính thức đối chiếu ngày hiệu lực:
[Luật 67/2025/QH15 trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=214607&pageid=27160&typ=).
Điểm chấm nội dung của các câu còn lại dựa trên đáp án người dùng cung cấp và
các đoạn nguồn trong lượt chạy; chưa phải một lần rà soát pháp lý độc lập toàn corpus.

## Bằng chứng

- [Kết quả API bản cuối](verification/CIT_2025_FINAL_LIVE_20261027.json)
- [Trace bản cuối và kiểm tra input/nguồn](verification/CIT_2025_FINAL_TRACE_20261027.json)
- [Tổng hợp chi phí và phiên bản thực chạy](verification/CIT_2025_REPAIR_SUMMARY_20261027.json)
- [Baseline đúng dấu](verification/CIT_2025_CLEAN_INPUT_BASELINE_20261027.json)
- [Kết quả trung gian, chưa đạt khi đọc tay](verification/CIT_2025_REPAIRED_LIVE_20261027.json)
- [Audit dữ liệu nguồn](verification/CIT_2025_CORPUS_AUDIT_20261027.json)
- [Trace của lượt input hỏng](verification/CIT_2025_SPOTCHECK_TRACE_AUDIT_20261027.json)
