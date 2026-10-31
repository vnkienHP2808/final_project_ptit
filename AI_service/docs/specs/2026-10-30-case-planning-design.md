# Spec: Bước liệt kê trường hợp (case planning) trước khi trả lời

Ngày: 30/10/2026 · Trạng thái: người dùng duyệt spec 30/10; code xong sau cờ, chưa đo live · Phạm vi code: `AI_service/app/modules/tax_qa/**`, `app/config.py`, prompts, tests, scripts chẩn đoán

## 1. Vấn đề

Chẩn đoán theo từng bước trên 7 câu còn sai (`docs/verification/STAGE_DIAG_20261030/SUMMARY.md`) cho thấy, sau khi đã sửa truy hồi (tối đa 5 đoạn mỗi phần) và hợp đồng `source_missing` (luật partial), lỗi còn lại thuộc hai loại:

1. **Câu trả lời không tách các trường hợp mà luật tách.**
   - 022: nguồn có cả điểm a (chỉ sai tên → không lập lại hóa đơn) và điểm b (sai mã số thuế → điều chỉnh hoặc thay thế). Cả Luna và GPT-6.1 Terra đều gộp hai lỗi vào thủ tục của điểm b, và checker vẫn chấm supported.
   - 039 và 008: model hỏi lại một dữ kiện yếu, không nêu hệ quả theo từng trường hợp.
2. **`check` đòi hệ quả ở sắc thuế khác với sắc thuế người dùng hỏi.**
   - 008: hỏi VAT, nhưng đáp án chuẩn đòi thêm điều kiện TNDN.
   - 027: hỏi chi phí TNDN, nhưng đáp án chuẩn đòi phân biệt khuyến mại với biếu tặng (giá tính VAT).
   - Bộ lọc sắc thuế của phần câu hỏi chặn mất các đoạn này.

Đổi model trả lời mạnh hơn không giải quyết được: Terra cũng gộp sai ở 022, còn Gemini 2.5 Pro từ chối schema v19.

Các hệ thống RAG pháp lý lớn xử lý loại lỗi này bằng một bước lập kế hoạch trước khi trả lời:
- Tree of Clarifications (EMNLP 2023) dựng các trường hợp từ chính nguồn đã tìm, tìm nguồn riêng cho từng trường hợp, rồi trả lời bao hết.
- ConditionalQA (ACL 2022) đòi mỗi đáp án kèm điều kiện của nó.
- Chain of Logic (ACL Findings 2024) tách quy định thành các yếu tố rồi ghép lại theo đúng quan hệ logic.
- Thomson Reuters CoCounsel Deep Research lập kế hoạch nhiều bước trước khi tìm và trả lời.

## 2. Mục tiêu và ràng buộc

- **Mục tiêu.** Câu trả lời nêu đủ và đúng từng trường hợp mà nguồn phân biệt; không gộp hai trường hợp có quy định khác nhau làm một. Trường hợp liên quan ở sắc thuế khác được tìm nguồn riêng, và chỉ được nêu khi có nguồn.
- **Tiêu chí đạt.**
  - Trên 7 câu lỗi (002, 008, 022, 027, 039, 047, 048), tỉ lệ đạt tăng rõ, chấm đúng/sai theo `check`; đúng một phần là sai.
  - 043 không hồi quy.
  - 0 số tiền hoặc thuế suất sai.
  - Chi phí mỗi câu không quá khoảng 1,5 lần hiện tại.
  - Thời gian trong hạn 55 giây.
- **Ràng buộc.**
  - Sửa cơ chế chung, không viết sẵn câu trả lời, không đưa câu hỏi hay đáp án của bộ phát triển vào prompt.
  - Dùng model rẻ.
  - Chỉ sửa AI_service.
  - Không đổi schema DB, không re-chunk hay re-ingest.
  - Không commit; người dùng tự commit tay.

## 3. Phần 1: Vị trí trong luồng và dữ liệu ra

### 3.1 Luồng
Cờ mới `TAX_QA_CASE_PLANNING_ENABLED` (mặc định `false`). Cờ chỉ có tác dụng khi `TAX_QA_PER_PART_DECISION_ENABLED` cũng bật (answer v19, support v18).

