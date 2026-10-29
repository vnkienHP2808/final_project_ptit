"""Async TypeSafe SDK through OpenRouter; SDK loading and network access are opt-in."""

import asyncio
import json
import logging
import math
import time
from typing import Any

from app.config import Settings
from app.shared.errors import JevUnavailableError
from app.shared.tracing import TraceContext, excerpt

log = logging.getLogger(__name__)


class TypeSafeDecisionClient:
    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self.client = client

    def response_cost(self, result) -> tuple[float, bool, str]:
        # The SDK's typed Usage drops OpenRouter's extra cost field. Read it
        # from the attached raw response before falling back to pinned rates.
        try:
            billed = result.raw_http_response.json().get("usage", {}).get("cost")
        except Exception:
            billed = None
        if isinstance(billed, (int, float)) and not isinstance(billed, bool) and math.isfinite(billed) and billed >= 0:
            return float(billed), True, "OpenRouter usage.cost"
        tokens = result.usage.input_tokens
        output = result.usage.output_tokens or 0
        if isinstance(tokens, int) and not isinstance(tokens, bool) and tokens >= 0 and output >= 0:
            cost = (
                tokens * self.settings.jev_input_usd_per_million + output * self.settings.jev_output_usd_per_million
            ) / 1_000_000
            return cost, True, "Estimate from pinned OpenRouter token prices"
        return 0.0, False, "Token usage/cost unavailable"

    async def ask(self, state: dict, questions: dict, trace: TraceContext | None, node_name: str) -> dict[str, Any]:
        started = time.perf_counter()
        attempted, recorded = False, False
        failure_detail = ""
        if self.client is None and not self.settings.openrouter_api_key.strip():
            raise JevUnavailableError("OPENROUTER_API_KEY is required when ENABLE_JEV=true")
        try:
            from typesafe_sdk import AsyncTypeSafeClient, Choice, Noul, RetryPolicy, Score

            if self.client is None:
                # Per-call context closes sockets; SDK retries are disabled so a
                # hidden retry cannot consume the graph's whole deadline.
                async with AsyncTypeSafeClient(
                    api_key=self.settings.openrouter_api_key,
                    model=self.settings.jev_model,
                    retry=RetryPolicy(max_retries=0),
                    timeout=self.settings.jev_timeout_s,
                    compression=False,
                    base_url=self.settings.jev_base_url,
                ) as client:
                    attempted = True
                    result = await asyncio.wait_for(
                        client.system_one(
                            state=state,
                            questions={
                                k: {"noul": Noul, "choice": Choice, "score": Score}[q["type"]](**q)
                                for k, q in questions.items()
                            },
                            model=self.settings.jev_model,
                        ),
                        self.settings.jev_timeout_s,
                    )
            else:
                attempted = True
                result = await asyncio.wait_for(
                    self.client.system_one(
                        state=state,
                        questions={
                            k: {"noul": Noul, "choice": Choice, "score": Score}[q["type"]](**q)
                            for k, q in questions.items()
                        },
                        model=self.settings.jev_model,
                    ),
                    self.settings.jev_timeout_s,
                )
            answers = {key: value.model_dump() for key, value in result.answers.items()}
            if set(answers) != set(questions):
                raise JevUnavailableError("Incomplete JEV question IDs")
            if trace is not None:
                cost, known, basis = self.response_cost(result)
                # Persist only bounded decision enums/numbers, never provider bodies or source text.
                decisions = {}
                for key, value in answers.items():
                    safe = {
                        k: v
                        for k, v in value.items()
                        if k in {"noul", "score", "confidence"} and type(v) in {int, float} and math.isfinite(v)
                    }
                    criteria = questions[key].get("criteria", {})
                    if isinstance(value.get("choice"), str) and value["choice"] in criteria:
                        safe["choice"] = value["choice"]
                    decisions[key] = safe
                trace.record(
                    node_name,
                    started,
                    model_name=result.model,
                    prompt_version="jev_guard.v7",
                    input_tokens=result.usage.input_tokens or 0,
                    output_tokens=result.usage.output_tokens or 0,
                    estimated_cost=cost,
                    cost_known=known,
                    output_excerpt=excerpt(f"{basis}; decisions={json.dumps(decisions, ensure_ascii=False)}"),
                )
                recorded = True
            return answers
        except JevUnavailableError:
            failure_detail = "failure=invalid_decision; "
            raise
        except Exception as exc:
            # SDK errors can contain request/response bodies; expose only a safe
            # error type, never credentials or the provider's body to callers.
            status = getattr(exc, "status", None)
            safe_status = status if type(status) is int and 100 <= status <= 599 else None
            failure_detail = f"exception={type(exc).__name__}; http_status={safe_status}; "
            log.warning(
                "JEV request failed: node=%s trace_id=%s %s",
                node_name,
                trace.trace_id if trace else "-",
                failure_detail,
            )
            raise JevUnavailableError(f"JEV request failed ({type(exc).__name__})") from exc
        finally:
            if trace is not None and not recorded:
                trace.record(
                    node_name,
                    started,
                    model_name=self.settings.jev_model,
                    prompt_version="jev_guard.v7",
                    cost_known=not attempted,
                    output_excerpt=f"{failure_detail}JEV decision did not complete; billing unknown."
                    if attempted
                    else "JEV request was not submitted.",
                )
