# Sửa ba nhóm lỗi phân loại sau batch 23 câu

> Đã có [lượt đo thật sau sửa](REQUEST_ROUTING_V11_OTHER_REVIEW_20261026.md): 23/23 contract hợp lệ,
> 0 lượt sửa JSON, nhưng chỉ 16/23 nhãn khớp kỳ vọng. Chưa chốt đạt về ngữ nghĩa.
> Bản hiện tại tiếp tục [cải thiện ý chính/ngữ cảnh và đo v13](REQUEST_ROUTING_FOCUS_IMPROVEMENT_20261026.md).

## Chẩn đoán

[Batch v10](REQUEST_ROUTING_V10_OTHER_REVIEW_20261026.md) có 12/23 câu khớp nhãn kỳ vọng.
Ba nhóm lỗi được xác nhận từ đầu ra lưu, không phải suy đoán thiếu dữ liệu RAG:

| Nhóm | Nguyên nhân cụ thể | Cách xử lý |
| --- | --- | --- |
| 5 ca thiếu/sai tên field | `requested_outputs` có mặc định `[]`; Pydantic bỏ qua field lạ nên `RequestedOutputs`/`RequestedOutput` hoặc thiếu field không bị báo lỗi | Schema mới yêu cầu đủ mọi field, cấm field lạ cả root và từng mục |
| 5 ca lỗi schema sau sửa | Thiếu query, sai tên/nội dung kind hoặc trả cấu trúc gần JSON Schema; provider trước nhận `strict:false` | Bật strict riêng cho schema mới; prompt có ví dụ JSON dữ liệu đầy đủ; repair chỉ rõ field bắt buộc và ghi kết quả repair |
| 1 ca bị loại cụm trích | Model đổi cách nói “mấy phần trăm” thành “bao nhiêu phần trăm”, không còn là cụm nguyên văn | Model chọn ID câu người dùng; code lấy nguyên văn, không yêu cầu model chép hoặc fuzzy-match câu |

Vấn đề nằm ở cả model lẫn hợp đồng đầu ra của code. Không bỏ kiểm tra hoặc chấp nhận các
field sai tên để tăng điểm. Đầu ra thiếu field không còn được hiểu là model chọn `general` hợp lệ.

## Thiết kế triển khai

Cờ `TAX_QA_EXPLANATION_ENABLED=true` hiện chọn **rewrite v11 / answer v12 / support v10**.
Chỉ phiên bản rewrite và schema nội bộ thay đổi trong bước này; các prompt/schema v9/v10
vẫn giữ để replay chỉ định rõ. Baseline khi tắt cờ giữ rewrite v6, answer/support v7.

`ReferencedRewriteResult` có đúng bốn field bắt buộc:

```json
{
  "query": "Câu hỏi độc lập giữ đúng yêu cầu và dữ kiện",
  "keywords": [],
  "search_queries": [],
  "requested_outputs": [{"kind": "rate_or_threshold", "source_id": 1}]
}
```

- Root và từng mục dùng `extra="forbid"`, strict validation. Không mặc định field phân loại
  thành mảng rỗng; `[]` phải được model trả rõ khi thực sự chưa xác định yêu cầu.
- `response_format_for()` chỉ bật `strict:true` khi schema chủ động khai báo
  `provider_strict_json=True`; các schema trước không bị chuyển đồng loạt.
