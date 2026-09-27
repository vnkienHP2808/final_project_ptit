from app.services.rule_engine import RuleEngine


async def evaluate_rules(product: dict[str, object]) -> dict[str, object]:
    return await RuleEngine().evaluate(product)
