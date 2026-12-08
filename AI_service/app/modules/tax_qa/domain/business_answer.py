"""The answers of the store-figures flow (spec 2026-12-08-store-figures-design §5-6), written by code. Pure.

The node reads the ERP and hands the rows over; nothing here calls a model, so every figure, unit and period in an
answer is the one that was read. Each function returns (answer, caveats).
"""

from calendar import monthrange
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.modules.tax_qa.domain.business_catalog import DIMENSIONS, MEASURES, TIMES, FiguresQuestion
from app.modules.tax_qa.domain.business_periods import (
    Span,
    Window,
    covered,
    day_label,
    days_label,
    previous_span,
    starts_late,
)
from app.shared.money import format_vnd

MAX_TIMES = 31  # rows of a table in order of time
MAX_NAMES = 15  # names a word the user typed matched, listed in full up to here
Part = tuple[str, list[str]]

# --------------------------------------------------------------------------- fixed answers

PERIOD_UNCLEAR = ("Anh/chị muốn xem số liệu của kỳ nào? Ví dụ: tháng 11/2026, quý 3/2026, hoặc từ 01/11 đến "
                  "14/11/2026.")
PART_UNCLEAR = ("Anh/chị muốn xem riêng mặt hàng, nhóm hàng, cửa hàng hay cách trả tiền nào? Anh/chị ghi rõ tên giúp "
                "em, ví dụ: doanh thu nhóm đồ uống tháng 11.")
ERP_UNAVAILABLE = "Hiện em chưa đọc được số liệu trên hệ thống. Anh/chị thử lại sau nhé."
CAN = ("Em xem được doanh thu, lãi gộp, số lượng bán, số đơn, hàng trả lại, tồn kho, hàng sắp hết, tiền nhập hàng và "
       "nợ nhà cung cấp.")
CANNOT = {
    "customers": "Em không xem được dữ liệu khách hàng, nên chưa trả lời được câu này. Anh/chị xem ở trang Khách hàng.",
    "employees": "Em không xem được dữ liệu của từng nhân viên, nên chưa trả lời được câu này.",
    "expenses": ("Em chưa xem được các khoản chi như lương, thuê mặt bằng, điện nước. Phần chi phí nhân sự có ở trang "
                 "Tổng quan."),
    "forecast": "Em chỉ xem được số đã có trên hệ thống, không dự báo số sắp tới.",
    "bank": "Em không xem được tài khoản và giao dịch ngân hàng. Anh/chị xem ở trang Đối soát ngân hàng.",
    "prices": "Em chưa xem được giá bán, giá nhập của từng mặt hàng. Anh/chị xem ở trang Sản phẩm.",
    "past": "Em chỉ xem được tồn kho và công nợ hiện tại, chưa xem được của một ngày trước đây.",
    "other": "Số liệu này em chưa xem được.",
}


def denied(measures: list[str]) -> str:
    names = ", ".join(MEASURES[m].label for m in measures)
    return f"Tài khoản của anh/chị không có quyền xem {names}, nên em không trả lời được phần này."


def cannot(missing: str, nearest: str | None = None) -> str:
    """What is missing, then what can be asked instead (spec §6)."""
    return f"{missing}\n\n" + (f'Câu gần nhất em trả lời được: "{nearest}".' if nearest else CAN)


def not_found(kind: str, asked: str, near: list[str]) -> str:
    text = f'Em không tìm thấy {DIMENSIONS[kind]} nào tên "{asked}" trên hệ thống.'
    return text + (f" Có phải anh/chị hỏi {_listed(near, 'hoặc')}?" if near else "")


def example(read: FiguresQuestion, period: str | None) -> str | None:
    """A question the table answers, as close as it gets to the one it does not."""
    if not read.measures:
        return None
    measure = MEASURES[read.measures[0]]
    by = f" theo {DIMENSIONS[read.by]}" if read.by in measure.by else ""
    when = f" {period}" if period and measure.source in {"sales", "purchases"} else ""
    return f"{measure.label}{by}{when}".capitalize() + (" hiện tại" if measure.source in {"stock", "debts"} else "")


# --------------------------------------------------------------------------- numbers and names

def _number(value: Decimal) -> str:
    return format_vnd(Decimal(value)).removesuffix(" đồng")


