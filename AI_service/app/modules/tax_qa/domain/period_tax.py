"""VAT and PIT of a period computed from the ERP, as the agent sees them (spec 2026-11-16 §7). Pure, no I/O.

Code computes (calculators/domain/vat.py, pit.py); the agent only explains. This module reads what the question
asks, writes the data block and the figures the number check accepts, the statements code adds when the answer
leaves an amount out, and the list of figures the user may add.
"""

import calendar
import re
from datetime import date
from decimal import Decimal

from app.modules.tax_qa.domain.cit_income import erp_derivation_notes, likely_case, unlikely_cases
from app.modules.tax_qa.domain.product_resolution import normalized
from app.modules.tax_qa.domain.request_profiles import asks_no_amount
from app.shared.calculation import PERIOD_INPUTS, CitFact
from app.shared.money import scan_amounts
from app.shared.periods import months_asked, span_label

NAMES = {"VAT": "thuế GTGT", "PIT": "thuế TNCN", "CIT": "thuế TNDN"}
_TAXES = {
    "VAT": r"\b(?:gtgt|vat|gia tri gia tang)\b",
    "PIT": r"\b(?:tncn|thu nhap ca nhan)\b",
    "CIT": r"\b(?:tndn|thu nhap doanh nghiep)\b",
}
# "phải nộp tờ khai/hồ sơ … ngày nào" asks a deadline, not an amount (live 16/11)
_AMOUNT = re.compile(r"\b(?:tinh|bao nhieu|so thue|tam tinh|(?:phai|can) (?:nop|dong)(?! (?:to khai|ho so)))\b")
_YEAR = re.compile(r"\bnam (20\d{2}|nay|ngoai)\b")


def _vnd(value: str) -> str:
    return f"{int(Decimal(value)):,}".replace(",", ".") + " đồng"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]  # "thuế GTGT" -> "Thuế GTGT" (str.capitalize would lower "GTGT")


def texts_of(state: dict) -> list[str]:
    units = state.get("request_units", [])
    return [t for t in (state.get("question"), *(u.get("query") for u in units),
                        *(u.get("request_quote") for u in units)) if t]


def period_facts(state: dict) -> list[CitFact]:
    """The user's figures for a period answer (PERIOD_INPUTS), verbatim quotes the calculator reads (as cit_facts)."""
    return [{"fact_id": f["fact_id"], "field": f["field"], "period": f.get("period"),
             "assertion": f.get("assertion") or "reported", "quote": f["quote"],
             "superseded": bool(f.get("superseded_by")), "superseded_by": f.get("superseded_by")}
            for f in (state.get("conversation_resolution") or {}).get("active_facts", [])
            if f["field"] in PERIOD_INPUTS]


def taxes_asked(texts: list[str]) -> set[str]:
    said = " ".join(normalized(t) for t in texts)
    return {tax for tax, pattern in _TAXES.items() if re.search(pattern, said)}


def amount_asked(texts: list[str]) -> bool:
    return any(_AMOUNT.search(normalized(t)) for t in texts)


def _accent_periods(text: str) -> str:
    """"quy 3", "thang 9" typed without accents read as "quý 3", "tháng 9" (months_asked reads accented text)."""
    return re.sub(r"\b(?:quy|qui)\b", "quý", re.sub(r"\bthang\b", "tháng", text, flags=re.I), flags=re.I)


def span_asked(texts: list[str], today: date) -> tuple[int, tuple[int, int]] | None:
    """(year, (first month, last month)) of the one period asked: a quarter or run of months, else a year named
    ("năm 2025", "năm nay", "năm ngoái"); None when the question names no period."""
    for text in texts:
        found = months_asked(text) or months_asked(_accent_periods(text))
        if found is not None:
            return (found[1] or today.year), found[0]
    for text in texts:
        if match := _YEAR.search(normalized(text)):
            word = match.group(1)
            year = today.year if word == "nay" else today.year - 1 if word == "ngoai" else int(word)
            return year, (1, 12)
    return None


