# Cải thiện ý chính, câu nhiều ý và câu trả lời làm rõ

## Kết quả model thật

Bản cuối dùng **rewrite v13, answer v12, support v10**, giữ GPT-5 nano cho rewrite.
Cả **7 ca sai của lượt v11 đã khớp nhãn kỳ vọng** ở lượt v13.

| Tập đối chiếu | Rewrite v11 | Rewrite v12 | Rewrite v13 cuối |
| --- | --- | --- | --- |
| Cùng 23 câu đã đo trước | 16/23 | 21/23 | **22/23** |
| Bộ 24 câu, gồm câu doanh thu 2,5 tỷ | Không cùng batch 24 câu | 22/24 | **23/24** |
| Nhóm 12 câu diễn đạt khác | Chưa đo | 10/12 | **12/12** |

Hai lượt v13 không có lỗi contract/tham chiếu và không cần sửa JSON. Thời gian rewrite trung
bình theo trace là **1,878 giây/câu** cho bộ 24 và **1,713 giây/câu** cho nhóm 12.
Chỉ đo rewrite; không gọi RAG, DB, embedding, JEV hoặc generator trả lời.

Còn một ca hồi quy so với v11: `rr_amount_car` hỏi số tiền GTGT được khấu trừ, model trả
`calculation, rate` thay vì chỉ `calculation`. Có nhóm đúng nhưng thêm nhóm không được hỏi
vẫn bị tính **không đạt exact match**. Không đổi nhãn kỳ vọng hoặc bỏ qua ca này để báo 100%.
Không tự khẳng định bộ phân loại đã đạt nghiệm thu tổng thể.

[Bảng đối chiếu máy đọc được, cả bốn lượt và chi phí](verification/REQUEST_ROUTING_FOCUS_IMPROVEMENT_20261026.json).

## Phân tích và thay đổi

1. **Bối cảnh khác đầu ra được hỏi.** Model trước chọn các công việc có thể cần để giải quyết
   vấn đề (hồ sơ, mức thuế, công thức) như thể người dùng đã yêu cầu chúng. Prompt mới yêu cầu
   xét sản phẩm câu trả lời phải cung cấp, giữ mỗi yêu cầu rõ ràng và bỏ các bước suy ra chỉ
   vì có liên quan. Bổ sung đối chứng cân bằng giữa có/không, tính tiền, tính tỷ lệ thay đổi,
   mức luật định, hồ sơ và công thức. Không chứa đáp án pháp luật hoặc số thuế.
2. **Câu bổ sung dữ kiện không phải yêu cầu mới.** Tách bộ đọc lựa chọn loại hình đã có trong
   `business_type()` thành `explicit_business_type_choice()`, dùng chung cho quản lý dữ kiện
   và bước hiểu câu hỏi. Chỉ khi trợ lý đang hỏi đúng field, người dùng trả lời trọn một lựa
   chọn và còn yêu cầu nghiệp vụ đang chờ, code giữ câu hỏi gốc cùng dữ kiện mới.
   Không cấp source ID cho lựa chọn đó như một yêu cầu mới; không để query bị rút thành
   “Cho doanh nghiệp”. Câu hỏi mới đầy đủ hoặc câu không có field đang chờ không bị ép kế thừa.
3. **Câu nhiều ý.** Lượt v12 đầu còn bỏ ý thứ hai. V13 cấp ID riêng cho các vế phân cách bởi
   liên từ/dấu câu; giữ toàn bộ câu hỏi đang xử lý để hiểu bối cảnh. Không tách dấu phẩy nằm
   giữa chữ số như `2,5`. Mỗi mảnh là chuỗi nguyên văn người dùng; code không gán kind từ
   các dấu phân cách hoặc từ khóa. Model phải xét lần lượt các vế, chỉ chọn vế có yêu cầu.
   Vế chứa dữ kiện không tự thành một mục tiêu.
4. **Hỏi nơi/hạn khác hỏi nghĩa vụ có/không.** Prompt phân biệt “phải nộp ở đâu/khi nào” với
   “có phải nộp không”, giữ cả nơi nộp và thời hạn khi người dùng hỏi hai phần.