def _quantity(value: Decimal) -> str:
    """Up to three decimals, as the ERP stores: 2.048 | 1,5"""
    whole, _, rest = f"{Decimal(value):,.3f}".partition(".")
    rest = rest.rstrip("0")
    return whole.replace(",", ".") + (f",{rest}" if rest else "")


def _percent(share: Decimal) -> str:
    return f"{(share * 100).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%".replace(".", ",")


def _listed(names: list[str], last: str = "và") -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} {last} {names[-1]}"


def _upper(text: str) -> str:
    return text[:1].upper() + text[1:]


@dataclass(frozen=True)
class Scope:
    """The part of the shop a question is about: the phrase that names it and the unit its goods are counted in."""
    phrase: str = ""  # " của Mì Hảo Hảo tại Cửa hàng Thủ Đức"
    unit: str = "sản phẩm"
    units: dict[int, str] = field(default_factory=dict)  # of each product, for a table of products
    caveats: tuple[str, ...] = ()
    place: str = ""  # " tại Cửa hàng Thủ Đức", the last part of the phrase alone


def scope_of(found: dict[str, list[dict]], asked: dict[str, str], payment: str | None, products: list[dict]) -> Scope:
    """`found`: the ERP items each typed name matched, `asked` the names as typed, `products` every product."""
    phrase, place, caveats = "", "", []
    for kind, lead in (("product", " của "), ("category", " của nhóm "), ("warehouse", " tại "), ("supplier", " từ ")):
        if not (items := found.get(kind)):
            continue
        names = list(dict.fromkeys(i["name"] for i in items))
        said = lead + names[0] if len(names) == 1 else (
            f'{lead.removesuffix("nhóm ")}{len(names)} {DIMENSIONS[kind]} khớp "{asked[kind]}"')
        phrase, place = phrase + said, said if kind == "warehouse" else place
        if len(names) == 1:
            continue
        caveats.append(f'"{asked[kind]}" khớp {len(names)} {DIMENSIONS[kind]}: {", ".join(names[:MAX_NAMES])}'
                       + (f" và {len(names) - MAX_NAMES} tên khác." if len(names) > MAX_NAMES else "."))
    if payment:
        phrase += " trả bằng " + PAYMENTS[payment]
    units = {i["product_id"]: i["unit"] for i in products if i.get("unit")}
    used = {i.get("unit") for i in found.get("product", [])}
    return Scope(phrase, used.pop() if len(used) == 1 and None not in used else "sản phẩm", units, tuple(caveats),
                 place)


PAYMENTS = {"CASH": "tiền mặt", "TRANSFER": "chuyển khoản"}
_WEEKDAYS = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")


def _label(by: str, row: dict, span: Span | None = None) -> str:
    """`span`: the period shown, so that a week or month it cuts is named by the days that are counted."""
    key = row["key"]
    if by == "payment":
        return _upper(PAYMENTS.get(key, "khác"))
    if by == "hour":
        return f"{key}–{key + 1} giờ"
    if by == "weekday":
        return _upper(_WEEKDAYS[key - 1])
    if by == "day":
        return day_label(key)
    if by in {"week", "month"}:
        last = key + timedelta(6 if by == "week" else monthrange(key.year, key.month)[1] - 1)
        days = (max(key, span.first), min(last, span.last)) if span else (key, last)
        if by == "week" or days != (key, last):
            return _upper(days_label(*days))
        return f"Tháng {key.month}/{key.year}"
    return str(row["label"] or "Chưa xếp nhóm").replace("|", "/")


# --------------------------------------------------------------------------- each figure of a period

@dataclass(frozen=True)
class Figure:
    """How one measure is taken from a row and said."""
    title: str  # of a table's row or column
    value: Callable[[dict], Decimal]
    kind: str  # money | quantity | count
    sentence: Callable[[dict, str, Scope, bool], str]  # (row, "tháng 11/2026 của …", scope, whole shop)
    adds_up: bool = True  # the rows of a split sum to the total


def _profit(row: dict) -> Decimal:
    return Decimal(row["revenue"]) - Decimal(row["cost"])


def _average(row: dict) -> Decimal:
    return Decimal(row["sale_total"]) / row["sales"] if row["sales"] else Decimal(0)


