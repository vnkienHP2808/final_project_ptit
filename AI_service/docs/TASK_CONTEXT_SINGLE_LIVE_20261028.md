# Một câu nối tiếp qua API thật — 28/10/2026

**Cập nhật:** đã có [một lượt chạy lại sau sửa schema](TASK_CONTEXT_SCHEMA_FIX_RERUN_20261028.md), status answered. Nội dung dưới đây giữ nguyên kết quả lịch sử của lượt lỗi trước sửa.

Chỉ một câu được gọi qua API: **“Thế còn nhập khẩu?”**.

Ngữ cảnh kiểm thử được thiết lập sẵn, không gọi mô hình: USER hỏi “Trà xanh bên anh bán trong nước thì thuế GTGT thế nào?”, gắn sản phẩm ERP ID 2 / TEST-TEA-001; doanh nghiệp bán lẻ, phương pháp khấu trừ. Lời trợ lý ở lượt thiết lập ghi rõ đây là fixture, không phải câu trả lời pháp lý hay một lượt mô hình thật. Do đó đây là kiểm tra một follow-up có ngữ cảnh xác định, chưa phải hai lượt mô hình tự hội thoại.

## Kết quả thật

Bot trả:

> Hiện không thể tạo câu trả lời do dịch vụ mô hình ngôn ngữ gặp sự cố. Vui lòng thử lại sau.

`status=error`, `error_code=answer_unavailable`.

- Thời gian: **10,356 giây**.
- Chi phí ghi trong trace: **0,003746258 USD**.
- Trace ID: `99f35ada-d210-4a18-97f9-59a1004bdc52`.
- Rewrite thật: “Thuế GTGT đối với trà xanh nhập khẩu là bao nhiêu?”.
- `conversation.mode=follow_up`, đúng ID lượt ngữ cảnh.
- `task_context_binding` giữ đúng product ID 2, SKU TEST-TEA-001; `product_resolution.matched_by=follow_up`.
- Retrieval tìm 30 candidates, rerank và đưa 5 chunks vào ngữ cảnh. Chưa đánh giá chất lượng pháp lý của nguồn do không có đáp án cuối.
- GPT-4.1 từ chối HTTP 400 `invalid_json_schema`: root StatementAnswerResult thiếu `additionalProperties: false`. Log provider chỉ rõ lỗi schema; đây không phải lỗi mất sản phẩm hoặc hết credit.

## Sửa offline sau lượt chạy

Gateway trước đây đặt `strict=true` nhưng dùng `schema.model_json_schema()` trực tiếp. Đã chuyển các schema có `provider_strict_json=True` sang `openai.lib._pydantic.to_strict_json_schema` của SDK đang cài: đóng object ở root và nested, đánh dấu đủ required, giữ nullable fields. Nhánh không bật strict giữ cách tạo schema cũ.

89 kiểm thử local đạt: strict wire mới, gateway, product resolution, statement grounding và task context. Hai kiểm thử mới kiểm tra cả root/nested và request thật tới HTTP mock, không chỉ kiểm tra dữ liệu Pydantic trong bộ nhớ. Ruff đạt.

**Không gọi API lần hai sau sửa.** Vì vậy có bằng chứng mô hình thật hiểu đúng follow-up và sản phẩm, có kiểm thử wire schema sau sửa, nhưng chưa có câu trả lời pháp lý thành công sau sửa để chấm nội dung.

## Artifact

- [Raw live run và 22 trace events](verification/TASK_CONTEXT_SINGLE_LIVE_20261028.json).
- [Scenario](verification/TASK_CONTEXT_SINGLE_SCENARIO_20261028.json).
- Fixture chứa ID nguồn và snapshot được giữ tại `.run/task-context-single.seed.json` (local, ignored); paid artifact ghi SHA-256 của fixture. Không chứa khóa API.

Chi phí và lỗi trong raw artifact là kết quả trước sửa schema, được giữ nguyên.
