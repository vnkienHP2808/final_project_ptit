"""Tools the tax agent calls through native tool calling (spec 2026-11-18-agent-tools): each has a name, a description
and a parameter model; the gateway renders it as a provider function with a strict JSON Schema. One registry for the
chat loop and, at step 3, the MCP server. How to use a tool lives in its description, so changing the tool list leaves
the prompt unchanged. Pure code: execution needs the workflow's dependencies and lives in nodes/agent.py."""

import json
import re
from dataclasses import dataclass
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model

from app.modules.tax_qa.domain.actions import PRODUCT_KIND, PROFILE_KIND
from app.tax_codes import ALL_CODES

MAX_CALLS = 2  # per model turn, as MAX_SEARCHES for the v4 searches


class SearchLaw(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(description="Câu ngắn nêu điều khoản cần tìm (chủ thể, giao dịch, nghĩa vụ); không chép cả câu "
                                   "hỏi.")
    tax_type: Literal[ALL_CODES] | None = Field(description="Mã sắc thuế của điều khoản cần tìm, hoặc null.")


class ReadArticle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_number: str = Field(description="Số hiệu văn bản (vd 181/2025/NĐ-CP), hoặc tên đầy đủ của văn bản như câu "
                                             "dẫn chiếu ghi (vd Luật Thuế thu nhập doanh nghiệp). Câu dẫn chiếu nói "
                                             "\"Luật này\", \"Nghị định này\" thì dùng số hiệu ở đầu đoạn đó.")
    article: int = Field(description="Số của Điều, vd 9 cho Điều 9.")
    clause: int | None = Field(description="Số khoản khi câu dẫn chiếu nêu khoản (vd 6 cho khoản 6 Điều 47), nếu "
                                           "không thì null. Điều quá dài thì chỉ đọc được theo khoản.")


class SearchWeb(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(description="Tên hoặc số hiệu văn bản, hoặc nội dung quy định cần biết văn bản nào điều chỉnh "
                                   "(vd \"nghị định hướng dẫn Luật Thuế thu nhập doanh nghiệp 2025\"); không ghi số "
                                   "tiền, mã số hay tên của doanh nghiệp.")


class ProposeProductTax(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: int = Field(description="Id sản phẩm trong DỮ LIỆU ERP của lượt này (#id). Không đoán id.")
    treatment: Literal["TAXABLE", "ZERO_RATED", "EXEMPT"] = Field(
        description="TAXABLE: chịu thuế 5/8/10%; ZERO_RATED: 0%; EXEMPT: không chịu thuế GTGT.")
    rate: Literal[0, 5, 8, 10] | None = Field(description="Thuế suất GTGT (%), null khi EXEMPT.")
    evidence: list[str] = Field(description="Nhãn [C#] trong NGUỒN làm căn cứ, ít nhất một.")


class ProposeTaxProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_type: Literal["UNKNOWN", "COMPANY", "SOLE_PROPRIETOR", "HOUSEHOLD"] | None = Field(
        description="Loại hình mới, null nếu giữ nguyên.")
    vat_method: Literal["UNKNOWN", "DEDUCTION", "DIRECT"] | None = Field(
        description="Phương pháp tính thuế GTGT mới (DEDUCTION khấu trừ, DIRECT trực tiếp), null nếu giữ nguyên.")
    main_industry: str | None = Field(description="Ngành nghề chính mới (tối đa 255 ký tự), null nếu giữ nguyên.")
    evidence: list[str] = Field(description="Nhãn [C#] trong NGUỒN làm căn cứ; rỗng khi người dùng tự nêu thông tin.")

class ScopedTax(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tax_type: Literal[ALL_CODES] = Field(description="Mã loại thuế hoặc lĩnh vực giao dịch chạm tới.")
    query: str = Field(description="Câu ngắn nêu điều khoản cần tìm cho loại thuế này (chủ thể, giao dịch, nghĩa vụ); "
                                   "không chép cả câu hỏi.")


class TaxScope(BaseModel):
    """Plan 2026-11-22 item 10: the taxes a transaction touches, each searched by its own code before the answer."""
    model_config = ConfigDict(extra="forbid")
    taxes: list[ScopedTax] = Field(description="Các loại thuế giao dịch chạm tới, quan trọng nhất trước.")

    def searches(self) -> list[tuple[str, str]]:
        return [(item.tax_type, item.query) for item in self.taxes if item.tax_type != "OTHER"]


AREAS = tuple(code for code in ALL_CODES if code != "OTHER")
# One required field per area, so leaving a tax out takes an explicit "no"
AreaVerdicts = create_model("AreaVerdicts", __config__=ConfigDict(extra="forbid"),
                            **{code: (Literal["yes", "no"], ...) for code in AREAS})


class AreaSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tax_type: Literal[AREAS]
    query: str


class TaxReview(BaseModel):
    """Prompt agent_tax_scope v3: a verdict on every area, then the searches of those that apply. Asked for a list
    (v1, v2) the model dropped CIT from a question about destroyed goods in 3 of 4 runs."""
    provider_strict_json: ClassVar[bool] = True
    model_config = ConfigDict(extra="forbid")
    areas: AreaVerdicts
    searches_: list[AreaSearch] = Field(alias="searches")

    def searches(self) -> list[tuple[str, str]]:
        """(tax code, query), at most two for an area, in the order of tax_codes; an area without a query has none"""
        return [(code, query) for code in AREAS if getattr(self.areas, code) == "yes"
                for query in [s.query.strip() for s in self.searches_ if s.tax_type == code and s.query.strip()][:2]]


SCOPE_ITEMS = 3
DUTY_STEPS = {"register": "đăng ký", "withhold": "khấu trừ tại nguồn", "declare": "khai, nộp", "settle": "quyết toán"}
# A search for each step, "" when the facts do not change it: told only in words (v2), the model never named settlement
StepSearches = create_model("StepSearches", __config__=ConfigDict(extra="forbid"),
                            **{step: (str, ...) for step in DUTY_STEPS})


class ItemReview(BaseModel):
    """Prompt v4: the items the question names too (three fees, a payment in cash and in kind). The area asked about
    has one search for each item and for each step of the duty the facts change, every other area that applies one for
    the whole transaction. The model writes the fields in this order, so the searches come after what they are for."""
    provider_strict_json: ClassVar[bool] = True
    model_config = ConfigDict(extra="forbid")
    items: list[str]
    areas: AreaVerdicts
    asked: Literal[AREAS]
    searches_: list[AreaSearch] = Field(alias="searches")
    steps: StepSearches

    def named_items(self) -> list[str]:
        return list(dict.fromkeys(i.strip() for i in self.items if i.strip()))[:SCOPE_ITEMS]

    def searches(self) -> list[tuple[str, str]]:
        def of(code: str, limit: int) -> list[tuple[str, str]]:
            queries = dict.fromkeys(s.query.strip() for s in self.searches_ if s.tax_type == code and s.query.strip())
            return [(code, query) for query in queries][:limit]
        others = [code for code in AREAS if code != self.asked and getattr(self.areas, code) == "yes"]
        taxes = [pair for code in others if code in ("VAT", "CIT", "PIT") for pair in of(code, 1)]
        rest = [pair for code in others if code not in ("VAT", "CIT", "PIT") for pair in of(code, 1)]
        items = of(self.asked, max(1, len(self.named_items())))
        steps = [(self.asked, getattr(self.steps, step).strip()) for step in self.changed_steps()]
        return list(dict.fromkeys([*items, *taxes, *steps, *rest]))

    def changed_steps(self) -> list[str]:
        """The steps with a search of their own: one the searches already hold is no separate step"""
        held = {s.query.strip() for s in self.searches_}
        return [step for step in DUTY_STEPS if (query := getattr(self.steps, step).strip()) and query not in held]


class ScopeItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    law_words: str


class ItemLawReview(ItemReview):
    """Prompt v5 (OVERFIT_AUDIT_20261211 part C): each item also carries the law's name for it, written by the model.
    It replaces the hand-written table domain/legal_terms.py, 9 of whose 14 entries were written from supermarket test
    questions and 5 matched no question at all."""
    items: list[ScopeItem]  # type: ignore[assignment]

    def named_items(self) -> list[str]:
        return list(dict.fromkeys(i.name.strip() for i in self.items if i.name.strip()))[:SCOPE_ITEMS]

    def item_law_words(self) -> list[str]:
        """The law's words of each named item, in the same order ("" when the model gave none)."""
        words: dict[str, str] = {}
        for item in self.items:
            words.setdefault(item.name.strip(), " ".join(item.law_words.split()))
        return [words[name] for name in self.named_items()]


class ActionCheck(BaseModel):
    """plan 2026-11-22 1(b): after the answer, code asks once whether it calls for a change (structured output, so
    the decision is explicit and may be "none"; the model never had to remember a tool)."""
    model_config = ConfigDict(extra="forbid")
    product_tax: ProposeProductTax | None = Field(description="Đề xuất đổi loại thuế sản phẩm, null nếu không cần.")
    tax_profile: ProposeTaxProfile | None = Field(description="Đề xuất cập nhật hồ sơ thuế, null nếu không cần.")


PROPOSE_NOTE = ("Công cụ KHÔNG đổi dữ liệu: nó tạo một thẻ đề xuất, người dùng bấm Xác nhận thì hệ thống mới đổi. "
                "Câu trả lời nói đã tạo đề xuất chờ xác nhận, không nói đã đổi.")


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: type[BaseModel]


TOOLS: dict[str, Tool] = {tool.name: tool for tool in (
    Tool("search_law",
         "Tìm trong kho văn bản pháp luật thuế còn hiệu lực các đoạn quy định về một nội dung NGUỒN chưa có. Đoạn tìm "
         "được nối vào cuối NGUỒN với nhãn [C#] mới.",
         SearchLaw),
    Tool("read_article",
         "Đọc một Điều (hoặc một khoản của Điều) của một văn bản trong kho, kèm văn bản sửa đổi nó. Khi một câu nguồn "
         "bạn cần dùng dẫn chiếu tới Điều, khoản khác (vd \"quy định tại khoản 6 Điều 47 Nghị định số "
         "253/2026/NĐ-CP\", \"điểm b khoản 1 Điều 9 của Luật Thuế thu nhập doanh nghiệp\") mà nội dung đó chưa có "
         "trong NGUỒN và có thể đổi câu trả lời, hãy đọc nó trước khi trả lời. Tìm theo nội dung thì dùng search_law. "
         "Đoạn đọc được nối vào cuối NGUỒN với nhãn [C#] mới.",
         ReadArticle),
    Tool("search_web",
         "Tìm trên các trang văn bản pháp luật được phép (không phải toàn web) khi kho không có văn bản cần: cho biết "
         "văn bản có tồn tại không, số hiệu, còn hiệu lực không. Kết quả có nhãn [W#] và KHÔNG phải nguồn: không đưa "
         "[W#] vào evidence; phần kho chưa có vẫn ghi vào missing (nêu số hiệu nếu đã biết). Văn bản có trong kho thì "
         "dùng search_law hoặc read_article.",
         SearchWeb),
    Tool("propose_product_tax",
         "Đề xuất đổi loại thuế GTGT của một sản phẩm trong DỮ LIỆU ERP: khi người dùng yêu cầu đổi, hoặc khi câu "
         "trả lời kết luận loại thuế hiện tại sai so với NGUỒN. Sản phẩm chưa có trong DỮ LIỆU ERP thì hỏi người "
         "dùng chọn sản phẩm, không đoán id. " + PROPOSE_NOTE,
         ProposeProductTax),
    Tool("propose_tax_profile",
         "Đề xuất cập nhật hồ sơ thuế công ty (loại hình, phương pháp tính thuế GTGT, ngành nghề chính) khi người "
         "dùng yêu cầu hoặc tự nêu thông tin khác với HỒ SƠ hiện tại. " + PROPOSE_NOTE,
         ProposeTaxProfile),
)}
ToolName = Literal["search_law", "read_article", "search_web", "propose_product_tax", "propose_tax_profile"]
ACTION_TOOLS: dict[str, str] = {"propose_product_tax": PRODUCT_KIND, "propose_tax_profile": PROFILE_KIND}


class ToolArgumentError(ValueError):
    """The model's arguments do not fit the tool; told back to the model as the tool's result."""


def offered(names: list[str] | tuple[str, ...]) -> list[Tool]:
    """The configured tools, in order."""
    return [TOOLS[name] for name in names]


def parse_arguments(name: str, arguments: str, allowed: list[str] | tuple[str, ...]) -> BaseModel:
    if name not in allowed or name not in TOOLS:
        raise ToolArgumentError(f"không có công cụ {name}")
    try:
        return TOOLS[name].parameters.model_validate(json.loads(arguments or "{}"))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ToolArgumentError(f"tham số không hợp lệ cho {name}") from exc


# A Vietnamese document number: number, optional year, issuer code ("181/2025/NĐ-CP", "114/VBHN-VPQH", "5522/CT-CS").
DOCUMENT_NUMBER = re.compile(r"\d+/(?:\d{4}/)?[A-ZĐ][A-ZĐ0-9]*(?:-[A-ZĐ0-9]+)*")


def document_number(text: str) -> str | None:
    """The document number inside what the model wrote ("Nghị định 181/2025/NĐ-CP" → "181/2025/NĐ-CP")."""
    match = DOCUMENT_NUMBER.search(text.strip().upper())
    return match.group(0) if match else None


def article_path(article: int) -> str:
    return f"Điều {article}"
