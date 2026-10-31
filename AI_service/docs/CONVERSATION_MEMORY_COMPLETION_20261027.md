# Hội thoại nối tiếp: triển khai và đối chiếu ngày 27/10/2026

Cập nhật tiếp theo về tách yêu cầu, kiểm tra đủ ý và các lượt live chưa đạt: [CONVERSATION_COVERAGE_REVIEW_20261027.md](CONVERSATION_COVERAGE_REVIEW_20261027.md).

## Phần đã triển khai

- Rewrite v16 phân biệt yêu cầu mới, hỏi tiếp, trả lời làm rõ, sửa dữ kiện, tóm tắt và tham chiếu mơ hồ ngay trong lần gọi rewrite hiện có. Mỗi liên hệ phải trỏ đúng ID lượt người dùng; ID bịa hoặc ID lời trợ lý bị từ chối ở schema.
- Dữ kiện có quote nguyên văn, nguồn lượt, kỳ, trạng thái người dùng báo cáo/giả định. Sửa dữ kiện giữ dấu vết superseded; kỳ khác nhau không được ghi đè nhau. Dữ kiện đã sửa không thể được phục hồi từ câu cũ.
- Snapshot hội thoại được lưu cùng message trong `chat_messages.conversation_state` qua migration `0006`; không đưa metadata nội bộ này vào response công khai. Lịch sử mang ID và tham chiếu citation, không dùng câu trả lời cũ làm nguồn luật.
- Chọn nguồn từ các lượt liên quan, nạp lại passage/children từ DB với cùng bộ lọc trạng thái, ngày hiệu lực và model embedding. Tối đa 6 nguồn được đưa vào pool trước rerank; tổng pool không vượt giới hạn cũ. Tái sử dụng vector truy vấn hiện tại, không thêm lần embedding riêng cho nguồn nhớ lại.
- Generator và checker được cung cấp câu hỏi đã phân giải, dữ kiện được chọn và đầu ra được hỏi. Ngày áp dụng chỉ kế thừa từ lượt được xác định rõ; ngày mới do người dùng cung cấp được ưu tiên.
- Trace ghi quyết định hội thoại, dữ kiện được dùng, ID nguồn được đề nghị, truy vấn đầy đủ, trạng thái generator và lý do validation thất bại.
- Sửa hai lỗi có bằng chứng từ live trace: hỏi `missing_field=details` cho câu chỉ cần phương pháp; checker đặt nguyên câu vào trường nhãn nguồn. Lỗi schema được sửa trong ngân sách repair hiện có, không nới tiêu chuẩn hỗ trợ của nguồn.

Local bật `TAX_QA_CONVERSATION_MEMORY_ENABLED=true`; mặc định ở `.env.example` vẫn false. Prompt thực tế: rewrite v16, answer v15, support v14. Mô hình trả lời GPT-4.1, rewrite/checker Gemini, JEV giữ nguyên. Migration local đã lên 0006. Khởi động bằng `scripts/restart_statement_backend.ps1`; `-Legacy` tắt cả memory và statement grounding trong tiến trình đó.

## Kiểm thử và phạm vi đo

- 894 kiểm thử qua: toàn bộ unit suite tại thời điểm đó và 6 kiểm thử tích hợp về hội thoại/lưu trữ. Kết quả `894 passed in 194.24s`.
- Sau khi bổ sung chặn lỗi trích xuất công thức và cờ cần chuyên gia: 57 kiểm thử liên quan qua (`57 passed in 3.79s`). Không cộng hai số này vì có kiểm thử trùng nhau.
- Kiểm thử DB xác nhận snapshot tồn tại qua kết nối mới; nguồn hết hiệu lực, nguồn chưa hiệu lực, nguồn superseded và vector sai model đều bị loại. Nguồn bị người dùng đánh giá sai không được lấy lại từ lịch sử gần nhất.
- Các lượt live là **replay có lịch sử đã lưu**: tạo phiên test riêng, nạp các trao đổi cũ từ artifact baseline, chỉ gọi model cho lượt đích. Không phải chạy mới lại toàn bộ 10 câu. Không đếm phần seed lịch sử là lượt gọi model mới.
- Các fixture giữ cùng company_context với baseline, bao gồm giả định phương pháp khấu trừ GTGT. Do đó chúng không chứng minh bot tự hỏi đúng phương pháp khi người dùng chưa cung cấp.

## Kết quả nội dung và giới hạn

