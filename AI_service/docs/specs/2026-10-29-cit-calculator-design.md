# Spec: Calculator thuế TNDN bằng code (bản gọn)

Ngày: 29/10/2026 · Trạng thái: chờ duyệt bản viết (bản gọn, người dùng chọn 29/10) · Phạm vi code: chỉ `AI_service`

## 1. Mục tiêu

Chatbot Task 2 hiện để LLM tự chọn thuế suất và tự viết phép tính "500 triệu × 15% = 75 triệu". Checker và JEV chỉ kiểm nhận định có đoạn luật hỗ trợ, không tính lại con số. Spec này thêm một **calculator bằng code** (`Decimal`, không gọi LLM): code chọn mức theo bảng luật trong DB và tính số tiền; LLM chỉ giải thích kết quả có sẵn (phương án A đã chốt).

Đây là hệ con 2 sau Kho luật (`2026-10-28-legal-corpus-admin-design.md`). Bản gọn **không nghe** sự kiện `legal.corpus_changed`: việc phát hiện luật đổi dựa hoàn toàn vào kiểm lúc tính (mục 5.1), vốn đúng cả khi sự kiện bị mất. Chỉ viết cho TNDN; khi có sắc thuế thứ hai mới tách phần dùng chung.

### Tiêu chí đạt

1. Doanh thu 2025 là 2,5 tỷ, thu nhập tính thuế 2026 là 500 triệu, không có quan hệ liên kết: `compute_cit` trả `computed`, mức 15%, số thuế 75.000.000 đồng, mỗi bước có căn cứ (số hiệu, Điều/Khoản, `chunk_id`).
2. Cùng dữ kiện nhưng thiếu thu nhập tính thuế: trả `missing_inputs: ["taxable_income"]`; không lấy doanh thu thay.
3. Sau khi văn bản căn cứ được công bố bản mới, khôi phục, ngừng dùng hoặc bị một quan hệ mới trỏ vào: calculator trả `needs_expert` và không ra số cho đến khi TAX_REVIEWER/OWNER xác nhận lại dòng luật; `GET /ai/calculators/rules` cho thấy dòng nào đang lệch và vì sao.
4. Luật đổi mức: người duyệt thêm dòng mới cho kỳ mới; hỏi kỳ cũ vẫn ra mức cũ.
5. Không có dòng luật nào ghi cứng trong code; mức thuế và ngưỡng chỉ nằm trong bảng `calculator_rules`, mỗi dòng có câu nguyên văn tồn tại trong chunk căn cứ.
6. Bộ đánh giá ~20 ca (mục 12) đạt 100% ở calculator khi chấm offline, và có bảng so sánh với câu trả lời LLM-tự-tính để đưa vào báo cáo.

### Ngoài phạm vi

- Gắn calculator vào luồng chat (`tax_qa/workflows/**`): do phiên song song làm theo hợp đồng ở mục 6 (xem mục 11).
- Trang FE quản lý dòng luật, API tính thử hay form FE: không làm. Dòng luật ít và hiếm khi đổi; vận hành bằng seed/script và gọi API ở mục 9 trực tiếp.
- TNCN, hộ kinh doanh, lương; registry nhiều sắc thuế. Lương vẫn do Java (`PayrollService.java`) là nguồn số duy nhất.
- Listener `legal.corpus_changed`, cờ "nên rà lại" cho văn bản cùng sắc thuế, bộ lọc nâng cao của danh sách dòng luật (để sau nếu cần).
- Quy doanh thu ra 12 tháng (19/VBHN-BTC Điều 11 khoản 4 điểm a), tạm nộp theo doanh thu dự kiến (điểm b), phương pháp tỷ lệ % trên doanh thu (113/VBHN-VPQH Điều 11 khoản 2), ưu đãi thuế suất (Điều 13): trả `needs_expert`.
- Tự trích tham số luật bằng LLM; sửa Java/FE/SQL platform; re-chunk hay nạp lại corpus.

