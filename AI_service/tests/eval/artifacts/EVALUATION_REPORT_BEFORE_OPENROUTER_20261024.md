# Bản lưu lịch sử trước sửa gateway OpenRouter

Các yêu cầu khóa TypeSafe riêng bên dưới đã được đính chính trong báo cáo hiện hành.

# Báo cáo baseline RAG và trạng thái đối chứng JEV — 24/10/2026

## Trạng thái nghiệm thu theo Jev&Ragas.md

- Giai đoạn 3: đã cố định source/corpus và chạy baseline 25 câu dev; RAGAS **chưa đủ**, mới chấm thành công 6/13 câu đủ điều kiện, 7 lượt lỗi provider. Không đánh dấu giai đoạn 3 hoàn tất.
- Giai đoạn 4: đã viết phần tích hợp JEV, cờ bật/tắt và test mock; **chưa gọi JEV thật, chưa chạy ablation** vì chưa có tài khoản/khóa TypeSafe. Đây là phần code chuẩn bị trong lúc xử lý điều kiện bên ngoài, không phải kết quả thực nghiệm.
- Giai đoạn 5: chưa commit/push/PR; chưa có đủ số liệu để hoàn tất báo cáo đối chứng.

## Baseline thực đo

Chạy graph thật, gồm intent/rewrite, embedding và reranker cục bộ, retrieval theo ngày, answer v4 và checker v5. Model trả lời GPT-4.1, không fallback ở answer. Các route khác giữ cấu hình. 25 câu dev đã được dùng nhiều lần; không phải test độc lập. Không chạy test cũ hoặc bộ 32 câu dự thảo. Không sửa prompt/thuật toán hoặc chạy lại câu sau khi xem output.

Source trước JEV lưu tại `C:/Đồ_án/.phase3-closeout-20261024/baseline_source.zip`, package versions ở `baseline_packages.json`; manifest, script hash, corpus fingerprint, raw/ranked/expanded, trace và toàn bộ output trong `results/baseline_closeout_dev_20261024.json`. Source và corpus trước/sau lượt baseline không đổi.

| Chỉ số | Số đo |
|---|---:|
| Câu đã chạy | 25/25 |
| Trả lời / hỏi lại / thiếu căn cứ / ngoài phạm vi / lỗi | 13 / 1 / 5 / 5 / 1 |
| Quote khớp nguồn | 20/20 |
| Hit văn bản vàng ở câu trả lời | 10/18 |
| Hit tất cả văn bản vàng | 6/18 |
| Độ trễ trung bình graph | 14,3367 giây |
| Độ trễ lớn nhất | 55,0255 giây |
| Chi phí ghi nhận trong trace | 0,35499126 USD |

Độ trễ bao gồm cold-start cục bộ của câu đầu, không gồm HTTP và lưu phiên chat. Câu đầu hết hạn; 016 bị từ chối nhầm sau lỗi/reroute provider intent; 009 hỏi thiếu dữ kiện quá chung. 010 không còn xuất bản kết luận thiếu căn cứ trong lượt này nhưng chuyển thành thiếu bằng chứng. 022 vẫn tổng hợp nghĩa vụ vượt căn cứ được dẫn. 045 vẫn chốt giới hạn khấu trừ cho tình huống cụ thể dù mục đích dùng xe chưa được xác nhận; nhắc ngoại lệ trong answer/caveat chưa giải quyết được nhánh. 049 có trả lời theo điều kiện, nên trạng thái không hỏi lại chưa tự chứng minh sai nội dung. Không kết luận bản mới tốt hơn từ các chỉ số này.

## Truy hồi trên nhãn dev cũ

Tính trên 18 câu dự kiến có đáp án, top 5 trước mở rộng cha. Nhãn cũ có căn cứ chưa đầy đủ/hết hiệu lực; đây là chỉ số khớp nhãn, không phải độ chính xác pháp lý.

| Chỉ số | Trung bình | CI 95% |
|---|---:|---|
| Recall văn bản@5 | 0,6944 | 0,5278–0,8611 |
| Recall văn bản + Điều@5 | 0,6389 | 0,4444–0,8056 |
| Recall chunk chính xác@5 | 0,5833 | 0,3611–0,7778 |
| MRR chunk@5 | 0,5509 | 0,3287–0,7593 |
| Đủ tất cả văn bản đa nguồn@5 | 0,50 (4 câu) | 0,00–1,00 |

20/20 đoạn ranked thuộc 4 câu thời gian đều phù hợp trạng thái/ngày trong metadata DB. Không gọi đó là 100% đúng luật: audit metadata không thẩm định hiệu lực thực tế, không bổ sung quan hệ pháp luật còn thiếu. Không chọn lại ngưỡng theo lượt này.

## RAGAS-style: mới có một phần

Thực hiện thuật toán tách nhận định → xác minh từng ID và tạo ba câu hỏi ngược để tính cosine; không dùng package `ragas`. Judge Gemini 2.5 Pro khác model trả lời. Chấm cả answer/caveats dựa trên toàn bộ context đã lưu, ngày và dữ kiện người dùng; không tra nguồn mới sau khi trả lời. Refusal/error/clarification được ghi riêng, không đưa vào mean faithfulness.