def figures_given(state: dict) -> bool:
    """The question brings its own amounts (a salary, the sales of a deal), so it is computed from them: the company's
    total of the period answers another question (17/12: the tax on one employee's salary was refused for lack of
    access to the payroll). The figures a period answer asked for (PERIOD_INPUTS) belong to the calculator."""
    texts = " \n ".join(texts_of(state))
    for fact in period_facts(state):
        texts = texts.replace(fact["quote"], " ")
    amounts = scan_amounts(texts)
    return amounts is None or bool(amounts)  # None: money written in a shorthand ("32tr")


def period_requested(state: dict) -> tuple[set[str], tuple[int, tuple[int, int]]] | None:
    """The VAT/PIT taxes and the period of a question asking their amounts, else None (asks_no_amount: "mức giảm trừ
    năm 2025 là bao nhiêu" asks a level the law sets)."""
    if asks_no_amount(state) or figures_given(state):
        return None
    texts = texts_of(state)
    taxes = taxes_asked(texts) & {"VAT", "PIT"}
    if not taxes or not amount_asked(texts):
        return None
    span = span_asked(texts, state["on_date"])
    return (taxes, span) if span is not None else None


def label(year: int, months: tuple[int, int]) -> str:
    return span_label(months, year)


# --------------------------------------------------------------------------- what the agent sees

def _cite(view: dict, key: str | None) -> str:
    found = (view.get("labels") or {}).get(key) if key else None
    return f" [{found}]" if found else ""


def _deadlines(filing: dict) -> str:
    return "; ".join(f"{d['months']}: {d['deadline']}" for d in filing.get("deadlines") or []) or filing["deadline"]


def period_block(view: dict | None) -> str:
    """The data block after the company profile: each tax's steps with their [C#] and filing. The summary table,
    the assumptions and the figures to add are shown by code (period_summary, period_caveats, period_clarification),
    so the model only explains (feedback 16/11: the answer was long and repeated the notes)."""
    if not view or view.get("denied"):
        return ""
    lines = ["", f"KẾT QUẢ TÍNH THUẾ THEO KỲ ({view['span']}) BẰNG CODE TỪ SỐ LIỆU HỆ THỐNG (dùng đúng các số này, "
                 "không tự tính số khác; mỗi statement nêu số dẫn [C#] của bước đó; không nhắc tới code hay máy tính). "
                 "Bảng tóm tắt (loại thuế, số tạm tính, hạn nộp), các giả định và mục cần bổ sung đã được hệ thống "
                 "hiển thị riêng: KHÔNG lặp lại chúng. Viết ngắn: mỗi loại thuế ĐÚNG MỘT statement, tối đa hai câu "
                 "(cách tính với số chính và căn cứ; kỳ khai, hạn nộp nằm ngay trong statement đó), không viết "
                 "statement riêng cho hạn nộp hay kỳ khai, không nhắc lại số đã nói. Số liệu lấy từ hệ thống không "
                 "cần nguồn luật: không đưa vào missing, không tự hỏi lại:"]
    for tax in ("VAT", "PIT"):
        result = view["taxes"].get(tax)
        if not result:
            continue
        lines.append(f"* {NAMES[tax].upper()}:")
        if result["status"] != "computed":
            lines.append(f"- Không tính được: {result['reason']}")
            continue
        if result.get("months_without_data"):
            lines.append(f"- Chỉ có số liệu {result['covered']}; số dưới đây là của {result['covered']}, không phải "
                         f"của cả {view['span']}.")
        lines += [f"- {s['label']}: {s['substituted']} = {s['result']}{_cite(view, s['basis'])}"
                  for s in result["steps"]]
        if result.get("given"):
            lines.append("- Phép tính đã gồm số người dùng nêu (ghi \"người dùng nêu\" ở trên); nói rõ số đó lấy từ "
                         "người dùng.")
        filing = result["filing"]
        if tax == "PIT":
            lines.append(f"- Đây là thuế TNCN của {result['employees']} người lao động mà doanh nghiệp khấu trừ khi "
                         f"trả lương và khai, nộp thay theo quý (tổ chức trả tiền lương khai theo quý, không phụ thuộc "
                         f"kỳ khai GTGT){_cite(view, 'pit.salary_quarterly')}; không phải thuế của chính doanh nghiệp.")
        else:
            how = "theo quý" if filing["quarterly"] else "theo tháng"
            basis = (f"doanh thu năm trước {filing['prior_revenue']}" if filing["prior_revenue"] else
                     f"giả định theo quy mô hiện tại, doanh thu quy ra cả năm khoảng {filing['run_rate']}")
            lines.append(f"- Kỳ khai thuế GTGT: {how} ({basis}){_cite(view, 'vat.quarterly')}.")
        lines.append(f"- Hạn nộp hồ sơ khai: {_deadlines(filing)}{_cite(view, filing['basis'])}.")
    return "\n".join(lines)


