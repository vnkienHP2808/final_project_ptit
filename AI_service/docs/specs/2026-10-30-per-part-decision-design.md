# Spec: Quyết định theo từng phần câu hỏi và bước áp dụng có kiểm

Ngày: 30/10/2026 · Trạng thái: người dùng duyệt thiết kế 4 phần trong hội thoại 30/10 · Phạm vi code: `AI_service/app/modules/tax_qa/**`, `app/infrastructure/llm/gateway.py`, `app/config.py`, prompts, tests

## 1. Vấn đề

Đo đủ 50 câu siêu thị (`docs/verification/SUPERMARKET_FULL50_20261030/SUMMARY.md`): đạt 14/50 (28%), 0 số tiền/thuế suất sai. Người dùng chấm theo đúng/sai: "đúng một phần" là không đạt.

Ba nguyên nhân gốc, đã đọc trace từng câu:

1. **Một phần câu hỏi có vấn đề thì cả câu bị kéo theo.**
   - Câu nhiều phần mà một phần thiếu nguồn thì từ chối cả câu (046, 048, 040, 044).
   - Câu có một phần thiếu nguồn và một phần thiếu dữ kiện không có trạng thái hợp lệ nào, nên ra `answer_contract_invalid` (007, 018).
2. **Thiếu dữ kiện thì chỉ được hỏi lại.** `statements=[]` bỏ cả điều đã xác định được, ví dụ thuế suất xác định từ doanh thu đã biết.
3. **Model không dám áp quy định chung vào tình huống.** Ví dụ 008: nguồn có "hàng hóa bị tổn thất không được bồi thường", câu hỏi là "thực phẩm hết hạn phải tiêu hủy", model từ chối. Có khoảng 6/13 câu từ chối nhầm thuộc loại này.

Cả 1 và 2 đều là luật do `case_resolution` thêm ngày 28/10, đè lên thiết kế hồ sơ yêu cầu ngày 26/10 (`domain/request_profiles.py`). Thiết kế đó đã có: "thiếu nguồn một phần thì nêu giới hạn, giữ các phần đã có căn cứ"; `eligibility` "hỏi đúng dữ kiện hoặc trình bày rõ các nhánh"; `calculation` "vẫn nêu phương pháp có nguồn và dữ kiện cần bổ sung". Danh sách 7 xung đột ở mục 9.

## 2. Mục tiêu và ràng buộc
- Tăng tỉ lệ đạt mà vẫn **0 câu sai**.
- Chi phí giữ mức hiện tại (~0,005 USD/câu): Luna trả lời, DeepSeek kiểm chứng.
- Không đổi kiến trúc graph, không đổi schema DB, không đổi API công khai.
- Bộ 50 câu là bộ phát triển. Báo cáo dùng bộ riêng. Không đưa câu hỏi hay đáp án của bộ 50 câu vào prompt.
- Mọi thay đổi nằm sau cờ `TAX_QA_PER_PART_DECISION_ENABLED` (mặc định false). Khi cờ bật: prompt answer v19, support v18. Tắt cờ thì hệ thống chạy y như hiện nay (answer v18 hoặc v17, support v17).

## 3. Phần 1: Quyết định theo từng phần

Mỗi request unit nhận một kết quả, rồi ghép lại:

| Trạng thái unit (sau checker) | Kết quả của phần |
|---|---|
| `resolved` / `not_required` | **answered**: các nhận định của unit còn lại sau mọi bước kiểm |
| `source_missing`, hoặc mọi nhận định của unit bị loại | **no_source**: caveat "Chưa đủ căn cứ trong kho để trả lời phần «{request_quote}»." Không có nhận định model nào |
| `missing_facts` | **asks**: các nhận định được phép (3.1) cộng câu hỏi lại cho field của condition unknown đầu tiên |

