"""What the assistant can tell about the shop's own figures (spec 2026-12-08-store-figures-design §3-4). Pure.

One table declares each figure: what it means, how it can be split and filtered, who may see it. The prompt, the checks
and the answer all read it. A small model only picks from it (FiguresQuestion); this module then keeps what the user
really wrote and finds the names they typed among the ERP's.
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict

from app.modules.tax_qa.domain.business_periods import Period, checked, known_numbers
from app.modules.tax_qa.domain.cit_calculation import REVENUE_VIEWERS
from app.modules.tax_qa.domain.product_resolution import normalized

MeasureName = Literal["revenue", "gross_profit", "quantity_sold", "orders", "average_order", "returns",
                      "stock_quantity", "low_stock", "stock_value", "purchases", "supplier_debt"]
DimensionName = Literal["none", "product", "category", "warehouse", "payment", "supplier", "hour", "weekday", "day",
                        "week", "month"]
Source = Literal["sales", "stock", "purchases", "debts"]
NAMED_FILTERS = ("product", "category", "warehouse", "supplier")
TIMES = ("hour", "weekday", "day", "week", "month")
MAX_ROWS = 20

# --------------------------------------------------------------------------- the table


@dataclass(frozen=True)
class Measure:
    source: Source
    label: str  # in a sentence: "doanh thu"
    meaning: str  # told to the model
    by: tuple[str, ...]
    filters: tuple[str, ...]
    roles: frozenset[str]


DIMENSIONS: dict[str, str] = {
    "product": "mặt hàng", "category": "nhóm hàng", "warehouse": "cửa hàng", "payment": "cách trả tiền",
    "supplier": "nhà cung cấp", "hour": "khung giờ", "weekday": "ngày trong tuần", "day": "ngày", "week": "tuần",
    "month": "tháng",
}
_SALES_BY = ("product", "category", "warehouse", "payment", *TIMES)
_SALES_FILTERS = ("product", "category", "warehouse", "payment")
_STOCK = ("product", "category", "warehouse")
_STOCK_VIEWERS = REVENUE_VIEWERS | {"WAREHOUSE_STAFF"}

# Who may see each figure follows the Java endpoint that shows it (ProductController, PurchaseOrderController,
# SupplierController, DashboardController); an accountant also sees the sales (approved 07/12).
MEASURES: dict[str, Measure] = {
    "revenue": Measure("sales", "doanh thu", "doanh thu, doanh số, tiền bán hàng, tình hình bán hàng, bán được bao "
                       "nhiêu (tiền)", _SALES_BY, _SALES_FILTERS, REVENUE_VIEWERS),
    "gross_profit": Measure("sales", "lãi gộp", "lãi, lời, lợi nhuận bán hàng (doanh thu trừ giá vốn)", _SALES_BY,
                            _SALES_FILTERS, REVENUE_VIEWERS),
    "quantity_sold": Measure("sales", "số lượng bán", "bán được mấy cái, số lượng bán ra; hàng bán chạy hay bán chậm "
                             "mà không nói theo tiền", _SALES_BY, _SALES_FILTERS, REVENUE_VIEWERS),
    "orders": Measure("sales", "số đơn bán", "số đơn, số hóa đơn bán, lượt khách mua, đông khách", _SALES_BY,
                      _SALES_FILTERS, REVENUE_VIEWERS),
    "average_order": Measure("sales", "tiền trung bình một đơn", "giá trị trung bình một đơn, mỗi khách mua bao nhiêu",
                             ("warehouse", "payment", *TIMES), ("warehouse", "payment"), REVENUE_VIEWERS),
    "returns": Measure("sales", "hàng trả lại", "số đơn và tiền hàng khách trả lại", _SALES_BY, _SALES_FILTERS,
                       REVENUE_VIEWERS),
    "stock_quantity": Measure("stock", "số lượng tồn kho", "còn bao nhiêu hàng, còn hàng không, tồn kho", _STOCK,
                              _STOCK, _STOCK_VIEWERS),
    "low_stock": Measure("stock", "mặt hàng sắp hết", "hàng sắp hết, gần hết, dưới mức tối thiểu, cần nhập thêm",
                         ("product",), ("product", "category"), _STOCK_VIEWERS),
    "stock_value": Measure("stock", "giá trị tồn kho", "giá trị hàng tồn, vốn nằm trong kho", _STOCK, _STOCK,
                           REVENUE_VIEWERS),
    "purchases": Measure("purchases", "tiền nhập hàng", "tiền mua hàng, nhập hàng từ nhà cung cấp",
                         ("supplier", "warehouse", "day", "week", "month"), ("supplier", "warehouse"),
                         frozenset({"OWNER", "ACCOUNTANT", "WAREHOUSE_STAFF"})),
    "supplier_debt": Measure("debts", "nợ nhà cung cấp", "cửa hàng đang nợ nhà cung cấp, khoản quá hạn", ("supplier",),
                             ("supplier",), REVENUE_VIEWERS),
}


def catalog_text() -> str:
    """The table as the model reads it."""
    return "\n".join(f"- {name}: {m.meaning}. Chia theo: {', '.join(m.by)}. Lọc theo: {', '.join(m.filters)}."
                     + ("" if m.source in {"sales", "purchases"} else " Chỉ có số hiện tại, không có kỳ.")
                     for name, m in MEASURES.items())


# --------------------------------------------------------------------------- what the model reads

Missing = Literal["customers", "employees", "expenses", "forecast", "bank", "prices", "other"]


class FiguresQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider_strict_json: ClassVar[bool] = True
    kind: Literal["figures", "missing", "other"]
    measures: list[MeasureName]
    by: DimensionName
    order: Literal["highest", "lowest", "rise", "fall"]
    compare: Literal["none", "previous", "last_year", "named"]
    overdue: bool
    product: str | None = None
    category: str | None = None
    warehouse: str | None = None
    supplier: str | None = None
    payment: Literal["cash", "transfer"] | None = None
    limit: int | None = None
    period: Period | None = None
    compare_period: Period | None = None
    missing: Missing | None = None

    @property
    def filters(self) -> dict[str, str]:
        return {k: v for k in (*NAMED_FILTERS, "payment") if (v := getattr(self, k))}

    def saved(self) -> dict:
        """What a follow-up question continues: without the fields that say nothing."""
        return {k: v for k, v in self.model_dump(exclude_none=True).items()
                if v not in ("none", [], False) and (k, v) != ("order", "highest")}


_PAYMENT = re.compile(r"\b(?:tien mat|chuyen khoan|ck|qr|quet ma|ngan hang|tra tien|thanh toan)\b")
_OVERDUE = re.compile(r"\b(?:han|tre|cham|lau)\b")


_COUNTS = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5, "sau": 6, "bay": 7, "tam": 8, "chin": 9, "muoi": 10}
_ROWS = re.compile(rf"\btop ({'|'.join(_COUNTS)})\b|\b({'|'.join(_COUNTS)}) (?:mat hang|san pham|mon|loai|nhom|nganh"
                   r"|cua hang|chi nhanh|kho|nha cung cap|ncc|khung gio)\b")


_HOW_MANY = re.compile(r"\b(?:bao nhieu|may) (?:hop|lon|goi|chai|cai|chiec|tui|bao|kg|ky|can|thung|loc|vi|hu|tuyp|cuon"
                       r"|ram|lit|qua|trai|cay|doi|bo)\b")


def _spoken(text: str, known: set[str]) -> str | None:
    """The words of a name that the user typed, None when there are none (the model adds the rest of a brand)."""
    return " ".join(w for w in text.split() if set(normalized(w).split()) & known) or None


def cleaned(read: FiguresQuestion, texts: list[str], previous: dict | None) -> FiguresQuestion | None:
    """The question with only what the user wrote: `texts` are this question and the one it continues, `previous` its
    reading. None when a period or a name that nobody wrote is all there is."""
    words, before = normalized(" ".join(texts)), previous or {}
    known = set(words.split()) | {w for k in NAMED_FILTERS for w in normalized(before.get(k) or "").split()}
    names = {k: _spoken(v, known) for k in NAMED_FILTERS if (v := getattr(read, k))}
    if None in names.values():
        return None  # the whole shop's figure must not stand for a part nobody can name
    if (not names and before.get("product") and read.by == "none" and _HOW_MANY.search(normalized(texts[0]))
            and all("product" in MEASURES[m].filters for m in read.measures)):
        names = {"product": before["product"]}  # "Tháng 11 bán được bao nhiêu hộp?" is still about that product
    try:
        periods = {k: checked(getattr(read, k), texts, previous) for k in ("period", "compare_period")}
    except ValueError:
        return None
    counts = {1, before.get("limit")} | known_numbers(texts, previous) | {_COUNTS[a or b] for a, b in
                                                                          _ROWS.findall(words)}
    limit = read.limit if read.limit in counts else None
    return read.model_copy(update={
        **names, **periods, "measures": list(dict.fromkeys(read.measures)),
        "limit": min(limit, MAX_ROWS) if limit and limit > 0 else None,
        "payment": read.payment if _PAYMENT.search(words) or before.get("payment") == read.payment else None,
        "overdue": read.overdue and bool(_OVERDUE.search(words) or before.get("overdue")),
    })


# --------------------------------------------------------------------------- what the table does not cover

_WITH_VAT = re.compile(r"\b(?:chua|da|co|gom|khong|truoc|sau|ca)(?: (?:bao gom|gom|tinh|co|ca|ke))*"
                       r"(?: thue(?: gtgt| vat)?| gtgt| vat)\b")
_TAX = re.compile(r"\b(?:thue|gtgt|vat|tncn|tndn)\b")
_THE_WHOLE = (r"(?:cong ty|doanh nghiep|cua hang|hang|sieu thi|shop|tiem|minh|toi|anh|chi|em|ben|nha|toan|ca|tat ca"
              r"|tong|ban hang|thang|quy|nam|tuan|ngay|hom|ky|ki|dau|truoc|sau|nua|tung|moi|cac|\d+)\b")
_PART = re.compile(rf"\b(?:doanh thu|doanh so|tien ban hang|lai|lai gop)(?: ban hang)? (?:cua|tu) (?!{_THE_WHOLE})"
                   r"|\b(?:doanh thu|doanh so)(?: ban hang)? (?:nhom|nganh|kho|kenh|quay)\b"
                   r"|\b(?:chi nhanh|chuyen khoan|tien mat)\b")
_STAFF = re.compile(r"\b(?:nhan vien|thu ngan)\b")
_CUSTOMER = re.compile(r"\b(?:khach hang|khach quen|khach) (?:nao|ten)\b")


def asks_tax(question: str) -> bool:
    """A tax is asked about. The table has no tax figure, so such a question belongs to the tax flow; "chưa VAT" only
    says which revenue is meant, and "thuê" is to rent."""
    return bool(_TAX.search(_WITH_VAT.sub(" ", normalized(re.sub(r"thuê", "muon", question.casefold())))))


def left_out(question: str, read: FiguresQuestion) -> Missing | Literal["part"] | None:
    """The words name people, or one part of the sales, that the reading does not have. The model decides first; this
    only stops the shop's total from being given for a part of it when the model missed that."""
    if read.by != "none" or read.filters or not all(MEASURES[m].source == "sales" for m in read.measures):
        return None
    words = normalized(question)
    return ("employees" if _STAFF.search(words) else "customers" if _CUSTOMER.search(words) else
            "part" if _PART.search(words) else None)


