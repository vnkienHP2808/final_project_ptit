from datetime import date
from typing import TypedDict


class ForecastState(TypedDict):
    job_id: str
    run_date: date
    sales_series: dict[int, list[float]]
    profiles: dict[int, str]
    forecasts: dict[int, dict[str, object]]
    restock: list[dict[str, object]]
    slow_moving: list[dict[str, object]]
    explanations: dict[int, dict[str, object]]
    errors: list[dict[str, object]]
    trace_id: str