def _say_profit(row: dict, where: str, scope: Scope, whole: bool) -> str:
    share = f", bằng {_percent(_profit(row) / Decimal(row['revenue']))} doanh thu" if row["revenue"] > 0 else ""
    return (f"Lãi gộp {where} là **{format_vnd(_profit(row))}**{share}: {format_vnd(Decimal(row['revenue']))} doanh "
            f"thu chưa VAT trừ {format_vnd(Decimal(row['cost']))} giá vốn.")


FIGURES: dict[str, Figure] = {
    "revenue": Figure("Doanh thu chưa VAT", lambda r: Decimal(r["revenue"]), "money", lambda r, where, scope, whole: (
        f"Doanh thu {where} là **{format_vnd(Decimal(r['revenue']))}** chưa VAT ({format_vnd(Decimal(r['total']))} gồm "
        f"VAT{', là số trên trang Tổng quan' if whole else ''}).")),
    "gross_profit": Figure("Lãi gộp", _profit, "money", _say_profit),
    "quantity_sold": Figure("Số lượng bán", lambda r: Decimal(r["quantity"]), "quantity", lambda r, where, scope, _: (
        f"Số lượng bán {where} là **{_quantity(r['quantity'])} {scope.unit}**"
        f"{', đã trừ hàng trả lại' if r['returns'] else ''}.")),
    "orders": Figure("Số đơn bán", lambda r: Decimal(r["sales"]), "count", lambda r, where, scope, _: (
        f"Số đơn bán {where} là **{_quantity(r['sales'])}**."), adds_up=False),
    "average_order": Figure("Trung bình một đơn", _average, "money", lambda r, where, scope, _: (
        f"Trung bình một đơn {where} là **{format_vnd(_average(r))}** gồm VAT, tính trên {_quantity(r['sales'])} đơn "
        "bán."), adds_up=False),
    "returns": Figure("Tiền hàng trả lại gồm VAT", lambda r: Decimal(r["return_total"]), "money", lambda r, where, *_: (
        f"Hàng trả lại {where}: **{_quantity(r['returns'])} đơn**, tiền hàng "
        f"**{format_vnd(Decimal(r['return_total']))}** gồm VAT.")),
    "purchases": Figure("Tiền nhập hàng gồm VAT", lambda r: Decimal(r["total"]), "money", lambda r, where, *_: (
        f"Tiền nhập hàng {where} là **{format_vnd(Decimal(r['total']))}** gồm VAT, từ {_quantity(r['orders'])} phiếu "
        "nhập đã hoàn tất.")),
}
EMPTY = {"key": 0, "label": None, "revenue": Decimal(0), "total": Decimal(0), "quantity": Decimal(0),
         "cost": Decimal(0), "cost_today": False, "sales": 0, "sale_total": Decimal(0), "returns": 0,
         "return_total": Decimal(0), "net": Decimal(0), "orders": 0}


def _text(figure: Figure, value: Decimal) -> str:
    return _number(value) if figure.kind == "money" else _quantity(value)


def _with_unit(figure: Figure, value: Decimal, unit: str) -> str:
    if figure.kind == "money":
        return format_vnd(value)
    return f"{_quantity(value)} {unit if figure.kind == 'quantity' else 'đơn'}"


def _change(figure: Figure, a: Decimal, b: Decimal, unit: str) -> str:
    if a == b:
        return "bằng nhau"
    share = f" ({_percent(abs(a - b) / b)})" if b > 0 else ""
    return f"**{'tăng' if a > b else 'giảm'} {_with_unit(figure, abs(a - b), unit)}{share}**"


# --------------------------------------------------------------------------- sales and purchases of a period

@dataclass(frozen=True)
class Comparison:
    how: str  # previous | last_year | named
    span: Span
    window: Window | str  # str: why the two cannot be compared
    a: dict = field(default_factory=dict)  # the totals over the window
    b: dict = field(default_factory=dict)
    groups_a: list[dict] = field(default_factory=list)
    groups_b: list[dict] = field(default_factory=list)