```
retrieve → expand_context → plan_cases → retrieve_branches (khi có nhánh thiếu nguồn) → check_missing → generate_with_citation → …
```

`plan_cases` không chạy, và state giữ nguyên như hiện nay, khi:
- không có `request_units`;
- `source_type == "user_guide"`;
- luồng thuế suất TNDN dạng cấu trúc (structured CIT rate);
- `intent == "system_action"`;
- `context_chunks` rỗng.

### 3.2 Model
`plan_cases` dùng `model_rewrite` (đo hiện tại: `google/gemini-2.5-flash`) qua `structured_completion`, temperature 0. Không thêm model mới.

### 3.3 Dữ liệu ra `CasePlan`
```
CasePlan
  units: list[UnitPlan]                 # mỗi request unit tối đa một mục
UnitPlan
  unit_id: str
  branches: list[Branch]                # trường hợp được hỏi; code giữ tối đa 4 mỗi unit, 6 toàn kế hoạch
  related: list[RelatedCheck]           # bắt buộc: đối chiếu hệ quả của cùng giao dịch ở từng sắc thuế khác
RelatedCheck
  tax_type: TaxCode
  applies: bool                         # false: không có hệ quả, hoặc dữ kiện đã loại trừ; các trường khác bỏ qua
  case, search                          # bắt buộc khi applies=true: hệ quả nào cũng được tìm thêm một lượt
  source                                # tùy chọn: câu sẵn có trong [C#]; giữ làm nguồn của trường hợp, search lưu thành `probe`
Branch
  id: str                               # "B1", "B2", … duy nhất trong kế hoạch
  case: str (2–300 ký tự; lưu 120)      # tên ngắn của trường hợp; dài thì code cắt khi lưu, không bỏ kế hoạch (đo bước 1, 30/10)
  relation: "asked" | "related"         # related = hệ quả trực tiếp của cùng giao dịch ở sắc thuế/nghĩa vụ khác
  source: {label: str, quote_index: int} | null   # [Q#] có sẵn trong [C#] nêu đúng trường hợp
  search: {query: str (8–200), tax_type: TaxCode | null} | null   # chỉ khi source = null
```

