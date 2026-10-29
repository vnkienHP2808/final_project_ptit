from typing import TypedDict


class TaxAlertState(TypedDict):
    job_id: str
    scope: dict[str, object]
    products: list[dict[str, object]]
    company_context: dict[str, object]
    rule_results: dict[int, dict[str, object]]
    undecided_ids: list[int]
    classifications: dict[int, dict[str, object]]
    regulations: dict[int, list[dict[str, object]]]
    evaluations: dict[int, dict[str, object]]
    alerts_created: list[int]
    report_summary: str | None
    errors: list[dict[str, object]]
    trace_id: str
