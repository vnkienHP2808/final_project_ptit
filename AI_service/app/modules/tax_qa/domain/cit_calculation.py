"""CIT calculator in chat (plan 2026-11-12-cit-calculator-chat). Code computes the tax with the calculator module
(through app.shared.calculation); the agent only explains the result. Pure functions, no I/O."""

import re
from datetime import date
from decimal import Decimal

from app.modules.tax_qa.domain.cit_income import (
    WITH_QUESTION,
    derivation_known,
    derivation_lines,
    derivation_step,
    scenario_lines,
)
from app.modules.tax_qa.domain.request_profiles import asks_no_amount
from app.shared.calculation import CitFact, CitResult
from app.shared.money import amounts_in_text, format_rate, format_vnd, normalize_space
from app.shared.periods import normal, part_of_year, period_year, relative_year, undated

CIT_FIELDS = ("revenue", "taxable_income", "related_party", "incentive", "new_business",
              "cost", "other_income", "exempt_income", "loss_carried")  # the last four: cit_income (phase 2)
FIGURES = ("revenue", "taxable_income", "cost")
FLAGS = ("related_party", "incentive", "new_business")
MISSING_NAMES = {
    "taxable_income": "thu nhập tính thuế năm {year}",
    "revenue": "tổng doanh thu năm {prior} (năm trước liền kề, dùng để chọn thuế suất)",
    "related_party": "doanh nghiệp có phải công ty con hoặc có quan hệ liên kết không",
}
EXPERT_NAMES = {
    "related_party_condition": "doanh nghiệp có quan hệ liên kết: mức thuế suất còn tùy doanh nghiệp liên kết",
    "incentive_claimed": "doanh nghiệp có ưu đãi thuế",
    "new_business": "doanh nghiệp mới thành lập hoặc năm trước hoạt động chưa đủ 12 tháng",
    "no_rule_for_period": "chưa có quy tắc thuế suất cho năm tính thuế này",
}
EXPERT_DEFAULT = "căn cứ của quy tắc tính đang chờ người duyệt xác nhận lại"


def cit_facts(state: dict) -> list[CitFact]:
    """The checked conversation facts the calculator reads (verbatim user quotes, never assistant text). Flag facts
    the rewrite split out of one user turn ("không phải là công ty con" / "không có quan hệ liên kết", live 12/11)
    are read together, joined as the user wrote them in a row: read apart, the calculator took them as two
    different answers and asked again. A mixed reading still comes out unknown (spec 2026-10-29 §6)."""
    facts, flags = [], {}
    for f in (state.get("conversation_resolution") or {}).get("active_facts", []):
        if f["field"] not in CIT_FIELDS:
            continue
        fact: CitFact = {"fact_id": f["fact_id"], "field": f["field"], "period": f.get("period"),
                         "assertion": f.get("assertion") or "reported", "quote": f["quote"],
                         "superseded": bool(f.get("superseded_by")), "superseded_by": f.get("superseded_by")}
        key = (f["field"], f.get("period") or "", f.get("source_turn_id"))
        if f["field"] in FLAGS and not fact["superseded"] and key in flags:
            flags[key]["quote"] += ", " + f["quote"]
            continue
        if f["field"] in FLAGS and not fact["superseded"]:
            flags[key] = fact
        facts.append(fact)
    return facts


def cit_tax_year(facts: list[CitFact], on_date: date, asked: int | None = None) -> int:
    """The year whose tax is asked: the latest taxable income year the user gave ("năm 2027", "năm nay"), else the
    year the question names right after the tax (`asked`, tax_year_asked), else the question date's year. Never a
    revenue year plus one: live 12/11 "Nếu năm nay doanh thu tăng lên 55 tỷ" made it next year, and the agent then
    wrote last year's 30 tỷ as this year's revenue. An income "năm trước" sets no year: the year before now or before
    the year asked (app.shared.periods)."""
    years = [y for f in facts if f["field"] == "taxable_income" and not f["superseded"]
             and (y := period_year(f["period"], on_date.year))]
    return years[-1] if years else (asked or on_date.year)