`rewrite_prompt()` dùng chung cho runtime và bộ đo để không lệch câu hỏi đang xử lý, source ID
hoặc ngữ cảnh làm rõ. Schema strict và tối đa một lần sửa JSON của bản trước được giữ;
không thêm một classifier, semantic verifier hoặc lần gọi model riêng. Prompt v11/v12 giữ
nguyên để đối chiếu; có thể replay chỉ định `--version`.

## Các ca cũ được xử lý ở lượt cuối

| ID | Vấn đề trước đây | Kết quả v13 |
| --- | --- | --- |
| rr_percentage_calculation | Tính phần trăm tăng bị nhầm mức thuế luật định | calculation |
| rr_eligibility_car | Hỏi được khấu trừ không nhưng chọn nhiều nhóm khác | eligibility |
| rr_docs_calc_context | Hỏi hồ sơ, chọn thêm cách tính từ bối cảnh | procedure |
| rr_calc_inventory | Hỏi công thức, chọn thêm hồ sơ | calculation |
| rr_eligibility_docs | Bỏ ý điều kiện trong câu hỏi điều kiện + hồ sơ | eligibility, procedure |
| rr_followup_rate | Câu trả lời loại hình bị coi là yêu cầu thủ tục | rate |
| rr_followup_amount | Mất câu hỏi ước tính tiền thuế đang chờ | calculation |

## Lượt đo và chi phí

Mỗi snapshot chạy một lần cho từng tập, giữ nguyên câu hỏi/nhãn giữa v12 và v13. Không chạy
lại riêng ca sai để chọn một kết quả thuận lợi. Nhóm 12 câu được cố định trước lượt v12;
sau khi đọc lỗi v12, nó cũng đã tham gia chẩn đoán để sửa v13, nên **cả hai tập hiện là dev**,
không phải holdout độc lập. Các con số trên không đo chất lượng câu trả lời thuế cuối cùng.

| Artifact | Khớp nhãn | Chi phí trace ghi nhận |
| --- | --- | --- |
| [v12 / 24 câu](verification/REQUEST_ROUTING_V12_LIVE_DEV_20261026_233523.json) | 22/24 | 0,00173349 USD |
| [v12 / 12 câu](verification/REQUEST_ROUTING_V12_LIVE_CHALLENGE_20261026_233622.json) | 10/12 | 0,00071206 USD |
| [v13 / 24 câu](verification/REQUEST_ROUTING_V13_LIVE_DEV_20261026_234038.json) | 23/24 | 0,00187319 USD |
| [v13 / 12 câu](verification/REQUEST_ROUTING_V13_LIVE_CHALLENGE_20261026_234038.json) | 12/12 | 0,00087519 USD |

Tổng bước sửa này: **0,00519393 USD**. Không có trace báo billing unknown trong bốn artifact.
Không gộp thêm lượt v11 trước đó vào chi phí bước này.

## Kiểm tra code và runtime

- Toàn bộ unit: **825 passed, 51,69 giây**; Ruff đạt.
- Test bảo toàn bộ đọc loại hình cũ, phân biệt lựa chọn dữ kiện với câu hỏi mới, giữ query
  đang chờ, loại ID chỉ trỏ vào câu trả lời field, tách vế nguyên văn, giữ số thập phân,
  cùng prompt/source ID giữa runtime và bộ đo, giữ nguyên kết quả sai khi replay để bộ đo
  không tự biến sai thành đạt. Test không được tính là điểm model thật.
- BE local nạp lại rewrite v13 cùng answer v12; embedding được warmup trước khi nhận chat.
- Giữ nguyên model, kho dữ liệu RAG và Java Platform. Không tạo nhánh hoặc commit.

Giới hạn còn lại: tính ổn định qua nhiều lượt, ca chọn thừa `rate` nói trên, kiểm tra độc lập
ngoài tập dev và chất lượng phản hồi đầu-cuối. Không dùng tỷ lệ nhóm có chứa nhãn đúng để
che nhãn thừa hoặc thay thế exact match.