## 2. Hiện trạng dùng lại

| Thành phần | Hiện có |
|---|---|
| Dữ kiện hội thoại | `conversation_view(state)["facts"]`: `fact_id`, `field` (`revenue`, `taxable_income`, `related_party`, ...), `period`, `assertion` (`reported`/`hypothetical`), `quote` nguyên văn đã kiểm, `source_turn_id`; fact bị thay thế được đánh dấu. Chưa có chỗ nào đọc số tiền từ quote |
| Kho luật | `legal_documents.active_version_id`, chunk `effective_to`, `legal_document_relations` (`replaces/amends/repeals`), sự kiện `legal.corpus_changed` (payload `document_id, version_id, action, related_document_ids, tax_types`) qua stream `ai:events` và callback; gửi "cố gắng hết sức", không có outbox |
| Phân quyền | `require_policy("legal_read")` (mọi role), `require_policy("legal_write")` (`TAX_REVIEWER`, `OWNER`, chỉ người dùng) |
| Lỗi API | Thân lỗi `{"code","detail"}` (`app/shared/errors.py`) |
| Bảng `tax_rules` | Phục vụ cảnh báo hóa đơn (`tax_alert`); không dùng lại để khỏi lẫn nghĩa |

Căn cứ luật trong DB `ai` (đã đọc 29/10):

- 113/VBHN-VPQH Điều 10: 20% mức chung (khoản 1); 15% khi tổng doanh thu năm không quá 03 tỷ (khoản 2); 17% khi trên 03 tỷ đến không quá 50 tỷ (khoản 3); doanh thu xét mức là của kỳ tính thuế trước liền kề.
- 113/VBHN-VPQH Điều 11 khoản 1: số thuế = thu nhập tính thuế × thuế suất.
- 19/VBHN-BTC Điều 11 khoản 4 điểm c: 15% và 17% không áp dụng cho công ty con hoặc công ty có quan hệ liên kết mà doanh nghiệp liên kết không đáp ứng điều kiện.
- Lưu ý: cùng một nội dung có thể nằm ở hai chunk (`Điều 10` và `Điều 10 > Khoản 1–4`), nên seed phải khớp đúng `structure_path`.

## 3. Kiến trúc

Module mới `app/modules/calculators/`, ngang hàng `tax_qa`:

Hợp đồng dùng chung nằm ở `app/shared/` vì `tests/unit/test_architecture.py` cấm module này import module kia (sửa khi lập plan 29/10):

| File | Nhiệm vụ |
|---|---|
| `app/shared/calculation.py` | `CitFact`, `CitResult`, `UsedInput`, `CalculationStep`, `LegalBasis`, `CitCalculatorPort` (Protocol), `CalculatorUnavailable` |
| `app/shared/money.py` | `parse_vnd(quote) -> ParsedAmount | None`, `amounts_in_text(text) -> list[ParsedAmount]`, `rates_in_text(text) -> list[Decimal]`, `format_vnd`, `format_rate` |

Trong `app/modules/calculators/`:

| File | Nhiệm vụ |
|---|---|
| `domain/flags.py` | Đọc giá trị có/không của fact cờ (`related_party`, `incentive`, `new_business`) từ quote, tất định (mục 8) |
| `domain/conditions.py` | Schema `conditions` theo sắc thuế (pydantic, `extra="forbid"`) |
| `domain/cit.py` | `evaluate_cit(facts, tax_year, rules) -> CitResult`: hàm thuần, đồng bộ, không I/O |
| `application/service.py` | `CitCalculator.compute(facts, tax_year)`: nạp `RuleSnapshot` qua port, kiểm lớp a (mục 5.1), gọi `evaluate_cit` |
| `application/rules_admin.py` | Use case thêm, xác nhận, ngừng dùng dòng luật |
| `api.py` | Router `/ai/calculators/rules` |
| `app/infrastructure/persistence/calculator_rule_repository.py` | Đọc/ghi bảng luật, truy vấn kiểm hiệu lực |