@dataclass(frozen=True)
class PeriodFigures:
    """What was read of one period for measures of one source."""
    source: str  # sales | purchases
    measures: list[str]
    span: Span
    first_day: date | None  # the first day of data in the whole system
    last_day: date | None  # the last one within the period
    total: dict | None
    by: str = "none"
    groups: list[dict] = field(default_factory=list)
    comparisons: list[Comparison] = field(default_factory=list)
    order: str = "highest"
    limit: int | None = None
    assumed: bool = False  # the question named no period and this month was taken
    unsold: list[dict] = field(default_factory=list)  # products on sale without a single sale: the slowest of all


_NOUN = {"sales": ("hóa đơn bán hàng", "hóa đơn"), "purchases": ("phiếu nhập hàng", "phiếu nhập")}


def _nothing(f: PeriodFigures, scope: Scope, today: date) -> str | None:
    """Why there is nothing to say about the period, None when there is."""
    noun, short = _NOUN[f.source]
    if f.span.first > today:
        return (f"Chưa có số liệu của {f.span.label} vì kỳ này chưa tới. Em chỉ xem được số đã có trên hệ thống, không "
                "dự báo.")
    if f.first_day is None:
        return f"Hệ thống chưa có {noun} nào."
    if f.last_day is None:
        return (f"Hệ thống chưa có số liệu của {f.span.label}: {short} đầu tiên là ngày {day_label(f.first_day)}."
                if f.span.last < f.first_day else f"Trên hệ thống không có {noun} nào của {f.span.label}.")
    if f.total is None and not any(isinstance(c.window, Window) for c in f.comparisons) and not f.unsold:
        return f"Trong {f.span.label} không có {'đơn bán' if f.source == 'sales' else 'phiếu nhập'} nào{scope.phrase}."
    return None


def _stops(source: str, span: Span, day: date) -> str:
    what, missing = ("Hóa đơn", "hóa đơn chưa nhập") if source == "sales" else ("Dữ liệu", "phiếu nhập chưa ghi")
    return f"{what} cuối cùng của {span.label} là ngày {day_label(day)}. Nếu còn {missing} thì số trên còn thiếu."


def _compared(f: PeriodFigures, c: Comparison, scope: Scope) -> str:
    if isinstance(c.window, str):
        name = f"cùng kỳ năm trước ({c.span.label})" if c.how == "last_year" else c.span.label
        return f"Chưa so được với {name}, vì {c.window}."
    changes = []
    for name in f.measures:
        figure = FIGURES[name]
        change = _change(figure, figure.value(c.a), figure.value(c.b), scope.unit)
        changes.append(change if len(f.measures) == 1 else f"{MEASURES[name].label} {change}")
    change, days = "; ".join(changes), c.window.days
    if days is None:
        return f"So với {c.span.label} thì {change}."
    if c.window.all_of_a:
        return f"So với {days} ngày đầu {c.span.label} thì {change}."
    return f"Tính {days} ngày đầu mỗi kỳ, so với {c.span.label} thì {change}."


def _heads(f: PeriodFigures, c: Comparison) -> list[str]:
    return [span.label if c.window.days is None else days_label(*days)
            for span, days in ((f.span, c.window.a), (c.span, c.window.b))]


def _rows_of(measures: list[str]) -> list[Figure]:
    rows = []
    for name in measures:
        rows.append(FIGURES[name])
        if name == "revenue":
            rows.append(Figure("Doanh thu gồm VAT", lambda r: Decimal(r["total"]), "money", FIGURES[name].sentence))
    return rows + ([FIGURES["orders"]] if measures == ["revenue"] else [])


def _table(heads: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads),
                      *("| " + " | ".join(row) + " |" for row in rows)]).replace("|  |", "| |")


def _comparison_table(f: PeriodFigures, c: Comparison) -> str:
    return _table(["", *_heads(f, c)], [[x.title, _text(x, x.value(c.a)), _text(x, x.value(c.b))]
                                        for x in _rows_of(f.measures)])


