from app.services.forecasting import ForecastingService


async def forecast_series(values: list[float], horizon: int) -> dict[str, float | str]:
    return await ForecastingService().forecast(values, horizon)