Quy tắc phụ thuộc: `calculators` và `tax_qa` không import nhau; cả hai chỉ dùng `app.shared.calculation` / `app.shared.money` (test kiến trúc hiện có đã bắt). `app/bootstrap.py` cấp `get_cit_calculator() -> CitCalculatorPort`.

## 4. Mô hình dữ liệu (migration 0009)

### 4.1 Bảng `calculator_rules`

| Cột | Kiểu, ràng buộc |
|---|---|
| `id` | UUID PK |
| `tax_type` | `String(20)`, CHECK `IN ('CIT')` (mở rộng khi thêm sắc thuế) |
| `rule_key` | `String(80)`, ví dụ `cit.rate.standard`, `cit.rate.tier_15`, `cit.rate.tier_17`, `cit.exclusion.related_party`, `cit.formula.taxable_income_times_rate` |
| `value` | `NUMERIC(20,6)` null được (dòng loại trừ, công thức) |
| `unit` | CHECK `IN ('rate', 'vnd', 'none')` |
| `conditions` | JSONB, kiểm bằng schema mục 4.3 khi ghi |
| `period_from` | `Integer` (năm tính thuế), NOT NULL |
| `period_to` | `Integer` null được; CHECK `period_to IS NULL OR period_to >= period_from` |
| `legal_document_id` | FK `legal_documents.id` RESTRICT |
| `verified_version_id` | FK composite `(verified_version_id, legal_document_id)` → `legal_document_versions(id, document_id)` |
| `verified_relation_ids` | JSONB mảng id `legal_document_relations` đang trỏ vào văn bản căn cứ lúc xác nhận (bảng quan hệ không có `created_at`) |
| `structure_path` | `String(512)` |
| `chunk_id` | FK `legal_chunks.id` RESTRICT |
| `source_quote` | `Text` NOT NULL: câu nguyên văn chứa con số, phải là chuỗi con của nội dung chunk |
| `status` | CHECK `IN ('active', 'needs_reverification', 'retired')` |
| `review_reason` | `Text` (lý do `needs_reverification`/`retired`) |
| `verified_by`, `verified_at` | người và thời điểm xác nhận gần nhất |
| `created_by`, `created_at`, `updated_at` | `updated_at` có `server_default now()` |

Chỉ mục: `(tax_type, status, period_from)`, `(legal_document_id)`. Cùng `rule_key` không được có hai dòng `active` chồng kỳ: kiểm trong transaction sau khi lấy advisory lock theo `hashtext(rule_key)` (không dùng `btree_gist`). Không có DELETE: câu trả lời đã lưu giữ `rule_ids`.

### 4.2 Bảng `calculator_rule_audit`

`id`, `actor_id`, `actor_roles`, `action` CHECK `IN ('create', 'confirm', 'retire', 'flag')`, `rule_id` (tham chiếu logic), `before`, `after` JSONB, `reason`, `created_at`. Bảng riêng vì `legal_admin_audit.document_id` NOT NULL và danh sách action của nó gắn với văn bản.

### 4.3 Schema `conditions` cho CIT

```text
{ "revenue_min_exclusive": Decimal | null,   # VND
  "revenue_max": Decimal | null,             # VND, bao gồm
  "revenue_period": "prior_year",            # bắt buộc với dòng tier
  "not_for": ["related_party"] }             # dòng tier 15/17
```

Key lạ hoặc sai kiểu thì từ chối (422 ở API, lỗi ở seed). `standard` và `formula` có `conditions = {}`.

## 5. Kiểm hiệu lực và luật đổi

### 5.1 Kiểm lúc tính (lớp a): luôn chạy, không phụ thuộc sự kiện

Với mỗi dòng luật `evaluate_cit` cần dùng cho kỳ `tax_year`, repository trả kèm cờ hợp lệ. Thiếu một điều thì `CitResult.status = "needs_expert"`, `expert_reasons` ghi mã:

