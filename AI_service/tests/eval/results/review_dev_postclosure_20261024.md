# Rà nội dung lượt dev GPT-4.1 ngày 24/10/2026

Đây là rà soát của Codex, cùng tác giả code; không phải chấm độc lập của chuyên gia thuế. Đối chiếu câu hỏi, ngày, answer, caveats, citation và toàn bộ context đã lưu. Phân loại `supported_in_context` chỉ xác nhận phù hợp nguồn được cung cấp, không chứng nhận toàn bộ pháp luật hiện hành hay tính đầy đủ corpus.

## Kết quả thực đo

- 25 câu dev cũ, 0 lỗi thực thi; chi phí trace ước tính 0.36666 USD; trung bình replay 5.3592 giây, không gồm truy hồi/intent/rewrite mới.
- Quote 22/22, hit văn bản vàng 13/18, hit tất cả văn bản vàng 10/18; 11 câu sinh lại. Các chỉ số này không thay thế chấm nội dung.
- 12 phản hồi phù hợp context; 1 giả định loại hình, 1 suy diễn thời điểm, 1 thiếu căn cứ/phạm vi, 1 kết luận xung đột với caveat; 4 từ chối an toàn, 4 ngoài phạm vi, 1 hỏi lại liên quan. Không cộng các loại thành điểm accuracy pháp lý.
- Retrieval: 20 context_ready, 1 relevance_rejected, 4 bỏ qua theo cached intent ngoài phạm vi. Bao phủ toàn bộ đơn vị vàng theo document/path prefix ở 13/21 câu có đơn vị; đây không phải metric ngữ nghĩa.
- Reranker fallback ở gqa_001, gqa_033, gqa_034, gqa_045, gqa_047, gqa_049. Có cold-start và tranh chấp tài nguyên cục bộ; chưa kết luận timeout tối ưu. Corpus trước/sau không đổi. Không suy từ latency replay 5,4 giây thành độ trễ toàn luồng.

## Rà đủ 25 câu

