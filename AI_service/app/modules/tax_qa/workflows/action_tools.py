"""What a propose_* call asked, checked against the ERP before anything is stored (spec
2026-11-21-agent-confirmed-actions §3.2). Pure code: the node reads the ERP and passes the rows in."""

import re
from decimal import Decimal

from app.modules.tax_qa.domain.actions import PRODUCT_KIND, PROFILE_FIELDS, PROFILE_KIND, category_label
from app.modules.tax_qa.workflows.agent_tools import ProposeProductTax, ProposeTaxProfile
from app.shared.tax_categories import TAXED_RATES, matching_tax_category

MAX_INDUSTRY = 255  # company_info.main_industry, as UpdateTaxProfileRequest
# the passage a label names, also when the model wrote the sentence too ("C1:Q49", "[C1][Q49]")
PASSAGE_LABEL = re.compile(r"\[?\s*([CW]\d+)(?![0-9])")


class ActionArgumentError(ValueError):
    """Told back to the model; no proposal is stored."""


def evidence_of(labels: list[str], sources: list[dict], required: bool) -> list[dict]:
    by_label = {s["label"]: s for s in sources}
    out = []
    for label in dict.fromkeys((m.group(1) if (m := PASSAGE_LABEL.match(raw.strip())) else raw.strip().strip("[]"))
                               for raw in labels):
        if label.startswith("W"):
            raise ActionArgumentError("kết quả web [W#] không phải căn cứ")
        if label not in by_label:
            raise ActionArgumentError(f"không có [{label}] trong NGUỒN")
        source = by_label[label]
        out.append({"label": label, "document_number": source.get("document_number"),
                    "structure_path": source.get("structure_path")})
    if required and not out:
        raise ActionArgumentError("cần ít nhất một căn cứ [C#] trong NGUỒN")
    return out


def product_tax_draft(args: ProposeProductTax, selected: list[dict], rows: list[dict], categories: list[dict],
                      sources: list[dict]) -> dict:
    if args.product_id not in {p.get("id") for p in selected}:
        raise ActionArgumentError(f"sản phẩm #{args.product_id} không có trong DỮ LIỆU ERP của lượt này; hãy hỏi "
                                  "người dùng chọn sản phẩm")
    product = next((r for r in rows if r.get("id") == args.product_id), None)
    if product is None:
        raise ActionArgumentError(f"sản phẩm #{args.product_id} không còn trong ERP")
    if args.treatment == "EXEMPT":
        if args.rate is not None:
            raise ActionArgumentError("thuế suất không hợp với không chịu thuế (EXEMPT thì rate là null)")
        rate = Decimal(0)
    else:
        if args.rate is None or Decimal(args.rate) not in TAXED_RATES[args.treatment]:
            raise ActionArgumentError(f"thuế suất {args.rate}% không hợp với {args.treatment}")
        rate = Decimal(args.rate)
    wanted = category_label({"rate": rate, "treatment": args.treatment})
    target_id = matching_tax_category(categories, rate, args.treatment)
    if target_id is None:
        raise ActionArgumentError(f"ERP chưa có loại thuế {wanted}; người dùng cần tạo loại thuế này trước")
    if target_id == product["tax_category_id"]:
        raise ActionArgumentError("sản phẩm đã đúng loại thuế này")
    evidence = evidence_of(args.evidence, sources, required=True)
    by_id = {c["id"]: c for c in categories}
    current = by_id.get(product["tax_category_id"]) or {"rate": product.get("rate"),
                                                         "treatment": product.get("treatment"),
                                                         "code": product.get("tax_code")}
    return {"kind": PRODUCT_KIND, "target": {"product_id": product["id"], "product_name": product["name"]},
            "before": {"tax_category_id": product["tax_category_id"], "label": category_label(current)},
            "after": {"tax_category_id": target_id, "label": category_label(by_id[target_id])},
            "evidence": evidence}


def tax_profile_draft(args: ProposeTaxProfile, profile: dict, sources: list[dict]) -> dict:
    if not profile:
        raise ActionArgumentError("ERP chưa có hồ sơ công ty")
    wanted = {field: getattr(args, field) for field in PROFILE_FIELDS if getattr(args, field) is not None}
    if "main_industry" in wanted:
        wanted["main_industry"] = wanted["main_industry"].strip() or None
        if wanted["main_industry"] and len(wanted["main_industry"]) > MAX_INDUSTRY:
            raise ActionArgumentError(f"ngành nghề chính tối đa {MAX_INDUSTRY} ký tự")
    changed = {field: value for field, value in wanted.items() if value != profile.get(field)}
    if not changed:
        raise ActionArgumentError("hồ sơ thuế đã đúng các giá trị này")
    return {"kind": PROFILE_KIND, "target": {"company_id": profile["id"]},
            "before": {field: profile.get(field) for field in changed}, "after": changed,
            "evidence": evidence_of(args.evidence, sources, required=False)}


def proposed_note(label: str, title: str, changes: list[dict]) -> str:
    what = "; ".join(f"{c['label']}: {c['before']} → {c['after']}" for c in changes)
    return (f"Đã tạo đề xuất {label}: {title} ({what}). Dữ liệu chưa đổi: thao tác chỉ chạy khi người dùng bấm "
            "Xác nhận trên thẻ.")
