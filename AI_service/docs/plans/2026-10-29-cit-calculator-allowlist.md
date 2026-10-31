# CIT Calculator — allow-list quote reader + explicit standard-rate bound (addendum plan)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax.

**Goal:** The calculator computes from a user quote only when it understands EVERY word of it; anything else is a refusal (ask again / expert). The 20% rate gets an explicit lower bound so a missing or lowered top tier is detected.

**Why:** the final review of `docs/plans/2026-10-29-cit-calculator.md` showed the block-list reader keeps leaking wrong numbers ("trên mức 50 tỷ" → 17%, "ít hơn 60 tỷ" → 20%, "500 triệu, năm ngoái lỗ" → 0, "không có công ty con. Có công ty mẹ" → 15%), and that a retired/lowered top tier yields 20% undetectably. The user approved the allow-list approach on 29/10/2026.

**Spec:** `AI_service/docs/specs/2026-10-29-cit-calculator-design.md` (§7, §8 are superseded on the points below). Global Constraints of the main plan apply unchanged.

## Global Constraints (additions)
- Direction of errors: a quote the reader does not fully understand is ALWAYS a refusal. A wrong rate or amount is never acceptable.
- `app/shared/money.py` (`parse_vnd`, `scan_amounts`, `amounts_in_text`, `rates_in_text`, formatting) keeps its public behaviour for the answer check; the calculator stops depending on its qualifier heuristics.
- The 34 eval cases and every existing test keep passing, except tests that assert a now-intentional refusal (change them to the refusal and list each in the report).

## Review Focus
1. Real chat quotes must still compute: "Tổng doanh thu năm 2025 là 2,5 tỷ đồng", "thu nhập tính thuế TNDN năm 2026 đã xác định là 500 triệu đồng", "nếu thu nhập tính thuế là 800 triệu", "500.000.000 đồng". Task 1 pins them.
2. Every wrong-number probe from the final re-review must refuse. Task 1 pins them (copy them from `.superpowers/sdd/2026-10-29-cit-calculator/final-rereview-probes.md`).
3. A flag quote with an unknown word must never read False. Task 1 pins it.
4. Top tier retired / lowered must give `no_rule_for_period`. Task 2 pins it.

---

### Task 1: Allow-list quote reader

**Files:**
- Create: `app/modules/calculators/domain/quotes.py`
- Modify: `app/modules/calculators/domain/cit.py` (use the reader; delete the block-list loss/qualifier logic that the reader replaces), `app/modules/calculators/domain/flags.py` (allow-list rules below)
- Test: `tests/unit/test_cit_quotes.py`; update `tests/unit/test_cit_rules.py`, `tests/unit/test_cit_final_review.py` only where a refusal is now intended

**Interfaces:**
- Produces: `read_amount(quote: str, field: Literal["revenue", "taxable_income"]) -> QuoteAmount | None` where `QuoteAmount(value: Decimal, bound: Literal["exact","upper","upper_exclusive","lower","lower_inclusive"], approximate: bool, loss: bool)`; `read_flag(fact)` keeps its signature.

**Amount rule (exact):**
1. Lowercase, NFC-normalise. Tokenise into words; punctuation `, . ; : ( ) ! ?` and line breaks are separators (a `.`/`,` inside a number such as `2,5` or `1.200.000` is part of the number).
2. Exactly one money amount must be present, read with `app.shared.money.parse_vnd` on the quote (None → refuse). Compound "2 tỷ 500 triệu" counts as one.
3. Every non-number token must be in the vocabulary, else refuse:
   - field words: `tổng doanh thu thu nhập tính thuế tndn chịu của doanh nghiệp công ty siêu thị cửa hàng bán lẻ`
   - period words: `năm` and a 4-digit year `19xx|20xx`, `kỳ`
   - verbs/fillers: `là đạt được đã xác định có`
   - hypothetical markers: `nếu giả sử giả định`
   - currency: `đồng vnđ vnd đ`
   - qualifiers, allowed ONLY as the words immediately before the amount (nothing between): approximate `khoảng | xấp xỉ | gần | tầm | khoảng chừng`; upper `không quá | tối đa` (inclusive) and `dưới` (exclusive → `upper_exclusive`); lower `trên | hơn` (exclusive → `lower`) and `ít nhất | tối thiểu` (inclusive → `lower_inclusive`). Any qualifier elsewhere, or two qualifiers, → refuse.
   - loss (taxable_income only): `lỗ` or `âm`, optionally preceded by `bị`, ONLY immediately before the amount → `loss=True`. Anywhere else → refuse.
