# Các lượt đo để anh xem sau khi hoàn tất code

**Hiện dừng toàn bộ gọi API trả phí theo yêu cầu của anh. Các lệnh dưới đây CHƯA chạy.**

Ưu tiên hiện hành: dựng khung FE thử riêng cho AI bằng mock/phát lại output, chuẩn bị adapter API thật.
Các việc đo/tái sử dụng/tối ưu/báo cáo dưới đây đã hoãn vào backlog EVAL/PERF/REPORT tại
`AI_service/docs/AI_TEST_UI_PLAN.md`. Dự toán một cặp chạy mới không đồng nghĩa phải chạy lại toàn bộ;
kiểm tra khả năng tái sử dụng trước khi chốt ngân sách. UI không tự bật API trả phí.

Code JEV đã chuyển sang OpenRouter, dùng OPENROUTER_API_KEY có sẵn, base URL `https://openrouter.ai/api`, pin `jev-1.14`. Không cần tài khoản/khóa TypeSafe khác. RAGAS nằm ngoài runtime chat, chỉ chạy trong CLI đánh giá. Nguồn/giá được kiểm tra tại [hướng dẫn OpenRouter](https://openrouter.ai/blog/insights/what-is-jev/) và [model card](https://openrouter.ai/typesafe/jev-1.14).

## Phân biệt xong code và xong thực nghiệm

| Phần | Đã kiểm chứng bằng code/mock/local | Còn phải đo khi anh chọn |
|---|---|---|
| Gateway | SDK gửi đúng `/api/v1/systemone`, cùng khóa OpenRouter, model pin; đọc usage.cost, không lộ khóa | Đã có một smoke nhỏ trước yêu cầu dừng; chưa có benchmark |
| JEV trong chat | Route/thiếu dữ kiện, batch rerank, verify, retry/HITL và error path; mặc định tắt | Chất lượng quyết định trên bộ thuế |
| Baseline và JEV | `--mode baseline|jev --split all` lấy đủ 50 câu; lưu raw/ranked/expanded, trace, fingerprint corpus | Một lượt mỗi mode với cùng source/corpus/prompt/model |
| RAGAS | Chấm ngoại tuyến, dùng cùng Gemini/prompt/output cap, kiểm đủ claim ID; resume giữ verdict thành công/lịch sử lỗi | Điểm Faithfulness và Answer Relevancy thực tế |
| Báo cáo đối chứng | Chặn source/dataset/corpus/model/prompt khác nhau hoặc RAGAS thiếu | Bảng số liệu chỉ xuất khi hai mode có kết quả đầy đủ |

Kết quả mock không chứng minh nội dung thuế đã đúng. Các ca lỗi nội dung còn lại của baseline, gồm 022/045, chưa được tuyên bố khỏi lỗi. Không mặc định JEV chắc chắn cải thiện.

## Lượt chính đề xuất: đúng một đối chứng đủ 50 câu

Hai mode sử dụng cùng bản code đã khóa trong `paired_protocol_offline_fixes_final_20261024.json`, chỉ khác cờ JEV. Bản này bổ sung policy theo ngày, guard thiếu dữ kiện và sửa truy hồi; protocol trước giữ lịch sử. Bộ 50 đã dùng trước đây nên kết quả là đối chứng mô tả, không phải holdout mới. Giữ nguyên cả lỗi, không chạy lại để chọn kết quả.

Kiểm chứng miễn phí sau audit đã hoàn tất trong [báo cáo sửa offline](OFFLINE_FIXES_REPORT_20261024.md): 554 test đạt, hai ca truy hồi mục tiêu có nguồn, replay chặn003/045. Chưa có LLM/RAGAS/JEV mới; CPU hiện chậm khoảng21–28s riêng rerank. Các ước lượng chi phí phía dưới vẫn dựa trên lượt cũ, không phải số đo sau thay đổi.

| Hạng mục trả phí | Ước lượng từ lượt đã đo | Ngưỡng dừng trước câu kế tiếp đề xuất |
|---|---|---|
| Baseline RAG, 50 câu | ~0,71 USD (từ 0,355 USD/25 câu) | 0,90 USD |
| Gemini Pro chấm baseline | ~1,43 USD nếu khoảng 26 câu được trả lời | 1,60 USD |
| RAG+JEV, 50 câu | Thành phần trả lời có thể gần baseline; thêm phí JEV | 1,10 USD cho graph, gồm JEV |
| Cùng Gemini Pro chấm JEV | Phụ thuộc số câu trả lời, khoảng 1,43 USD nếu 26 câu | 1,60 USD |

Ước lượng LLM+RAGAS khoảng **4,3 USD cộng phần JEV**, không cam kết giá thực tế. JEV tính theo usage.cost; mức kiểm tra hiện tại 0,042 USD/1M input, output miễn phí. Ngưỡng dừng không phải trần hóa đơn tuyệt đối vì chỉ dừng trước câu tiếp theo. Có lỗi provider hoặc chưa biết phí thì dừng ngay và giữ checkpoint, tránh gọi dồn.

**Không cần trả tiền chấm nốt 7 câu của đợt dev 25 cũ rồi lại đo cả 50.** Có thể giữ đợt cũ làm lịch sử và thực hiện một cặp 50 câu mới với protocol đồng nhất. Tùy chọn chấm tiếp 7 câu cũ chỉ cần nếu anh muốn hoàn tất riêng hồ sơ cũ; dự trù thêm khoảng 0,38 USD, không phải bước bắt buộc trước đối chứng chính.

```powershell
# CHƯA CHẠY — chỉ thực hiện sau khi anh chọn lượt đo và bổ sung ngân sách.
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_eval --mode baseline --split all --model openai/gpt-4.1 --tag paired50_baseline_or14_v1 --budget 0.9 --ragas --judge-model google/gemini-2.5-pro --judge-budget 1.6
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_eval --mode jev --split all --model openai/gpt-4.1 --tag paired50_jev_or14_v1 --budget 1.1 --ragas --judge-model google/gemini-2.5-pro --judge-budget 1.6
```

RAGAS đọc đúng context đã dùng khi trả lời, không truy hồi lại luật lúc chấm. Câu từ chối/hỏi lại/lỗi được đếm riêng; không dùng mean faithfulness để che việc từ chối quá nhiều. Báo cáo gồm Recall@5 Điều/chunk, MRR@5, hit văn bản, quote, độ trễ, phí, RAGAS và số lượng từng trạng thái.

## Tiếp tục phần chấm sau sự cố — tùy chọn, không phát sinh lại câu trả lời

Lệnh chỉ đọc source đã lưu, giữ sáu verdict thành công và failure history; từ chối đổi judge/prompt/source, ghi sang output mới. Tùy chọn này không gộp đợt 25 cũ thành bộ đối chứng 50.

```powershell
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_eval --judge-source tests/eval/results/baseline_closeout_dev_20261024.json --judge-output tests/eval/results/baseline_closeout_ragas_continued_20261024.json --resume-judge-from tests/eval/results/baseline_closeout_ragas_dev_20261024.json --judge-model google/gemini-2.5-pro --judge-budget 0.5
```

## Xuất bảng sau khi có đủ hai lượt — miễn phí

```powershell
.venv/Scripts/python.exe -X utf8 -m tests.eval.paired_report --baseline tests/eval/results/compare_generators_all_paired50_baseline_or14_v1.json --jev tests/eval/results/compare_generators_all_paired50_jev_or14_v1.json --baseline-judge tests/eval/results/compare_generators_all_paired50_baseline_or14_v1_ragas.json --jev-judge tests/eval/results/compare_generators_all_paired50_jev_or14_v1_ragas.json --output tests/eval/artifacts/PAIRED50_OR14_REPORT.md
```

Những file paired50 chưa tồn tại vì chưa thực hiện đo. Không điền số giả để hoàn tất báo cáo. Sau khi có kết quả mới đánh giá được JEV giúp hay làm giảm chất lượng; kiến trúc code hoặc số test không thay thế phép đo đó.
