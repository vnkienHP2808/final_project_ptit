from app.modules.forecasting.nodes import forecast_series


async def run_forecast_for_product(values: list[float], horizon: int) -> dict[str, float | str]:
    return await forecast_series(values, horizon)