- Thành công **6/13** câu answered có citation; 7 lượt lỗi provider, log có HTTP 402 `in_flight_budget_exhausted`. Tại thời điểm kiểm tra, tài khoản OpenRouter còn khoảng 0,149 USD; dừng gọi thêm model trả phí.
- Trên đúng 6 câu đã chấm: faithfulness 1,00; answer relevancy 0,7959 (CI 0,7564–0,8313). Đây là nhóm đầu bộ, phần lớn câu trực tiếp; **không đại diện 13 câu trả lời hoặc cả 25 câu**.
- 7 ID chưa chấm thành công: 022, 023, 026, 029, 033, 045, 049. Những lỗi nội dung khó nằm trong nhóm này; không được dùng mean của 6 câu để che phần chưa đo.
- Chi phí trace judge gồm cả phần gọi thành công trước khi lỗi: **0,366365 USD**. Tổng phát sinh baseline + judge: **0,72135626 USD**, chưa đối soát hóa đơn.
- File raw judge có `complete=true` nghĩa là đã xử lý hết các ID kể cả failure; `baseline_closeout_summary_20261024.json` ghi rõ `quality_evaluation_complete=false`. Không chạy lại 6 câu đã chấm khi tiếp tục phần thiếu; giữ lịch sử failure.

## Đối chứng baseline và RAG + JEV

| Mục | Baseline dev hiện tại | RAG + JEV |
|---|---|---|
| Graph / câu trả lời | Đã ghi 25 câu, gồm lỗi | Chưa chạy thật |
| RAGAS | 6/13 câu đủ điều kiện, chưa đủ | Chưa chạy |
| Chi phí JEV / tác động chất lượng | Không áp dụng | Chưa đo |

JEV code dùng [SDK TypeSafe chính thức](https://docs.typesafe.ai/sdk/python), pin `typesafe-sdk==0.7.5`, model cấu hình `jev-1.13.0` chưa xác minh quyền truy cập tài khoản. Adapter cô lập trong infrastructure; baseline tắt mặc định và không gọi SDK. `Choice` dùng cho intent/loại thuế/trường thiếu/căn cứ; `Noul` cho phạm vi, thiếu dữ kiện và từng nhận định; một batch `Score` chấm tối đa 15 candidate theo bốn mức 0–3, lọc dưới 1,2 và giữ cosine cho relevance gate.

Route chạy trước retrieval cho intent và sau retrieval để quyết định hỏi lại từ căn cứ đã có, tránh lấy một dự đoán thiếu dữ kiện không có nguồn để chặn ngay. Kiểm quote, hiệu lực và semantic checker v5 vẫn giữ; JEV là chốt kiểm chứng bổ sung. Một retry có thể sửa; còn sai thì giữ lại kết luận để chuyên gia xem. Lỗi JEV/timeout không âm thầm chuyển thành baseline và không được tính như thành công.

**447 test đạt (392 unit, 55 integration), không skip, 84,39 giây**; 36 test mới dùng mock provider, có kiểm real SDK primitives/response types và timeout, không có request TypeSafe thật. Ruff, diff-check, `uv lock --check` đạt. Test không chứng minh chất lượng JEV hay hiệu chỉnh ngưỡng trên tiếng Việt. `TraceEvent.cost_known=false` khi TypeSafe chỉ cung cấp token: tổng chi phí JEV phải để chưa biết, không báo 0 USD. Budget trong runner chỉ cộng thành phần chi phí LLM đã biết, không phải trần hóa đơn tổng cho JEV.

## Lệnh và điều kiện tiếp tục

Các lệnh trả phí bên dưới chỉ dùng sau khi có credit/khóa và chốt protocol; **chưa chạy** trong đợt này. So sánh trên dev đã dùng chỉ là thực nghiệm mô tả. Cả hai mode phải có cùng source/corpus/model/prompt và tag riêng; không sửa giữa hai nhánh hoặc chọn lại đầu ra. Bộ 32 câu mới vẫn draft, cần duyệt trước khi coi là holdout độc lập.

```powershell
# Optional SDK installation; do not uv sync over the separately installed GPU torch.
uv pip install --python .venv/Scripts/python.exe "typesafe-sdk==0.7.5"
# Configure TYPESAFE_API_KEY locally; never paste it into chat or commit .env.
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_eval --mode baseline --split dev --model openai/gpt-4.1 --tag paired_baseline_v1 --budget 0.5
.venv/Scripts/python.exe -X utf8 -m tests.eval.run_eval --mode jev --split dev --model openai/gpt-4.1 --tag paired_jev_v1 --budget 0.5
# run_holdout and holdout_gate also accept --mode, using separately bound reviewed locks.
```

Lệnh đã dùng cho số đo baseline/RAGAS lần này nằm ngoài repo, hash lưu trong các JSON:

```powershell
$env:PYTHONPATH=(Get-Location).Path
.venv/Scripts/python.exe -X utf8 C:/Đồ_án/.phase3-closeout-20261024/run_baseline.py
.venv/Scripts/python.exe -X utf8 C:/Đồ_án/.phase3-closeout-20261024/judge_baseline.py
```

Các script dùng output mới và từ chối ghi đè; đây là truy vết, không phải chỉ dẫn chạy lại để chọn kết quả. Các tệp golden/frozen/results/prompt có trước (127 tệp) giữ nguyên. Không ghi corpus `ai`, không đổi schema/ERP/backend/frontend, chưa commit/push. Nguồn baseline trước tích hợp được giữ trong archive, không giả dùng source JEV hiện tại để tái tạo bản trước đó.
