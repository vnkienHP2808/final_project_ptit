# Hợp đồng calculator thuế TNDN (bàn giao cho phiên `tax_qa`)

Ngày: 29/10/2026 · Spec: `docs/specs/2026-10-29-cit-calculator-design.md` · Chỉ TNDN. Calculator là code `Decimal`, không gọi LLM; LLM chỉ giải thích kết quả có sẵn.

Chưa gắn vào chat. Việc gắn nằm ở `tax_qa/workflows/**` (phiên "ai-service-rag-implementation"). `app/modules/calculators` và `app/modules/tax_qa` không import nhau; chỉ dùng hai file hợp đồng:

- `app/shared/calculation.py`: `CitFact`, `CitResult`, `UsedInput`, `CalculationStep`, `LegalBasis`, `CitCalculatorPort`, `CalculatorUnavailable`.
- `app/shared/money.py`: `scan_amounts`, `parse_vnd` (và `locate_vnd`, cùng kết quả kèm vị trí), `amounts_in_text`, `rates_in_text`, `format_vnd`, `format_rate`, `normalize_space`.

## 1. Cách gọi

```python
from app.bootstrap import get_cit_calculator          # -> CitCalculatorPort
result = await get_cit_calculator().compute(facts, tax_year)
```

`CitCalculatorPort.compute(facts: list[CitFact], tax_year: int) -> CitResult`. `tax_year` do luồng chat truyền theo kỳ của unit đang hỏi; calculator không dùng ngày hôm nay để chọn luật.

`CalculatorUnavailable` (DB luật không đọc được) nghĩa là **không ra số**: luồng chat không được tự tính thay, phải trả lời theo nhánh "chưa tính được". Mọi lỗi dữ liệu khác trả bằng `status`, không ném.

## 2. `CitFact`

| Khóa | Ý nghĩa |
|---|---|
| `fact_id`, `field`, `period`, `assertion`, `quote`, `superseded` | Lấy nguyên từ `conversation_view(state)["facts"]`. `field` được dùng: `revenue`, `taxable_income`, `related_party`, `incentive`, `new_business`; field khác bị bỏ qua |
| `superseded_by` (tùy chọn) | `str \| None`, id fact thay thế, lấy nguyên từ `conversation_view`. Có giá trị thì fact coi như `superseded` (calculator bỏ fact khi `superseded` là `True` **hoặc** `superseded_by` có giá trị), nên có thể truyền fact của `conversation_view` mà không đổi gì |
| `value` (tùy chọn) | `bool \| None`, chỉ cho fact cờ (`related_party`, `incentive`, `new_business`). Nếu có `bool` thì dùng nguyên; nếu không, calculator đọc từ `quote` bằng `domain/flags.py`: `False` chỉ khi mọi lần nhắc đối tượng trong quote đều bị phủ định; quote có "mà", "ngoài", "chỉ", "trừ", "nhưng" hoặc hai từ phủ định trong một mệnh đề thì không bao giờ đọc thành `False` (thành chưa biết); khẳng định -> `True`; lẫn lộn, câu hỏi hoặc "không rõ" -> chưa biết |

`period` đọc thành năm. `revenue` bắt buộc đúng năm `tax_year - 1`; `taxable_income` nhận năm `tax_year` hoặc không ghi kỳ (`period` là `None` hoặc rỗng); kỳ không đọc được ("năm ngoái", "2025-2026") hoặc kỳ khác thì không dùng. Fact bị thay (xem `superseded_by`) bị bỏ; cùng field cùng kỳ mà hai giá trị khác nhau, hoặc một quote trong số đó không đọc được (ví dụ "500 triệu" rồi "à nhầm, 800tr"), thì coi là chưa biết.