| Điều kiện | Mã lý do |
|---|---|
| Không có dòng `active` nào phủ `tax_year` cho key cần dùng | `no_rule_for_period` |
| Dòng có `status = needs_reverification` | `rule_needs_reverification` |
| Văn bản căn cứ không `active`, hoặc `active_version_id != verified_version_id` | `source_version_changed` |
| Văn bản hoặc chunk căn cứ có `effective_to` ≤ 31/12 của `tax_year`, hoặc chunk không `active` (phương án B của Kho luật: văn bản bị thay vẫn `active`, chỉ có `effective_to`) | `source_not_effective` |
| Có quan hệ `replaces/repeals/amends` trỏ vào văn bản căn cứ mà id không nằm trong `verified_relation_ids` | `source_relation_added` |

Không kiểm `effective_from` của chunk: văn bản hướng dẫn có thể có ngày hiệu lực sau ngày đầu kỳ nhưng vẫn áp dụng cho cả kỳ (19/VBHN-BTC Điều 11 có `effective_from` 15/12/2025, hướng dẫn kỳ 2025). Kỳ áp dụng do `period_from/period_to` của dòng luật quyết định.

### 5.2 Người duyệt biết dòng nào cần xem

Không có listener. Người duyệt thấy dòng lệch bằng hai cách, cả hai đều tính trực tiếp từ DB theo đúng các điều kiện ở mục 5.1:

- `GET /ai/calculators/rules` trả `validity` của từng dòng (`ok` hoặc danh sách mã lý do).
- Script chỉ đọc `scripts/check_calculator_rules.py` in các dòng lệch (dùng sau khi công bố văn bản hoặc trước demo).

`status = needs_reverification` chỉ do người duyệt đặt khi cần đánh dấu thủ công; còn lệch phiên bản thì lớp a tự chặn mà không phải ghi gì.

### 5.3 Xác nhận lại

`confirm` tìm `source_quote` trong chunk `active` của phiên bản đang dùng có cùng `structure_path` (so sau khi gộp khoảng trắng). Đúng một chunk khớp thì trỏ lại `chunk_id`, đặt `verified_version_id = active_version_id`, `verified_relation_ids` = các quan hệ đang trỏ vào văn bản, `verified_at = now()`, `status = active`. Không khớp hoặc khớp nhiều chunk thì 409 `quote_not_found` / `quote_ambiguous`: người duyệt phải tạo dòng mới (luật đổi nội dung) hoặc ngừng dùng dòng này.

## 6. Hợp đồng với luồng chat

```python
CitFact = TypedDict("CitFact", {"fact_id": str, "field": str, "period": str | None,
                                "assertion": Literal["reported", "hypothetical"],
                                "quote": str, "superseded": bool})

class CitCalculator:
    async def compute(self, facts: list[CitFact], tax_year: int) -> CitResult: ...

@dataclass(frozen=True)
class CitResult:
    status: Literal["computed", "missing_inputs", "needs_expert", "not_applicable"]
    rate: Decimal | None          # có thể có khi chỉ thiếu thu nhập tính thuế
    amount: Decimal | None        # ROUND_HALF_UP đến đồng
    inputs: list[UsedInput]       # fact_id, field, period, value, approximate
    missing_fields: list[str]     # thứ tự hỏi: taxable_income, revenue, related_party
    expert_reasons: list[str]
    basis: Literal["reported", "hypothetical"]
    rule_ids: list[str]
    legal_basis: list[LegalBasis] # document_id, document_number, structure_path, chunk_id, source_quote
    steps: list[CalculationStep]  # label, formula, substituted, result, legal_basis_index
    warnings: list[str]           # approximate_input, incentives_not_considered, loss_no_tax
```

