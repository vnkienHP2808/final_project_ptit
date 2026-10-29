# Hội thoại theo từng yêu cầu — triển khai ngày 27/10/2026

> Cập nhật sau phản hồi về chi phí: đã chuyển sang sửa/đo riêng hai ca lỗi, không chạy lại 10 lượt. Kết quả và giới hạn mới ở [TARGETED_TWO_FAILURES_20261027.md](TARGETED_TWO_FAILURES_20261027.md). Báo cáo dưới đây giữ nguyên lịch sử revision trước; dòng công thức hiện đã được phục hồi thành phiên bản nguồn mới trong DB.

## Phần đã triển khai

1. **Phân giải việc cần trả lời:** rewrite v17 chọn ID số từ `UNIT_SOURCES`. Backend tách các vế từ câu người dùng, gắn câu chữ và lượt nguồn, loại lượt lặp nguyên câu. Model không phải chép lại UUID/quote. Summary chọn các việc cũ trong phạm vi hiện tại; danh sách related turns được suy ra từ các nguồn đã chọn.
2. **Truy xuất theo từng việc:** mỗi U# có query và kết quả riêng. Các pool chia nhau ngân sách rerank hiện có; chọn nguồn theo vòng để một việc không đẩy hết việc khác ra khỏi context. Nguồn nhớ lại vẫn qua lọc ngày/model/trạng thái và rerank.
3. **Tìm bổ sung có giới hạn:** khi checker xác định thiếu nguồn của U#, graph tìm bổ sung đúng U# một lần. Query gốc vẫn là mục tiêu; fallback là truy vấn phụ để mở phạm vi tìm kiếm. Giữ nguyên chủ thể/sự kiện khi rerank. Không viết lại nhiều lần trên cùng nguồn thiếu.
4. **Kiểm tra đáp án cuối:** mỗi unit phải có request_checks riêng, không gộp hoặc bỏ ID. Coverage mang hash của bản answer/citations/bindings; sau khi loại/sửa nhận định thì không dùng chứng nhận cũ để nói đáp án mới đã đủ ý.
5. **Giữ phần đã xác minh:** JEV bác một claim không còn tự làm bỏ toàn bộ đáp án. Checker giữ kết quả theo hash từng claim/quote và hash context. Khi chỉ pruning/remap indices mà nội dung/quote/nguồn không đổi, kết quả checker được tái sử dụng; JEV kiểm tra phần còn lại. JEV tiếp tục bác một phần thì giữ đúng subset đã được cả hai lớp xác nhận, không gọi thêm vòng model. Coverage được remap; phần mất claim chuyển `unverified`, không tự suy thành thiếu corpus. Nội dung/quote/context đổi hoặc không đủ proof thì phải kiểm chứng lại. Điều kiện quyết định chưa giải quyết vẫn không được lách bằng cách cắt văn bản.
6. **Checker v15 có một nguồn sự thật:** provider chỉ trả verdict cho từng claim/caveat; backend tự tính checked/unsupported IDs. Những lỗi hai danh sách tự mâu thuẫn không còn được đưa vào output contract. Verdict phải giữ ID, citation indices đúng liên kết; lỗi cần lý do. Báo cáo điều kiện/mâu thuẫn làm claim không đạt dù provider đánh supported=true.
   Nếu coverage do model báo answered nhưng lại dùng claim không đạt, backend hạ unit thành `unverified`; không gọi sửa schema chỉ để model khai lại một kết quả tổng hợp. Lỗi kỹ thuật checker được giữ trong `support_check_pending`, tách khỏi điều kiện pháp lý chưa giải quyết; lần kiểm tra hợp lệ tiếp theo xóa cờ kỹ thuật.
7. **Trích dẫn và trace:** v17 ghép heading ngắn với câu quy định liền sau khi chuỗi ghép còn khớp nguyên văn nguồn. Không đổi Q-index của luồng legacy. Trace có unit/query, candidate/rank/context coverage, chiến lược retry, từng claim với hash quote, verdict, model/token/chi phí. Renderer tạo bản câu hỏi/phản hồi dễ đọc từ JSON gốc.

Reranker được nhắc kiểm tra đúng vai trò đối tượng và sự kiện, thay vì chỉ giống từ khóa. Chưa có phép đo độ chính xác hiệu chỉnh lại ngưỡng; không thay model JEV hay nới ngưỡng để làm ca lỗi qua.

## Giới hạn vận hành

- Tối đa 4 unit mỗi lượt; tối đa 30 candidate được đưa vào chấm tổng cộng mỗi đợt, chia giữa các unit; top 5 seed chung; context tối đa 6.000 token.
- Tối đa một đợt tìm bổ sung và một lượt sửa answer, trong deadline 55 giây của request. Schema repair hiện có của gateway vẫn giới hạn một lần. Không hiểu “30 candidate” là tổng số mọi quyết định JEV hoặc tổng số hàng DB được đọc.
- `TAX_QA_REQUEST_UNITS_ENABLED=true` trên local; mặc định trong `.env.example` false. Cấu hình active: rewrite v17, answer v15, support v15. Migration 0006 đã có từ bước memory trước.
- Corpus không được re-chunk/re-embed/ghi lại ở bước này. Dòng công thức mất ngoặc vẫn bị cách ly; metadata pháp lý chưa được coi là đã kiểm toán toàn kho.