Số tiền trong quote đọc theo allow-list (xem §3): đúng một số tiền VND (`locate_vnd`). Từ chỉ đứng ngay trước số tiền, tối đa một: `khoảng | khoảng chừng | xấp xỉ | gần | tầm` (ước lượng, `approximate`), `không quá | tối đa | dưới` (cận trên; "dưới" là cận trên mở), `trên | hơn` (cận dưới mở), `ít nhất | tối thiểu` (cận dưới đóng; `ít nhất 50 tỷ` cắt ngưỡng 50 tỷ nên thiếu doanh thu). Với `taxable_income`, lỗ là `[bị] lỗ | âm` đứng ngay trước số tiền (không dùng cùng từ chỉ mức). Sau số tiền chỉ được dấu câu, `đồng/VNĐ/VND/đ` hoặc `năm <năm>`; mọi chữ khác ("trở lên", "mấy", "lẻ", "USD", "cho/thì/và/là...") thì không đọc được. Số viết "2.500 tỷ" (1-3 chữ số, dấu chấm, đúng 3 chữ số, rồi "tỷ") nhập nhằng nên bị từ chối; "2.500 triệu" và "2.500.000.000 đồng" vẫn đọc được. Gặp bất kỳ điều gì ngoài danh sách thì field là chưa biết.

## 3. `CitResult`

`status`: `computed`, `missing_inputs`, `needs_expert`, `not_applicable` (kiểu có sẵn, hiện `evaluate_cit` chưa trả giá trị này).

- `computed`: có `rate`, `amount` (`ROUND_HALF_UP` đến đồng), `steps`, `legal_basis`, `rule_ids`.
- `missing_inputs`: `missing_fields` theo thứ tự hỏi `taxable_income`, `revenue`, `related_party`. `rate` có thể có khi chỉ thiếu thu nhập tính thuế; **`rate` là `None` khi thiếu `related_party`** (chưa biết có áp 15%/17% hay không). `amount` luôn `None`.
- `needs_expert`: `rate` và `amount` đều `None`, không có `steps`; `expert_reasons` giải thích. Không được nêu con số.
- `basis`: `hypothetical` nếu một fact giả định được dùng, ngược lại `reported`.
- `inputs` (`UsedInput`: `fact_id`, `field`, `period`, `value`, `approximate`), `rule_ids` (là `id` của dòng `calculator_rules` trong DB, tức `RuleRow.id`, không phải `rule_key`; câu trả lời lưu lại giữ các id này theo spec 4.1; thứ tự trùng `legal_basis`), `legal_basis` (`LegalBasis`: `document_id`, `document_number`, `structure_path`, `chunk_id`, `source_quote`), `steps` (`CalculationStep`: `label`, `formula`, `substituted`, `result`, `legal_basis_index` trỏ vào `legal_basis`).

### `expert_reasons` (khi `needs_expert`)

| Mã | Nghĩa |
|---|---|
| `no_rule_for_period` | Không có dòng `active` phủ `tax_year` cho khóa cần dùng; các bậc 15%/17% không phủ liền (0, ngưỡng cao nhất] (mỗi `revenue_min_exclusive` phải bằng `revenue_max` của bậc trước); dòng 20% thiếu cận dưới `revenue_min_exclusive` hoặc cận dưới đó khác `revenue_max` của bậc cao nhất (bậc 17% bị ngừng hay hạ ngưỡng thì phát hiện được); hoặc một dòng `cit.rate.*` không có `value` hợp lệ |
| `rule_needs_reverification` | Dòng đang `needs_reverification` |
| `source_version_changed` | Văn bản căn cứ không còn `active` hoặc `active_version_id` khác phiên bản đã xác nhận |
| `source_not_effective` | Văn bản hoặc chunk căn cứ hết hiệu lực trước hết `tax_year`, hoặc chunk không `active` |
| `source_relation_added` | Có quan hệ `replaces/repeals/amends` mới trỏ vào văn bản căn cứ mà người duyệt chưa xác nhận |
| `related_party_condition` | Là công ty con hoặc có quan hệ liên kết: 15%/17% còn tùy doanh nghiệp liên kết |
| `incentive_claimed` | Có fact `incentive` báo có ưu đãi, hoặc có fact `incentive` không đọc được thành `False` (kể cả khi không chứa từ khóa): chỉ đọc ra `False` mới loại trừ được |
| `new_business` | Có fact `new_business` là `True` (mới thành lập hoặc năm trước dưới 12 tháng), hoặc không đọc được thành `False` ("không đủ 12 tháng", "hoạt động được 6 tháng" đều chuyển chuyên gia; "không phải mới thành lập" thì tính) |