def period_answer(f: PeriodFigures, scope: Scope, today: date) -> Part:
    assumed = [f'Câu hỏi chưa nêu kỳ nên em lấy tháng này. Anh/chị có thể hỏi kỳ khác, ví dụ "'
               f'{MEASURES[f.measures[0]].label} tháng {previous_span(f.span).first.month}".'] if f.assumed else []
    if nothing := _nothing(f, scope, today):
        return nothing, assumed
    running = f" (tính đến {day_label(today)})" if f.span.last > today else ""
    where, total = f"{f.span.label}{running}{scope.phrase}", f.total or EMPTY
    usable = [c for c in f.comparisons if isinstance(c.window, Window)]
    whole = not scope.phrase
    sentences = [FIGURES[m].sentence(total, where, scope, whole) for m in f.measures]
    if f.measures == ["revenue"] and not usable and f.by == "none":
        returned = f" và {total['returns']} đơn trả lại" if total["returns"] else ""
        sentences[0] += f" Kỳ này có {total['sales']} đơn bán{returned}."
    compared = [" ".join(_compared(f, c, scope) for c in f.comparisons)] if f.comparisons else []
    caveats = list(scope.caveats)
    if f.by == "none":
        parts = [" ".join(sentences), *compared, *(_comparison_table(f, c) for c in usable)]
    else:
        split, notes = _split(f, scope, where, usable)
        parts, caveats = [*split, *compared, "\n".join(sentences)], caveats + notes
    if "gross_profit" in f.measures:
        caveats.append(("Giá vốn lấy theo giá vốn hiện tại của từng mặt hàng, vì hệ thống chưa lưu giá vốn lúc bán. "
                        if total["cost_today"] else "")
                       + "Lãi gộp chưa trừ lương, mặt bằng và chi phí khác, nên khác số lợi nhuận trên trang Tổng "
                       "quan.")
    if covered(f.span, f.last_day, today) < min(f.span.last, today):
        caveats.append(_stops(f.source, f.span, f.last_day))
    caveats += [_stops(f.source, c.span, c.window.b_stops) for c in usable if c.window.b_stops]
    if starts_late(f.span, f.first_day):
        caveats.append(f"Hệ thống chỉ có {_NOUN[f.source][1]} từ {day_label(f.first_day)}, nên số trên chưa gồm phần "
                       "trước ngày đó.")
    return "\n\n".join(p for p in parts if p), caveats + assumed


# --------------------------------------------------------------------------- a split into rows

def _split(f: PeriodFigures, scope: Scope, where: str, usable: list[Comparison]) -> tuple[list[str], list[str]]:
    """The table of a split and what it says first."""
    if f.by in TIMES and f.limit is None:
        return _in_order(f, scope, where)
    if usable and f.by not in TIMES:
        return _changes(f, scope, usable[0])
    return _ranked(f, scope, where)


def _unit(f: PeriodFigures, scope: Scope, row: dict) -> str:
    return scope.units.get(row["key"], "sản phẩm") if f.by == "product" else scope.unit


def split_by(by: str, span: Span) -> tuple[str, str | None]:
    """The split to read: days over more than MAX_TIMES rows become weeks, those months, and the answer says so."""
    asked, days = by, (span.last - span.first).days + 1
    if by == "day" and days > MAX_TIMES:
        by = "week"
    if by == "week" and days > 7 * MAX_TIMES:
        by = "month"
    note = None if by == asked else f"Kỳ này dài nên em chia theo {DIMENSIONS[by]} thay vì {DIMENSIONS[asked]}."
    return by, note


def _filled(f: PeriodFigures) -> list[dict]:
    """Every day, week or month up to the last one with data: one without an invoice is a zero, not a missing row."""
    if f.by not in {"day", "week", "month"} or not f.groups or f.source != "sales" or f.last_day is None:
        return f.groups
    rows, found = {r["key"]: r for r in f.groups}, []
    day = max(f.span.first, f.first_day or f.span.first)
    key = {"day": day, "week": day - timedelta(day.weekday()), "month": day.replace(day=1)}[f.by]
    while key <= f.last_day:
        found.append(rows.get(key, {**EMPTY, "key": key}))
        key += timedelta({"day": 1, "week": 7}.get(f.by) or monthrange(key.year, key.month)[1])
    return found