- Câu 9 đã phân giải đúng chủ đề TNDN; trace cho thấy quay lại được nguồn Điều 11/12 thay vì chỉ tìm “công thức ước tính” chung chung. Có truy vấn bổ sung tìm biến đầu vào.
- Câu 3 chọn đúng hai lượt về địa điểm/chi nhánh và trả lời được, nhưng còn thiếu phần kê khai thuế. Chưa đạt yêu cầu trả lời đủ mọi vế.
- Câu 10 được nhận diện là summary nhưng chọn khá nhiều lượt lịch sử. Cần tiếp tục đánh giá chọn phạm vi và độ bao phủ; không coi `answered` là đã chấm đúng/đủ.
- Đã đính chính báo cáo baseline: 9 câu answered, 1 insufficient_evidence, cộng một lần lỗi verifier được gửi lại. Nhãn complete của runner chỉ nói đã thực hiện đủ các lượt được chọn.

## Phát hiện về chất lượng nguồn công thức

Khi kiểm tra bằng mắt câu 9, phát hiện một dòng bảng trong dữ liệu đã mất ngoặc nhóm phép tính. Quote khớp DB nhưng vẫn có thể dẫn tới công thức sai. PDF gốc 67/2025/QH15 trang 7 và PDF 113/VBHN-VPQH trang 8 đều thể hiện ngoặc bao quanh nhóm sau dấu trừ.

- Artifact `CONVERSATION_V16_FINAL_T9_20261027.json` đã trả answered nhưng có công thức sai do dòng trích xuất này; **không sử dụng nó làm đáp án mẫu đạt chất lượng**.
- Lượt `CONVERSATION_V16_SAFE_T9_20261027.json` đã loại dòng mất ngoặc, nhưng vẫn có lỗi đổi tên đại lượng ở vế trái; đã thêm guard dựa vào chính quote của công thức. **Không dùng lượt này làm đáp án chuẩn**.
- Runtime loại riêng dòng đã đối chiếu bằng SHA-256, giữ các đoạn còn lại và nêu giới hạn nguồn. Không chèn công thức tự sửa vào quote và không sửa dữ liệu đã được trích dẫn trong DB.
- Cần phục hồi cấu trúc bảng trong quy trình nhập liệu và tạo phiên bản nguồn đã sửa có kiểm toán để khôi phục đầy đủ công thức này. Việc đó là hạng mục dữ liệu còn lại, không phải lỗi nhớ ngữ cảnh.
- Lượt `CONVERSATION_V16_CLOSEOUT_T9_20261027.json` trả lời được phần phương pháp, giữ đúng “thu nhập chịu thuế” trong công thức còn có nguồn. Trace ghi lần guard phát hiện đổi tên đại lượng và generator sửa lại. Thời gian 17,557 giây; chưa đủ để làm hướng dẫn tính thuế hoàn chỉnh vì công thức bị loại vẫn chưa được phục hồi.
- Sau lượt trên, thêm xử lý xác định bằng code: có source_integrity_warnings thì confidence tối đa 0,3, needs_expert=true và citation_check.source_integrity_review_required=true. Đã kiểm thử offline; không gọi model lại chỉ để kiểm tra việc đặt các field này. Response đã lưu của lượt CLOSEOUT phản ánh thời điểm trước khi thêm giới hạn field, không sửa lại lịch sử.

Hồ sơ đối chiếu: [formula_extraction_review_20261027.json](verification/legal_sources_20261027/formula_extraction_review_20261027.json), ảnh `formula-67-page7.png` và `formula-113-page8.png` trong cùng thư mục. Nguồn chính thức: [Luật 67/2025/QH15](https://chinhphu.vn/?docid=214607&pageid=27160), [113/VBHN-VPQH](https://chinhphu.vn/?classid=0&docid=218265&pageid=27160).

## Trace để đối chiếu

- Baseline: `verification/MULTITURN_ACCOUNTING_CHAT_20261027.json`.
- Lần đầu v16 câu 9: `verification/CONVERSATION_V16_REPLAY_T9_20261027.json`.
- Lượt tìm nguyên nhân: `verification/CONVERSATION_V16_T9_DIAGNOSTIC_20261027.json`.
- Câu 3 và 10: `verification/CONVERSATION_V16_FINAL_T3_20261027.json`, `verification/CONVERSATION_V16_FINAL_T10_20261027.json`.
- Hai lượt câu 9 có hạn chế nội dung nêu trên được giữ nguyên để điều tra, không xóa hoặc ghi đè.

Runner `scripts/run_multiturn_chat.py` hỗ trợ `--seed-from`, `--start-at`, `--end-at` và output mới; mỗi artifact mới ghi hash scenario/source và phiên bản prompt để tái lập. Các trace lưu request/response, node, model, tokens và chi phí ghi nhận; không lưu khóa API.

Tổng chi phí trace ghi nhận cho 7 lượt live mới, gồm cả lần lỗi/chẩn đoán: **0,211471262 USD**. Không bao gồm lượt baseline 10 câu trước đó. Tổng hợp máy đọc được: [CONVERSATION_MEMORY_COMPLETION_20261027.json](verification/CONVERSATION_MEMORY_COMPLETION_20261027.json).
