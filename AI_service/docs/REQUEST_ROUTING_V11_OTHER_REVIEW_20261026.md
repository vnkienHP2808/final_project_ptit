# Đo lại bộ phân loại sau sửa hợp đồng đầu ra — 26/10/2026

**Chưa chốt đạt về ngữ nghĩa: 16/23 câu khớp kỳ vọng (69,57%).** Đầu ra/tham chiếu hợp lệ ở cả 23 câu, không có lượt sửa schema.

Cùng 23 ID, câu hỏi UTF-8, nhãn kỳ vọng và hash tập câu của batch v10. Dùng GPT-5 nano thật, rewrite v11. Không chạy lại câu sai, không sửa code/prompt giữa batch; không gọi RAG, DB, embedding, JEV hoặc sinh câu trả lời. Câu 2,5 tỷ đã đo riêng trước đây không nằm trong hai batch đối chiếu này.

[Artifact gốc mới](verification/REQUEST_ROUTING_V11_LIVE_OTHER_20261026_231830.json) · [Đối chiếu JSON](verification/REQUEST_ROUTING_V11_VS_V10_OTHER_20261026.json) · [Báo cáo cũ](REQUEST_ROUTING_V10_OTHER_REVIEW_20261026.md)

| Chỉ số | V10 trước sửa | V11 sau sửa |
| --- | --- | --- |
| Khớp toàn bộ nhãn và thứ tự kỳ vọng | 12/23 (52,17%) | 16/23 (69,57%) |
| Phân loại/tham chiếu hợp lệ theo contract mới | Không đo cùng contract | 23/23 |
| Lượt sửa schema được ghi riêng | Chưa có telemetry để đếm chính xác | 0 |
| Thời gian rewrite trung bình theo trace | 24,838 giây | 2,040 giây |
| Chi phí ghi nhận | 0,00234656 USD | 0,00152485 USD |

Cải thiện ròng 4 câu (17,39 điểm phần trăm): 7 câu trước sai chuyển sang khớp, nhưng 3 câu trước khớp lại sai. Không chỉ báo 7 ca hồi phục mà bỏ qua ca hồi quy. Chi phí hai lần chạy là số đo quan sát, không phải cam kết tốc độ/chi phí cho mọi lượt sau.

## Bảy ca chưa khớp

| ID | Câu hỏi | Kỳ vọng | Thực tế | So với trước |
| --- | --- | --- | --- | --- |
| rr_percentage_calculation | Năm ngoái nộp 100 triệu, năm nay nộp 120 triệu; tính tỷ lệ phần trăm tăng tiền thuế thế nào? | calculation | rate | Trước khớp, nay sai |
| rr_eligibility_car | Công ty mua xe 7 chỗ giá 2 tỷ có được khấu trừ hết thuế GTGT không? | eligibility | rate, calculation, procedure | Trước khớp, nay sai |
| rr_docs_calc_context | Siêu thị tính giá vốn bình quân thì hồ sơ nào cần lưu? | procedure | procedure, calculation | Vẫn chưa khớp |
| rr_calc_inventory | Siêu thị tính giá vốn bình quân theo công thức nào? | calculation | procedure, calculation | Trước khớp, nay sai |
| rr_eligibility_docs | Hàng siêu thị hết hạn có được đưa vào chi phí được trừ không và cần hồ sơ gì? | eligibility, procedure | procedure | Vẫn chưa khớp |
| rr_followup_rate | Cho doanh nghiệp | rate | rate, procedure | Vẫn chưa khớp |
| rr_followup_amount | Cho doanh nghiệp | calculation | rate | Vẫn chưa khớp |

## Nhận định và phần cần cải thiện

- Trong lượt đo này đã không còn lỗi thiếu/sai field, lỗi JSON cần repair hoặc loại quote vì model diễn đạt lại. `resolved` chỉ xác nhận cấu trúc và ID hợp lệ, không phải nhãn đã đúng nghĩa.
- Model vẫn nhầm phép tính tỷ lệ tăng với thuế suất, bỏ sót ý điều kiện và tự thêm hồ sơ/cách tính khi người dùng không hỏi. Câu trả lời làm rõ “Cho doanh nghiệp” còn bị hiểu thành yêu cầu mới hoặc bị chọn sai loại so với câu đang chờ.
- Cần xử lý nhận diện đầu ra thực sự được yêu cầu, phân biệt bối cảnh với yêu cầu và kế thừa mục đích trong câu làm rõ. Không thay nhãn kỳ vọng hoặc thêm quy tắc đáp án cho từng câu để tăng điểm.
- Đây là tập dev đã dùng phân tích lỗi, có ví dụ gần prompt. Chưa phải holdout hoặc bằng chứng về chất lượng trả lời thuế. Bảy ca chưa khớp đủ để chưa chấp nhận bộ phân loại hiện tại; không đặt ngưỡng nghiệm thu mới sau khi xem điểm.
- Chỉ đo và ghi báo cáo trong bước này; giữ nguyên runtime v11/answer v12. Chưa chạy thêm batch hoặc chat đầy đủ.