def _in_order(f: PeriodFigures, scope: Scope, where: str) -> tuple[list[str], list[str]]:
    figure, notes = FIGURES[f.measures[0]], []
    rows, by = _filled(f), f.by
    if not rows:
        return [], notes
    heads = [_upper(DIMENSIONS[by]), *(FIGURES[m].title for m in f.measures)]
    table = _table(heads, [[_label(by, r, f.span), *(_text(FIGURES[m], FIGURES[m].value(r)) for m in f.measures)]
                           for r in rows[-MAX_TIMES:]])
    if len(rows) > MAX_TIMES:
        notes.append(f"Bảng chỉ hiện {MAX_TIMES} dòng gần nhất trong {len(rows)} dòng.")
    if len(rows) == 1:
        return [table], notes
    top, low = (pick(rows, key=figure.value) for pick in (max, min))
    said = [f"**{_label(by, r, f.span)}** ({_with_unit(figure, figure.value(r), scope.unit)})" for r in (top, low)]
    return [f"{_upper(MEASURES[f.measures[0]].label)} {where} chia theo {DIMENSIONS[by]}: cao nhất là {said[0]}, thấp "
            f"nhất là {said[1]}.", table], notes


def _shown(limit: int | None) -> int:
    return limit if limit and limit > 1 else 5 if limit == 1 else 10


def _ranked(f: PeriodFigures, scope: Scope, where: str) -> tuple[list[str], list[str]]:
    figure, name = FIGURES[f.measures[0]], DIMENSIONS[f.by]
    lowest = f.order in {"lowest", "fall"}
    rows = sorted([*f.groups, *(f.unsold if lowest else [])],
                  key=lambda r: (figure.value(r) if lowest else -figure.value(r), _label(f.by, r, f.span)))
    if not rows:
        return [], []
    first = rows[0]
    tied = sum(figure.value(r) == figure.value(first) for r in rows)
    shown = rows[:max(_shown(f.limit), min(tied, 10))]  # a tie at the top is shown whole, up to ten rows
    heads = [_upper(name), *(FIGURES[m].title for m in f.measures)]
    values = [figure.value(r) for r in f.groups]
    share = figure.kind == "money" and figure.adds_up and f.by not in TIMES and sum(values) > 0 and min(values) >= 0
    cells = [[_label(f.by, r, f.span), *(_text(FIGURES[m], FIGURES[m].value(r))
                                 + (f" {_unit(f, scope, r)}" if FIGURES[m].kind == "quantity" else "")
                                 for m in f.measures),
              *([_percent(figure.value(r) / sum(values))] if share else [])] for r in shown]
    if lowest and figure.value(first) == 0 and tied > 1:
        head = f"Có **{tied} {name}** không bán được trong {where}." if f.source == "sales" else (
            f"Có **{tied} {name}** bằng 0 trong {where}.")
    elif tied > 1:
        head = (f"Có **{tied} {name}** cùng có {MEASURES[f.measures[0]].label} {'thấp' if lowest else 'cao'} nhất "
                f"{where}: {_text(figure, figure.value(first))}{' đồng' if figure.kind == 'money' else ''}.")
    else:
        amount = _with_unit(figure, figure.value(first), _unit(f, scope, first))
        head = (f"{_upper(name)} có {MEASURES[f.measures[0]].label} {'thấp' if lowest else 'cao'} nhất {where} là "
                f"**{_label(f.by, first, f.span)}**: {amount}.")
    notes = [f"Bảng hiện {len(shown)} trong {len(rows)} {name}."] if len(shown) < len(rows) else []
    return [head, _table([*heads, *(["Tỷ trọng"] if share else [])], cells)], notes


