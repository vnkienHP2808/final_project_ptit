"""VAT categories shared by the tax alert flow and confirmed agent actions."""

from decimal import Decimal

# A VAT category is valid as one of these (Luật GTGT 114/VBHN-VPQH Điều 9 rates, the NĐ 174 reduction to 8%); the
# treatments that are not taxed carry no rate of their own.
TAXED_RATES = {"TAXABLE": {Decimal(5), Decimal(8), Decimal(10)}, "ZERO_RATED": {Decimal(0)}}


def matching_tax_category(categories: list[dict], rate: Decimal, treatment: str) -> int | None:
    """The ERP VAT category Java applies on confirm: same rate and treatment (never an UNCLASSIFIED legacy one)."""
    for category in categories:
        if (category.get("tax_type") == "VAT" and category.get("treatment") == treatment
                and Decimal(category.get("rate") or 0) == Decimal(rate)):
            return category["id"]
    return None
