# Sửa nhận diện loại yêu cầu sau lượt thật v12

> Lịch sử bản rewrite v10. Batch thật sau đó chỉ khớp 12/23 nhãn;
> bản hiện tại là [rewrite v11 sửa hợp đồng đầu ra và nguồn tham chiếu](REQUEST_ROUTING_CONTRACT_REPAIR_20261026.md).

## Nguyên nhân đã thấy

[Artifact lượt thật](verification/CIT_RATE_V12_LIVE_20261026_221808.json) chứa câu hỏi nguyên vẹn
về mức thuế suất theo doanh thu. Rewrite v9/GPT-5 nano trả `calculation, general`; schema chấp
nhận vì đây là các nhãn hợp lệ. Code chuẩn hóa thành `calculation` và chọn hướng dẫn sai.

Đây là lỗi ngữ nghĩa trong quyết định model. Hợp lệ JSON không chứng minh phân loại đúng.
Prompt v9 có định nghĩa ngắn các loại nhưng chưa tách rõ số liệu đầu vào khỏi kết quả được hỏi.
Chưa đủ bằng chứng để kết luận chỉ cần đổi model là giải quyết được lỗi.

## Bản sửa

Giữ answer v12, support v10 và pipeline hiện có; khi bật `TAX_QA_EXPLANATION_ENABLED`, rewrite
chọn **v10 / GoalAwareRewriteResult**. V9 và schema cũ giữ để replay chỉ định rõ.

Trong chính lần gọi rewrite, model phải xác định các đầu ra thực sự được hỏi:

| `kind` | Loại hướng dẫn được chọn |
| --- | --- |
| `rate_or_threshold` | `rate`: mức, tỷ lệ hoặc ngưỡng áp dụng |
| `monetary_amount`, `formula` | `calculation`: số tiền hoặc công thức/phương pháp tính |
| `steps`, `documents`, `deadline` | `procedure`: bước/nơi nộp, hồ sơ, hạn |
| `eligibility` | `eligibility`: có được/có phải/đủ điều kiện |
| `explanation` | `general`: giải thích độc lập |

Mỗi đầu ra có `evidence`, cụm nguyên văn thể hiện yêu cầu từ người dùng. Code đối chiếu cụm này
với câu hỏi hiện tại hoặc chuỗi yêu cầu đang chờ khi trả lời làm rõ; không nhận bằng chứng chỉ
xuất hiện trong lời trợ lý hay truy vấn do model tự viết lại. Không ép mọi trường hợp thành một loại.
Thiếu đầu ra hoặc không còn đầu ra có căn cứ thì dùng hướng dẫn chung và giữ câu hỏi để trả lời.

Prompt/schema mới nhấn mạnh:

- Doanh thu/giá mua là dữ kiện đầu vào; không mặc định sinh yêu cầu tính số tiền.
- “Áp dụng thuế suất bao nhiêu phần trăm” khác “phải nộp bao nhiêu tiền thuế”.
- Ngưỡng doanh thu dù có đơn vị tiền vẫn thuộc mức/ngưỡng.
- Phép tính phần trăm tăng từ hai số liệu không phải hỏi thuế suất luật định.
- Hỏi hồ sơ chứng minh giá vốn vẫn là hồ sơ, dù bối cảnh chứa từ “tính”.
- Câu hỏi nhiều ý giữ đủ đầu ra; câu làm rõ dùng ngữ cảnh đang chờ; đổi chủ đề theo câu mới.
- Chưa rõ thì để danh sách rỗng; không phỏng đoán. Không thêm truy vấn phụ để điền loại.

Đây là hướng dẫn ngữ nghĩa cho model cộng kiểm tra nguồn cụm từ, không phải router từ khóa,
không chứa thuế suất hay đáp án cho mức doanh thu cụ thể. Số lần gọi model thông thường không tăng.

## Kiểm tra code

