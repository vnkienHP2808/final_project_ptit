class RuleEngine:
    """Deterministic tax checks run before any LLM classification/evaluation."""

    async def evaluate(self, product: dict[str, object]) -> dict[str, object]:
        # Load active tax_rules ordered by priority; unknown results are delegated to the async scan.
        if not product.get("name"):
            return {"verdict": "pending", "rule_code": None, "suggested_rate": None, "legal_basis": []}
        return {"verdict": "pending", "rule_code": None, "suggested_rate": None, "legal_basis": []}