| `source_missing` nhưng còn nhận định của unit đó (sửa 30/10, người dùng duyệt) | **partial**: giữ các nhận định; checker vẫn kiểm từng câu; code thêm caveat "Nguồn trong kho chưa đủ để trả lời đầy đủ phần «{request_quote}».". Lý do: Luna và GPT-6.1 Terra đều đánh dấu cả unit `source_missing` chỉ vì một ý phụ không có nguồn, trong khi vẫn viết nhận định có nguồn. Luật cũ ép cả lượt thành từ chối (gặp ở 6 lần chạy, `docs/verification/STAGE_DIAG_20261030`) |

Luật ghép:
- Có ít nhất một nhận định còn lại ở bất kỳ phần nào ⇒ `status=answered`. `answer` là các nhận định theo thứ tự unit. Caveats chứa dòng no_source của các phần thiếu nguồn. Nếu có phần asks thì `clarification` và `clarification_options` của phần asks **đầu tiên** đi kèm, và các phần asks khác nhận caveat "Phần «…» cần thêm thông tin; em sẽ hỏi tiếp sau.".
- Không còn nhận định nào nhưng có phần asks ⇒ `status=needs_clarification`, như v18.
- Mọi phần đều no_source ⇒ `status=insufficient_evidence`, như hiện nay.
- Mỗi lượt có nhiều nhất một câu hỏi lại. Task frame lưu `pending_field` của câu hỏi đó, như v18.

### 3.1 Nhận định được phép ở phần asks
Được nêu: quy tắc chung, công thức, và kết luận chỉ dựa vào dữ kiện đã biết. Không được nêu: kết luận dựa vào dữ kiện chưa biết. Ba lớp kiểm:
1. **Code chặn chọn nhánh:** loại mọi nhận định của unit asks có `evidence` chứa đúng (label, quote_index) của một condition `unknown` của unit đó. Ngoại lệ (sửa 30/10 sau đo live): nhận định mở đầu bằng "Nếu", "Trường hợp", "Khi", "Đối với/Với trường hợp" và `application=null` thì được giữ. Nhận định đó nêu nhánh đúng như điều kiện của nguồn, không xếp tình huống vào nhánh. Bản đầu của lớp 1 loại cả các câu quy tắc này nên trái với câu "được nêu quy tắc chung" ở trên; ở 002, 022, 027, 043 nó loại hết nhận định, chỉ còn câu hỏi. Lớp 3 vẫn kiểm `depends_on_unknown`.
2. **Code chặn số tiền:** nếu field unknown của unit thuộc `VALUE_FIELDS` (`revenue`, `taxable_income`, `tax_period`, `application_date`), loại mọi nhận định của unit có số tiền (`app.shared.money.scan_amounts` trả về ít nhất một khoản; `None` thì cũng loại). Thuế suất không phải số tiền.
3. **Checker:** với mỗi nhận định thuộc unit `missing_facts` của case_checks, trả `depends_on_unknown: bool`. Giá trị true thì loại.

## 4. Phần 2: Bước áp dụng tình huống

### 4.1 Prompt
Thay câu "không viện dẫn điều về một khái niệm để chứng minh khái niệm khác" trong `CASE_INSTRUCTIONS` khi chạy v19 bằng:
- Được xếp tình huống của người dùng vào một khái niệm hoặc quy tắc chung của nguồn khi tình huống có đủ mọi dấu hiệu của khái niệm, và phải khai `application`. Dấu hiệu nào chưa biết là dữ kiện unknown, phải hỏi, không đoán.
- Không đồng nhất các khái niệm pháp lý khác nhau (không chịu thuế, thuế suất 0%, miễn thuế, không phải kê khai).

### 4.2 Schema
Mỗi `GroundedStatement` ở v19 có thêm:
- `unit_id: str`: unit mà nhận định trả lời. Bắt buộc khi có request units, và phải là unit_id có thật.
- `application: {label, quote_index, case_quote, reasoning} | null`:
  - `label` và `quote_index` chọn câu luật đang áp, và câu đó phải nằm trong `evidence` của nhận định;
  - `case_quote` (2–200 ký tự) là nguyên văn lời người dùng, hoặc nguyên văn một giá trị trong FACT_SOURCES;
  - `reasoning` (≤ 240 ký tự) là một câu giải thích vì sao tình huống thuộc quy định.