def widened(read: FiguresQuestion, previous: dict | None) -> str | None:
    """The name the question before was about, when this one has none although its figures could be of that part."""
    if read.by != "none" or read.filters:
        return None
    return next((name for k in NAMED_FILTERS if (name := (previous or {}).get(k))
                 and all(k in MEASURES[m].filters for m in read.measures)), None)


def unsupported(read: FiguresQuestion) -> tuple[str, str] | None:
    """(the figure, how it was asked) when the table does not declare that split or filter."""
    for name in read.measures:
        measure = MEASURES[name]
        if read.by != "none" and read.by not in measure.by:
            return measure.label, f"theo {DIMENSIONS[read.by]}"
        for key in read.filters:
            if key not in measure.filters:
                return measure.label, f"của riêng một {DIMENSIONS[key]}" if key != "payment" else "theo cách trả tiền"
    return None


def viewable(measures: list[str], roles) -> list[str]:
    return [m for m in measures if MEASURES[m].roles.intersection(roles or ())]


# --------------------------------------------------------------------------- the names the user typed

_GENERIC = set("san pham mat hang nhom nganh loai mon cua kho chi nhanh nha cung cap ncc cong ty phan phoi".split())


def _words(text: str) -> list[tuple[str, frozenset[str]]]:
    """Each word without its accents, and the accents. Where the tone stands does not matter ("hoà", "hòa")."""
    found = []
    for word in re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold()):
        marks = {c for c in unicodedata.normalize("NFD", word) if unicodedata.combining(c)}
        found.append((normalized(word), frozenset(marks | ({"đ"} if "đ" in word else set()))))
    return found


