"""The VAT rules pinned for a turn about an ERP product (spec 2026-11-02-vat-reduction-catalog-design §4).

The model matches the product against these passages itself: no lookup table, no embedding."""

# (document_number, structure_path, role), in pinning order: the 10% → 8% reduction and its exclusions first, then
# the excise goods that are not reduced, then the base rates. Outside the reduction period the validity filter drops
# the NĐ 174 passages and only the rates remain.
PINNED_RULES: tuple[tuple[str, str, str], ...] = (
    ("174/2025/NĐ-CP", "Điều 1 > Khoản 1–2", "reduction"),
    ("174/2025/NĐ-CP", "Phụ lục II (phần 1/3)", "excise"),
    ("174/2025/NĐ-CP", "Phụ lục II (phần 2/3)", "excise"),
    ("174/2025/NĐ-CP", "Phụ lục II (phần 3/3)", "excise"),
    ("114/VBHN-VPQH", "Điều 9", "rates"),
)

VAT_RULES_CAVEAT = ("Việc đối chiếu sản phẩm với danh mục hàng hóa không được giảm thuế GTGT dựa trên tên và mô tả "
                    "sản phẩm trong ERP; nếu sản phẩm có thành phần hoặc dạng chế biến đặc biệt, kế toán nên xác "
                    "nhận lại.")


def has_rules(vat_rules: dict | None) -> bool:
    labels = (vat_rules or {}).get("labels") or {}
    return bool(labels.get("reduction") or labels.get("excise") or labels.get("rates"))


def has_lists(vat_rules: dict | None) -> bool:
    """A list to match the product against was pinned: the reduction and its exclusions, or the excise goods."""
    labels = (vat_rules or {}).get("labels") or {}
    return bool(labels.get("reduction") or labels.get("excise"))


def rules_block(vat_rules: dict | None) -> str:
    """The hint appended after the ERP product block; names only the passages that were pinned."""
    if not has_rules(vat_rules):
        return ""
    labels = vat_rules["labels"]
    parts = []
    if labels.get("rates"):
        parts.append(f"mức thuế suất [{labels['rates']}]")
    if labels.get("reduction"):
        parts.append(f"giảm còn 8% và nhóm không được giảm [{labels['reduction']}]")
    if labels.get("excise"):
        parts.append("hàng chịu thuế tiêu thụ đặc biệt không được giảm " + "".join(f"[{c}]" for c in labels["excise"]))
    return ("\nCĂN CỨ ĐÃ ĐƯA SẴN ĐỂ XÁC ĐỊNH THUẾ SUẤT GTGT CỦA SẢN PHẨM (hệ thống chọn, không phải kết luận):\n"
            + "; ".join(parts) + ".\nĐối chiếu sản phẩm với các căn cứ này trước khi kết luận thuế suất.")