def _changes(f: PeriodFigures, scope: Scope, c: Comparison) -> tuple[list[str], list[str]]:
    """Each row in both periods, over the same days."""
    figure, name = FIGURES[f.measures[0]], DIMENSIONS[f.by]
    before, now = ({r["key"]: r for r in rows} for rows in (c.groups_b, c.groups_a))
    pairs = [(now.get(k, {**before.get(k, EMPTY), **_ZEROS}), before.get(k, {**now.get(k, EMPTY), **_ZEROS}))
             for k in {**now, **before}]
    if not pairs:
        return [], []

    def moved(pair: tuple[dict, dict]) -> Decimal:
        return figure.value(pair[0]) - figure.value(pair[1])

    sign = {"rise": lambda p: -moved(p), "fall": moved, "lowest": lambda p: figure.value(p[0]),
            "highest": lambda p: -figure.value(p[0])}[f.order]
    pairs.sort(key=lambda p: (sign(p), _label(f.by, p[0])))
    shown, first = pairs[:_shown(f.limit)], pairs[0]
    heads = _heads(f, c)
    change, unit = moved(first), _unit(f, scope, first[0])
    if f.order in {"rise", "fall"} and (change <= 0 if f.order == "rise" else change >= 0):
        head = f"Không có {name} nào {'tăng' if f.order == 'rise' else 'giảm'} so với {c.span.label}."
    elif f.order in {"rise", "fall"}:
        head = (f"{_upper(name)} {'tăng' if f.order == 'rise' else 'giảm'} nhiều nhất về "
                f"{MEASURES[f.measures[0]].label} là **{_label(f.by, first[0])}**: "
                f"{_change(figure, *map(figure.value, first), unit)}.")
    else:
        head = (f"{_upper(name)} có {MEASURES[f.measures[0]].label} {'thấp' if f.order == 'lowest' else 'cao'} nhất "
                f"({heads[0]}) là **{_label(f.by, first[0])}**: {_with_unit(figure, figure.value(first[0]), unit)}.")
    cells = [[_label(f.by, a), _text(figure, figure.value(a)), _text(figure, figure.value(b)),
              ("+" if moved((a, b)) > 0 else "−" if moved((a, b)) < 0 else "") + _text(figure, abs(moved((a, b))))]
             for a, b in shown]
    notes = [f"Bảng hiện {len(shown)} trong {len(pairs)} {name}."] if len(shown) < len(pairs) else []
    return [head, _table([_upper(name), *heads, "Chênh lệch"], cells)], notes


_ZEROS = {k: v for k, v in EMPTY.items() if k not in {"key", "label"}}

# --------------------------------------------------------------------------- what is in stock and owed now


def stock_answer(measures: list[str], rows: list[dict], by: str, scope: Scope, order: str = "highest",
                 limit: int | None = None, ranking: bool = True) -> Part:
    """`rows`: of the split asked; `ranking` False: one per variant of the products named, without a split asked."""
    quantity, value = (sum((Decimal(r[k]) for r in rows), Decimal(0)) for k in ("quantity", "value"))
    items, parts = sum(r["items"] for r in rows), []
    named = len(rows) == 1 and by == "product"
    counted = scope.phrase.removeprefix(" của") if scope.unit != "sản phẩm" else scope.phrase  # "1.813 hộp Sữa TH"
    what = f" {rows[0]['label']}{scope.place}" if named else counted
    unit = rows[0]["unit"] or "sản phẩm" if named else scope.unit
    if "stock_quantity" in measures:
        if quantity <= 0:
            parts.append(f"Hiện **hết hàng**{what}.")
        else:
            least = named and Decimal(rows[0]["minimum"] or 0)
            parts.append(f"Hiện còn **{_quantity(quantity)} {unit}**{what}"
                         + ("." if scope.phrase or named else f", của {_quantity(items)} mặt hàng tính theo quy cách.")
                         + (f" Số này không quá mức tối thiểu đã đặt ({_quantity(least)})." if least
                            and quantity <= least else ""))
    if "stock_value" in measures:
        parts.append(f"Giá trị tồn kho hiện tại{scope.phrase} là **{format_vnd(value)}** theo giá "
                     f"vốn{'' if scope.phrase else ', là số trên trang Tổng quan'}.")
    text, notes = " ".join(parts), list(scope.caveats)
    if by == "none" or len(rows) < 2:
        return text, notes
    main = "value" if measures[0] == "stock_value" else "quantity"
    lowest = order in {"lowest", "fall"}
    ranked = sorted(rows, key=lambda r: (Decimal(r[main]) * (1 if lowest else -1), _label(by, r)))
    shown = ranked[:_shown(limit)]
    name, first = DIMENSIONS[by], ranked[0]
    amount = format_vnd(Decimal(first["value"])) if main == "value" else (
        f"{_quantity(first['quantity'])} {first['unit'] if by == 'product' else 'sản phẩm'}")
    head = f"{_upper(name)} tồn {'ít' if lowest else 'nhiều'} nhất là **{_label(by, first)}**: {amount}."
    columns = {"stock_quantity": ("Còn trong kho", lambda r: _quantity(r["quantity"])
                                  + (f" {r['unit']}" if by == "product" and r["unit"] else "")),
               "stock_value": ("Giá trị theo giá vốn", lambda r: _number(r["value"]))}
    used = [columns[m] for m in measures if m in columns]
    table = _table([_upper(name), *(t for t, _ in used)], [[_label(by, r), *(show(r) for _, show in used)]
                                                           for r in shown])
    if len(shown) < len(ranked):
        notes.append(f"Bảng hiện {len(shown)} trong {len(ranked)} {name}.")
    return "\n\n".join([head, table, text] if ranking else [text, table]), notes