Bốn mã lớp a (`rule_needs_reverification` ... `source_relation_added`) xếp trước, rồi các mã còn lại. Khi đã chọn được mức thuế (bậc hay 20%), lỗi lớp a của **mọi** dòng bậc đều tính, vì ngưỡng của các bậc quyết định việc chọn.

### `warnings` (không chặn số), thứ tự phát ra cố định

1. `approximate_input`: có số liệu "khoảng", "dưới", "trên"... (quy tắc cách ngưỡng ít nhất 10% chỉ áp dụng cho doanh thu; nếu doanh thu cắt ngưỡng thì `missing_inputs: [revenue]`. Thu nhập tính thuế ước lượng vẫn được dùng, kèm cảnh báo `approximate_input`).
2. `incentives_not_considered`: không có thông tin ưu đãi nên số chưa xét ưu đãi (luôn có khi không có fact `incentive` báo `False`).
3. `loss_no_tax`: thu nhập tính thuế <= 0 nên `amount = 0`. "lỗ"/"âm" đọc thành số âm chỉ khi là `[bị] lỗ | âm` đứng ngay trước số tiền ("lỗ 200 triệu", "bị lỗ 200 triệu"), không kèm từ chỉ mức. Mọi chỗ khác của chữ "lỗ" ("Doanh nghiệp lỗ, thu nhập tính thuế 500 triệu", "200 triệu bị lỗ", "lỗ trước thuế là 200 triệu", "chuyển lỗ", "bù lỗ", "lỗ lũy kế") thì không đoán, trả `missing_inputs: [taxable_income]`.

### Cách calculator đọc quote: allow-list (29/10, addendum)

Calculator chỉ tính khi hiểu **hết** quote; câu có bất kỳ chữ nào ngoài danh sách được phép đều bị từ chối (hỏi lại hoặc chuyển chuyên gia), không có danh sách chặn. Đọc ở `domain/quotes.py` (tiền) và `domain/flags.py` (cờ). Quy tắc ngắn:

- **Năm:** năm xuất hiện trong quote phải trùng năm của kỳ (doanh thu: `tax_year - 1`; thu nhập: `tax_year`); khác năm hoặc hai năm thì không đọc được.
- **Từ vựng theo từng field:** mỗi field (`revenue`, `taxable_income`) có bộ từ riêng; từ lạ thì field là chưa biết.
- **Cờ `False`:** chỉ khi mỗi mệnh đề có dạng đúng `[công ty/doanh nghiệp/của]* (không|chưa) ["từng"] [phải|là|có|được|bất kỳ|thuộc diện|được hưởng]* <chủ thể> [công ty/doanh nghiệp/của | "nào" (tối đa một)]*`; "bất kỳ", "thuộc diện", "được hưởng" khớp nguyên cụm. `related_party` là `False` chỉ khi có phủ định "liên kết"/"quan hệ liên kết" (phủ định riêng "công ty con" không đủ). Có chủ thể mà không có phủ định thì `True`; mọi dạng khác là chưa biết.
- **Chưa biết thì:** `related_party` -> `missing_inputs`; `incentive`/`new_business` -> `needs_expert`.
- **Phía chat nên gửi `value`:** khi người dùng chỉ trả lời có/không trống ("Không", "Không có"), hãy gửi `value: false` (hoặc `value: true`) trên fact cờ. Nếu chỉ có `quote` "Không" thì calculator không biết chủ thể nên coi là chưa biết (hỏi lại hoặc chuyển chuyên gia).
- **Hàng luật hỏng:** mỗi dòng luật được kiểm `conditions` lúc tính; dòng sai dạng, ngưỡng không phải số, hoặc bậc đầu có `revenue_max <= 0` thì `needs_expert no_rule_for_period` (không ném lỗi).