### 3.4 Code kiểm (validator của schema)
- `unit_id` thuộc `request_units`.
- `source.label` là một [C#] có trong ngữ cảnh, và `1 ≤ quote_index ≤ len(quote_choices)`. Nguyên văn câu luật do code lấy lại từ [Q#], model không chép.
- Mỗi nhánh có đúng một trong hai: `source` hoặc `search`.
- `case` không trùng nhau (so sau khi chuẩn hóa khoảng trắng và chữ hoa/thường) trong cùng unit.
- `search.tax_type`, nếu có, thuộc `app.tax_codes.ALL_CODES`.
- Mục `related` có `applies=true` phải có `case` và `search`; `source`, nếu có, là [Q#] thật. Lý do: ngữ cảnh ban đầu chỉ được truy hồi theo phần được hỏi, nên một câu của sắc thuế khác tình cờ có mặt không có nghĩa là điều khoản chính của sắc thuế đó đã có (008, bước 1 lần 3). Nhánh có `source` vẫn giữ câu đó làm nguồn. Tìm thêm thất bại thì nhánh vẫn còn; tìm được thì đoạn mới được ghi là nguồn bổ sung.

Giới hạn số lượng do code áp khi lưu, không làm hỏng kế hoạch (sửa sau đo bước 1 lần 2, 30/10: ba câu vượt 4 nhánh và tốn một lượt sửa schema). Code giữ theo thứ tự tối đa 4 nhánh được hỏi mỗi unit và 6 cho cả kế hoạch, cộng tối đa 2 hệ quả `related` có `applies=true` cho cả kế hoạch. Các nhánh `related` này nhận id kế tiếp do code cấp và không tranh chỗ với nhánh được hỏi. Hệ quả `related` trỏ đúng câu nguồn mà một nhánh được hỏi trong cùng unit đã dùng thì bị bỏ. Trace `case_plan` ghi danh sách đối chiếu (`related_checks`) và số đề xuất bị bỏ (`left_out`).

Vi phạm sau một lần sửa schema thì bỏ cả kế hoạch: `case_plan = None`, ghi trace `case_plan_unavailable`, luồng chạy như khi tắt cờ.

### 3.5 Hướng dẫn cho model lập kế hoạch (prompt `case_plan.v1`)
- Chỉ liệt kê các trường hợp mà nguồn quy định khác nhau: khác thủ tục, mức, điều kiện hoặc hệ quả.
- Bỏ trường hợp mà dữ kiện của USER hoặc hồ sơ doanh nghiệp đã loại trừ.
- `related` chỉ dùng cho hệ quả trực tiếp của cùng giao dịch ở sắc thuế hoặc nghĩa vụ khác (ví dụ VAT ↔ TNDN; hóa đơn ↔ khấu trừ), không mở sang chủ đề khác. Khi câu hỏi nói về một giao dịch cụ thể (tiêu hủy, khuyến mại, cho/tặng, mua bán, lập hóa đơn…), model điền danh sách `related` bắt buộc: với từng sắc thuế khác (thường VAT, CIT, INVOICE), ghi giao dịch có hệ quả ở đó không. Có hệ quả mà nguồn chưa có thì kèm `search`. Bổ sung sau đo bước 1 ngày 30/10: khi `related` chỉ là một giá trị của `relation`, cả hai lần đo model không đề xuất nhánh liên quan nào, vì nhánh được hỏi đã chiếm hết chỗ.
- Không viết kết luận hay số liệu. `case` chỉ là tên trường hợp.

`case` là lời model: không hiện cho người dùng, chỉ làm chỉ dẫn cho bước trả lời và checker.

## 4. Phần 2: Truy hồi bổ sung theo nhánh (`retrieve_branches`)

- **Khi chạy.** Kế hoạch có ít nhất một nhánh `search`, hoặc một hệ quả `related` có nguồn sẵn kèm `probe`. Mỗi lượt chạy tối đa một vòng; không chạy lại ở retry.
- **Cách tìm.** Dùng lại `unit_search` của `nodes/retrieval.py`. Mỗi nhánh `search` là một làn:
  - truy vấn chính là `search.query`, cộng `request_quote` của unit;
  - bộ lọc sắc thuế là `search.tax_type`, thay cho `tax_type` của unit; `null` thì giữ của unit;
  - JEV rerank và ngưỡng điểm như hiện tại.
- **Ngân sách.**
  - Tối đa 2 đoạn mới mỗi nhánh và 3 đoạn mới mỗi lượt.
  - Ngữ cảnh đã có giữ nguyên từng đoạn. Từng đoạn mới được mở rộng riêng (đoạn sửa đổi, đoạn cha) trong phần ngân sách mà ngữ cảnh cũ còn để lại, tính trên `max_context_tokens` cộng phần dự trữ riêng `tax_qa_case_planning_extra_context_tokens` (mặc định 2.000, người dùng duyệt 30/10, vì riêng ngữ cảnh của phần được hỏi ở 008 đã dùng 5.686/6.000 token), rồi nối vào sau với nhãn [C#] tiếp theo. Đoạn đã có trong ngữ cảnh (kể cả qua điều cha) thì bỏ qua; đoạn không vừa thì bỏ. Không đoạn nào vừa thì bỏ các nhánh `search`.
  - Lý do (đo bước 1 lần 4, 30/10): bản đầu mở rộng đoạn cũ và đoạn mới cùng lúc. Phần ngân sách dành cho đoạn mới làm một điều cũ bị thu về một khoản, nên chốt chặn "không đẩy đoạn cũ ra" bỏ cả ba lượt tìm.
- **Đánh dấu.** Đoạn mới mang `branch_ids` (thêm vào context chunk; không lưu DB). Nhánh có ít nhất một đoạn mới thì có nguồn ứng viên; nhánh không có đoạn nào thì bị bỏ khỏi kế hoạch.
- **Thời gian.** Config mới `tax_qa_case_planning_retrieval_cutoff_s` (mặc định 20,0). Nếu thời gian đã trôi qua của lượt vượt ngưỡng này khi tới `retrieve_branches` thì bỏ qua bước này và bỏ các nhánh `search`.
- **Lỗi.** `LLMError`, `RetrievalError`, `OSError` khiến bước này bỏ các nhánh `search`, giữ ngữ cảnh cũ và ghi trace `case_branch_retrieval_unavailable`. `JevUnavailableError` vẫn lan ra như ở `repair_retrieval`.

## 5. Phần 3: Bước trả lời

### 5.1 Prompt
Answer v19 nhận thêm khối `CASE_PLAN` khi kế hoạch tồn tại, ghi rõ "không phải nguồn luật". Mỗi nhánh một dòng: unit, id, `case`, quan hệ, và nguồn cố định `[C#][Q#]` hoặc nguồn bổ sung `[C#]` (các đoạn mang `branch_ids` của nhánh). Thêm quy tắc:
- Mỗi nhánh có nguồn cố định: ít nhất một statement của đúng unit đó trích câu luật của nhánh.
  - Chưa biết tình huống thuộc nhánh nào: dạng "Nếu/Trường hợp … thì …", `application=null`.
  - Dữ kiện đã cho thấy tình huống thuộc nhánh nào: kết luận cho nhánh đó, kèm `application`.
- Không gộp hai nhánh có quy định khác nhau vào cùng một statement.
- Nhánh `related` có nguồn bổ sung: statement riêng nếu nguồn đủ căn cứ, nếu không thì bỏ qua.
- Khi hỏi lại: các lựa chọn của `clarification` ưu tiên dùng các nhánh của kế hoạch.

### 5.2 Schema
Không đổi schema v19. Lý do: schema đã sát giới hạn độ phức tạp của provider. Việc nhánh nào đã được nêu được code suy ra từ `evidence` của statement.

### 5.3 Code kiểm sau render (hàm thuần trong `workflows/per_part.py`)
`plan_violations(answer, checks, plan) -> list[Violation]`, chỉ xét nhánh có nguồn cố định:
1. **Thiếu nhánh.** Unit của nhánh không phải `source_missing`, và không có claim hay caveat nào của unit đó có citation trùng (label, nguyên văn quote) với câu luật của nhánh. Ngoại lệ: câu luật của nhánh trùng với quote của một condition `unknown` của unit (câu hỏi lại đã nêu nó).
2. **Gộp nhánh.** Một statement (theo `claim_items`) có citation trùng câu luật của hai nhánh khác nhau của cùng unit. Ngoại lệ: hai nhánh có cùng câu luật.

Các nhận định bị lớp chặn nhánh hay lớp chặn số tiền loại (per-part §3.1) không được tính là đã nêu.

### 5.4 Khi vi phạm
- **Lượt đầu** (`retry_count == 0`): đặt `validation_error`, ghi đích danh từng vi phạm. Ví dụ: "Nhánh B2 «…» [C6][Q1] chưa được nêu", "Statement 1 gộp B1 và B2; tách thành hai statement". Sau đó đi đường `prepare_retry` sẵn có, sinh lại một lần. Không dùng sửa schema, vì trace 022 cho thấy sửa schema làm rơi nội dung.
- **Sau retry vẫn vi phạm:**
  - statement gộp nhánh bị loại bằng `retain_statement_evidence`;
  - mỗi nhánh còn thiếu có một caveat do code viết: "Trường hợp khác, nguồn quy định riêng tại [C#]: «<nguyên văn câu luật>»" (mở bằng từ chỉ điều kiện để lớp per-part không bỏ nó như một nhánh được chọn), kèm citation của câu đó.
  - Không hiện `case` (lời model).

## 6. Phần 4: Checker, lỗi, test, đo

### 6.1 Checker (support v18)
- Prompt checker nhận cùng khối `CASE_PLAN`.
- Câu dặn của v18 thêm: "Một ý gộp nhiều đối tượng dưới cùng một quy tắc thì quy tắc đó phải đúng cho từng đối tượng; nếu nguồn hoặc CASE_PLAN xếp một đối tượng vào trường hợp có quy định khác thì supported=false."
- Schema checker không đổi.

### 6.2 Xử lý lỗi
Mọi lỗi của bước mới đều lùi về hành vi khi tắt cờ, không làm cả lượt lỗi:

| Tình huống | Xử lý |
|---|---|
| `plan_cases` lỗi provider hoặc schema | `case_plan=None`, trace `case_plan_unavailable` |
| Kế hoạch không có nhánh | `case_plan=None` |
| `retrieve_branches` lỗi hoặc quá ngưỡng thời gian | bỏ nhánh `search`, giữ ngữ cảnh |
| Vi phạm sau retry | 5.4 |

### 6.3 Trace
- `case_plan`: kế hoạch đã kiểm, gồm id, quan hệ, nguồn hoặc truy vấn; `case` đã cắt còn tối đa 120 ký tự khi lưu nên trace không ghi tên dài.
- `case_branch_retrieval`: mỗi nhánh, gồm truy vấn, tax_type, các đoạn mới, kết quả giữ hay bỏ.
- `case_plan_violations`: vi phạm ở mỗi lượt và cách xử lý.

### 6.4 Test offline
- Schema `CasePlan`: [Q#] không tồn tại, nhánh có cả `source` lẫn `search`, `tax_type` lạ, tên trùng, vượt giới hạn số lượng.
- `retrieve_branches`: dùng `tax_type` của nhánh; giữ đoạn cũ khi vượt token; tôn trọng 2/3 đoạn và ngưỡng thời gian; lỗi thì giữ ngữ cảnh.
- `plan_violations`: thiếu nhánh, gộp nhánh, và hai ngoại lệ.
- Vi phạm lượt đầu thì có retry đúng thông báo. Sau retry: loại statement gộp, caveat nguyên văn.
- Khối `CASE_PLAN` có trong prompt answer và checker khi bật cờ, không có khi tắt.
- Tắt cờ thì hành vi cũ giữ nguyên.
- `tests/unit` pass hết, ruff sạch.

### 6.5 Đo (có phí, báo người dùng trước mỗi đợt)
1. **Chỉ truy hồi.** `scripts/diagnose_stage_retrieval.py` mở rộng để chạy cả `plan_cases` và `retrieve_branches`; chấm theo `gold.json`, nhất là phần TNDN của 008 và phần VAT khuyến mại/biếu tặng của 027. Khoảng 0,01–0,02 USD.
2. **Cả chuỗi, lưu output đầy đủ.** `scripts/diagnose_stage_answer.py` trên 7 câu lỗi cộng 043. Khoảng 0,08 USD.
3. Chỉ khi tỉ lệ đạt tăng rõ mới đo 13 câu từ chối nhầm, rồi 50 câu. Mỗi đợt người dùng duyệt riêng.

### 6.6 Tiêu chí bật mặc định
Không bật mặc định trong spec này. Sau bước 3 ở 6.5, người dùng quyết định dựa trên tỉ lệ đạt, chi phí và thời gian.

## 7. Ngoài phạm vi
- Đổi model trả lời hoặc checker.
- Re-chunk, re-ingest; schema DB; BE Java, FE và SQL platform.
- Sửa dao động của rewrite (048, 002): đo sau khi có bước này để biết bước liệt kê nhánh đã bù được bao nhiêu.
- Chấm theo nugget tự động cho bộ đánh giá.

## 8. Rủi ro
- **Kế hoạch sai** (bỏ sót nhánh hoặc đặt ra nhánh không có): nhánh không có nguồn sẽ bị bỏ; nhánh bị bỏ sót thì quay về hành vi hiện tại. Kế hoạch chỉ thêm ràng buộc, không thêm nội dung chưa kiểm.
- **Thêm nhiễu từ nhánh `related`:** giới hạn 3 đoạn mới, ngưỡng JEV, và checker kiểm từng câu.
- **Chi phí và thời gian:** thêm 1 lượt model rẻ, đôi khi thêm một vòng JEV và một lượt sinh lại. Đo ở 6.5 trước khi bật.
- **Lớp gộp nhánh quá chặt:** câu nêu đúng hai trường hợp có cùng hệ quả mà trích hai câu luật khác nhau sẽ bị bắt tách thành hai statement. Chấp nhận: tách vẫn đúng và rõ hơn.