def low_stock_answer(rows: list[dict], scope: Scope) -> Part:
    if not rows:
        return f"Hiện không có mặt hàng nào sắp hết{scope.phrase}: tồn đều trên mức tối thiểu đã đặt.", [*scope.caveats]
    ranked = sorted(rows, key=lambda r: (Decimal(r["quantity"]) - Decimal(r["minimum"]), r["label"]))
    shown = ranked[:20]
    gone = sum(Decimal(r["quantity"]) <= 0 for r in rows)
    head = (f"Có **{len(rows)} mặt hàng**{scope.phrase} sắp hết (tồn không quá mức tối thiểu đã đặt)"
            + (f", trong đó {gone} mặt hàng đã hết." if gone else "."))
    table = _table(["Mặt hàng", "Còn trong kho", "Mức tối thiểu"], [
        [_label("product", r), f"{_quantity(r['quantity'])} {r['unit'] or ''}".strip(), _quantity(r["minimum"])]
        for r in shown])
    return f"{head}\n\n{table}", [*scope.caveats, *([f"Bảng hiện {len(shown)} trong {len(rows)} mặt hàng."]
                                                    if len(shown) < len(rows) else [])]


def debt_answer(rows: list[dict], by: str, scope: Scope, overdue: bool, order: str = "highest",
                limit: int | None = None) -> Part:
    who = scope.phrase.replace(" từ ", " ", 1) or " nhà cung cấp"
    debt, late, opening = (sum((Decimal(r[k]) for r in rows), Decimal(0)) for k in ("debt", "overdue", "opening"))
    orders, late_orders = (sum(r[k] for r in rows) for k in ("orders", "overdue_orders"))
    if not rows:
        return f"Hiện không còn nợ{who}{' nào' if not scope.phrase else ''}.", [*scope.caveats]
    if overdue:
        text = (f"Nợ quá hạn{who} là **{format_vnd(late)}**, của {_quantity(late_orders)} phiếu nhập. Tổng nợ hiện tại "
                f"là {format_vnd(debt)}." if late else
                f"Hiện không có khoản nợ{who} nào quá hạn. Tổng nợ hiện tại là {format_vnd(debt)}.")
    else:
        text = (f"Đang nợ{who} **{format_vnd(debt)}**, trong đó {format_vnd(late)} đã quá hạn"
                + (f". Số này gồm {_quantity(orders)} phiếu nhập chưa trả hết" if orders else "")
                + (f" và {format_vnd(opening)} nợ đầu kỳ." if opening and orders else
                   "." if not opening else f". Số này là nợ đầu kỳ {format_vnd(opening)}."))
    key = "overdue" if overdue else "debt"
    listed = [r for r in rows if Decimal(r[key]) > 0]
    if by == "none" or len(rows) < 2 or not listed:
        return text, [*scope.caveats]
    lowest = order in {"lowest", "fall"}
    ranked = sorted(listed, key=lambda r: (Decimal(r[key]) * (1 if lowest else -1), r["label"]))
    shown = ranked[:_shown(limit) if limit else 20]
    head = (f"Nhà cung cấp đang nợ{' quá hạn' if overdue else ''} {'ít' if lowest else 'nhiều'} nhất là "
            f"**{_label(by, ranked[0])}**: {format_vnd(Decimal(ranked[0][key]))}.")
    table = _table(["Nhà cung cấp", "Còn nợ", "Quá hạn"], [[_label(by, r), _number(r["debt"]), _number(r["overdue"])]
                                                           for r in shown])
    notes = [f"Bảng hiện {len(shown)} trong {len(ranked)} nhà cung cấp."] if len(shown) < len(ranked) else []
    return "\n\n".join([head, table, text]), [*scope.caveats, *notes]
