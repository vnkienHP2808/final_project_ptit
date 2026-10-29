# Kết quả chạy hội thoại kế toán nhiều lượt — 27/10/2026

## Kết quả

- Phiên: `multiturn-46e0d307-5d71-41bf-973e-8b94530991a9`; cả 10 câu được gửi lần lượt trong cùng một `session_id`.
- Có 9 câu `answered`, 1 câu `insufficient_evidence` và 1 lần lỗi verifier ở câu 3. Câu 3 được gửi lại trong cùng phiên và trả lời được; log giữ cả lần lỗi lẫn lần chạy lại. Không coi `insufficient_evidence` là trả lời thành công.
- Độ trễ trung bình của 10 lượt không có lỗi kỹ thuật (bao gồm câu thiếu căn cứ): **14,70 giây**.
- Chi phí ước tính ghi trong trace cho cả 11 lần chat: **$0,327431**. Đây là số hệ thống ghi nhận, không phải hóa đơn cuối của nhà cung cấp.
- Ngữ cảnh gửi kèm: doanh nghiệp bán lẻ thực phẩm/hàng tiêu dùng, phương pháp khấu trừ GTGT. Lưu ý phương pháp khấu trừ là giả định của bộ kịch bản; người dùng chưa nói điều này trong lời thoại.
- Không truyền `as_of_date`; BE dùng ngày mặc định.

## Nhận xét về hội thoại

1. **Nhớ ngữ cảnh được một phần.** Câu 7 hiểu “năm nay” dựa trên câu 6. Câu 10 hỏi các việc trước khi mở địa điểm, không phải toàn bộ mọi chủ đề trong phiên. Đối chiếu trace sau đó thấy bản nháp có nhắc hóa đơn nhưng gắn sai nguồn về đăng ký địa điểm nên checker loại; chưa thể quy lỗi này hoàn toàn cho mất trí nhớ.
2. **Câu 3 gặp lỗi verifier thật.** Trace đầu có `verification_unavailable`; log BE ghi Gemini trả verdict `supported` không khớp danh sách claim bị đánh dấu không hỗ trợ. Gửi lại câu này trong cùng phiên thì thành công sau 14,44 giây.
3. **Câu 9 bị chặn quá mức.** Trạng thái `insufficient_evidence` dù câu 8 vừa nêu công thức tính TNDN và câu 9 hỏi tiếp công thức ước tính cùng các số liệu cần có. Đây là ca ưu tiên cho xử lý hội thoại nhiều lượt và truy xuất căn cứ từ lượt trước.
4. **Một số câu trả lời chưa phủ hết câu hỏi.** Câu 3 trả lời về hóa đơn nhưng chưa trả lời phần kê khai thuế. Câu 1 lặp lại thành phần hồ sơ theo cách ít giá trị. `status=answered` chưa đủ để kết luận nội dung tốt.
5. Câu 4, 5 và 10 có dẫn căn cứ, nhưng chưa được rà soát pháp lý độc lập từng điều kiện; chưa coi lượt chạy này là chứng nhận độ chính xác pháp luật.

## Trace ID theo lượt

| Lượt | Kết quả | Trace ID |
|---|---|---|
| 1 — Mở địa điểm | answered | `cc2a97a3-b3d6-4f8f-8ef2-7a654f9810c0` |
| 2 — Chi nhánh hay địa điểm | answered | `55582b41-54a6-4df5-bce1-e23976ba7ebb` |
| 3 — Lỗi verifier lần đầu | verification_unavailable | `300c12ee-10bd-4857-820b-5298113967f6` |
| 3 — Gửi lại | answered | `bc05df91-4980-416f-b8c2-30cab72737be` |
| 4 — GTGT đầu vào chưa thanh toán | answered | `d891739c-b5ff-4c17-9f53-05dc46fe235e` |
| 5 — Hàng hư hỏng, hết hạn | answered | `84b330d1-436f-47d8-836e-e001d43f7fff` |
| 6 — Thuế suất với doanh thu 30 tỷ | answered | `cdd96908-fb16-4c5d-95ec-9aeffb9edcfc` |
| 7 — Doanh thu năm nay tăng | answered | `4067c376-dc4c-4674-8327-9b6fe3ad7259` |
| 8 — Công thức tính TNDN | answered | `0148c012-b530-4cbc-af0d-59b033a50ace` |
| 9 — Ước tính khi thiếu lợi nhuận | insufficient_evidence | `c5e56f99-a1e5-42f8-88d4-7628d5a2b0ce` |
| 10 — Tóm tắt phiên | answered | `5d3c9b44-72b0-494c-a30f-00b0e94b6a4d` |

## File để xem và tái chạy

- [Trace JSON đầy đủ](C:/Đồ_án/final_project_ptit/AI_service/docs/verification/MULTITURN_ACCOUNTING_CHAT_20261027.json): request/response từng lượt, trace ID, node pipeline, model và phiên bản prompt, token, thời gian, chi phí ước tính, input/output excerpt. File giữ cả lỗi lần đầu và lần gửi lại câu 3.
- [Bộ kịch bản](C:/Đồ_án/final_project_ptit/AI_service/tests/eval/accounting_multiturn.v1.json).
- [Runner](C:/Đồ_án/final_project_ptit/AI_service/scripts/run_multiturn_chat.py). Chạy phiên mới với output mới:

  ```powershell
  .\.venv\Scripts\python.exe -X utf8 scripts/run_multiturn_chat.py --output docs/verification/MULTITURN_ACCOUNTING_CHAT_<ngay_gio>.json
  ```

  Tiếp tục một artifact sau lỗi, giữ nguyên `session_id`: thêm `--resume --start-at <lượt>`. Runner chỉ ghi nối và không xóa lần lỗi cũ.

## Việc nên cải thiện tiếp

- Giữ căn cứ và dữ kiện từ câu trước để trả lời follow-up như câu 9.
- Làm verifier chịu được verdict schema sai mà không biến câu hỏi thành lỗi toàn luồng; trace phải thể hiện rõ lần sửa/retry.
- Khi người dùng yêu cầu tóm tắt, chọn các lượt thuộc đúng phạm vi họ yêu cầu và lấy lại căn cứ phù hợp cho các ý đó.
- Chấm độ bao phủ từng ý trong câu ghép: hồ sơ, hóa đơn, kê khai, điều kiện khấu trừ, công thức và số liệu đầu vào.