- Nhận định thuộc unit `apply_to_case` mà áp quy định chung vào tình huống thì phải có `application`. Unit `general_rule` để null.

### 4.3 Code kiểm (trong validator của schema answer v19)
- Câu luật nằm trong evidence của nhận định.
- `case_quote` là chuỗi con của một nguồn `user:` hoặc `company:` trong `fact_sources(state)`.
- `reasoning` không có chữ số nào mà không có trong `case_quote` hoặc trong câu luật.

Vi phạm thì báo lỗi schema (đường sửa schema sẵn có), giống các lỗi provenance khác.

### 4.4 Checker
Mỗi phần tử `claim_evidence` của checker v18 có thêm `application_valid: bool | null`: null khi nhận định không có application. Checker xét ba điều:
- tình huống có đủ mọi dấu hiệu của khái niệm không;
- nguồn đã tra có ngoại lệ loại tình huống ra không;
- có đúng sắc thuế và đối tượng không.

Giá trị false thì loại nhận định, và nhận định đó được coi như không có căn cứ.

### 4.5 Hiển thị
Text của nhận định có application là câu suy luận, ví dụ "Thực phẩm hết hạn phải tiêu hủy thuộc trường hợp hàng hóa bị tổn thất không được bồi thường [C2]". Không thêm trường mới vào API.

## 5. Phần 3: Luồng và schema
- Graph giữ nguyên các node. Gom theo unit và ghép (mục 3) được làm trong `verify_support`/`gate_case` (support v18) và trong `escalation_check`. Không thêm node.
- **Schema checker phải gọn.** Hai cờ mới chỉ là `bool`/`bool|null` trên phần tử `claim_evidence` đang có, không thêm cấu trúc lồng mới. Một test unit đo schema wire của checker v18 (số property toàn schema và độ sâu lồng tối đa) và so với checker v17 với giới hạn: số property không tăng quá 4, độ sâu không tăng. Lý do: Anthropic từ chối schema checker hiện tại ("compiled grammar is too large", 30/10).
- **API không đổi.** `answer`, `caveats`, `clarification`, `clarification_options` và `citations` đã đủ để hiển thị kết quả ghép. Không thêm trường mới.
- `derive_decision` ở v19 không còn ép `statements=[]`. Nó vẫn đặt `needs_clarification` và `missing_field` từ condition unknown, và vẫn đổi `resolved` thành `missing_facts` khi có unknown.
- `valid_case` ở v19 không còn đòi `insufficient_context` khi có một unit `source_missing`. Nó chỉ đòi `insufficient_context` khi **mọi** unit là `source_missing`. Nhận định của unit `source_missing` bị loại.
- `generation.py` ở v19 không xóa `statements`/`caveats` khi `needs_clarification`.

## 6. Phần 4: Test, đo và tiêu chí bật

### 6.1 Test offline
Viết test trước:
- (a) 3 unit: 2 resolved, 1 source_missing ⇒ answered, có caveat no_source.
- (b) 1 source_missing và 1 missing_facts ⇒ không còn `answer_contract_invalid`; kết quả hợp lệ theo mục 3.
- (c) missing_facts trên `taxable_income`, có nhận định thuế suất dựa vào doanh thu đã biết ⇒ giữ nhận định đó và hỏi `taxable_income`.
- (d) Nhận định có evidence là câu luật của condition unknown ⇒ bị loại.
- (e) Nhận định có số tiền khi unknown là VALUE_FIELD ⇒ bị loại.
- (f) `application.case_quote` không đúng nguyên văn ⇒ lỗi schema.
- (g) `reasoning` thêm số ⇒ lỗi schema.
- (h) Checker `application_valid=false` hoặc `depends_on_unknown=true` ⇒ loại nhận định.
- (i) Test kích thước schema checker (mục 5).
- (j) Cờ tắt ⇒ phiên bản prompt và hành vi như cũ.