def period_summary(view: dict | None, cit_view: dict | None = None) -> str:
    """The table code puts first in the answer: tax | provisional amount | deadline, and which months the figures
    cover (feedback 16/11: no summary, and "quý 3" when only September had data)."""
    if not view or view.get("denied"):
        return ""
    rows, covered = [], set()
    for tax in ("VAT", "PIT"):
        result = view["taxes"].get(tax)
        if not result:
            continue
        if result["status"] != "computed":
            rows.append(f"| {_cap(NAMES[tax])} | Chưa tính được | |")
            continue
        covered.add(result["covered"])
        amount = result["amount"] + (f" (còn {result['carry_forward']} chuyển kỳ sau)"
                                     if result.get("carry_forward") else "")
        how = "khai theo quý" if result["filing"]["quarterly"] else "khai theo tháng"
        rows.append(f"| {_cap(NAMES[tax])} | {amount} | {_deadlines(result['filing'])} ({how}) |")
    cit = cit_view or {}
    cases = cit.get("rate_scenarios") or []
    if cit.get("status") == "computed" and cit.get("amount"):
        rows.append(f"| Thuế TNDN (tạm tính) | {cit['amount']} | tạm nộp chậm nhất "
                    f"{_quarter_deadline(view)} |")
    elif cases:
        case = likely_case(cases, cit.get("run_rate")) or cases[-1]
        rows.append(f"| Thuế TNDN (tạm tính, thuế suất {case['rate_text']}) | {case['amount']} | tạm nộp chậm nhất "
                    f"{_quarter_deadline(view)} |")
    if not rows:
        return ""
    head = f"**Tạm tính {view['span']} theo số liệu trên hệ thống**"
    partial = [c for c in covered if c]
    if any(view["taxes"][t].get("months_without_data") for t in view["taxes"]) and partial:
        head += f": hệ thống chỉ có số liệu {', '.join(sorted(partial))}, chưa đủ cả kỳ"
    return "\n".join([head + ".", "", "| Loại thuế | Số tạm tính | Hạn nộp |", "|---|---|---|", *rows])