- [Tài liệu OpenRouter](https://openrouter.ai/docs/guides/features/structured-outputs) hướng dẫn
  `strict:true`, `required`, `additionalProperties:false` và `require_parameters:true`.
  Mức thực thi phụ thuộc endpoint, nên vẫn kiểm tra lại bằng Pydantic, không tin tuyệt đối provider.
- `request_sources()` đánh số các câu người dùng liên quan. Khi trả lời làm rõ, dùng chung
  logic lịch sử đang chờ với `pending_question()`; không cấp ID cho lời trợ lý. Câu hỏi mới
  thông thường chỉ cấp nguồn cho câu hiện tại.
- Mỗi đầu ra chỉ có `kind` và `source_id`. Code xác minh ID có thật và lấy nguyên văn câu
  người dùng thành `evidence` trong trace. Không tự tạo câu trích, không nới đối chiếu bằng
  độ giống từ hoặc synonym. Nhiều kind có thể cùng tham chiếu một câu.
- Không thêm lần gọi classifier hoặc tầng semantic repair riêng. Cơ chế sửa JSON vẫn tối đa
  một lần; thông báo sửa strict nêu đúng tên field, yêu cầu dữ liệu thay vì JSON Schema và
  không được xóa một yêu cầu rõ thành `[]` chỉ để vượt kiểm tra.
- Trace mới `structured_output_repair` ghi schema, vị trí/loại lỗi đầu tiên và kết quả
  `repaired`, `schema_error` hoặc `provider_error`. Nếu dịch vụ lỗi khi repair, vẫn lưu usage
  của phản hồi đầu đã nhận. Không cộng chi phí hai lần cho event telemetry.

## Trạng thái và cách chấm

Trace/state nội bộ phân biệt `resolved`, `uncertain`, `partial`, `invalid_reference`,
`schema_error`, `provider_error` và `bypassed` cho hướng dẫn phần mềm.

Trường hợp lỗi vẫn có thể dùng hướng dẫn trả lời chung để không làm hỏng toàn bộ RAG;
**fallback này không được tính là một quyết định phân loại thành công**.

Bộ đo `tests.eval.request_routing` mặc định đo snapshot mới, nhận `--version v10` nếu cần
replay phiên bản trước. Kết quả có hai trường khác nhau:

- `label_matches_expected`: nhãn đầu ra có bằng kỳ vọng hay không.
- `matches_expected`: chỉ đạt nếu nhãn khớp và phân loại có trạng thái hợp lệ. Một lỗi schema
  rơi về `general` không đạt dù ca kiểm tra cũng kỳ vọng `general`.

`classification_valid` chỉ nói hợp đồng/tham chiếu hợp lệ, **không xác nhận kind đúng nghĩa**.
Nếu model chọn `monetary_amount` cho một câu hỏi thuế suất nhưng tham chiếu ID có thật,
việc hiểu sai vẫn phải được phát hiện bằng đo nhãn với bộ câu thật. Unit test giữ đối chứng này.

Report mới lưu cả history/context/tax_type ngoài prompt đã render, hash code/schema/prompt/tập
câu và kết quả repair. Không sửa các artifact v10 hoặc gộp điểm giữa hai snapshot.

## Kiểm tra đã hoàn thành

- Toàn bộ unit: **778 passed, 35,92 giây**.
- Ruff đạt trên code/test đã chỉnh.
- [Replay offline 11 đầu ra lỗi](verification/REQUEST_ROUTING_V11_OFFLINE_CONTRACT_20261026.json):
  cả 11 hình dạng không tương thích được phát hiện; đối chứng tham chiếu lấy đúng nguyên văn
  câu GTGT chứa “mấy phần trăm”; **0 external calls**, không có điểm chất lượng model mới.
- Test HTTP giả lập đưa các đầu ra lỗi đã lưu qua gateway thật, xác nhận một lần repair,
  strict được gửi tới provider, thông báo sửa đủ field, và phân biệt lỗi schema/provider.
  Các phản hồi sửa trong test là fixture có chủ ý, không phải model tự sửa đã được đo.
- Kiểm tra field bắt buộc, field lạ, sai chữ hoa/thường, ID dạng chuỗi/bool, ID không tồn tại,
  nguồn lời trợ lý, chủ đề cũ, chuỗi làm rõ lặp, nhiều loại, lỗi không được làm tăng điểm nhóm
  general, và giữ nguyên các luồng kiểm chứng/quote/retry trước đó.
- [24 prompt đã chuẩn bị offline](verification/REQUEST_ROUTING_V11_PREPARED_20261026.json)
  chưa có outcomes hoặc điểm model thật. Không chạy batch trả phí trong bước sửa này.

BE local được nạp lại bản sửa và warmup embedding; không thay model, kho RAG, Java Platform,
nhánh Git hoặc commit. Bước nghiệm thu còn lại là đo classifier thật trên snapshot mới,
đối chiếu nhãn và tỷ lệ sửa JSON, rồi mới đánh giá phản hồi chatbot đầu-cuối.

Lệnh đo sau này (có phí, chưa chạy ở bước này; dùng tên output mới để giữ bằng chứng):

```powershell
.\.venv\Scripts\python.exe -m tests.eval.request_routing --live --ids rr_rate_vat rr_amount_vat rr_docs_calc_context rr_followup_rate --out docs/verification/REQUEST_ROUTING_V11_LIVE_SMOKE_20261026.json
```
