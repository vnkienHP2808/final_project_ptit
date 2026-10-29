# Tổ chức câu trả lời theo loại yêu cầu

Triển khai ngày 26/10/2026, chỉ trong AI_service. Đây là mở rộng chung cho hỏi đáp thuế/kế toán,
bao gồm scope siêu thị và TNDN; không phải bản vá riêng cho câu doanh thu 2,5 tỷ.

Cập nhật 27/10: runtime bật cờ hiện dùng rewrite v14, answer v14, support v13;
xem [phân tích lỗi và kết quả TNDN](CIT_2025_FAILURE_ANALYSIS_20261027.md).
Batch phân loại ngày 26/10 dùng rewrite v13, có contract strict, tham chiếu vế câu người dùng
bằng ID và giữ yêu cầu đang chờ khi bổ sung loại hình; khi đó answer v12 và support v10.
Xem [cải thiện ý chính và ngữ cảnh](REQUEST_ROUTING_FOCUS_IMPROVEMENT_20261026.md). Số liệu kiểm thử 710 bên dưới
thuộc lần triển khai đầu; không phải điểm phân loại của model thật.

## Cơ sở thiết kế

[Anthropic mô tả routing](https://www.anthropic.com/research/building-effective-agents)
là phân loại đầu vào để chọn prompt hoặc luồng chuyên biệt, với ví dụ chăm sóc khách hàng.
Đó là cơ sở cho lựa chọn kiến trúc, không phải bằng chứng mọi sản phẩm đều dùng cùng cách.
Ở đây chỉ chọn hướng dẫn tổ chức phản hồi trong một pipeline chung, không tạo nhiều agent.

## Luồng và phần tái sử dụng

```text
Phân luồng hiện có (LLM/JEV)
  → Rewrite + nhận diện đầu ra được hỏi trong cùng một lần gọi
  → Đối chiếu cụm từ với yêu cầu người dùng, chuyển sang loại trình bày
  → RAG hiện có
  → Sinh một answer hoàn chỉnh theo các loại đã chọn
  → Kiểm tra trích dẫn, phạm vi, điều kiện và JEV hiện có
  → Sửa bản nháp tối đa một lần theo lỗi cụ thể, kiểm tra lại
  → ChatResponse hiện có
```

| Loại | Cách tổ chức nội dung |
| --- | --- |
| `rate` | Mức áp dụng gắn dữ kiện, lý do theo ngưỡng/kỳ, điều kiện quyết định |
| `procedure` | Bước thực hiện, hồ sơ, nơi nộp, thời hạn hoặc mẫu theo đúng phần được hỏi |
| `calculation` | Công thức có nguồn, biến, dữ kiện đã biết/thiếu, đơn vị và kỳ |
| `eligibility` | Có/không hoặc các nhánh có điều kiện, căn cứ và ngoại lệ liên quan |
| `general` | Giải thích, so sánh hoặc dự phòng khi chưa rõ loại |

Một câu có thể mang nhiều loại. Câu tiếp nối như “Cho doanh nghiệp” được hiểu cùng yêu cầu
đang chờ trong lịch sử; yêu cầu mới rõ ràng thay chủ đề cũ. Nhãn loại không phụ thuộc sắc thuế.
Câu chào hỏi vẫn qua luồng hội thoại riêng. Hướng dẫn phần mềm dùng generator/checker v7.

- Tái sử dụng query rewrite: không có lần gọi classifier mới. Model trả `requested_outputs`
  gồm kind và ID câu người dùng; code lấy nguyên văn từ câu có ID đó và chuyển sang
  `request_types` nội bộ. Không dùng router regex theo một câu mẫu. Xác minh tham chiếu không
  chứng minh model hiểu đúng nghĩa; cần phép đo riêng trên model thật.
- Tái sử dụng RAG, hybrid search, rerank, nguồn bổ sung và dữ liệu đã nạp. Nhãn loại không tự
  thêm truy vấn, thay bộ lọc nguồn hoặc chứng minh nguồn đã đủ.
- Tái sử dụng lựa chọn quote bằng `label + quote_index`, kiểm tra phạm vi áp dụng và phủ định,
  kiểm tra từng nhận định/thành phần, JEV và feedback cho retry. Không thay ngưỡng JEV.
- Một nơi định nghĩa hướng dẫn/tiêu chí: `domain/request_profiles.py`. Generator và checker cùng
  nhận hợp đồng này. Phản hồi vẫn dùng `AnswerResult`; checker vẫn dùng `SupportResult`.
- Với profile mới, model viết một `answer` hoàn chỉnh. Không ghép bốn danh sách v11 hoặc tự
  chèn cả định nghĩa doanh thu vào văn bản cuối. Quote nguyên văn vẫn được giữ trong citations.
- Trace ghi loại, nguồn chọn, prompt thực chạy, attempt và hash UTF-8 câu hỏi. Manifest giữ cả
  prompt dự phòng và hash code để đối chiếu. Không đưa metadata phân loại vào response public.

Không chứa mức thuế, ngưỡng doanh thu hoặc đáp án mẫu trong các profile. Chỉ trình bày phần có
căn cứ. Thiếu nguồn không được giải quyết bằng cách ép model điền đủ dàn ý.

## Cấu hình và tương thích

Dùng lại `TAX_QA_EXPLANATION_ENABLED`, không thêm cờ hay tầng xử lý song song:

| Cấu hình | Rewrite | Answer | Support |
| --- | --- | --- | --- |
| `false` (mặc định) | v6 | v7 | v7 |
| `true` | v13 | v12 | v10 |

Các phiên bản v8–v11 trước đây giữ để replay qua `deps.prompts` chỉ định rõ. Cờ bật hiện tại
không còn chọn riêng khung bốn phần CIT v11. Không chạy v11 trước rồi chạy v12 lần nữa.

Ban đầu chỉ cập nhật `.env.example`. Theo yêu cầu chạy thử sau đó, đã bật cờ trong `.env` thật
và khởi động BE local; xem [lượt thật đầu tiên](REQUEST_PROFILES_V12_LIVE_20261026.md).
Khi chuyển runtime khác sang profile mới, đặt `TAX_QA_EXPLANATION_ENABLED=true` rồi khởi động lại BE.
Không cần đổi request/response FE. Số lần gọi model trong đường đi thông thường không tăng;
prompt dài hơn có thể tăng token/chi phí mỗi lần gọi, chưa đo trên provider thật.

## Kiểm chứng đã thực hiện

- Nhóm liên quan: **60 passed**.
- Toàn bộ `tests/unit`: **710 passed, 27,85 giây**.
- Ruff đạt trên các file code/test đã chỉnh.
- 16 tình huống dev bao phủ nhiều loại thuế, yêu cầu kết hợp, câu làm rõ và đổi chủ đề tại
  `tests/eval/request_profiles.cases.json`. Unit test giả lập quyết định phân loại để kiểm tra
  nối luồng, số lần gọi, prompt/schema, trace, retry và giữ nguyên phản hồi được kiểm chứng.
  **Chưa đo độ chính xác phân loại của model** trên 16 câu này.
- Replay lỗi phủ định thật vẫn bị chặn; contract kiểm chứng thiếu ID vẫn báo lỗi kỹ thuật;
  hội thoại không đi vào RAG; override phiên bản cũ còn hoạt động.
- Không gọi API trả phí, nạp/chunk lại DB, sửa Java Platform, tạo nhánh hay commit.

## Đánh giá chất lượng tiếp theo

Hướng dẫn chung nhằm cải thiện nhiều nhóm câu hỏi; chưa có số liệu để kết luận chất lượng
model thật đã tăng. Checker vẫn kiểm chứng pháp lý trên phản hồi cuối; không đánh trượt chỉ
vì văn phong hoặc thiếu mục trình bày tùy chọn. `answered` và quote khớp không thay cho chấm
tay mức độ trực tiếp, dễ hiểu, đủ ý và không lặp. Phần này không có điểm tự động mới.

Đã thêm CLI offline để tạo phiếu chấm từ response đã lưu, giữ nguyên văn câu trả lời và hash
artifact. Phiếu có trạng thái `pending_manual_review`, các verdict để trống; từ chối ghi đè:

```powershell
.\.venv\Scripts\python.exe -m tests.eval.request_profile_review --input docs/verification/CIT_RATE_V11_LIVE_20261026_REPAIRED.json --request-types rate --out docs/verification/REQUEST_PROFILE_V11_REVIEW_TEMPLATE_20261026.json
```

Khi nghiệm thu model thật: đo riêng phân loại trên tập dev; so sánh generator với cùng câu hỏi,
ngày, lịch sử và context cố định; sau đó kiểm tra truy xuất đầu-cuối trên nhiều nhóm câu hỏi
siêu thị/TNDN và các câu chưa dùng tinh chỉnh. Chấm từng ý từ nguồn, độ đầy đủ, dễ hiểu,
lặp ý, thời gian và chi phí. Không dùng các ca dev này thay holdout hoặc gộp điểm các snapshot.

Ghi chú về số liệu cũ: artifact `CIT_RATE_V11_LIVE_20261026.json` chứa câu hỏi đã hỏng dấu tiếng Việt
thành `?`. Không coi lượt đó là đối chứng cùng đầu vào với artifact `_REPAIRED`; xem đính chính
trong [báo cáo sửa v11](CIT_RATE_REPAIR_20261026.md).