def _same(asked: frozenset[str], marks: frozenset[str]) -> bool:
    return asked == marks


def _close(asked: frozenset[str], marks: frozenset[str]) -> bool:
    """Typed without (all) the accents, or stored without them: "mi" and "sưa" find "mì", "sữa"; "cá" never "cà"."""
    return asked <= marks or not marks


def match_names(asked: str, items: list[dict]) -> list[dict]:
    """The items whose text has every word the user typed: with the same accents, else with fewer, else without words
    like "nhóm hàng". An item whose own name is exactly that comes before longer names that contain it. Each item has a
    `name` and may have a longer `search` text (its variant and SKU)."""
    wanted = _words(asked)
    named = [w for w in wanted if w[0] not in _GENERIC]
    texts = [(item, _words(item.get("search") or item["name"])) for item in items]
    accents = any(m for _, m in wanted)  # typed without any, "do uong" means "Đồ uống" as much as "Do uong"
    for words, agree in [(w, a) for w in (wanted, named) for a in ((_same, _close) if accents else (_close,))]:
        found = [item for item, text in texts
                 if words and all(any(w == x and agree(m, n) for x, n in text) for w, m in words)]
        if found:
            exact = [i for i in found if normalized(i["name"]) == " ".join(w for w, _ in words)]
            return exact or found
    return []


def near_names(asked: str, items: list[dict], count: int = 3) -> list[str]:
    """Names with more than half of the words typed, when none has them all."""
    wanted = [w for w in _words(asked) if w[0] not in _GENERIC]
    scored = {item["name"]: sum(any(w == x and _close(m, n) for x, n in _words(item["name"])) for w, m in wanted)
              for item in items}
    return sorted((n for n, s in scored.items() if 2 * s > len(wanted)), key=lambda n: (-scored[n], len(n), n))[:count]