def assumed_revenue(facts: list[CitFact], tax_year: int, current_year: int) -> tuple[list[CitFact], str] | None:
    """(facts with the one undated revenue figure filed under the prior year, its quote), or None.

    "Doanh thu năm của doanh nghiệp khoảng 5 tỷ" (feedback 12/11) names no year, and the rate rests on the prior
    year's revenue, so the calculator never uses it. Read as that year's on an explicit condition the answer must
    state, it still gives the rate. Only when no revenue of that year was given and exactly one undated one was."""
    revenue = [f for f in facts if f["field"] == "revenue" and not f["superseded"]]
    if any(period_year(f["period"], current_year, tax_year) == tax_year - 1 for f in revenue):
        return None
    loose = [f for f in revenue if undated(f["period"])]
    if len(loose) != 1:
        return None
    return [{**f, "period": f"năm {tax_year - 1}"} if f is loose[0] else f for f in facts], loose[0]["quote"]


# --- prior-year revenue from the ERP invoices (spec 2026-11-15-cit-revenue-from-invoices)

REVENUE_VIEWERS = frozenset({"OWNER", "ADMIN", "ACCOUNTANT"})
ERP_QUALIFIER = "theo doanh thu hóa đơn trên hệ thống"


def may_view_revenue(roles) -> bool:
    """The company's revenue is read for these roles only (spec §5): the chat itself is open to every signed-in user."""
    return bool(REVENUE_VIEWERS.intersection(roles or ()))


def needs_erp_revenue(facts: list[CitFact], tax_year: int, current_year: int) -> bool:
    """No revenue the user gave for the prior year, nor an undated one (assumed_revenue's): the user's figure always
    wins over the invoices, even one the calculator could not read."""
    return not any(f["field"] == "revenue" and not f["superseded"]
                   and (undated(f["period"]) or period_year(f["period"], current_year, tax_year) == tax_year - 1)
                   for f in facts)


def rate_inputs_unasked(missing: list[str], facts: list[CitFact], tax_year: int, current_year: int) -> list[str]:
    """Names of what the rate still needs (prior-year revenue, related party) that the user never mentioned, asked
    with the income's parts so the user is asked once. Never one the user gave: the calculator may have refused
    its reading, and asking again would ignore it (shown())."""
    names = []
    if "revenue" in missing and needs_erp_revenue(facts, tax_year, current_year):
        names.append(MISSING_NAMES["revenue"].format(prior=tax_year - 1))
    if "related_party" in missing and not any(f["field"] == "related_party" for f in facts):
        names.append(MISSING_NAMES["related_party"])
    return names


def _day(moment) -> str:
    return moment.strftime("%d/%m/%Y")


def erp_revenue(row: dict, year: int, months: tuple[int, int] = (1, 12)) -> dict | None:
    """What the invoices of that year (or of those months) say, as plain data; None without any invoice. Invoices
    from the first month to the last are the whole period; otherwise (the software adopted in August, say) only a
    lower bound (spec §4.2)."""
    if not (row.get("sale_count") or row.get("return_count")) or row.get("first_at") is None:
        return None
    first, last = row["first_at"], row["last_at"]
    return {"year": year, "amount": str(Decimal(row["amount"]).quantize(Decimal(1))),
            "sale_count": int(row["sale_count"]), "return_count": int(row["return_count"]),
            "first": _day(first), "last": _day(last),
            "partial": not (first.month == months[0] and last.month == months[1])}


def erp_revenue_fact(summary: dict) -> CitFact:
    """The calculator's input: read by code, so it carries the amount and no user quote; never put in the history."""
    return {"fact_id": f"erp:revenue:{summary['year']}", "field": "revenue", "period": f"năm {summary['year']}",
            "assertion": "reported", "quote": "", "superseded": False, "amount": summary["amount"],
            "bound": "lower_inclusive" if summary["partial"] else "exact", "source": "erp_invoices"}


