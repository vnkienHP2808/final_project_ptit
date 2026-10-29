# Nguyên nhân và phương án cải thiện hội thoại

Bản vá guard và đối chiếu offline đã hoàn thành: [APPLICABILITY_BINDING_FIX_20261027.md](APPLICABILITY_BINDING_FIX_20261027.md). Script chẩn đoán hiện ghi kết quả sau sửa vào `APPLICABILITY_BINDING_FIX_REPRO_20261027.json`, giữ nguyên artifact trước sửa.

Phạm vi: đọc code, trace bốn lượt coverage/parts ngày 27/10, metadata và câu nguồn trong DB; tái hiện tối giản offline. Không gọi provider, không sửa runtime/corpus trong lượt chẩn đoán này. Artifact: `verification/CONVERSATION_ROOT_CAUSE_20261027.json`; chạy lại bằng `.venv\Scripts\python.exe scripts/diagnose_conversation_failures.py`.

## 1. Lỗi liên kết nguồn trong guard — đã tái hiện

`domain/applicability.py::application_risks` tạo dict `citations[label]`, nên nhiều quote cùng nhãn bị ghi đè. Sau đó mọi claim dùng nhãn đó bị xét theo quote cuối, bỏ qua `evidence_bindings.claims`.

Tái hiện bằng hai quote thật cùng chunk C4 của 254/2026/NĐ-CP:

| Ca tối giản | Liên kết thực tế của claim | Kết quả code hiện tại |
|---|---|---|
| Một quote áp dụng doanh nghiệp | Quote doanh nghiệp | Không báo lỗi |
| Thêm quote hộ kinh doanh ở cuối, không gắn với claim | Vẫn quote doanh nghiệp | Báo sai đối tượng |
| Đảo thứ tự và cập nhật index để giữ nguyên liên kết | Vẫn quote doanh nghiệp | Không báo lỗi |
| Gắn claim doanh nghiệp với quote hộ, nhưng quote doanh nghiệp đứng cuối | Quote hộ kinh doanh | Bỏ lọt |

Trace T3 ghi claim đầu chọn C4/Q7. DB hiện tại Q7 là câu tên/địa chỉ/mã số thuế theo giấy chứng nhận đăng ký doanh nghiệp. Guard lại báo claim ấy bằng quote riêng của hộ kinh doanh. Vì vậy báo cáo trước quy toàn bộ lỗi này cho generator là chưa chính xác. Tái hiện chứng minh lỗi code; không suy rằng mọi claim trong bản nháp đều đúng.

**Sửa ưu tiên đầu:** dùng một resolver chung claim → citation indices → quote. Guard đối tượng, scope và các lớp verifier phải dùng cùng liên kết này. Thiếu/sai binding phải xử lý theo contract, không tự lấy quote khác cùng nhãn. Với đường legacy chưa có binding, không được âm thầm chọn quote cuối. Giữ toàn đoạn để kiểm tra ngoại lệ nhưng không tráo bằng chứng trực tiếp. JEV hiện cũng không nhận `evidence_bindings` trong payload answer, cần truyền evidence cards theo từng claim.

**Nghiệm thu offline:** đổi thứ tự citation và cập nhật indices không đổi verdict; thêm citation không liên quan không ảnh hưởng claim; quote sai đối tượng thật vẫn bị chặn; hai claim cùng C# có verdict độc lập; kiểm tra lại sau khi loại claim/remap indices.

## 2. Truy xuất thiếu ràng buộc theo từng việc — đã xác nhận thiết kế, chưa đo recall corpus

T3 rewrite đã có query phụ riêng cho hóa đơn và kê khai. Tuy nhiên hybrid search gộp các danh sách vào pool 30, JEV chọn top 5 chung cho câu hỏi. `request_parts` chưa tham gia API truy xuất hoặc phân bổ context. Relevance gate chỉ yêu cầu best_score vượt ngưỡng: một đoạn phù hợp đủ làm cả lượt qua, không chứng minh đủ nguồn cho mọi vế.

Không phải INVOICE lọc hết nguồn kê khai: `tax_codes.retrieval_codes` trả None khi chỉ có chủ đề INVOICE, nghĩa là không lọc theo mã thuế. Đây cũng là lý do nguồn HKD/TAX_ADMIN vẫn có thể vào pool. T3 context có 68/2026/NĐ-CP, metadata/title xác định phạm vi hộ/cá nhân kinh doanh. Không có ràng buộc đối tượng doanh nghiệp ở bước này.

**Giải pháp:** nâng request_parts thành các đơn vị có ID, yêu cầu độc lập, nguồn lượt, chủ thể/sự kiện đã xác nhận và query tương ứng. Giữ kết quả tìm kiếm gắn với unit_id; rerank/đánh giá mức hỗ trợ từng unit; chọn context có phân bổ cho từng phần và giới hạn tổng token. Tái sử dụng kết quả chung, không nhân vô hạn số request. Reranker nhận hồ sơ đã xác nhận thay vì chỉ query. Dùng metadata phạm vi đã kiểm chứng để giảm ưu tiên/loại nguồn chỉ dành cho đối tượng không phù hợp; không loại cả văn bản hỗn hợp chỉ vì xuất hiện từ “hộ kinh doanh”.

