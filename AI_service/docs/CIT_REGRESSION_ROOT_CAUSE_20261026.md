# Đối chiếu hồi quy sau thay đổi phần giải thích TNDN

> Bản sửa tiếp theo sau lượt v10 sai nghĩa được ghi tại
> [CIT_RATE_REPAIR_20261026.md](CIT_RATE_REPAIR_20261026.md). Các lượt và số liệu dưới đây là lịch sử.

Ngày rà: 26/10/2026. Chỉ đọc file, SELECT trace trong transaction READ ONLY và chạy unit.
Không gửi request model mới trong bước rà/sửa này.

## Bằng chứng từ ba lượt thật

Cùng câu hỏi, hồ sơ `{}`, ngày áp dụng 26/10/2026; GPT-4.1 và JEV bật ở cả ba lượt.
[Bảng đối chiếu JSON, kèm hash artifact và chunk](verification/CIT_REGRESSION_COMPARISON_V2_20261026.json).

| Lượt | Rewrite / answer / checker | Kết quả | Context | Thời gian | Phí ghi nhận USD |
|---|---|---|---|---:|---:|
| Trước thay đổi | v6 / v7 / v7 | answered | 3 đoạn | 20,655s | 0,023842266 |
| Thêm kế hoạch giải thích | v8 / v9 / v9 | insufficient_evidence | 3 đoạn, C3 thay đổi | 25,410s | 0,035225834 |
| Sửa mục kiểm tra dư | v8 / v9 / v9 | insufficient_evidence | 7 đoạn | 26,030s | 0,035774268 |

C1 (`113/VBHN-VPQH`, Điều10) và C2 (`19/VBHN-BTC`, Điều11) có cùng ID và hash ở cả ba lượt.
C3 từ Điều13 của113/VBHN đổi sang Điều12 của19/VBHN ở lượt thứ hai.
Lượt thứ ba có thêm các đoạn sửa đổi của141/2026/NĐ-CP. Vì vậy không được giả định context giữ nguyên
chỉ vì hai lượt đầu cùng có3 đoạn và cùng hai số văn bản.

## Nguyên nhân đã xác định

1. **Thay đồng thời nhiều phần của luồng đang chạy.** Mục tiêu thêm vài ý giải thích đã kéo theo đổi
   rewrite, truy vấn phụ, prompt trả lời và checker; bản mới còn kế thừa các chỉ dẫn khác của promptv8.
   Không có phép đo đối chứng từng thay đổi trước khi đưa tất cả vào mặc định.
2. **Schema mới dùng chung với luồng cũ.** `answer_requirements` và `answer_part_checks` đã được thêm
   thẳng vào `RewriteResult`/`SupportResult`. Chỉ đổi số phiên bản prompt về cũ chưa khôi phục được
   toàn bộ hợp đồng gửi cho model.
3. **Kế hoạch giải thích trở thành cổng chặn.** Câu chỉ hỏi mức thuế lại được rewrite chọn cả công thức
   và dữ kiện để tính tiền. Checker trả thêm `rate_basis` so với danh sách; code ban đầu coi mục thêm
   là hợp đồng hỏng, từ đó không cho xuất bản nháp. Lỗi phần trình bày đã tác động đến kết quả hỏi đáp.
4. **Sai tham chiếu nguồn trong checker.** Lượt tiếp theo dùng `141/2026/NĐ-CP — Điều2` ở trường
   cần nhãn C, làm lỗi kiểm chứng. Không được bỏ qua mâu thuẫn pháp lý chỉ vì label sai;
   cũng không được kết luận kho thiếu nguồn từ lỗi cấu trúc này.
5. **Báo lỗi cuối không phân biệt nguyên nhân.** Quote thất bại bằng0 nhưng hệ thống vẫn hiển thị
   thông báo trích dẫn không kiểm chứng được/thiếu căn cứ và chuyển chuyên gia. Điều này gây hiểu nhầm
   về nguyên nhân lỗi và hướng sửa dữ liệu.