def _count(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def erp_line(erp: dict | None) -> str:
    """The data line about the invoices for the agent; empty when they were not consulted."""
    if not erp:
        return ""
    if erp.get("denied"):
        return ("- Tài khoản người hỏi không có quyền xem doanh thu của doanh nghiệp trên hệ thống, nên doanh thu "
                "không được lấy từ hệ thống. Câu trả lời phải nói rõ: \"Tài khoản của anh/chị không có quyền xem "
                "doanh thu của doanh nghiệp trên hệ thống\", và mời người dùng tự cho số hoặc nhờ kế toán/chủ "
                "doanh nghiệp hỏi. Không nêu hay đoán doanh thu của doanh nghiệp. " + WITH_QUESTION)
    amount = format_vnd(Decimal(erp["amount"]))
    span = (f"{_count(erp['sale_count'])} hóa đơn bán, {_count(erp['return_count'])} hóa đơn trả hàng, từ "
            f"{erp['first']} đến {erp['last']}")
    if not erp.get("used"):
        return (f"- Hóa đơn trên hệ thống năm {erp['year']} chỉ có từ {erp['first']} đến {erp['last']} (tổng {amount}, "
                "chưa gồm VAT), chưa đủ cả năm nên không dùng để chọn thuế suất. Câu trả lời phải nêu số này để "
                "người dùng tham khảo (nói rõ hóa đơn trên hệ thống chỉ có từ ngày đến ngày như trên) và hỏi tổng "
                f"doanh thu cả năm {erp['year']}. " + WITH_QUESTION)
    line = (f"- Doanh thu năm {erp['year']} dùng để chọn thuế suất lấy từ hóa đơn trên hệ thống: {amount} ({span}); "
            "đã trừ trả hàng và chiết khấu, chưa gồm VAT và thu nhập khác ngoài bán hàng. Người dùng không tự nêu số "
            "này: câu trả lời phải nói rõ nguồn này (được nói \"theo hóa đơn trên hệ thống\") và mời người dùng cho số "
            "đúng nếu doanh thu thực tế khác.")
    if erp["partial"]:
        line += (f" Hóa đơn chỉ có từ {erp['first']} đến {erp['last']}, nên đây là mức tối thiểu của doanh thu cả "
                 "năm; như vậy đã đủ để chọn thuế suất.")
    return line


def cit_applies(state: dict) -> bool:
    """A CIT turn with a revenue or income figure, or about a quarter or a month (its provisional-payment passage is
    pinned, phase 2 step 5b). Not the request classifier: it missed "phải ước tính đóng bao nhiêu tiền" (feedback
    12/11), and the calculator costs one database read."""
    if not (_is_cit(state) and state.get("on_date")):
        return False
    return (any(f["field"] in FIGURES for f in cit_facts(state))
            or (part_of_year_asked(state) and not asks_no_amount(state)))  # "đổi loại hình tháng 3/2026" is a fact


def _is_cit(state: dict) -> bool:
    return state.get("tax_type") == "CIT" or any(u.get("tax_type") == "CIT" for u in state.get("request_units", []))


# --- a tax amount asked with no figure yet (feedback 15/11: "thuế TNDN năm nay bao nhiêu" computed nothing)
_AMOUNT = re.compile(r"phải (?:nộp|đóng)|(?:nộp|đóng) (?:khoảng )?bao nhiêu|bao nhiêu tiền|số (?:tiền )?thuế|tiền thuế"
                     r"|tính (?:giúp |hộ |giùm )?(?:số |tiền )?thuế|(?:ước|tạm) tính")
_HOW_MUCH = re.compile(r"(?<!\w)bao (?:nhiêu|nhiu)(?!\w)")
_RATE = re.compile(r"thuế suất|%|phần trăm")
_PERIOD = re.compile(r"(?<!\w)năm (?:nay|ngoái|trước)(?!\w)|(?<!\d)(?:19|20)\d{2}(?!\d)")
_TAX_YEAR = re.compile(r"(?:tndn|thu nhập doanh nghiệp)(?:\s+(?:phải|cần|nộp|đóng|tạm|tính|của|công|ty|mình|cho|trong"
                       r"|cả|doanh|nghiệp))*\s+năm\s+(nay|ngoái|trước|(?:19|20)\d{2})(?!\d)")


def _texts(state: dict) -> list[str]:
    units = state.get("request_units", [])
    return [t for t in (state.get("question"), *(u.get("query") for u in units),
                        *(u.get("request_quote") for u in units)) if t]


def _asks_amount(text: str) -> bool:
    """The text asks how much tax, not which rate: "thuế suất TNDN năm 2026 là bao nhiêu" asks a rate."""
    return bool(_AMOUNT.search(text) or (_HOW_MUCH.search(text) and not _RATE.search(text)))


def amount_asked(state: dict) -> bool:
    """A CIT turn that asks the tax amount of a named period with no figure given yet: the calculator then asks for
    the figures (and, for the roles allowed, shows the invoices of the period). Only with the phase 2 flag: before it
    nothing could be computed without a figure."""
    if not (_is_cit(state) and state.get("on_date")) or asks_no_amount(state):
        return False
    return any(_asks_amount(t) and (_PERIOD.search(t) or part_of_year(t)) for t in map(normal, _texts(state)))


def tax_year_asked(texts: list[str], current_year: int) -> int | None:
    """The year written right after the tax's name ("thuế TNDN năm 2025", "thu nhập doanh nghiệp phải nộp năm nay"),
    when the texts name exactly one; a year after "doanh thu" is a revenue year and never read here."""
    years = {relative_year(f"năm {m}", current_year, current_year) if not m.isdigit() else int(m)
             for text in texts for m in _TAX_YEAR.findall(normal(text))}
    years.discard(None)
    return years.pop() if len(years) == 1 else None


def part_of_year_asked(state: dict) -> bool:
    """The turn names a quarter or a month (app.shared.periods.part_of_year) in its question or a request unit.
    Units are rewritten with the conversation, so a follow-up keeps the quarter: feedback 12/11 "Doanh thu năm của
    doanh nghiệp khoảng 5 tỷ" after "TNDN quý 3" became "ước tính … thuế TNDN … quý 3 … doanh thu năm khoảng 5 tỷ"."""
    return any(part_of_year(text) for text in _texts(state))


def calculation_view(result: CitResult, tax_year: int, labels: list[str | None], assumed: str | None = None,
                     provisional: str | None = None, erp: dict | None = None, income: dict | None = None,
                     income_source: str | None = None) -> dict:
    """The result as plain data for the state, trace and prompt; `labels[i]` is the context label of
    result.legal_basis[i] (None when that passage could not be pinned); `assumed` is the quote of an undated
    revenue the calculator read as the prior year's (assumed_revenue); `provisional` is the context label of
    result.provisional_basis, given only on a turn about a quarter or a month; `erp` is what the invoices said
    (erp_revenue plus `used`), or {"denied": True} for a user who may not see the revenue; `income` is the taxable
    income made from its parts (cit_income.derivation), `income_source` the context label of its passage."""
    assumption = {"quote": assumed, "year": tax_year - 1} if assumed else None
    def source(index: int | None) -> str | None:
        return labels[index] if index is not None and index < len(labels) else None

    from_invoices = bool(erp and erp.get("used"))
    # a lower bound from partial invoices sets the approximate warning; its own wording says it better
    approximate = "approximate_input" in result.warnings and not (from_invoices and erp["partial"])
    qualifier = [text for flag, text in ((result.basis == "hypothetical", "theo giả định người dùng nêu"),
                                         (approximate, "theo số ước lượng"),
                                         (from_invoices, ERP_QUALIFIER),
                                         (bool(income and "income" in income),
                                          "theo chi phí được trừ người dùng cung cấp"),
                                         (bool(assumption), assumption and assumption_text(assumption))) if flag]
    return {"status": result.status, "tax_year": tax_year,
            "rate": format_rate(result.rate) if result.rate is not None else None,
            "conditional_rate": format_rate(result.conditional_rate) if result.conditional_rate is not None else None,
            "amount": format_vnd(result.amount) if result.amount is not None else None,
            "steps": [step for step in [derivation_step(income, income_source) if income else None] if step]
                     + [{"label": s.label, "substituted": s.substituted, "result": s.result,
                       "source": source(s.legal_basis_index),
                       "quote": result.legal_basis[s.legal_basis_index].source_quote
                       if s.legal_basis_index is not None and s.legal_basis_index < len(result.legal_basis) else None}
                      for s in result.steps],
            "rate_source": next((label for label in labels if label), None),
            "missing": list(result.missing_fields), "expert_reasons": list(result.expert_reasons),
            "warnings": list(result.warnings), "qualifier": "; ".join(qualifier), "assumption": assumption,
            "rule_ids": list(result.rule_ids), "provisional_source": provisional,
            **({"erp_revenue": erp} if erp else {}), **({"income_derivation": income} if income else {})}


def assumption_text(assumption: dict) -> str:
    return f"nếu \"{assumption['quote']}\" là tổng doanh thu năm {assumption['year']}"


def shown(view: dict | None) -> bool:
    """Only what the calculator established reaches the agent: an amount, a rate or a reason for an expert. Its
    reader refuses every figure it does not fully understand (live 12/11: "Doanh thu năm trước … 30 tỷ"), so its
    "missing" alone would make the agent ask for what the user already gave."""
    return bool(view) and (view["status"] in {"computed", "needs_expert"}
                           or bool(view["rate"] or view.get("conditional_rate")))


def calculation_block(view: dict | None) -> str:
    """The data block appended after the company profile, beside the pinned VAT rules hint (no prompt version)."""
    provisional = view.get("provisional_source") if view else None
    invoices = erp_line(view.get("erp_revenue")) if view else ""
    income = view.get("income_derivation") if view else None
    # the amounts per rate case are also the period's own estimates (live 16/11: told "số của cả năm", the agent
    # called the quarter's 151.985.179 đồng a yearly figure)
    estimate = bool(income and "income" in income and not income["annual"]) and (
        view["status"] == "computed" or bool(view.get("rate_scenarios")))
    pending = bool(income and "income" not in income and not income["annual"])
    if not shown(view):
        extra = [line for line in (invoices, *derivation_lines(income), *scenario_lines(view),
                                   provisional and provisional_line(provisional, estimate, pending)) if line]
        return "\n".join(["", "DỮ LIỆU THUẾ TNDN TỪ CODE (khi viết cho người dùng, không nhắc tới code, máy tính "
                          "hay hệ thống tính):", *extra]) if extra else ""
    year = view["tax_year"]
    lines = ["", "KẾT QUẢ TÍNH THUẾ TNDN BẰNG CODE (máy tính của hệ thống, từ dữ kiện người dùng; dùng đúng các số "
             "này, không tự tính số khác; statement nêu số thuế dẫn [C#] của bước tính; khi viết cho người dùng, "
             "không nhắc tới code, máy tính hay hệ thống tính: nêu kết quả và giả định như cách bạn tính):",
             f"- Năm tính thuế: {year}"]
    lines += [f"- {s['label']}: {s['substituted']} = {s['result']}" + (f" [{s['source']}]" if s["source"] else "")
              for s in view["steps"]]
    if view["status"] == "computed":
        lines.append(f"- Số thuế: {view['amount']}" + (f" ({view['qualifier']})" if view["qualifier"] else ""))
    elif view["rate"]:
        lines.append(f"- Thuế suất đã xác định: {view['rate']}"
                     + (f" [{view['rate_source']}]" if view["rate_source"] else ""))
    elif view.get("conditional_rate"):
        lines.append(f"- Thuế suất theo bậc doanh thu: {view['conditional_rate']}, chỉ áp dụng khi doanh nghiệp không "
                     "là công ty con và không có quan hệ liên kết (người dùng chưa cho biết; nêu rõ điều kiện này)"
                     + (f" [{view['rate_source']}]" if view["rate_source"] else ""))
    if view.get("assumption"):
        lines.append(f"- Giả định khi tính: người dùng nêu \"{view['assumption']['quote']}\" mà không nói năm nào; "
                     f"phép tính coi đó là tổng doanh thu năm {view['assumption']['year']} (năm trước liền kề, căn cứ "
                     "chọn thuế suất). Câu trả lời phải nêu rõ giả định này và mời người dùng xác nhận.")
    if invoices:
        lines.append(invoices)
    lines += derivation_lines(income)
    # the taxable income missing: the derivation lines ask for its parts instead
    missing = [m for m in view["missing"] if not (income and m == "taxable_income")]
    if missing:
        names = [MISSING_NAMES.get(m, m).format(year=year, prior=year - 1) for m in missing]
        lines.append("- Chưa tính được số thuế, còn thiếu: " + "; ".join(names)
                     + ". Chỉ hỏi lại các dữ kiện này khi người dùng cần số tiền.")
    if view["status"] == "needs_expert":
        lines.append("- Không ra được số thuế vì: " + "; ".join(expert_reasons(view)) + ".")
    if provisional:
        lines.append(provisional_line(provisional, estimate, pending))
    return "\n".join(lines)


def provisional_line(label: str, estimate: bool = False, pending: bool = False) -> str:
    """No rule text in code: the passage says how a quarter's provisional payment is set; code only points at it.
    `estimate`: the amount above is the period's own estimate from its taxable income (cit_income), not the year's;
    `pending`: that estimate waits for the figures the derivation lines ask for."""
    if pending:
        return (f"- Tạm nộp theo quý: quy định về số thuế TNDN tạm nộp theo quý ở [{label}], nêu quy định đó và dẫn "
                f"[{label}]. Khi người dùng cho đủ số liệu của kỳ được hỏi như nêu ở trên, sẽ tạm tính được số thuế "
                "của kỳ đó (thu nhập tính thuế của kỳ nhân thuế suất) để tham khảo; vì vậy hỏi đúng các số của kỳ "
                "đó, không hỏi số cả năm.")
    if estimate:
        return (f"- Tạm nộp theo quý: quy định về số thuế TNDN tạm nộp theo quý ở [{label}], nêu quy định đó và dẫn "
                f"[{label}]. Số đã tính ở trên là số tạm tính từ thu nhập tính thuế của kỳ được hỏi nhân thuế suất, "
                "để tham khảo; số tạm nộp do doanh nghiệp tự xác định theo quy định đó.")
    return (f"- Tạm nộp theo quý: câu hỏi nhắc tới một quý hoặc tháng; quy định về số thuế TNDN tạm nộp theo quý ở "
            f"[{label}], nêu quy định đó và dẫn [{label}]. Số đã tính ở trên (nếu có) là số của cả năm; không tự đặt "
            "ra công thức tính số tạm nộp của một quý hoặc tháng mà nguồn không nêu.")


def expert_reasons(view: dict) -> list[str]:
    return list(dict.fromkeys(EXPERT_NAMES.get(r, EXPERT_DEFAULT) for r in view["expert_reasons"]))


def calculation_known(view: dict | None) -> str:
    """Every figure the calculator printed: the code check accepts them as given, like the user's own numbers."""
    if not view:
        return ""
    erp = view.get("erp_revenue") or {}
    invoices = ([format_vnd(Decimal(erp["amount"])), f"{_count(erp['sale_count'])} hóa đơn bán",
                 f"{_count(erp['return_count'])} hóa đơn trả hàng", erp["first"], erp["last"]]
                if erp.get("amount") is not None else [])
    return "\n".join([*(f"{s['substituted']} = {s['result']}" for s in view["steps"]),
                      *(v for v in (view["rate"], view.get("conditional_rate"), view["amount"]) if v), *invoices,
                      *derivation_known(view.get("income_derivation")),
                      *(f"{c['substituted']} = {c['amount']}" for c in view.get("rate_scenarios") or []),
                      *(c["rate_text"] for c in view.get("rate_scenarios") or [])])


def _quote_index(quotes: list[str], source_quote: str) -> int | None:
    wanted = normalize_space(source_quote)
    for i, quote in enumerate(quotes, 1):
        if wanted and wanted in normalize_space(quote):
            return i
    return None


def guaranteed_statement(view: dict | None, kept: list[dict], chunks: list[dict]) -> dict | None:
    """When the calculator computed the tax and no kept statement states that amount, one statement made by code
    from the calculator's own step, citing the formula passage it rests on. None otherwise."""
    if not view or view["status"] != "computed" or not view["steps"]:
        return None
    amount = {a.value for a in amounts_in_text(view["amount"])}
    if any(amount & {a.value for a in amounts_in_text(s["text"])} for s in kept):
        return None
    step = view["steps"][-1]
    chunk = next((c for c in chunks if c["label"] == step["source"]), None)
    index = _quote_index(chunk["quotes"], step["quote"] or "") if chunk else None
    if index is None:
        return None
    qualifier = f" ({view['qualifier']})" if view["qualifier"] else ""
    return {"text": f"Số thuế TNDN năm {view['tax_year']} ước tính{qualifier}: {step['substituted']} = "
                    f"{step['result']}.",
            "refs": [[step["source"], index]], "quotes": [chunk["quotes"][index - 1]]}