Toàn bộ `tests/unit` xanh, ruff sạch.

### 6.2 Bộ lỗi cài sẵn
`tests/eval/checker_planted_errors.v1.json`: khoảng 20 câu trả lời viết tay, dựng trên chunk thật trong kho, gồm 4 loại lỗi:
- sai thuế suất;
- chọn nhánh khi chưa biết dữ kiện;
- áp quy định sai đối tượng hoặc sai sắc thuế;
- trích dẫn có thật nhưng không chứng minh được điều được nói.

Script chỉ chạy bước checker. Chỉ số là tỉ lệ bắt được lỗi; mục tiêu 100% với lỗi sai số và sai nhánh. Chạy có phí (~0,03 USD), báo người dùng trước.

### 6.3 Đo
- Đợt đầu (người dùng chốt 30/10): chỉ 13 câu từ chối nhầm của FULL50 (002, 008, 010, 022, 025, 027, 039, 040, 043, 044, 046, 047, 048), cờ bật, Luna + DeepSeek, chấm đúng/sai (~0,07 USD). Chạy đủ 50 câu chỉ sau khi đợt này có tiến triển.
- Kịch bản happy case chạy mỗi kịch bản 3 lần (~0,1 USD).
- Mọi lần chạy có phí phải được người dùng duyệt. Script chạy phải dừng sớm khi lượt đầu có lỗi provider hoặc lỗi schema checker.

### 6.4 Tiêu chí bật mặc định
- 0 câu sai trên 50 câu và trên bộ lỗi cài sẵn.
- Tỉ lệ đạt cao hơn rõ so với 28%.
- Kịch bản demo đạt 3/3 lần.
- Trễ p90 ≤ 30 s.

Không đạt thì giữ cờ tắt và báo số đo thật.

## 7. Ngoài phạm vi
- Sửa tra cứu (002, 010, 039, 047): điều tra offline riêng.
- Lỗi rewrite (001, 029).
- Đổi model, bao gồm checker Haiku 5.5: cần rút gọn schema trước, làm sau.
- Seed của Luna đã làm riêng (gateway, 30/10).

## 8. Rủi ro
- **Model và checker cùng xếp sai tình huống.** Đo bằng mục 6.2. Câu sai trên 50 câu thì không bật.
- **Checker đánh `depends_on_unknown` sai.** Lớp kiểm 1 và 2 do code làm, chặn được hai kiểu sai phổ biến.
- **Câu trả lời dài hơn.** Chấp nhận được, chỉ gồm các phần người dùng đã hỏi.

## 9. Xung đột đã rà (30/10)
| # | Luật đè | Thiết kế bị đè | Sửa ở |
|---|---|---|---|
| 1 | `valid_case`: có source_missing là phải insufficient_context | thiếu nguồn một phần thì giữ phần có căn cứ | 5 |
| 2 | `gate_case`: source_missing thì tra lại rồi xóa toàn bộ câu trả lời | như trên | 3, 5 |
| 3 | `derive_decision`/`gate_case`/generation: unknown thì `statements=[]` | eligibility, calculation, rate | 3.1, 5 |
| 4 | Không có trạng thái hợp lệ cho source_missing cùng missing_facts | như trên | 3, 5 |
| 5 | `CASE_ANSWER_STYLE`: còn unknown thì luôn hỏi, không kết luận một phần | eligibility "trình bày rõ các nhánh"; calculation "vẫn nêu phương pháp" | 3.1 |
| 6 | `CASE_INSTRUCTIONS`: không viện dẫn khái niệm này để chứng minh khái niệm khác | áp quy định vào tình huống | 4.1 |
| 7 | Prompt: "không đủ nguồn cho câu trả lời" thì insufficient_context | như #1 | 4.1, prompt v19 |