Unit dùng model giả đã chứng minh một số nhánh điều khiển, chưa chứng minh model thật tuân thủ schema
và chọn đúng phạm vi giải thích. Đây là giới hạn của các kiểm tra trước khi nâng bộ prompt mới lên mặc định.
Trace model bị cắt ngắn, nên không đủ toàn bộ graph state để gọi việc đọc lại này là replay hoàn chỉnh.

## Sửa theo nguyên nhân

- Khôi phục mặc định về đúng bộ đã ghi trong lượt thành công: rewritev6, answerv7, supportv7;
  intentv4, clarifyv2, missing-infov1, conversationv2. `PromptVersions()` và snapshot runtime cùng bộ.
- Phần giải thích mở rộng được chọn rõ bằng `TAX_QA_EXPLANATION_ENABLED=true`, mặc địnhfalse.
  Sau sửa thiết kế: khi bật chỉ đổi answerv10; rewritev6/supportv7 và schema gốc được giữ.
  Các bộv8/v9 lỗi trước đó được giữ riêng để đối chiếu. Cấu hình đọc từ môi trường hiện tại làfalse;
  JEV vẫn bật, model trả lời vẫn GPT-4.1.
- Tách `ExplanationRewriteResult` và `ExplanationSupportResult`. Luồng mặc định gửi schema cũ,
  không chứa trường lập kế hoạch/đánh giá phần giải thích; không phát sinh truy vấn phụ từ kế hoạch đó.
- Giữ xử lý mục enum thêm và gắn lại label chỉ khi metadata trùng chính xác, quote có thật,
  nguồn được xác định duy nhất hoặc trùng hoàn toàn nội dung. Các mâu thuẫn pháp lý vẫn được kiểm tra.
- Checker hỏng hợp đồng mà không xác minh được bản nháp: trả `status=error`,
  `error_code=verification_unavailable`. Không hiển thị bản nháp hoặc gọi đó là thiếu dữ liệu RAG.
- Snapshot đánh giá ghi cả cờ thử nghiệm. Không cho resume/ghép kết quả hai cấu hình khác nhau.
- Thêm kiểm tra đối chiếu cấu hình mặc định với artifact thành công, cách chọn schema thực tế của graph,
  cô lập hai cấu hình trong cùng tiến trình và báo lỗi kỹ thuật. Các kiểm tra quote/nhận định vẫn giữ.

Đã tải lại BE local tại127.0.0.1:8000 với code sửa; `/ready` trảready và mô hình cục bộ đã warmup.
Gateway8010 còn bật API thật. Chưa gửi câu hỏi hoặc chạy model thật sau bản sửa này.
Không kết luận chỉ số chất lượng đã phục hồi từ unit.
Mục tiêu trả lời đầy đủ hơn vẫn cần được đánh giá riêng trước khi bật lại cho luồng mặc định.

## Kết quả kiểm tra

- Toàn bộ unit:649 passed /27,89 giây; Ruff đạt cho code/test sửa trong bước này.
- Kiểm tra đọc cấu hình thực tế: phần mở rộngfalse, JEVtrue, model trả lời `openai/gpt-4.1`,
  các phiên bản mặc định khớp lượt thành công.
- Giữ các kiểm tra chặn quote giả, ID/label sai, điều kiện chưa rõ và nguồn mâu thuẫn.
  Các ca checker hỏng hợp đồng vẫn không hiển thị bản nháp, nhưng có mã lỗi kỹ thuật đúng nguyên nhân.
- Không sửa Platform Java, không nạp/rechunk dữ liệu, không commit/push và không có lượt API tính phí mới.

Phần sửa tiếp theo sau phản hồi “chỉ back version” đã xử lý cách ghép tính năng mới:
giữ hợp đồng rewrite/checker, thêm nguồn39 token bằng tra trực tiếp và chỉ đổi hướng dẫn trả lời.
Xem [thiết kế mới và bằng chứng DB](CIT_EXPLANATION_REDESIGN_20261026.md).
