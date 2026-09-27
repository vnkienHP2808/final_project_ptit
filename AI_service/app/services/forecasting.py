from statistics import fmean


class ForecastingService:
    """Forecast selection boundary for Holt-Winters, moving average and sparse/new-product rules."""

    async def forecast(self, values: list[float], horizon: int) -> dict[str, float | str]:
        if not values:
            return {"method": "new_product", "forecast_qty": 0.0, "lower_bound": 0.0, "upper_bound": 0.0}
        baseline = fmean(values[-min(4, len(values)) :])
        return {
            "method": "moving_average",
            "forecast_qty": baseline * horizon,
            "lower_bound": 0.0,
            "upper_bound": baseline * horizon * 2,
        }