- `tax_year` do luồng chat truyền theo kỳ của unit đang hỏi. Calculator không dùng ngày hôm nay để chọn luật.
- `period` của fact được đọc thành năm (`"năm 2025"`, `"2025"`). `revenue` bắt buộc đúng năm `tax_year − 1`; `taxable_income` nhận năm `tax_year` hoặc không ghi kỳ; kỳ khác thì không dùng.
- Fact cờ (`related_party`, `incentive`, `new_business`) có thể kèm `value: bool | None` do luồng chat điền; không có thì calculator đọc từ quote bằng `domain/flags.py`: mọi mệnh đề nhắc tới đối tượng đều phủ định ("không", "không phải", "chưa") → `False`; đều khẳng định → `True`; lẫn lộn hoặc không nhắc → chưa biết.
- Lỗi hạ tầng (DB không sẵn sàng) ném `CalculatorUnavailable`; mọi lỗi dữ liệu trả về bằng `status`, không ném.

## 7. Đọc số tiền (`domain/money.py`)

- Đơn vị: `tỷ`, `triệu`, `nghìn`/`ngàn`, `đồng`/`đ`/`VNĐ`/`VND`.
- `"2,5 tỷ"`: dấu phẩy là thập phân. `"1.200.000.000"`: dấu chấm tách nhóm 3 chữ số. `"2.5 tỷ"`: có đơn vị và 1–2 chữ số sau dấu chấm thì là thập phân.
- `"2 tỷ 500 triệu"`: các cụm liền nhau có đơn vị giảm dần được cộng thành một số.
- Số không có đơn vị và không có chữ "đồng" (ví dụ năm `2025`) không phải tiền, trừ dạng nhóm nghìn từ một triệu trở lên (`1.200.000.000`).
- Trả `None` (không đoán) khi: quote có từ hai con số tiền trở lên, không có số, hoặc dạng mơ hồ như `"1,200 tỷ"` (dấu phẩy kèm đúng 3 chữ số).
- Doanh thu `approximate` chỉ dùng được khi cách mọi ngưỡng ít nhất 10%; nếu không thì hỏi lại.
- Từ chỉ khoảng: `khoảng`, `gần`, `xấp xỉ` → `approximate=True`; `dưới`, `không quá`, `tối đa` → chặn trên; `trên`, `hơn`, `ít nhất` → chặn dưới.
- `amounts_in_text` dùng cùng bộ đọc để luồng chat kiểm con số trong câu trả lời.

## 8. Quy tắc tính CIT (`domain/cit.py`)

Chọn dữ kiện: bỏ fact `superseded`; cùng field, cùng kỳ mà có hai giá trị khác nhau thì coi như chưa biết field đó. `basis = hypothetical` nếu có fact giả định được dùng.

| Ca | Kết quả |
|---|---|
| Doanh thu năm `tax_year − 1` ≤ ngưỡng `tier_15`, không liên kết, có thu nhập tính thuế | `computed`, 15% |
| Doanh thu trong khoảng `tier_17` | `computed`, 17% |
| Doanh thu trên ngưỡng trên của `tier_17` | `computed`, 20%; không cần `related_party` |
| Doanh thu chỉ là chặn hoặc ước lượng: khoảng giá trị nằm gọn trong một bậc | dùng bậc đó, gắn `approximate_input` |
| Khoảng giá trị cắt ngưỡng (ví dụ "khoảng 3 tỷ") | `missing_inputs: [revenue]` |
| Thiếu thu nhập tính thuế | `missing_inputs: [taxable_income]`, `rate` vẫn có nếu đã xác định |
| Chỉ có doanh thu của chính `tax_year` | `missing_inputs: [revenue]` (cần doanh thu kỳ trước liền kề) |
| Doanh thu ≤ ngưỡng trên `tier_17`, chưa biết quan hệ liên kết | `missing_inputs: [related_party]` |
| Có quan hệ liên kết hoặc là công ty con | `needs_expert`, `related_party_condition` (còn tùy doanh nghiệp liên kết) |
| Fact `incentive` báo có ưu đãi (khi luồng chat có field này) | `needs_expert`, `incentive_claimed`; không có thông tin thì vẫn tính, gắn `incentives_not_considered` |
| Thu nhập tính thuế là chặn hoặc không đọc được số | `missing_inputs: [taxable_income]` |
| Thu nhập tính thuế ≤ 0 | `computed`, `amount = 0`, `loss_no_tax` |
| Fact `new_business` là `True` (mới thành lập hoặc năm trước dưới 12 tháng) | `needs_expert`, `new_business` |
| Lớp a không đạt | `needs_expert` với mã ở mục 5.1, `rate` và `amount` đều null |

