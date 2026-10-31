"""Source-neutral explanation requirements selected by the existing rewrite step."""

from typing import Literal

AnswerRequirement = Literal["rate_basis", "tax_base", "calculation_formula", "missing_inputs"]

REQUIREMENT_DESCRIPTIONS = {
    "rate_basis": "Giải thích chỉ tiêu, điều kiện và kỳ doanh thu dùng chọn thuế suất.",
    "tax_base": "Phân biệt doanh thu dùng xét ngưỡng với đại lượng được nhân thuế suất để tính thuế.",
    "calculation_formula": "Nêu công thức có nguồn và ý nghĩa các biến; chỉ thay số từ dữ kiện đã có.",
    "missing_inputs": "Nêu dữ kiện còn thiếu để tính số tiền thuế; không suy lợi nhuận từ doanh thu.",
}

REQUIREMENT_LABELS = {
    "rate_basis": "cách chọn thuế suất theo doanh thu và kỳ tính thuế",
    "tax_base": "sự khác nhau giữa doanh thu xét ngưỡng và căn cứ tính tiền thuế",
    "calculation_formula": "công thức tính thuế và ý nghĩa các biến",
    "missing_inputs": "dữ kiện cần để xác định số tiền thuế",
}


def format_requirements(requirements: list[str]) -> str:
    return "\n".join(f"- {key}: {REQUIREMENT_DESCRIPTIONS[key]}" for key in requirements) or "(không có)"


def explanation_queries(tax_type: str | None, requirements: list[str]) -> list[str]:
    if tax_type == "CIT" and {"tax_base", "calculation_formula"}.intersection(requirements):
        return ["Căn cứ và phương pháp tính thuế thu nhập doanh nghiệp: thu nhập tính thuế và thuế suất"]
    return []


def tax_basis_targets(chunks) -> set[tuple[str, str]]:
    """Reading references only; no thresholds, rates or tax decisions are encoded."""
    targets = set()
    if any(
        c.document_number == "113/VBHN-VPQH" and c.structure_path.split(">", 1)[0].strip() == "Điều 10" for c in chunks
    ):
        targets.add(("113/VBHN-VPQH", "Điều 6"))
    # Article 11 uses the taxable-income variable defined by Article 7. Reading
    # the multiplication alone cannot substantiate the inputs to that variable.
    for chunk in chunks:
        if chunk.document_number in {"113/VBHN-VPQH", "67/2025/QH15"} and (
            chunk.structure_path.split(">", 1)[0].strip() == "Điều 11"
        ):
            targets.add((chunk.document_number, "Điều 7"))
    return targets