- Toàn bộ `tests/unit`: **735 passed / 27,58 giây**; Ruff đạt trên các file đã chỉnh.
- Replay đầu ra phân loại sai đã lưu: field `request_types` v9 không được dùng để lén chọn
  nhánh v10; khi thiếu đầu ra mới, giữ truy vấn và dùng hướng dẫn chung.
- Kiểm tra mapping, nhiều đầu ra, nguồn cụm từ, câu tiếp nối, loại bỏ bằng chứng từ trợ lý/
  truy vấn tự sinh/chủ đề cũ, giữ bản replay v9 và retry/grounding cũ.
- Bộ đo riêng giữ nguyên quyết định sai của model giả để báo không khớp, không sửa nhãn
  nhằm tạo điểm đạt. Chế độ offline không khởi tạo provider; không cho ghi đè bằng chứng cũ.
- Chưa gọi API trả phí trong bước sửa này. BE local được khởi động lại để nạp profile mới;
  warmup chỉ dùng embedding cục bộ. Không đổi model, kho RAG hoặc Java Platform.

## Giới hạn của bản sửa

Đối chiếu `evidence` chỉ xác nhận cụm từ có thật, **không xác nhận kind đúng nghĩa**. Model vẫn có
thể gán `monetary_amount` cho cụm thật “bao nhiêu phần trăm”; code không tuyên bố bắt được lỗi đó.
Unit test ghi rõ giới hạn này. Không chấm điểm phân loại bằng model giả hoặc bằng việc schema hợp lệ.

Lỗi provider 429 ở checker là vấn đề riêng đã ghi trong báo cáo lượt thật; không đổi ngưỡng
JEV hoặc bỏ kiểm chứng để che lỗi phân loại trong bước này.

## Chuẩn bị đánh giá

Thêm 24 câu dev đối chứng trong `tests/eval/request_routing.cases.json`. Đây là nhãn kỳ vọng
do người phát triển ghi, không phải kết quả provider và không phải holdout. Có các cặp cùng
doanh thu nhưng hỏi phần trăm hoặc số tiền, dữ kiện thuế suất đã biết, yêu cầu hồ sơ, câu
tiếp nối, đổi chủ đề và yêu cầu chưa rõ.

`tests.eval.request_routing` dùng chính node rewrite runtime, có thể đo riêng phân loại mà
không chạy DB, embedding, truy xuất, JEV hoặc generator. Mặc định chỉ chuẩn bị prompt offline:

```powershell
.\.venv\Scripts\python.exe -m tests.eval.request_routing --out docs/verification/REQUEST_ROUTING_V10_PREPARED_20261026.json
```

[Artifact đã chuẩn bị](verification/REQUEST_ROUTING_V10_PREPARED_20261026.json) giữ UTF-8,
hash câu hỏi/prompt/tập câu, kỳ vọng và prompt thật; `outcomes=[]`, `quality_score=null`.
Lệnh từ chối ghi đè file cũ. Chế độ model thật cần `--live` và `--ids` cụ thể; không mặc định
chạy cả tập trả phí. Ví dụ đo một cặp đối chứng (lệnh có phí, **chưa chạy trong bước sửa này**):

```powershell
.\.venv\Scripts\python.exe -m tests.eval.request_routing --live --ids rr_saved_rate_cit rr_amount_same_revenue --out docs/verification/REQUEST_ROUTING_V10_LIVE_PAIR_20261026.json
```

Mỗi ca báo nhãn thực, đối chiếu kỳ vọng, bằng chứng được chọn/bị loại, trace và chi phí; không
đổi nhãn thực để khớp kỳ vọng. Gateway vẫn có chính sách sửa schema/retry/fallback sẵn có;
lệnh không tự chạy lại chat đầy đủ. Chỉ khi phân loại đạt mới dùng phản hồi cuối để đánh giá
các cải thiện nội dung v12. Không tuyên bố lỗi model thật đã hết trước phép đo đó.
