# Hoàn tất ba việc sau audit — 24/10/2026

Đã sửa code và kiểm chứng cục bộ: chấm reference theo ngày, truy hồi hai ca 030/034,
và chặn hai kiểu kết luận áp cho người hỏi khi thiếu dữ kiện. **0 API trả phí, 0 USD.**
Chưa có câu trả lời LLM mới hoặc phép đối chứng JEV mới.

## Dữ liệu được giữ

Không chunk lại, ingest, sửa metadata, hiệu lực, vector, quan hệ hoặc schema.
Fingerprint trước/sau trùng kho cũ: **274 văn bản, 13.623 chunk, 27 quan hệ**.
148 tệp lịch sử đã khóa (prompt, vàng, context, kết quả và protocol cũ) giữ nguyên SHA256.
Làm trên `feature/ai`, chưa commit/push. Bằng chứng tổng hợp:
`../results/offline_fixes_verification_final_20261024.json`.

## 1. Mẫu số reference theo ngày

`applicable_references_v1` dùng giao khoảng hiệu lực của văn bản/Khoản, đầu đóng/cuối mở,
tại ngày hỏi. Sáu reference của 022/023/029/030/033/034 nằm ngoài khoảng lưu trong metadata
được lưu riêng là contextual. Không thay bộ vàng hoặc điểm legacy. Đây là xử lý metadata
hiện có, không xác nhận độc lập tính đúng pháp lý của ngày hiệu lực.

Reference thiếu hoặc primary gold không có nguồn áp dụng sẽ chặn trước khi gọi provider.
Thiếu vector, nhãn thuế, trạng thái hoặc truy hồi thất bại không làm giảm mẫu số.
Cả hai mode phải khóa cùng policy và metadata. Policy đủ 50 câu nằm ở
`../results/reference_policy50_20261024.json`.

Chấm lại **cùng output baseline cũ**, không sinh lại câu trả lời:

| Chỉ số truy hồi, 18 câu phải trả lời | Legacy | Theo ngày |
|---|---:|---:|
| Recall Điều@5 | 0,64 | 0,78 |
| Recall chunk@5 | 0,58 | 0,67 |
| MRR chunk@5 | 0,55 | 0,55 |

Đây là khác cách tính mẫu số, **không phải chất lượng hệ thống tăng**. Câu lỗi/nhận diện nhầm
ngoài phạm vi vẫn ở mẫu số. Dùng `date_scoped_baseline_complete_denominator_20261024.json`;
bản thử đầu `date_scoped_baseline_20261024.json` chỉ có 16 capture, không dùng để kết luận.

## 2. Nguồn bị mất ở 030/034

Từng cụm từ khóa có một nhánh tìm kiếm nhỏ, ghép có giới hạn vào hybrid pool.
Xét 20 ứng viên thay vì 10; giữ cụm hành động pháp lý tường minh qua bước chọn cuối để
cụm nền như “sổ kế toán” không lấn hết “ấn định thuế”. Không nhúng ID câu hỏi hoặc số văn bản vàng
vào runtime. Giữ riêng cosine, điểm reranker và thứ tự chọn; không tăng điểm relevance giả.

Khi cả Điều quá dài, có thể bổ sung Khoản đầu còn hiệu lực vào ngân sách còn lại.
Nguồn sửa đổi bắt buộc và các seed được dành chỗ trước. Đây là mở rộng context lúc truy vấn.

Đo lại **đúng hai ca dev đã dùng**, cùng cache intent/rewrite cũ, không sinh câu trả lời:

| Ca | Recall chunk@5 theo ngày trước → sau | MRR@5 trước → sau | Phủ reference trong context trước → sau |
|---|---:|---:|---:|
| gqa_030 | 0 → 0,50 | 0 → 1,00 | 0/2 → 2/2 |
| gqa_034 | 0 → 1,00 | 0 → 0,33 | 0/1 → 1/1 |

030: Điểm b Khoản 2 Điều 36 vào hạng 1; Điều 24 được mở rộng từ Khoản 3 sang cả Điều,
chứa Khoản 1–2. 034: Khoản 1–3 Điều 9 vào hạng 3, ở candidate #11 vượt pool10 cũ.
Phủ context tính bằng ID hoặc tất cả dòng reference xuất hiện đúng thứ tự trong cùng đoạn của
cùng văn bản; **không cộng nguồn mở rộng vào Recall@5**.

