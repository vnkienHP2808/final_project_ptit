"""The VAT rules pinned for a turn about an ERP product (spec 2026-11-02-vat-reduction-catalog-design §4).

The model matches the product against these passages itself: no lookup table, no embedding."""

# (document_number, structure_path, role), in pinning order: the 10% → 8% reduction and its exclusions first, then
# the excise goods that are not reduced, then the base rates. Outside the reduction period the validity filter drops
# the NĐ 174 passages and only the rates and the goods not subject to VAT remain.
PINNED_RULES: tuple[tuple[str, str, str], ...] = (
    ("174/2025/NĐ-CP", "Điều 1 > Khoản 1–2", "reduction"),
    ("174/2025/NĐ-CP", "Phụ lục II (phần 1/3)", "excise"),
    ("174/2025/NĐ-CP", "Phụ lục II (phần 2/3)", "excise"),
    ("174/2025/NĐ-CP", "Phụ lục II (phần 3/3)", "excise"),
    ("114/VBHN-VPQH", "Điều 9", "rates"),
    # goods not subject to VAT (unprocessed farm produce, salt…): last, so the budget drops it first. TAX_ALERT_SCAN
    # 22/11: "Muối i ốt" at 8% passed as fine, Điều 5 khoản 4 was not in the sources.
    ("114/VBHN-VPQH", "Điều 5 > Khoản 1–5", "exempt"),
)

VAT_RULES_CAVEAT = ("Việc đối chiếu sản phẩm với danh mục hàng hóa không được giảm thuế GTGT dựa trên tên và mô tả "
                    "sản phẩm trong ERP; nếu sản phẩm có thành phần hoặc dạng chế biến đặc biệt, kế toán nên xác "
                    "nhận lại.")


def has_rules(vat_rules: dict | None) -> bool:
    labels = (vat_rules or {}).get("labels") or {}
    return bool(labels.get("reduction") or labels.get("excise") or labels.get("rates") or labels.get("exempt"))


def has_lists(vat_rules: dict | None) -> bool:
    """A list to match the product against was pinned: the reduction and its exclusions, or the excise goods."""
    labels = (vat_rules or {}).get("labels") or {}
    return bool(labels.get("reduction") or labels.get("excise") or labels.get("exempt"))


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
    if labels.get("exempt"):
        parts.append(f"hàng hóa không chịu thuế GTGT [{labels['exempt']}]")
    if labels.get("excise"):
        parts.append("hàng chịu thuế tiêu thụ đặc biệt không được giảm " + "".join(f"[{c}]" for c in labels["excise"]))
    ended = vat_rules.get("reduction_ended")
    note = (f"\nMức giảm thuế GTGT còn 8% theo {ended['document_number']} đã hết hiệu lực từ {ended['effective_to']}, "
            "trước ngày áp dụng (hệ thống đọc ngày hết hiệu lực trong kho, không phải nguồn để dẫn): không còn áp "
            "dụng mức giảm, hàng hóa áp dụng mức thuế suất trong căn cứ trên." if ended else "")
    return ("\nCĂN CỨ ĐÃ ĐƯA SẴN ĐỂ XÁC ĐỊNH THUẾ SUẤT GTGT CỦA SẢN PHẨM (hệ thống chọn, không phải kết luận):\n"
            + "; ".join(parts) + "." + note + "\nĐối chiếu sản phẩm với các căn cứ này trước khi kết luận thuế suất.")
