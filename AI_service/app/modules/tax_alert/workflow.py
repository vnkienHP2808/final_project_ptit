from app.modules.tax_alert.nodes import evaluate_rules


async def check_product(product: dict[str, object]) -> dict[str, object]:
    result = await evaluate_rules(product)
    return {
        "verdict": result["verdict"],
        "rule_code": result.get("rule_code"),
        "suggested_rate": result.get("suggested_rate"),
        "legal_basis": result.get("legal_basis", []),
        "job_id": None,
    }
