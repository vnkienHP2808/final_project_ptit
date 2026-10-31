# Rubric duyệt hỏi lại (bổ sung, không thay nhãn bộ vàng đã khóa)

`ambiguous_clarified` chỉ đếm trạng thái, không phải tỷ lệ hỏi đúng nội dung. Các lượt mới lưu `clarification_text` và danh sách `clarifications_pending_review`.

Với mỗi ca dev, người duyệt kiểm tra:

1. Câu hỏi gốc yêu cầu quy định chung hay kết luận áp dụng riêng? Dữ kiện được hỏi lại có thực sự làm đổi kết luận theo nguồn không?
2. Dữ kiện đã có trong câu hỏi, hồ sơ hoặc lịch sử do người dùng xác nhận chưa? Nếu đã có thì hỏi lại là thừa.
3. Câu hỏi bổ sung có đúng dữ kiện thiếu, ngắn, không kèm kết luận pháp lý không có nguồn không?
4. Khi trả lời có điều kiện cũng đáp ứng yêu cầu, ghi nhận riêng là phương án hợp lệ; không mặc nhiên coi hỏi lại là lỗi hoặc thưởng mọi lời từ chối.
5. Thiếu nguồn khác với thiếu dữ kiện: câu hỏi doanh thu không khắc phục việc kho không có điều luật cần tìm.

Ghi kết quả duyệt trong tệp riêng: question_id, quyết định (appropriate / unnecessary / wrong_fact / missing_evidence / needs_review), lý do, người duyệt, ngày và hash manifest. Không sửa `golden_qa.jsonl` hoặc test đã khóa theo kết quả prompt.

Ví dụ cần duyệt: gqa_030 có nhãn không yêu cầu hỏi lại nhưng đáp án chuẩn phụ thuộc phương pháp nộp thuế. Phải xét nguồn và đầu vào cụ thể trước khi gọi việc hỏi phương pháp là sai. Giữ nguyên benchmark gốc và báo thêm kết quả duyệt độc lập; không sửa nhãn để tăng điểm.

Đánh giá prompt trên cùng context/snapshot, rồi mới đo toàn graph. Sau khi tối ưu trên dev, dùng holdout mới để báo cáo khả năng khái quát; không tiếp tục gọi test đã phân tích là chưa được xem.