`steps` cho ca tiêu chí 1: (1) so doanh thu 2025 với ngưỡng, căn cứ Điều 10 khoản 2 và câu "kỳ tính thuế trước liền kề"; (2) không thuộc loại trừ của 19/VBHN-BTC Điều 11 khoản 4 điểm c; (3) `500.000.000 × 15% = 75.000.000`, căn cứ Điều 11 khoản 1.

## 9. API cho người duyệt

Đọc: `require_policy("legal_read")`. Ghi: `require_policy("legal_write")`. Lỗi theo `{"code","detail"}`.

Không có trang FE cho dòng luật: chỉ khoảng 6 dòng, hiếm khi đổi, nên người phụ trách AI vận hành bằng seed/script và gọi API trực tiếp; nhóm platform không cần proxy hay làm màn hình cho các route này.

| Endpoint | Hành vi |
|---|---|
| `GET /ai/calculators/rules` | Lọc `status`, `period`; mỗi dòng kèm `validity` (kết quả kiểm lớp a ngay lúc gọi). Số dòng nhỏ nên không phân trang |
| `GET /ai/calculators/rules/{id}` | Chi tiết, nội dung chunk căn cứ hiện tại, lịch sử audit |
| `POST /ai/calculators/rules` | Thêm dòng. Bắt buộc `reason`, `legal_document_id`, `structure_path`, `source_quote`. Quote không có trong chunk `active` của phiên bản đang dùng: 422 `quote_not_found`. Chồng kỳ với dòng `active` cùng key: 409 `rule_overlap`, trừ khi có `supersedes_rule_id` thì tự đóng `period_to = period_from − 1` của dòng cũ trong cùng transaction |
| `POST /ai/calculators/rules/{id}/confirm` | Mục 5.3. Body `expected_updated_at`, lệch thì 409 `stale_rule` |
| `POST /ai/calculators/rules/{id}/retire` | Bắt buộc `reason`; dòng đã `retired` thì 409 `invalid_state` |
| `POST /ai/calculators/rules/{id}/flag` | Đánh dấu thủ công `needs_reverification`, bắt buộc `reason` |

Mọi thao tác ghi đều ghi `calculator_rule_audit` trong cùng transaction. `docs/integration/PLATFORM_INTEGRATION.md` và `openapi.json` được cập nhật.

## 10. Seed

`scripts/seed_calculator_rules.py`: danh sách dòng TNDN kỳ từ 2025 nằm trong file dữ liệu có phiên bản `app/data/calculator_rules.cit.v1.json` (rule_key, value, unit, conditions, period_from, document_number, structure_path, source_quote).

- Tìm chunk theo số hiệu văn bản `active` + `structure_path` khớp đúng + `source_quote` là chuỗi con. Không thấy hoặc thấy nhiều hơn một: dừng, không ghi gì.
- Idempotent theo `(rule_key, period_from)`: dòng đã có và giống hệt thì bỏ qua; khác thì dừng và báo (sửa phải qua API để có audit).
- Không re-chunk, không nạp lại corpus. Áp 0009 và chạy seed trên DB `ai` thật cần người dùng cho phép.

## 11. Lỗi, kiểm thử, ranh giới

### Lỗi

- `CitCalculator.compute` không bao giờ trả số khi một bước kiểm không chắc chắn; mọi ca chưa xử lý được là `needs_expert` kèm mã.
- Migration 0009 chỉ thêm bảng, không đụng dữ liệu cũ; downgrade xóa hai bảng.

### Kiểm thử (không gọi model trả phí)