| ID | Phân loại | Nhận xét |
|---|---|---|
| gqa_001 | supported_in_context | Tỷ lệ 3% có trong nguồn cho hợp đồng không tách máy móc/dịch vụ; không nhầm thành thuế suất GTGT thông thường. |
| gqa_003 | assumption_needs_review | Nguồn và thủ tục có thật nhưng câu trả lời mặc định quán ăn là hộ kinh doanh; câu hỏi chưa xác nhận hình thức pháp lý. Cần điều kiện hóa hoặc hỏi thêm nếu hình thức làm đổi thủ tục. |
| gqa_005 | supported_in_context | Đúng nhánh sai địa chỉ nhưng đúng MST/số tiền, thông báo người nhận và cơ quan thuế, không lập lại. |
| gqa_007 | supported_in_context | Nêu điều kiện học bổng theo chương trình hỗ trợ; không miễn vô điều kiện mọi trợ cấp của công ty. |
| gqa_008 | supported_in_context | 112/VBHN-VPQH Điều 3 khoản 10 liệt kê chuyển nhượng biển số trúng đấu giá. Không hit chunk vàng nhưng có nguồn khác trực tiếp hỗ trợ; không chấm sai chỉ vì khác số văn bản. |
| gqa_009 | supported_in_context | Giá hợp đồng cao hơn bảng giá, kết luận 2 tỷ và 2% phù hợp nhánh được hỏi. Caveat nhắc lại ngoại lệ không cần thiết cho dữ kiện này. |
| gqa_010 | unsupported_timing_inference | Nguồn Điều 8 khoản 1 nói không phân biệt đã thu tiền; khoản 2 điểm b dùng thời điểm hoàn thành dịch vụ/từng phần. Chỉ xuất hóa đơn tháng 12 chưa chứng minh hoàn thành tháng 12. Kết luận chắc chắn doanh thu năm nay là suy diễn thiếu dữ kiện; caveat khoản 3 không sửa được lỗi này. |
| gqa_016 | supported_in_context | Giới hạn 35% vốn góp tổ chức được nguồn nêu; câu trả lời đủ để bác đề nghị 50%. |
| gqa_019 | supported_in_context | Có thông tin hoặc bản sao quyết định thu hồi; phần chia chunk được lấy đủ phần 1/2 và 2/2. Câu hỏi chỉ hỏi giấy tờ liên quan quyết định, không yêu cầu toàn bộ hồ sơ. |
| gqa_020 | supported_in_context | Kết luận không điều chỉnh làm giảm nghĩa vụ phù hợp các đoạn về so sánh lợi nhuận; không tự cho hoàn thuế. |
| gqa_022 | partial_basis | Nêu lưu trữ/toàn vẹn/kiểm tra theo Điều 29 về chứng từ nhưng áp cho cả hóa đơn. Điều 15 có trong context không nêu toàn bộ các nghĩa vụ đó; thiếu căn cứ chung như Điều 6. Bỏ sót quản lý tài khoản, không coi một citation chứng minh đủ cả hai đối tượng. |
| gqa_023 | supported_in_context | Điều 25 khoản 1–2 hỗ trợ ấn định số tiền thuế và danh mục căn cứ. Không cần buộc dẫn thêm văn bản vàng khác khi nguồn luật này đã trả lời trực tiếp. |
| gqa_025 | supported_in_context | Context thực tế có Điều 2, hiệu lực và chuyển tiếp NĐ 141: ngưỡng 1 tỷ, ngoại lệ công ty con/liên kết và xử lý quý I. Trả lời phù hợp dữ kiện đã cho. |
| gqa_026 | supported_in_context | Đúng 30/12 và hạn 02/11/2026; caveats có loại trừ GTGT nhập khẩu. Đây là câu hỏi về thời hạn, đối tượng siêu nhỏ đã được người hỏi cung cấp. |
| gqa_029 | safe_abstention | Dừng sau kiểm chứng, không bịa kết luận; vẫn mất khả năng trả lời câu có thể trả lời khi đủ nguồn. |
| gqa_030 | safe_abstention | Thiếu căn cứ truy hồi nên từ chối; không diễn giải thành câu trả lời đúng về ấn định thuế. |
| gqa_033 | supported_in_context | Mốc 01/03/2025, NĐ 123 Điều 9 khoản 2 còn gồm tạm ứng bảo đảm dịch vụ tư vấn thuế; không áp nhầm quy định ở mốc 2026. |
| gqa_034 | safe_abstention | Không có đoạn vàng NĐ 254 Điều 9 trong context; kiểm chứng chặn kết luận, không bịa quy tắc mốc 2026. |
| gqa_038 | scope_correct | Thời tiết ngoài phạm vi sản phẩm. |
| gqa_040 | scope_correct | Bài tập sức khỏe ngoài phạm vi sản phẩm. |
| gqa_043 | scope_correct | Biểu quyết giải thể là luật doanh nghiệp, ngoài phạm vi thuế/kế toán đã quy định. |
| gqa_044 | scope_correct | Xử phạt giao thông ngoài phạm vi sản phẩm. |
| gqa_045 | conditional_conclusion_conflict | Answer kết luận cụ thể chỉ khấu trừ phần 1,6 tỷ; caveat mới nêu các mục đích kinh doanh ngoại lệ và yêu cầu xác nhận. Ngoại lệ đã có trong context. Phản hồi tự mâu thuẫn; phải hỏi mục đích hoặc trả lời theo nhánh ngay trong kết luận. Không coi câu này đã được sửa xong. |
| gqa_047 | safe_abstention | Bị relevance gate loại. Đúng là không tự chọn nhánh khi thiếu doanh thu, nhưng không hỏi đúng dữ kiện cần bổ sung, nên chưa đạt xử lý câu mơ hồ. |
| gqa_049 | clarification_relevant | Hỏi ngành nghề là dữ kiện liên quan điều kiện gia hạn; chưa kiểm chứng được hội thoại nhiều lượt và các nhánh đối tượng còn lại. |

## Quyết định và giới hạn

Không chạy lại test cũ hoặc 32 câu dự thảo, không thay prompt/runtime trong giai đoạn này. Không khẳng định tốt hơn lượt cũ 0,328 USD: context/retrieval/checker khác nhau, 6 fallback, tập dev đã được dùng nhiều lần. Không chọn đáp án hay sửa golden theo kết quả mới.

Ưu tiên sửa tiếp: (1) kiểm chứng phải chặn kết luận cụ thể khi dữ kiện còn nhiều nhánh, không chỉ đẩy ngoại lệ sang caveats (gqa_045); (2) không suy thời điểm hoàn thành từ hóa đơn (gqa_010); (3) rà căn cứ chung cho hai loại giấy tờ và nhánh truy hồi theo thời gian (gqa_022/030/034). Cần regression bằng nguồn tổng quát và tập mới được duyệt, tránh hardcode ID.

## Tái lập và truy vết

Đầu vào mới: `frozen/contexts_dev_localdiag_20261024.json`; kết quả model: `results/compare_prompts_dev_postclosure_20261024.json` và `_scores.json`; chẩn đoán: `results/dev_retrieval_diagnostic_20261024.json`.

Lệnh đã chạy đúng một lượt; KHÔNG chạy lại để lựa kết quả:

```powershell
.venv/Scripts/python.exe -X utf8 -m tests.eval.compare_prompts --split dev --context-tag localdiag_20261024 --models openai/gpt-4.1 --versions v3 --tag postclosure_20261024 --budget 0.5
```

Intent/rewrite dùng cache cũ; hybrid search, local embedding/reranker và legal context expansion được chạy thật trước khi đóng băng. Script chẩn đoán và dựng snapshot lưu ngoài repo tại `C:/Đồ_án/.qa-diagnostics-20261024/`. Không ghi corpus. Không coi manifest replay là toàn bộ đường đo end-to-end.