def _quarter_deadline(view: dict) -> str:
    """The provisional CIT deadline of the quarter holding the last month asked: the last day of the next quarter's
    first month (252/2026/NĐ-CP Điều 24 khoản 2)."""
    year, month = view["year"], ((view["months"][1] - 1) // 3 + 1) * 3 + 1
    year, month = (year + 1, 1) if month > 12 else (year, month)
    return f"{calendar.monthrange(year, month)[1]:02d}/{month:02d}/{year}"


def period_known(view: dict | None) -> str:
    """Every figure printed above: the number check accepts them like the user's own."""
    if not view or view.get("denied"):
        return ""
    lines = []
    for result in view["taxes"].values():
        lines += [f"{s['substituted']} = {s['result']}" for s in result.get("steps", [])]
        lines += [v for v in (result.get("amount"), result.get("carry_forward"), result.get("total_income"),
                              str(result.get("employees") or "")) if v]
        lines += result.get("user_figures", [])
        if result.get("filing"):
            filing = result["filing"]
            lines += [filing["deadline"], filing.get("prior_revenue") or "", filing.get("run_rate") or "",
                      *(d["deadline"] for d in filing.get("deadlines") or [])]
        lines += result.get("assumptions", [])
    return "\n".join(line for line in lines if line)


def _quote_ref(view: dict, key: str, chunks: list[dict]) -> tuple[list, list] | None:
    found = (view.get("labels") or {}).get(key)
    chunk = next((c for c in chunks if c["label"] == found), None)
    if chunk is None:
        return None
    wanted = " ".join((view.get("quotes") or {}).get(key, "").split())
    if not wanted:
        return None
    for index, quote in enumerate(chunk.get("quotes", []), 1):
        if wanted in " ".join(quote.split()):
            return [[found, index]], [quote]
    return None


def period_statements(view: dict | None, kept: list[dict], chunks: list[dict]) -> list[dict]:
    """One statement per computed tax whose amount no kept statement states, made by code from its last step and
    citing that step's passage (like the CIT calculator's guaranteed statement)."""
    if not view or view.get("denied"):
        return []
    said = " ".join(s["text"] for s in kept)
    added = []
    for tax in ("VAT", "PIT"):
        result = view["taxes"].get(tax)
        if not result or result["status"] != "computed" or result["amount"] in said:
            continue
        last = next(s for s in reversed(result["steps"]) if s["key"] in {"payable", "withheld"})
        ref = _quote_ref(view, last["basis"], chunks)
        if ref is None:
            continue
        # the months it covers, not the period asked when some months have no data (feedback 16/11)
        covered = result["covered"] if result.get("months_without_data") else view["span"]
        text = (f"{_cap(NAMES[tax])} {covered} tạm tính theo số liệu trên hệ thống: {last['substituted']} "
                f"= {last['result']}.")
        if result.get("carry_forward"):
            text += f" Số thuế đầu vào chưa khấu trừ hết {result['carry_forward']} được chuyển sang kỳ sau."
        added.append({"text": text, "refs": ref[0], "quotes": ref[1]})
    return added


_DATA_GAP = re.compile(r"\b(?:he thong|so lieu|du lieu|thang \d+)\b")


def computed_from_erp(view: dict | None, cit_view: dict | None) -> bool:
    income = (cit_view or {}).get("income_derivation") or {}
    return bool((view and not view.get("denied")) or income.get("cost_erp") or (cit_view or {}).get("rate_scenarios"))


def without_data_gaps(missing: list[str]) -> list[str]:
    """The agent's missing sources less the figures it filed there (live 16/11: "các số liệu lấy từ hệ thống",
    "chưa có số liệu tháng 7"); those are in the code's "cần bổ sung" list, and a gap in the data is no gap in the
    law. Used only on a turn whose figures came from the ERP."""
    return [m for m in missing if not _DATA_GAP.search(normalized(m))]


def period_caveats(view: dict | None, cit_view: dict | None = None) -> list[str]:
    """The assumptions of each computed tax, shown by code beside the answer whatever the model wrote (live 16/11:
    a short VAT answer left the months without data out). The months without data are in the summary's first line,
    so not repeated here (feedback 16/11); the CIT costs say what they leave out."""
    notes = []
    if view and not view.get("denied"):
        notes += [f"{_cap(NAMES[tax])}: {a}" for tax in ("VAT", "PIT")
                  for a in (view["taxes"].get(tax) or {}).get("assumptions", [])
                  if not a.startswith("Hệ thống không có số liệu của")]
    months_shown = bool(view and not view.get("denied") and any(
        r.get("months_without_data") for r in view["taxes"].values()))
    notes += erp_derivation_notes((cit_view or {}).get("income_derivation"), months_shown)
    notes += unlikely_cases(cit_view)
    costs = ((cit_view or {}).get("income_derivation") or {}).get("cost_erp")
    if costs:
        if costs.get("cogs_basis") != "sale_snapshot":
            notes.append("Thuế TNDN: giá vốn hàng bán đang tạm tính theo giá vốn hiện tại ở những dòng hóa đơn hệ "
                         "thống chưa lưu giá vốn lúc xuất kho; giá vốn đúng là giá bình quân gia quyền hoặc FIFO lúc "
                         "xuất kho, nên chi phí và số thuế TNDN có thể lệch.")
        notes.append("Thuế TNDN: chi phí " + (
            f"đã gồm BHXH, BHYT, BHTN doanh nghiệp đóng {_vnd(costs['employer_insurance'])} người dùng nêu, chưa gồm"
            if costs.get("employer_insurance") else "lương chưa gồm BHXH, BHYT, BHTN doanh nghiệp đóng và")
            + " các chi phí không có trên hệ thống (thuê mặt bằng, điện nước, khấu hao…).")
    return notes


def period_clarification(view: dict | None, cit_view: dict | None = None,
                         company: dict | None = None) -> str | None:
    """What the user may add for a more exact figure, one line per tax; None when nothing is missing. The business
    type and industry come first when unknown: they decide the filing period and the rate (feedback 16/11)."""
    items = []
    company = company or {}
    if (view and not view.get("denied") or cit_view) and not (company.get("business_type")
                                                              and company.get("industry")):
        # The company's profile, filled once by its owner (spec 2026-11-17-company-profile-design)
        items.append("Loại hình doanh nghiệp và ngành nghề của công ty (chủ doanh nghiệp khai ở trang Doanh nghiệp)")
    if view and not view.get("denied"):
        for tax in ("VAT", "PIT"):
            result = view["taxes"].get(tax)
            if result:
                items += [f"{_cap(NAMES[tax])}: {m}" for m in result.get("missing", [])]
    income = (cit_view or {}).get("income_derivation") or {}
    if (cit_view or {}).get("rate_scenarios"):
        # One figure per line, in words the quote reader understands outside the brackets: the user may answer in
        # these very words (tests/unit/test_clarification_readable.py)
        items.append(f"Thuế TNDN: tổng doanh thu năm {cit_view['tax_year'] - 1} (chưa gồm VAT, để chọn đúng thuế suất)")
        items.append("Thuế TNDN: doanh nghiệp có là công ty con hoặc có quan hệ liên kết không")
    if income.get("cost_erp"):
        insured = income["cost_erp"].get("insurance_base")
        if not income["cost_erp"].get("employer_insurance"):
            items.append(f"Thuế TNDN: số BHXH, BHYT, BHTN doanh nghiệp đóng {income['span']}"
                         + (f" (lương đóng bảo hiểm trên hệ thống: {_vnd(insured)})" if insured and insured != "0"
                            else ""))
        items.append(f"Thuế TNDN: tổng chi phí được trừ {income['span']} (gồm cả chi phí không có trên hệ thống: thuê "
                     "mặt bằng, điện nước, khấu hao…)")
    if not items:
        return None
    return ("Để tính chính xác hơn, anh/chị có thể bổ sung:\n" + "\n".join(f"- {i};" for i in items)[:-1] + ".")


def denied_reply(taxes: set[str], span: str) -> tuple[str, str]:
    """(answer, question) for a user who may not see the company's figures (spec 2026-11-16 §1.3)."""
    asked = ", ".join(NAMES[t] for t in ("VAT", "PIT", "CIT") if t in taxes)
    items = {
        "VAT": [f"tổng thuế GTGT đầu ra {span} (thuế trên hóa đơn bán ra, đã trừ hàng bán bị trả lại)",
                f"tổng thuế GTGT đầu vào được khấu trừ {span}"],
        "PIT": [f"tổng thuế TNCN đã khấu trừ của người lao động {span}"],
        "CIT": [f"doanh thu {span} (chưa gồm VAT)", f"tổng chi phí được trừ {span}"],
    }
    lines = [i for t in ("VAT", "PIT", "CIT") if t in taxes for i in items[t]]
    question = (f"Nếu anh/chị muốn tính {asked} {span}, vui lòng cung cấp:\n"
                + "\n".join(f"- {i};" for i in lines)[:-1] + ".")
    answer = ("Tài khoản của anh/chị không có quyền xem số liệu kinh doanh của doanh nghiệp trên hệ thống (doanh "
              "thu, mua vào, bảng lương), nên trợ lý chưa tính được số thuế từ hệ thống.")
    return answer + "\n\n" + question, question
