# Sửa lỗi diễn giải và thiếu ý trong câu trả lời thuế suất TNDN

> Báo cáo lịch sử của profile v11. Cờ bật hiện chuyển sang thiết kế chung
> [theo loại yêu cầu](REQUEST_PROFILES_20261026.md): rewrite v14, answer v14, support v13.
> Kết quả mới nhất: [phân tích và sửa lỗi TNDN 27/10](CIT_2025_FAILURE_ANALYSIS_20261027.md).
> Các kiểm tra nguồn và retry bên dưới được tái sử dụng; khung ghép bốn phần chỉ giữ để replay.

## Vấn đề đã xác nhận

Lượt thật v10 có đủ nguồn nhưng trả lời sai phạm vi “không bao gồm”: loại cả doanh thu tài chính
và thu nhập khác, trong khi câu trích chỉ đặt khoản giảm trừ doanh thu trong ngoặc loại trừ.
Gemini và JEV vẫn cho qua. Câu trả lời còn thiếu phần căn cứ tính tiền thuế dù có nguồn trong context.

Đây là lỗi diễn giải/kiểm chứng, không phải bằng chứng cần nạp lại kho dữ liệu.
Artifact gốc giữ nguyên: [v10 live](verification/CIT_EXPLANATION_V10_LIVE_20261026_193951.json).

## Thay đổi đã triển khai

1. `domain/polarity.py`: kiểm tra hẹp theo câu trích có thật. Với cấu trúc doanh thu chứa
   ngoặc “không bao gồm”, phát hiện khi câu trả lời kéo thành phần ngoài ngoặc vào phạm vi loại trừ.
   Không chứa thuế suất/ngưỡng hay đáp án cho câu hỏi 2,5 tỷ. Không phải bộ phân tích ngữ nghĩa tổng quát.
   Gate chạy trước model checker và trên phần giữ lại sau khi loại nhận định sai.
2. Kiểm tra từng thành phần doanh thu: Gemini nhận các mục đối chiếu dưới ID nhận định cha;
   JEV nhận các câu hỏi thành phần trong cùng request, một mục không đạt làm nhận định cha không đạt.
   Không đổi ngưỡng JEV; vẫn kiểm tra toàn câu và toàn bộ ngữ cảnh. Metadata bản nháp không gửi sang JEV.
3. Khi retry, truyền lại bản nháp và lỗi cụ thể, yêu cầu sửa đúng lỗi và giữ các phần còn có nguồn.
   Toàn bộ phản hồi mới vẫn được kiểm tra lại; không mặc định phần cũ đúng. Vẫn tối đa một retry.
   Đây là hỗ trợ sửa có ngữ cảnh, không phải cam kết LLM giữ nguyên mọi câu.
4. Cờ `TAX_QA_EXPLANATION_ENABLED=true` chọn profile answer v11. Chỉ câu hỏi CIT về thuế suất
   được dùng `CITRateAnswerResult`: kết luận, căn cứ/ngưỡng/kỳ, điều kiện/ngoại lệ, căn cứ tính tiền thuế.
   Mỗi phần chứa các nhận định có citations riêng. Không hardcode câu trả lời hoặc con số thuế.
5. Định nghĩa danh sách doanh thu dùng lựa chọn `label + quote_index`; code lấy nguyên văn câu Q từ nguồn.
   Không nhận câu định nghĩa do model viết lại. Chọn sai index vẫn bị chặn ở quote validation.
6. Thiếu phần trình bày được ghi riêng trong `citation_check.section_coverage_checked/missing_sections`.
   Sau retry nếu vẫn thiếu, phản hồi có cảnh báo rõ phần chưa trình bày, giữ phần đã qua kiểm chứng.
   Không biến thiếu giải thích thành thiếu toàn bộ căn cứ. Điều kiện/ngoại lệ làm đổi kết luận vẫn chịu gate pháp lý.
   Chỉ kiểm tra cấu trúc có mặt, **không** đồng nghĩa mọi phần đã đúng nghĩa hoặc đủ nội dung.
7. Trace ghi số nhận định và hash từng phần theo lượt, giúp đối chiếu phần nào đổi/mất khi retry.
   Manifest đánh giá ghi cả prompt v11 và v7 dùng cho câu ngoài nhánh cấu trúc. Trace JEV chuyển sang v7.

Luồng lấy nguồn đã bổ sung ở bản trước được giữ. Rewrite v6 và schema checker v7 không đổi.
Public chat vẫn trả `answer`, `citations`, `status`... như cũ; cấu trúc bốn phần chỉ dùng nội bộ.
Với cờ tắt, generator vẫn v7. Với cờ bật nhưng không phải câu hỏi CIT về thuế suất, generator cũng dùng v7;
câu yêu cầu số tiền/công thức/ước tính không bị ép vào khung chỉ hỏi thuế suất.
   Profile v11 nhận diện phạm vi thuế suất từ từ ngữ TNDN rõ trong câu hỏi, không phụ thuộc classifier
   có điền `tax_type` hay không. Tuy nhiên, kết luận trước đây rằng lượt thật rơi về v7 do
   `tax_type` chưa có đủ bằng chứng: artifact `CIT_RATE_V11_LIVE_20261026.json` chứa câu hỏi
   bị hỏng dấu tiếng Việt thành `?`, còn artifact `_REPAIRED` có câu hỏi nguyên vẹn. Đây là
   đầu vào khác nhau, ảnh hưởng nhận diện cụm “thuế suất”; không được dùng làm đối chứng
   để quy nguyên nhân cho field `tax_type`. Các lần sau cần đọc/ghi UTF-8 và đối chiếu hash.

