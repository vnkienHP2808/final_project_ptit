"""CIT calculator in chat (plan 2026-11-12-cit-calculator-chat). Code computes the tax with the calculator module
(through app.shared.calculation); the agent only explains the result. Pure functions, no I/O."""

from datetime import date

from app.shared.calculation import CitFact, CitResult
from app.shared.money import amounts_in_text, format_rate, format_vnd, normalize_space
from app.shared.periods import part_of_year, period_year, undated

CIT_FIELDS = ("revenue", "taxable_income", "related_party", "incentive", "new_business")
FIGURES = ("revenue", "taxable_income")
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


def cit_tax_year(facts: list[CitFact], on_date: date) -> int:
    """The year whose tax is asked: the latest taxable income year the user gave ("năm 2027", "năm nay"), else the
    question date's year. Never a revenue year plus one: live 12/11 "Nếu năm nay doanh thu tăng lên 55 tỷ" made it
    next year, and the agent then wrote last year's 30 tỷ as this year's revenue. An income "năm trước" sets no
    year: the year before now or before the year asked (app.shared.periods)."""
    years = [y for f in facts if f["field"] == "taxable_income" and not f["superseded"]
             and (y := period_year(f["period"], on_date.year))]
    return years[-1] if years else on_date.year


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


def cit_applies(state: dict) -> bool:
    """A CIT turn with a revenue or income figure, or about a quarter or a month (its provisional-payment passage is
    pinned, phase 2 step 5b). Not the request classifier: it missed "phải ước tính đóng bao nhiêu tiền" (feedback
    12/11), and the calculator costs one database read."""
    cit = state.get("tax_type") == "CIT" or any(u.get("tax_type") == "CIT" for u in state.get("request_units", []))
    if not (cit and state.get("on_date")):
        return False
    return any(f["field"] in FIGURES for f in cit_facts(state)) or part_of_year_asked(state)


def part_of_year_asked(state: dict) -> bool:
    """The turn names a quarter or a month (app.shared.periods.part_of_year) in its question or a request unit.
    Units are rewritten with the conversation, so a follow-up keeps the quarter: feedback 12/11 "Doanh thu năm của
    doanh nghiệp khoảng 5 tỷ" after "TNDN quý 3" became "ước tính … thuế TNDN … quý 3 … doanh thu năm khoảng 5 tỷ"."""
    units = state.get("request_units", [])
    texts = [state.get("question"), *(u.get("query") for u in units), *(u.get("request_quote") for u in units)]
    return any(part_of_year(text) for text in texts if text)


def calculation_view(result: CitResult, tax_year: int, labels: list[str | None], assumed: str | None = None,
                     provisional: str | None = None) -> dict:
    """The result as plain data for the state, trace and prompt; `labels[i]` is the context label of
    result.legal_basis[i] (None when that passage could not be pinned); `assumed` is the quote of an undated
    revenue the calculator read as the prior year's (assumed_revenue); `provisional` is the context label of
    result.provisional_basis, given only on a turn about a quarter or a month."""
    assumption = {"quote": assumed, "year": tax_year - 1} if assumed else None
    def source(index: int | None) -> str | None:
        return labels[index] if index is not None and index < len(labels) else None

    qualifier = [text for flag, text in ((result.basis == "hypothetical", "theo giả định người dùng nêu"),
                                         ("approximate_input" in result.warnings, "theo số ước lượng"),
                                         (bool(assumption), assumption and assumption_text(assumption))) if flag]
    return {"status": result.status, "tax_year": tax_year,
            "rate": format_rate(result.rate) if result.rate is not None else None,
            "conditional_rate": format_rate(result.conditional_rate) if result.conditional_rate is not None else None,
            "amount": format_vnd(result.amount) if result.amount is not None else None,
            "steps": [{"label": s.label, "substituted": s.substituted, "result": s.result,
                       "source": source(s.legal_basis_index),
                       "quote": result.legal_basis[s.legal_basis_index].source_quote
                       if s.legal_basis_index is not None and s.legal_basis_index < len(result.legal_basis) else None}
                      for s in result.steps],
            "rate_source": next((label for label in labels if label), None),
            "missing": list(result.missing_fields), "expert_reasons": list(result.expert_reasons),
            "warnings": list(result.warnings), "qualifier": "; ".join(qualifier), "assumption": assumption,
            "rule_ids": list(result.rule_ids), "provisional_source": provisional}


def assumption_text(assumption: dict) -> str:
    return f"nếu «{assumption['quote']}» là tổng doanh thu năm {assumption['year']}"


def shown(view: dict | None) -> bool:
    """Only what the calculator established reaches the agent: an amount, a rate or a reason for an expert. Its
    reader refuses every figure it does not fully understand (live 12/11: "Doanh thu năm trước … 30 tỷ"), so its
    "missing" alone would make the agent ask for what the user already gave."""
    return bool(view) and (view["status"] in {"computed", "needs_expert"}
                           or bool(view["rate"] or view.get("conditional_rate")))


def calculation_block(view: dict | None) -> str:
    """The data block appended after the company profile, beside the pinned VAT rules hint (no prompt version)."""
    provisional = view.get("provisional_source") if view else None
    if not shown(view):
        return "\n".join(["", "DỮ LIỆU THUẾ TNDN TỪ CODE (khi viết cho người dùng, không nhắc tới code, máy tính "
                          "hay hệ thống tính):", provisional_line(provisional)]) if provisional else ""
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
        lines.append(f"- Giả định khi tính: người dùng nêu «{view['assumption']['quote']}» mà không nói năm nào; "
                     f"phép tính coi đó là tổng doanh thu năm {view['assumption']['year']} (năm trước liền kề, căn cứ "
                     "chọn thuế suất). Câu trả lời phải nêu rõ giả định này và mời người dùng xác nhận.")
    if view["missing"]:
        names = [MISSING_NAMES.get(m, m).format(year=year, prior=year - 1) for m in view["missing"]]
        lines.append("- Chưa tính được số thuế, còn thiếu: " + "; ".join(names)
                     + ". Chỉ hỏi lại các dữ kiện này khi người dùng cần số tiền.")
    if view["status"] == "needs_expert":
        lines.append("- Không ra được số thuế vì: " + "; ".join(expert_reasons(view)) + ".")
    if provisional:
        lines.append(provisional_line(provisional))
    return "\n".join(lines)


def provisional_line(label: str) -> str:
    """No rule text in code: the passage says how a quarter's provisional payment is set; code only points at it."""
    return (f"- Tạm nộp theo quý: câu hỏi nhắc tới một quý hoặc tháng; quy định về số thuế TNDN tạm nộp theo quý ở "
            f"[{label}], nêu quy định đó và dẫn [{label}]. Số đã tính ở trên (nếu có) là số của cả năm; không tự đặt "
            "ra công thức tính số tạm nộp của một quý hoặc tháng mà nguồn không nêu.")


def expert_reasons(view: dict) -> list[str]:
    return list(dict.fromkeys(EXPERT_NAMES.get(r, EXPERT_DEFAULT) for r in view["expert_reasons"]))


def calculation_known(view: dict | None) -> str:
    """Every figure the calculator printed: the code check accepts them as given, like the user's own numbers."""
    if not view:
        return ""
    return "\n".join([*(f"{s['substituted']} = {s['result']}" for s in view["steps"]),
                      *(v for v in (view["rate"], view.get("conditional_rate"), view["amount"]) if v)])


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