## 4. Kiểm con số trong câu trả lời

```python
from app.shared.money import scan_amounts, amounts_in_text, rates_in_text
```

- `scan_amounts` không áp danh sách từ được phép đứng sau số tiền của `parse_vnd` (câu trả lời có thể viết "75 triệu đồng trở lên"); nó vẫn ghi nhận cận ("ít nhất" là `lower_inclusive`, "trên dưới" là ước lượng).
- **Dùng `scan_amounts(text)` để kiểm câu trả lời.** Trả `list[ParsedAmount]` (có thể rỗng), hoặc **`None` khi có một token giống tiền mà không đọc được** (ví dụ `"1,200 tỷ"`). `None` nghĩa là **không thể kiểm**, không phải "không có số": phải coi câu trả lời là chưa xác minh được, không được cho qua như hợp lệ.
- `amounts_in_text(text)` trả `[]` trong trường hợp `None` ở trên, nên nó không phân biệt được "không có số" với "không đọc được"; chỉ dùng khi không cần phân biệt.
- `rates_in_text(text)` trả các mức `%` (`Decimal`, ví dụ `Decimal("0.15")`) để đối chiếu với `result.rate`.
- `format_vnd`, `format_rate`: cách viết chuẩn của số trong `steps`.
- `legal_basis[*].source_quote`: dùng để đối chiếu mức thuế với đoạn luật truy hồi.

## 5. Các dòng luật (người duyệt)

Mức thuế và ngưỡng chỉ nằm trong bảng `calculator_rules` (migration 0009), không có trong code. API quản lý: `/ai/calculators/rules` (xem `PLATFORM_INTEGRATION.md` §13), không có trang FE; vận hành bằng seed/script. Calculator chạy kiểm hiệu lực (lớp a) ở mỗi lần tính nên luật đổi thì chặn số mà không cần sự kiện.

## 6. Trạng thái triển khai (29/10)

- Migration 0009 và seed **chưa áp lên DB `ai` thật**; cần người dùng cho phép. Chưa áp thì `get_cit_calculator().compute` sẽ ném `CalculatorUnavailable` (bảng chưa tồn tại) hoặc trả `needs_expert` với `no_rule_for_period` (bảng rỗng); cả hai đều không ra số.
- Bộ đánh giá `tests/eval/cit_calculator_cases.v1.json`: 34 ca (20 ca gốc cit-01..20 và 14 cách nói gây nhầm cit-21..34 từ lần review cuối, nhóm `adversarial`, tất cả phải từ chối ra số), chấm offline đạt 34/34. Baseline LLM trả phí chưa chạy.
- Lần review cuối 29/10 tìm ra các đường đọc tiếng Việt cho ra con số sai thay vì từ chối (lỗ đặt sai chỗ, "không chỉ/mà/ngoài" với công ty con, "ít nhất", "trở lên", ngoại tệ, bậc thuế bị hở); nay đều trả `missing_inputs` hoặc `needs_expert`. Sau đó đổi sang allow-list (xem §3) và thêm cận dưới tường minh cho mức 20% (`cit.rate.standard` có `conditions = {"revenue_min_exclusive": "50000000000"}`). Hồi quy 29/10: `tests/unit` = 2004 passed; `tests/integration` chạy từng file một (38 file, ai_test): 37 file đạt, 204 test passed, 1 file lỗi là `test_erp_schema.py` (2 failed, đã biết từ trước, ngoài AI_service); `ruff check .` sạch; `export_openapi.py --check` exit 0.