## Lỗi tương thích provider đã xử lý

Gemini trả 400 vì schema ràng buộc mảng lồng nhau quá phức tạp. Chỉ các schema mới có compact mode trên wire: giữ cấu trúc/type/required/enums, chuyển kiểm tra độ dài/số lượng sang Pydantic như cũ. Kiểm thử xác nhận dữ liệu vượt giới hạn vẫn bị từ chối ở backend. Tài liệu chính thức có nêu giới hạn này: [Gemini structured output — schema complexity](https://ai.google.dev/gemini-api/docs/structured-output).

Không lấy trạng thái answered, quote khớp hoặc coverage của checker làm bằng chứng nội dung pháp lý đúng. Chấm tay và kiểm thử model thật được ghi riêng dưới đây.

## Các lần đo trước bản sửa checker cuối

- T3 sau compact schema: đã trả cả hóa đơn/kê khai, nhưng còn chọn heading ngắn làm quote và có kết luận áp dụng cần kiểm tra. Artifact `CONVERSATION_UNITS_V17_T3_PROVIDERFIX_20261027.json`; không coi là đáp án chuẩn đạt.
- T10 ban đầu lỗi nguồn tham chiếu/quote; T10 tiếp theo đã trả lời nhưng gộp yêu cầu từ lịch sử lặp và thiếu kê khai. Artifact giữ nguyên để điều tra.
- Hội thoại mới đủ 10 lượt, một session, không seed: `CONVERSATION_UNITS_V17_FRESH10_20261027.json`; **7 answered, 2 insufficient_evidence, 1 error**, chi phí 0,259201626 USD. Đây là trạng thái vận hành của bản trước khi đổi sang tham chiếu ID số và checker một-verdict, không phải điểm đúng 70% hay kết quả bản cuối.
- Ca tổng kết với ID số đã chọn đúng bốn việc: đăng ký địa điểm, chi nhánh, hóa đơn, kê khai. Nó còn bị checker hai danh sách mâu thuẫn từ chối; do đó thêm checker v15. Artifact `CONVERSATION_UNITS_V17_REFERENCE_T10_20261027.json` vẫn giữ là ca chưa đạt.

Các trace lỗi/đo trung gian đều được giữ; JSON mới ghi hash code/prompt, model, flag và ngân sách. Không chạy lại các lượt seed bằng model và không tính seed vào chi phí mới.

## Kiểm thử và kết quả bản cuối

**972 passed in 44.40s**: toàn bộ unit suite và 6 kiểm thử tích hợp hội thoại/lưu trữ. Ruff các file thay đổi qua. Đây là kiểm tra logic và tích hợp, không phải 972 câu thuế đã chấm đúng.

Trong khi chạy kiểm thử có lỗi khóa tệp Windows ở bộ ghi artifact holdout. Đã sửa retry có giới hạn cho đúng thao tác atomic rename; không gọi lại model hoặc question. Kiểm thử xác nhận lỗi vĩnh viễn vẫn báo lỗi, giữ `.tmp` để phục hồi và không bỏ mất số liệu chi phí. Không chạy lại tập holdout có trả phí trong task này.

### Hội thoại đủ 10 lượt

Artifact: [CONVERSATION_UNITS_V17_CLOSEOUT10_20261027.json](verification/CONVERSATION_UNITS_V17_CLOSEOUT10_20261027.json).
Bản dễ đọc: [câu hỏi và phản hồi 10 lượt](verification/CONVERSATION_UNITS_V17_CLOSEOUT10_READABLE_20261027.md).

- Một session mới; 10 request thực, không seed và không gửi lại câu lỗi từ bên ngoài.
- 9 answered, 1 insufficient_evidence, 0 error. **Không diễn giải thành chính xác 90%.**
- Latency trung bình 20,502 giây, tối đa 35,088 giây. Chi phí trace 0,272767568 USD; không dùng model fallback trong lượt này.
- Câu 3 có cả hóa đơn/kê khai. Đọc tay phát hiện giả định “địa điểm là cơ sở hạch toán phụ thuộc” chưa được người dùng xác nhận; **không dùng nó làm đáp án mẫu đạt chất lượng**.
- Câu 8 bị giữ lại do không đủ căn cứ xác minh. Câu 9 trả công thức cơ bản nhưng chưa xác minh đủ dữ liệu đầu vào; confidence 0,3 và chuyển chuyên gia.
- Câu 10 trả nhóm việc mở địa điểm/hóa đơn/kê khai, không chuyển sang thuế suất/doanh thu của các lượt khác; nêu phần chi nhánh chưa xác minh. Nó cũng lặp giả định hạch toán chưa xác nhận. Vì thế sau lượt đo đã thêm guard `unit_accounting`, không xóa/ghi đè kết quả cũ để coi là bản đã sửa.

### Bản sửa sau khi đọc tay

Guard chỉ chặn phát biểu phân loại hạch toán chưa có dữ kiện; cho phép trình bày quy tắc có điều kiện hoặc định nghĩa thực sự có trong quote. “Cùng công ty”, “cửa hàng” hoặc “địa điểm” không tự xác nhận chế độ hạch toán. Có slot làm rõ `unit_accounting`; trả lời ngắn đúng câu hỏi làm rõ được lưu dưới `confirmed_fields` kèm lượt nguồn. Chỉ kế thừa trong phạm vi hội thoại liên quan, không chuyển chế độ của địa điểm cũ sang yêu cầu mới.

Replay offline trên response cũ xác định phát biểu cần chặn ở lượt 3 và 10; không gọi model: [UNIT_ACCOUNTING_GUARD_REPLAY_20261027.json](verification/UNIT_ACCOUNTING_GUARD_REPLAY_20261027.json). Đây là kiểm tra guard trên response công khai (không có private bindings), không phải replay toàn graph hoặc điểm đúng pháp lý.

Kiểm tra model thật thêm một hội thoại hai lượt: [bản dễ đọc](verification/CONVERSATION_UNITS_V17_ACCOUNTING_FOLLOWUP_READABLE_20261027.md), [JSON/trace](verification/CONVERSATION_UNITS_V17_ACCOUNTING_FOLLOWUP_20261027.json). Lượt đầu chưa xác nhận hạch toán; lượt sau người dùng xác nhận hạch toán phụ thuộc, không khai riêng và cùng tỉnh. Hai phản hồi answered, nhưng đều giữ phần hóa đơn và báo phần kê khai chưa xác minh đầy đủ. Lượt sau đã sử dụng dữ kiện được bổ sung, không tự tạo dữ kiện ở lượt đầu. Chi phí 0,101959018 USD. **Đây vẫn là câu trả lời từng phần, không đạt tiêu chí trả đủ hướng dẫn kê khai.**

Chưa chạy lại toàn bộ 10 lượt sau guard cuối; dữ liệu 10 lượt ở trên được ghi đúng revision trước guard. Bản cuối có 972 kiểm thử và hội thoại hai lượt riêng. Không trộn các revision thành một tỷ lệ đúng.

## Kết luận và phần nội dung còn phải cải thiện

Các thay đổi về phân rã yêu cầu, nguồn theo từng việc, truy xuất bù, bảo toàn phần đã xác minh và tổng kết theo phạm vi đã được nối, kiểm thử và bật trên local. Hai nhóm nội dung vẫn chưa đạt đầy đủ:

1. **Kê khai cho địa điểm kinh doanh:** tách được việc và nhớ được dữ kiện, nhưng chưa ổn định chọn/áp dụng đủ căn cứ. Không được kết luận DB thiếu chỉ từ request_checks. Cần đối chiếu từng trường hợp hạch toán/phân cấp kê khai và kiểm tra source có trong corpus, có trong pool, bị mất sau rerank hay bị áp sai điều kiện. Metadata 26/2015/TT-BTC active/effective_to=null cần kiểm toán có mục tiêu; chưa tự đánh hết hiệu lực toàn văn bản.
2. **Công thức/dữ liệu đầu vào TNDN:** một công thức mất ngoặc đã bị cách ly từ bước trước; cần phục hồi có phiên bản từ bản gốc và kiểm tra đủ thu nhập miễn thuế/lỗ chuyển/điều chỉnh. Không dùng quote khớp của dữ liệu sai làm đáp án chuẩn, không sửa quote bằng kiến thức model để lấp thiếu nguồn.

Đây là phần chất lượng nguồn/áp dụng pháp luật còn tồn tại sau khi hoàn thiện luồng code, cần xử lý trước khi coi chatbot hoàn thiện hoặc dùng cho tư vấn thực tế. Không tự công bố phần trăm hoàn thiện/độ chính xác toàn chatbot từ các ca hồi quy này.

Tổng mọi lượt model mới của đợt unit-pipeline, gồm cả lỗi provider/schema và các revision trung gian: **0,935229810 USD ghi nhận trong trace**. Không bao gồm các lượt memory/guard ở đợt trước; phí cuộc gọi bị gián đoạn có thể chưa phản ánh đầy đủ nếu provider không trả usage. Tổng hợp từng artifact/model/status: [REQUEST_UNIT_RUNS_SUMMARY_20261027.json](verification/REQUEST_UNIT_RUNS_SUMMARY_20261027.json).

Local bổ sung `MODEL_FALLBACK_FAST=openai/gpt-4.1-mini` và `MODEL_FALLBACK_LITE=openai/gpt-4.1-mini` khi shared provider của Gemini trả 429. Primary rewrite/checker vẫn Gemini, model trả lời vẫn GPT-4.1. Artifact/trace ghi fallback thực tế; các lượt ấy không phải so sánh đối chứng cùng model. RAGAS ngoài hệ thống chưa được chạy lại ở task này.
