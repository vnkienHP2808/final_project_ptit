# Chạy thử v12 trên BE local — 26/10/2026

## Kết quả

BE đang chạy tại `http://127.0.0.1:8000`; BGE đã warmup trước khi gửi chat.
Đã bật `TAX_QA_EXPLANATION_ENABLED=true` trong `.env` thật. Không thay Java Platform.
Một HTTP chat được gửi; trong pipeline có một lần sinh lại theo cơ chế retry hiện có.

- Profile thực chạy: rewrite **v9**, answer **v12** (hai lượt), support **v10**.
- Answer model: GPT-4.1; checker: Gemini 2.5 Flash; JEV: 1.14.
- Giữ nguyên câu hỏi, company_context rỗng và ngày áp dụng 26/10/2026 của lượt v11;
  dùng session mới để tránh lịch sử ảnh hưởng.
- Thời gian HTTP: **23,583 giây**; HTTP 200; trạng thái nghiệp vụ **insufficient_evidence**.
- Tổng chi phí đã ghi trong trace: **0,025953462 USD**. Đây là tổng trường chi phí được lưu;
  DB hiện không lưu `cost_known`, nên không suy tính đầy đủ của billing chỉ từ tổng này.
- Trace ID: `28b19e5f-50b1-4bcd-8f59-c91c25313818`.

[Request, response nguyên văn, trace và hash code](verification/CIT_RATE_V12_LIVE_20261026_221808.json).

## Phản hồi cuối nguyên văn

> Chưa đủ căn cứ đã xác minh để trả lời câu hỏi này; các trích dẫn của câu trả lời nháp không kiểm chứng được với văn bản nguồn. Câu hỏi được chuyển chuyên gia xem xét.

Không có citations trong phản hồi cuối; `needs_expert=true`. Đây là kết quả chưa đạt mục tiêu
trả lời hữu ích, không phải một câu trả lời thuế thành công.

## Chẩn đoán từ trace và log

1. Rewrite GPT-5 nano trả `request_types=["calculation", "general"]`; code chuẩn hóa thành
   `["calculation"]`. Với câu chỉ hỏi mức thuế suất, loại mong đợi trong tập dev là `rate`.
   Vì vậy hướng dẫn riêng về mức/ngưỡng/kỳ xét chưa được chọn trong lượt này. Đây là sai
   quyết định phân loại của model thật mà unit test giả lập trước đó chưa đo được.
2. Bản nháp đầu nêu mức thuế; checker phát hiện thiếu ngoại lệ về công ty con/quan hệ liên kết
   trong nguồn. Pipeline yêu cầu sửa bản nháp, không trả ngay cho người dùng.
3. Excerpt bản nháp thứ hai đã thêm điều kiện đó. Tuy nhiên lần gọi Gemini để kiểm chứng lại
   bị OpenRouter từ chối với HTTP **429**: `OpenRouter could not verify available credits for
   this request in time`. Thông báo này không xác nhận số dư bằng không. Không có kết quả
   kiểm chứng thành công của bản nháp thứ hai; response có `support_error=true`.
4. Hệ thống kết thúc bằng phản hồi thiếu căn cứ đã xác minh. Wording public hiện tại không
   phân biệt rõ lỗi dịch vụ checker với trích dẫn sai; không được diễn giải response này thành
   bằng chứng rằng nguồn luật sai hoặc cần nạp lại DB.

[Log BE](verification/BE_V12_20261026_221711.stderr.log).
Trace chỉ giữ excerpt bản nháp, không có toàn văn để chấm đủ ý/dễ hiểu chính xác;
không dựng lại bản nháp từ excerpt rồi coi là phản hồi chatbot.

## Đối chiếu với v11

V11 trước trả `answered`; v12 lượt này không đưa được câu trả lời cuối cho người dùng.
**Chưa có bằng chứng v12 cải thiện chất lượng; lượt này chưa đạt.**

Context truy xuất khác nhau (v11: 7 chunk, v12: 4 chunk), nên đây là thử nghiệm đầu-cuối,
không phải so sánh generator trên context cố định. Không quy mọi khác biệt cho prompt v12.
Lượt này cũng chưa đi qua đúng profile `rate` và gặp lỗi provider ở checker.

Các việc cần xử lý trước khi nghiệm thu: cải thiện quyết định phân loại theo đầu ra mong muốn
(phần trăm/thuế suất khác số tiền thuế), kiểm tra các trường hợp lân cận; làm rõ lỗi dịch vụ
kiểm chứng trong response; sau đó đo lại bằng model thật và chấm tay. Chưa sửa thêm prompt
hay gửi lượt trả phí thứ hai trong bước chạy thử này. BE vẫn bật v12 để kiểm tra local.