Lượt cuối: `offline_fixes_retrieval_action_20261024.json`, cả hai `context_ready`, không fallback.
Rerank CPU mất **21,073 / 27,585 giây**, chưa tính LLM; warm-up embedding/reranker
**14,017 / 4,740 giây** được ghi riêng. Không so tốc độ trực tiếp với lượt GPU/pool10 cũ.
Máy dev ghim `EMBEDDING_DEVICE=cpu`, `RERANKER_DEVICE=cpu`, timeout30s; default code vẫn hỗ trợ auto/GPU.
GPU trên máy này chưa được xác nhận ổn định: các lượt thử trước có gián đoạn/native failure hoặc timeout;
tất cả JSON/log được giữ và liệt kê trong bằng chứng tổng hợp. Một lượt GPU cuối chưa có outcome;
sau đó máy dừng Docker nên không quy toàn bộ gián đoạn đó cho riêng thuật toán.

Không gọi đây là benchmark mới đủ 25/50 câu; chưa đo hồi quy chất lượng ngoài hai ca mục tiêu.
Ưu tiên cụm hành động hiện là quy tắc hẹp, có thể ảnh hưởng cách xếp hạng ở câu khác và cần đánh giá rộng hơn.

## 3. Thiếu dữ kiện nhưng vẫn kết luận trực tiếp

Guard xác định theo nội dung nguồn và lời người dùng, bỏ qua lời trợ lý trong lịch sử:

- Quote chỉ dành cho hộ/cá nhân kinh doanh: không tự áp cho người chưa rõ loại hình hoặc đã biết là công ty.
- Nguồn có ngoại lệ theo mục đích dùng tài sản: ngành nghề công ty không thay dữ kiện cách dùng xe thực tế.

Kết luận sai điều kiện đi qua retry hữu hạn. Nếu vẫn thiếu đúng một dữ kiện thì trả hỏi lại;
dữ kiện đã biết trái đối tượng nguồn hoặc nhiều vướng mắc thì không đủ căn cứ/HITL.
Mô tả quy tắc chung hoặc các nhánh có điều kiện vẫn được phép. Không sửa prompt v4/v5.

Replay validator trên 13 câu đã trả lời của baseline cũ, không có gateway/embedder:
chặn đúng **003 và 045**; nếu draft không được sửa sau retry, cả hai thành hỏi lại.
11 draft khác không bị guard này chặn. Điều đó không xác nhận 11 câu đều đúng;
vấn đề nội dung 022 còn cần đánh giá riêng. Xem `applicability_saved_replay_final_20261024.json`.

## Kiểm chứng và phần tiếp theo

- **554 test đạt, 0 lỗi, 0 skip, 86,78 giây**, gồm integration với PostgreSQL `ai_test` riêng.
- Ruff đạt. Sau chỉnh nhãn bảng báo cáo, 9 test paired-report đạt lại (0,10 giây).
- Không thay dependency/lock trong đợt sửa này. Các lượt local không tạo client trả phí;
  diagnostic chặn kết nối ra ngoài, DB corpus chỉ đọc.
- Protocol chuẩn bị mới: `../paired_protocol_offline_fixes_final_20261024.json`.
  Protocol cũ giữ lịch sử. Chưa chạy 50 baseline/JEV, chưa chấm RAGAS thêm.

Lệnh tái tạo từ `AI_service` (dùng tên output mới, không ghi đè lịch sử):

```powershell
.venv/Scripts/python.exe -X utf8 -m pytest tests/unit tests/integration -q
.venv/Scripts/ruff.exe check app tests scripts
.venv/Scripts/python.exe -X utf8 -m tests.eval.reference_policy --source tests/eval/results/baseline_closeout_dev_20261024.json --output tests/eval/results/date_scoped_replay_NEW.json
.venv/Scripts/python.exe -X utf8 -m tests.eval.replay_applicability --source tests/eval/results/baseline_closeout_dev_20261024.json --output tests/eval/results/applicability_replay_NEW.json
$env:HF_HUB_OFFLINE='1'
$env:EMBEDDING_DEVICE='cpu'
$env:RERANKER_DEVICE='cpu'
$env:OMP_NUM_THREADS='4'
$env:MKL_NUM_THREADS='4'
.venv/Scripts/python.exe -X utf8 scripts/diagnose_local_retrieval.py --frozen tests/eval/frozen/contexts_dev.json --output tests/eval/results/retrieval_targets_NEW.json --ids gqa_030,gqa_034
```

Các thay đổi đã kiểm chứng bằng code/local. Chỉ kết luận chất lượng toàn bộ và tác động JEV sau
phép đối chứng chung protocol/RAGAS. Danh sách lượt đo trả phí vẫn ở measurement plan và chưa thực hiện.