- Unit: bảng ca của `parse_vnd`/`amounts_in_text` (gồm ca mơ hồ trả `None`); mỗi dòng bảng mục 8; làm tròn; schema `conditions` từ chối key lạ; kiến trúc phụ thuộc.
- Integration (`ai_test`): repository chọn dòng theo kỳ; từng mã lớp a (đổi phiên bản qua publish/restore/withdraw thật của Kho luật, chunk hết hiệu lực, quan hệ mới, dòng `needs_reverification`), không cần sự kiện; API 401/403/422/409, thêm/xác nhận/ngừng dùng/đánh dấu, `supersedes_rule_id`, audit; seed idempotent và dừng khi quote không khớp hoặc khớp hai chunk; migration lên/xuống trên DB mới.
- Hồi quy: `tests/unit` một lần; `tests/integration` từng file một; `ruff check .`; `scripts/export_openapi.py --check`.
- Kiểm live trong chat chỉ sau khi phiên song song gắn xong và người dùng cho phép.

### Ranh giới với phiên song song

| Bên | Phạm vi |
|---|---|
| Spec này | `app/modules/calculators/**`, `calculator_rule_repository.py`, `models.py` (hai bảng mới), migration 0009, seed và file dữ liệu, script kiểm, bộ đánh giá (mục 12), `bootstrap.py` (`get_cit_calculator`), router trong `main.py`, test tương ứng, tài liệu tích hợp |
| Phiên song song | `tax_qa/workflows/**` (node `calculation.py`, khối CALCULATION trong prompt, kiểm con số trong câu trả lời bằng `amounts_in_text`, ánh xạ `missing_inputs` sang câu hỏi làm rõ, đối chiếu mức với đoạn luật truy hồi bằng `legal_basis`), `graph.py`, `state.py`, field `incentive` nếu thêm |

Thứ tự: calculator và migration trước, gửi `contract.py` cho phiên song song; API người duyệt và bộ đánh giá độc lập với phần gắn chat.

## 12. Bộ đánh giá TNDN

File `tests/eval/cit_calculator_cases.v1.json`, khoảng 20 ca do người viết, mỗi ca có dữ kiện dạng `CitFact`, `tax_year`, kết quả mong đợi (`status`, `rate`, `amount`, `missing_fields`, `expert_reasons`) và câu hỏi tiếng Việt tương ứng. Nhóm ca:

- Số tròn và số lẻ (ví dụ thu nhập 1.234.567.890 đồng × 17%), làm tròn đến đồng.
- Sát ngưỡng: đúng 3 tỷ, 3 tỷ + 1 đồng, đúng 50 tỷ, trên 50 tỷ.
- Cách viết tiền: "2,5 tỷ", "2.500.000.000 đồng", "2 tỷ 500 triệu" (phải trả `None` nếu không đọc chắc), "khoảng 3 tỷ".
- Thiếu dữ kiện: thiếu thu nhập tính thuế, chỉ có doanh thu năm nay, thiếu quan hệ liên kết.
- Chuyển chuyên gia: có liên kết, có ưu đãi, lỗ, giả định.

Hai cách chấm:

1. **Offline, 0 USD:** `tests/unit/test_cit_eval_cases.py` chạy `evaluate_cit` trên mọi ca với bộ luật seed giả lập; phải đạt 100%. Chạy trong hồi quy.
2. **So với LLM tự tính (có phí, cần người dùng cho phép từng lần):** `scripts/eval_cit_llm_baseline.py` gửi câu hỏi của từng ca qua `/ai/chat` hiện tại (chưa gắn calculator), đọc số tiền và mức trong câu trả lời bằng `amounts_in_text`, so với kết quả mong đợi. Ước tính trên DeepSeek vài cent cho 20 ca. Kết quả ghi `docs/verification/CIT_CALCULATOR_BASELINE_<ngày>.json` và một bảng tỉ lệ đúng vào `Báo cáo.md`; chạy lại sau khi phiên song song gắn calculator để có cột "sau".
