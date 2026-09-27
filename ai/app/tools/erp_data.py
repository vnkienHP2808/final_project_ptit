class ERPDataTool:
    """The only AI Service boundary allowed to read products, tax categories, sales, and stock."""

    async def products(self, scope: dict[str, object]) -> list[dict[str, object]]:
        return []

    async def sales_series(self, product_id: int) -> list[float]:
        return []

    async def stock(self, product_id: int) -> dict[str, float]:
        return {}
