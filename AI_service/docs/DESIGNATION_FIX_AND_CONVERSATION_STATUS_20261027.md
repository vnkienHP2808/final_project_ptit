# Sửa tên văn bản và tác động lên các luồng đã hoàn thiện

## Bản sửa diễn đạt

Lỗi thực tế: nháp đã trả “Điều 11 Nghị định 19/VBHN-BTC”. Mã văn bản trong citation là `19/VBHN-BTC`; phần tên loại được model tự thêm sai.

- Chuẩn hóa tên loại ngay khi render statement/caveat, **trước** quote validation, checker và JEV. Chỉ áp dụng khi mã VBHN được viết chính xác và có trong nguồn gắn với chính nhận định ấy.
- Giữ số văn bản, số điều, nội dung công thức, mức thuế, dữ kiện người dùng, danh sách quote và evidence binding. Không sửa text nguồn trong DB hoặc sửa response sau khi đã được kiểm chứng.
- Tên loại của văn bản gốc khác, mã gần giống, câu phủ định “không phải Nghị định...” không bị thay. Mã không được dẫn trong nhận định không được tự sửa bằng suy đoán.
- Guard chung phát hiện tên loại VBHN sai nếu còn đi qua nhánh legacy. Prompt generator/checker cũng nêu cách gọi đúng.
- Không gọi API trả phí cho sửa này. Replay đúng draft thành công đã lưu và kiểm tra hash quote: thay duy nhất `Nghị định 19/VBHN-BTC` → `Văn bản hợp nhất 19/VBHN-BTC`; caveats/quote giữ nguyên. Đây là kiểm chứng renderer và guard, không phải một lần chấm lại bằng LLM/JEV.

Artifact: [DOCUMENT_DESIGNATION_REPLAY_20261027.json](verification/DOCUMENT_DESIGNATION_REPLAY_20261027.json). Response và trace live cũ giữ nguyên để truy vết.

Kiểm tra sau sửa: **994 passed in 66,59 giây**, gồm toàn bộ unit suite và hai file integration hội thoại/lưu trữ; Ruff các file Python thay đổi đạt. Backend local đã restart với bản mới. Không phát sinh chi phí API ở lượt sửa này.

## Tác động

Sửa tên loại có phạm vi hẹp; phản hồi sinh mới được chuẩn hóa trước kiểm chứng nên không dùng lại chứng nhận cũ cho text đã thay. Guard có thể khiến nháp legacy gọi sai tên bị yêu cầu sửa theo retry hiện có. Không đổi model, threshold hay thêm lượt gọi bình thường.

Các sửa trước đó về truy xuất có phạm vi rộng hơn: keyword theo từng yêu cầu và biến thể thứ tự từ cùng/khác tỉnh có thể thay đổi pool nguồn và đáp án của câu khác. Bộ kiểm thử hồi quy không phát hiện lỗi code; chưa đủ để khẳng định mọi câu trả lời thật giữ nguyên hoặc tốt hơn. Không chạy lại benchmark trả phí chỉ để đưa ra kết luận đó.

Nguồn TNDN đã sửa thành version mới; các ID nguồn cũ vẫn được giữ archived để tra cứu lịch sử. Việc nạp lại nguồn nhớ dùng bộ lọc hiệu lực/model/status, không dùng lại chunk cũ đã archived làm căn cứ mới. Java backend không nằm trong các thay đổi này.

## Hội thoại nối tiếp hiện tại

Đã triển khai và có kiểm thử:

1. Nhận diện hỏi tiếp, trả lời câu làm rõ, sửa dữ kiện, đổi chủ đề, tổng kết và tham chiếu mơ hồ.
2. Lưu dữ kiện với lượt người dùng, quote và kỳ; phân biệt giả định với xác nhận; dữ kiện bị sửa giữ lịch sử nhưng không được phục hồi thành dữ kiện hiện tại.
3. Ghi snapshot trong `conversation_state`; nguồn nhớ lại phải nạp lại từ DB và qua bộ lọc hiện hành.
4. Hỏi tiếp sau “cho doanh nghiệp” và sau xác nhận hạch toán không tự hỏi lại cùng slot hoặc tự suy thành hộ kinh doanh.
5. Tách các việc hóa đơn/kê khai, công thức/đầu vào; tìm bổ sung đúng phần thiếu, giữ phần đã chứng minh và cập nhật coverage sau khi loại claim.
6. Tổng kết theo sự kiện và lượt nguồn đã chọn, không gom câu TNDN độc lập vào phần mở địa điểm chỉ vì cùng công ty.

Bằng chứng live hiện có:

- Hội thoại 10 lượt trước bản sửa nguồn mới có 9 answered và 1 insufficient_evidence, nhưng phát hiện lỗi nội dung ở lượt 3/9/10. Không lấy 9/10 làm độ đúng.
- Ca hỏi tiếp về địa điểm đã dùng dữ kiện bổ sung của người dùng và trả được phần GTGT trước đây bị thiếu.
- Ca tiếp theo về công thức đã dùng lịch sử và trả đủ ba bước cùng dữ liệu cần có sau sửa nguồn/guard. Hai ca này seed lịch sử thật đã lưu; các lượt seed không gọi model mới.

**Trạng thái: cơ chế hội thoại nối tiếp đã hoạt động; đang ở bước nghiệm thu chất lượng theo từng ca.** Chưa nghiệm thu toàn bộ hội thoại dài, nhiều lần đổi chủ đề hoặc sửa dữ kiện. Chưa chạy lại lượt tổng kết 10 sau toàn bộ sửa mới, và lượt hỏi doanh thu nhân thuế suất từng thất bại cũng chưa có lần đo mới riêng. Các phần đó chưa được tuyên bố đạt chỉ từ việc ca công thức đã đạt.

Hai ca nội dung vừa sửa và chi phí từng lượt: [TARGETED_TWO_FAILURES_20261027.md](TARGETED_TWO_FAILURES_20261027.md).