4. No token after the amount except currency words and `năm <year>` / `<year>`.
5. The vocabulary is a module constant with a comment "add words only with a test"; no regex beyond tokenising.

**Flag rule (exact), `flags.py`:**
- Clauses split on `, ; . ! ?`, line breaks, ` và `. Subject keywords as today.
- `False` only when (a) every token of the quote is in the flag vocabulary for that field (negators `không chưa`; connectors `phải là có thuộc diện được hưởng bất kỳ nào từng`; subject words for the field; neutral `công ty doanh nghiệp của`), and (b) every clause that mentions a keyword has a negator directly before the keyword phrase (connectors allowed between).
- `True` when some clause mentions a keyword with no negator anywhere in that clause and no hedge (`không rõ`, `không biết`, `chưa rõ`, `?`). For `new_business` the phrases `mới thành lập`, `chưa đủ 12 tháng`, `dưới 12 tháng` are `True`.
- Otherwise `None`.
- `cit.py`: a `related_party` fact reading `None` → missing `related_party` (ask). An `incentive` or `new_business` fact that mentions its keyword but reads `None` → `needs_expert` (`incentive_claimed` / `new_business`) — it cannot be ruled out.

- [ ] Step 1: failing tests — Review Focus 1–3 lists, plus: each vocabulary category accepted in place; a qualifier one word away refused; `dưới 3 tỷ` → `upper_exclusive` fits tier_15; `ít nhất 50 tỷ` refused for revenue (straddles); `lỗ 200 triệu` → 0 / `loss_no_tax`; `500 triệu, năm ngoái lỗ` refused; `không có công ty con. có công ty mẹ` not False; `là công ty con của tập đoàn ABC` → True.
- [ ] Step 2: RED. Step 3: implement. Step 4: GREEN: `tests/unit/test_cit_quotes.py`, `test_cit_rules.py`, `test_cit_final_review.py`, `test_cit_eval_cases.py`, then `tests/unit` once; ruff.
- [ ] Step 5: checkpoint (list files; no git).

### Task 2: Explicit lower bound for the standard rate + docs + regression

**Files:**
- Modify: `app/modules/calculators/domain/conditions.py` (`cit.rate.standard` accepts exactly `{"revenue_min_exclusive": <VND>}`), `app/modules/calculators/domain/cit.py`, `app/modules/calculators/application/rules_admin.py` (`check_value_against_quote`: the standard row's threshold is checked against the top tier's `revenue_max` at compute time, not against its own quote — the 20% clause does not state 50 tỷ), `app/data/calculator_rules.cit.v1.json` (standard gets `"conditions": {"revenue_min_exclusive": "50000000000"}`), `tests/integration/calculator_helpers.py` / `tests/unit/cit_rule_fixtures.py` FALLBACK (mirror the seed), docs.
- Test: `tests/unit/test_cit_rules.py`, `tests/unit/test_calculator_contract.py`, `tests/integration/test_calculator_seed.py`

**Rule (exact):** tiers sorted by `revenue_max` must be contiguous from 0 AND the last tier's `revenue_max` must equal the standard row's `revenue_min_exclusive`; otherwise `needs_expert no_rule_for_period`. Standard applies only when the revenue interval lies entirely above `standard.revenue_min_exclusive`.

- [ ] Step 1: failing tests: tier_17 removed → 10 tỷ and 50 tỷ give `no_rule_for_period`; tier_17 max lowered to 40 tỷ → 45 tỷ gives `no_rule_for_period`; tier_15 max 50 tỷ with tier_17 gone → `no_rule_for_period`; standard without the condition → refused by `validate_conditions`; seed still creates 6 rows on the helper documents.
- [ ] Step 2: RED. Step 3: implement. Step 4: GREEN.
- [ ] Step 5: docs — update only the 29/10 calculator sections of `docs/integration/CALCULATOR_CONTRACT.md` (§3 reader is allow-list; refusals), `docs/integration/PLATFORM_INTEGRATION.md` §13 (remove the documented top-tier residual), `PROJECT_SYNC.md`, `docs/CLAUDE_HANDOFF_20261028.md`, `C:\Đồ_án\Tailieu\Báo cáo.md` §9.58 (one paragraph: block-list → allow-list and why; numbers). Re-read each file before editing (a parallel session edits docs).
- [ ] Step 6: full regression: `tests/unit` once; every `tests/integration` file one at a time (per-file table; known `test_erp_schema.py` 2 failed); `ruff check .`; `scripts/export_openapi.py --check`. Put the numbers into the docs.
- [ ] Step 7: checkpoint.