**Nghiệm thu:** báo coverage trước sinh theo từng unit; phân biệt thiếu trong corpus, có trong pool nhưng mất sau rerank, mất do context budget. Muốn kết luận DB thiếu phải thực hiện kiểm tra riêng; trace hiện chưa đủ kết luận đó.

## 3. Retry đang sửa câu chữ trên cùng nguồn — xác nhận bằng graph và trace

Mọi lỗi validation chuyển `prepare_retry → generate_with_citation`; không có cạnh truy xuất bù. T3 guard báo sai gây tiêu hao một lượt sửa. T10 checker trả nhãn sai/schema_error, sau đó hệ thống sinh lại toàn bộ answer. Nguồn thiếu không được bổ sung, phần đúng có thể bị thay đổi.

**Giải pháp:** phân loại lỗi thành schema/checker, unsupported claim, missing evidence, missing user fact. Schema repair thuộc checker; thiếu nguồn thì tìm bù đúng unit một lần trong ngân sách; thiếu dữ kiện thì hỏi field thực sự quyết định; sửa nội dung chỉ nhắm phần lỗi và kiểm chứng lại toàn bộ đáp án cuối. Một tổng ngân sách thời gian/token và số lần thử cho cả request, không retry lồng vô hạn.

## 4. Đúng quote chưa đủ chứng minh đúng tình huống — xác nhận ở ca summary

T10 cuối đã chọn ba lượt đầu, nhưng request_checks vẫn là hai yêu cầu rộng, nên bộ chấm đánh đạt khi thiếu nghiệp vụ cụ thể. Ngoài ra, câu trả lời đưa quy định chuyển địa chỉ/tiếp tục dùng hóa đơn đã phát hành vào checklist mở thêm địa điểm. Quote có thật nhưng sự kiện và điều kiện không được giữ đầy đủ. JEV trả 0.49 cho claim này, vượt ngưỡng 0.45; không có cơ sở để chỉ chỉnh ngưỡng rồi coi đã sửa nguyên nhân.

**Giải pháp:** summary dùng các đơn vị yêu cầu đã chọn, không tự làm một bài tra cứu chung về “chuẩn bị kế toán”. Checker phải đối chiếu từng nghĩa vụ với chủ thể, sự kiện, điều kiện, ngày và quote trực tiếp. Kết quả coverage gắn với bản answer cuối hoặc hash của nó; sửa/loại claim thì kết quả cũ mất hiệu lực. Những ràng buộc summary mới nhất đã có kiểm thử offline nhưng chưa được đo live; không dùng trace cũ làm bằng chứng bản mới đạt.

## 5. Metadata pháp lý cần kiểm tra có mục tiêu — chưa kết luận hết hiệu lực

Chunk 26/2015/TT-BTC được dùng trong T10 có status active, effective_to null ở cả chunk và document. Bộ lọc ngày hiện tại không thể loại nó bằng metadata đó. Điều này chưa chứng minh văn bản hết hiệu lực; cần kiểm tra quan hệ thay thế/bãi bỏ theo đúng điều khoản và chế độ hóa đơn. Không xóa/đánh hết hiệu lực toàn văn bản chỉ dựa năm ban hành. Công thức mất ngoặc là lỗi dữ liệu riêng đã cách ly, cần phục hồi từ bản gốc bằng version/audit sau này.

## Thứ tự thực hiện

1. Sửa liên kết evidence trong guard và đồng bộ các verifier; chạy hồi quy offline trước.
2. Dùng unit_id xuyên suốt lập yêu cầu → truy xuất → chọn context → câu trả lời → coverage. Ưu tiên nguồn theo đúng đối tượng, giữ ngân sách truy xuất hiện có trước khi tăng thêm.
3. Thêm truy xuất bù có giới hạn và tách loại retry; không hạ tiêu chuẩn xác minh.
4. Kiểm tra metadata đúng các nguồn bị nghi và phục hồi dữ liệu công thức có phiên bản; không chunk lại toàn bộ kho.
5. Chạy offline ma trận đơn/đa ý, doanh nghiệp/hộ, mở mới/chuyển địa chỉ, hỏi tiếp/đổi chủ đề/tóm tắt, đủ/thiếu nguồn. Khi qua mới replay thật T3/T10 và các câu biến thể chưa dùng để sửa. Đo đủ ý, đúng điều kiện, báo sai/bỏ lọt guard, chi phí và độ trễ; không dùng status answered làm điểm chất lượng.

Ưu tiên 1 có lỗi tất định, tái hiện không mất phí và có thể sửa độc lập; đây là bước nên làm trước mọi lần đổi model, tăng top_k hoặc nới ngưỡng JEV.