## Bằng chứng miễn phí

- [Replay lỗi thật đã lưu](verification/CIT_RATE_REPAIR_OFFLINE_20261026.json): bắt hai thành phần bị loại nhầm;
  đối chứng dùng nguyên văn câu nguồn không bị chặn. Bản response public đã bỏ nhãn inline nên phép replay
  chỉ phục hồi C2 cuối câu đang kiểm tra từ citation đã lưu, không thay lời trong câu trả lời.
- Lệnh tái lập: `.\.venv\Scripts\python.exe -m scripts.verify_cit_rate_repair`.
  Chỉ đọc artifact, chạy hàm kiểm tra và ghi báo cáo; không đọc DB hoặc gọi mạng/model.
- Toàn bộ unit: **682 passed / 36,32 giây** sau bản sửa chính.
- Sau hoàn thiện kiểu chọn câu nguồn, trace và manifest: nhóm hồi quy liên quan **109 passed / 5,51 giây**.
- Sau loại metadata bản nháp khỏi request JEV: nhóm CIT/JEV **75 passed / 4,07 giây**; Ruff đạt.
  Đây đều là kiểm tra code, không phải phép đo model thật.
- Test gồm phản hồi sai thật, từng thành phần sai riêng, câu đúng với ngoặc/liên từ/dấu chấm phẩy,
  quote giả/nhãn sai, chọn Q không tồn tại, thiếu phần giải thích, cắt phần sau kiểm chứng,
  truyền bản nháp, mapping lỗi JEV thành phần về nhận định cha và tương thích profile cũ.
  Fake gateway chỉ kiểm tra luồng/code, không được tính là chất lượng model thật.

## Lượt thật v11 cho câu 2,5 tỷ

[Response, trace, chi phí và hash code](verification/CIT_RATE_V11_LIVE_20261026_REPAIRED.json).
Đã chạy qua `ChatService` thật với RAG/DB, GPT-4.1, Gemini checker và JEV 1.14.
Profile trace xác nhận answer `v11`, support `v7`, rewrite `v6`; chạy trên ngày áp dụng 26/10/2026.

- Thời gian 38,281 giây; chi phí ghi theo trace **0,020600804 USD**, billing không unknown.
- `answered`; quote khớp 9/9; 6 nhận định đã kiểm tra, 0 lỗi; JEV 0 nhận định bị đánh rớt.
- Trace có đủ bốn phần conclusion, rate_basis, eligibility, tax_base; không retry.
- Duyệt nội dung lượt này: nêu ngưỡng 3 tỷ và mức 15%; chép đúng định nghĩa doanh thu, giữ khoản giảm trừ trong ngoặc loại trừ mà không loại doanh thu tài chính/thu nhập khác; nêu ngoại lệ công ty con/quan hệ liên kết; phân biệt căn cứ tính thuế là thu nhập tính thuế và thuế suất. Lỗi phủ định ở lượt v10 không lặp lại.
- Đây là một câu hỏi, nên chưa chứng minh chất lượng tổng thể, mọi biến thể ngôn ngữ hay độ ổn định giữa các lần sinh. Checkers cùng đồng ý không thay cho kiểm tra pháp lý độc lập; cần mở rộng sang câu hai phía ngưỡng, ngoại lệ, nguồn sửa đổi và câu hỏi tính tiền trước khi tuyên bố đạt.

Đính chính ghi chép lượt chạy: có hai lượt chẩn đoán v7, một lượt timeout khi BGE lạnh và một
lượt v11 thành công. Báo cáo cũ đếm “ba lượt” và quy nguyên nhân v7 cho `tax_type` là không
chính xác. Không dùng tổng **0,065880486 USD** cũ làm tổng chi phí đầy đủ vì thiếu lượt timeout.
Chi phí **0,020600804 USD** ở trên chỉ thuộc lượt v11 thành công có artifact riêng.

Rà lại chất lượng trình bày: v11 vẫn lặp ngưỡng/kết luận, trích định nghĩa doanh thu dài và
chưa giải thích rõ sự khác nhau giữa doanh thu xét mức với thu nhập tính tiền thuế. Bốn trường
có mặt và checker đồng ý không đủ để kết luận câu trả lời đã tốt. Thiết kế chung mới xử lý
hướng dẫn trình bày tại một nơi và kiểm chứng trên answer hoàn chỉnh, xem tài liệu liên kết đầu trang.

## Trạng thái và bước nghiệm thu còn lại

Không sửa `.env` thật, không bật cờ mặc định, không restart BE đang chạy và không gửi chat trả phí trong bước này.
Không sửa Java Platform; không chunk/nạp lại DB; không commit hoặc tạo nhánh.

Kế hoạch nghiệm thu hiện chuyển sang profile chung v12; v11 chỉ còn đối chứng lịch sử.
Cần kiểm tra các câu ở hai phía ngưỡng, câu có điều kiện liên kết,
câu thiếu doanh thu năm trước, câu chỉ hỏi thuế suất và câu yêu cầu số tiền. Đối chiếu bằng cùng ngày áp dụng/context
khi chẩn đoán, rồi kiểm tra truy xuất đầu-cuối riêng.
Chấm tay từng ý, đặc biệt bao gồm/loại trừ và thu nhập tính thuế; không lấy status `answered`, quote khớp
hay checker đồng ý làm chứng minh độ đúng. Không dùng các kết quả này để thay điểm holdout đã công bố.

Chưa xác nhận v11 cải thiện chất lượng model thật hoặc tỷ lệ đúng toàn hệ thống.
