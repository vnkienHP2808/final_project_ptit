"""Single integration point for LLM providers: OpenAI-compatible client (OpenRouter by default),
per-task model routes with fallback, retry with backoff, structured output and tracing.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, TypeVar

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.tracing import TraceContext, excerpt

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class LLMError(Exception):
    """Base class for gateway failures."""


class LLMUnavailableError(LLMError):
    """Primary and fallback models both failed."""


class LLMOutputError(LLMError):
    """The model answered but not in the requested structure."""


@dataclass(frozen=True)
class ModelRoute:
    primary: str
    fallback: str | None
    timeout_seconds: int


@dataclass(slots=True)
class LLMCallResult:
    model: str
    content: str
    input_tokens: int
    output_tokens: int
    used_fallback: bool
    duration_ms: int
    cost: float = 0.0


def build_routes(settings: Settings) -> dict[str, ModelRoute]:
    return {
        "intent": ModelRoute(settings.model_intent, settings.model_fallback_fast, 5),
        "rewrite": ModelRoute(settings.model_rewrite, settings.model_fallback_fast, 5),
        "clarify": ModelRoute(settings.model_intent, settings.model_fallback_fast, 5),
        "tag_document": ModelRoute(settings.model_intent, settings.model_fallback_fast, 20),
        "answer": ModelRoute(settings.model_answer, settings.model_answer_fallback, 60),
        "classify": ModelRoute(settings.model_classify, settings.model_fallback_lite, 30),
        "evaluate": ModelRoute(settings.model_evaluate, settings.model_fallback_strong, 90),
        "summary": ModelRoute(settings.model_summary, settings.model_fallback_fast, 15),
        "explain": ModelRoute(settings.model_explain, settings.model_fallback_lite, 30),
    }


def make_client(settings: Settings) -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.openrouter_api_key or "missing-key",
        max_retries=0,  # retries and fallback are handled by the gateway itself
        default_headers={
            "HTTP-Referer": settings.openrouter_site_url,
            "X-OpenRouter-Title": settings.openrouter_app_title,
        },
    )


def response_format_for(schema: type[BaseModel]) -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {"name": schema.__name__, "strict": False, "schema": schema.model_json_schema()},
    }


PROVIDER_ORDER = {
    "anthropic/": ["Anthropic", "Google Vertex", "Amazon Bedrock"],
    "openai/": ["OpenAI", "Azure"],
    "deepseek/": ["Fireworks", "Together", "DeepInfra"],
}
OPEN_MODEL_QUANTIZATIONS = ["bf16", "fp16", "fp8"]  # never route open models to int4/int8 sub-providers


def build_provider_policy(model: str, data_collection: str = "deny") -> dict[str, Any]:
    """OpenRouter provider routing sent with every request: only providers that support every requested
    parameter (JSON schema), no prompt logging or training on tax/business data (zero data retention), and
    pinned first-tier hosts for the models that several sub-providers serve.
    """
    policy: dict[str, Any] = {
        "require_parameters": True,
        "data_collection": data_collection,
        "allow_fallbacks": True,
    }
    for prefix, order in PROVIDER_ORDER.items():
        if model.startswith(prefix):
            policy["order"] = list(order)
            if prefix == "deepseek/":
                policy["quantizations"] = list(OPEN_MODEL_QUANTIZATIONS)
            break
    return policy


class LLMGateway:
    def __init__(
        self,
        settings: Settings | None = None,
        client: AsyncOpenAI | None = None,
        backoff_base: float = 0.5,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = client or make_client(self.settings)
        self.routes = build_routes(self.settings)
        self.backoff_base = backoff_base

    # ------------------------------------------------------------------ public API

    async def structured_completion(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[T],
        trace: TraceContext | None = None,
        node_name: str | None = None,
        prompt_version: str | None = None,
        temperature: float = 0.0,
    ) -> T:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        response_format = response_format_for(schema)
        result = await self._call(task, messages, response_format, temperature)
        try:
            parsed = schema.model_validate_json(_strip_code_fence(result.content))
        except (ValidationError, json.JSONDecodeError) as first_error:
            log.warning("structured output invalid for task=%s model=%s: %s", task, result.model, first_error)
            repair_messages = [
                *messages,
                {"role": "assistant", "content": result.content},
                {
                    "role": "user",
                    "content": (
                        "Đầu ra trước không hợp lệ theo schema JSON yêu cầu. Lỗi: "
                        f"{str(first_error)[:400]}. Hãy trả lời lại CHỈ bằng một đối tượng JSON hợp lệ."
                    ),
                },
            ]
            repaired = await self._call(task, repair_messages, response_format, temperature)
            result.input_tokens += repaired.input_tokens
            result.output_tokens += repaired.output_tokens
            result.content = repaired.content
            result.used_fallback = result.used_fallback or repaired.used_fallback
            result.cost += repaired.cost
            result.duration_ms += repaired.duration_ms
            result.model = repaired.model
            try:
                parsed = schema.model_validate_json(_strip_code_fence(repaired.content))
            except (ValidationError, json.JSONDecodeError) as second_error:
                self._trace(trace, node_name or task, result, prompt_version, user)
                raise LLMOutputError(f"{task}: model output does not match {schema.__name__}") from second_error
        self._trace(trace, node_name or task, result, prompt_version, user)
        return parsed

    async def text_completion(
        self,
        task: str,
        system: str,
        user: str,
        trace: TraceContext | None = None,
        node_name: str | None = None,
        prompt_version: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        result = await self._call(task, messages, None, temperature)
        self._trace(trace, node_name or task, result, prompt_version, user)
        return result.content

    # ------------------------------------------------------------------ internals

    async def _call(
        self,
        task: str,
        messages: list[dict[str, str]],
        response_format: dict[str, Any] | None,
        temperature: float,
    ) -> LLMCallResult:
        route = self.routes[task]
        candidates = [route.primary] + ([route.fallback] if route.fallback else [])
        last_error: Exception | None = None
        started = time.perf_counter()
        for index, model in enumerate(candidates):
            used_fallback = index > 0
            for attempt in range(self.settings.llm_max_retries + 1):
                try:
                    kwargs: dict[str, Any] = {
                        "model": model,
                        "messages": messages,
                        "temperature": temperature,
                        "timeout": route.timeout_seconds,
                    }
                    # OpenRouter returns the billed cost in `usage.cost` when asked to.
                    extra_body: dict[str, Any] = {
                        "usage": {"include": True},
                        "provider": build_provider_policy(model, self.settings.llm_data_collection),
                    }
                    if response_format is not None:
                        kwargs["response_format"] = response_format
                    kwargs["extra_body"] = extra_body
                    response = await self.client.chat.completions.create(**kwargs)
                    content = (response.choices[0].message.content or "") if response.choices else ""
                    usage = response.usage
                    return LLMCallResult(
                        model=model,
                        content=content,
                        input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                        output_tokens=getattr(usage, "completion_tokens", 0) or 0,
                        used_fallback=used_fallback,
                        duration_ms=round((time.perf_counter() - started) * 1000),
                        cost=_usage_cost(usage),
                    )
                except (APITimeoutError, APIConnectionError, RateLimitError) as exc:
                    last_error = exc
                except APIStatusError as exc:
                    last_error = exc
                    if exc.status_code not in RETRYABLE_STATUS:
                        log.warning("non-retryable %s from model %s (task=%s)", exc.status_code, model, task)
                        break  # try the fallback model instead
                if attempt < self.settings.llm_max_retries:
                    await asyncio.sleep(self.backoff_base * (2**attempt))
            log.warning("model %s exhausted for task=%s: %s", model, task, last_error)
        raise LLMUnavailableError(f"{task}: all models failed ({last_error})") from last_error

    @staticmethod
    def _trace(
        trace: TraceContext | None,
        node_name: str,
        result: LLMCallResult,
        prompt_version: str | None,
        user_input: str,
    ) -> None:
        if trace is None:
            return
        trace.record(
            node_name,
            time.perf_counter() - result.duration_ms / 1000,
            model_name=result.model,
            prompt_version=prompt_version,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            used_fallback=result.used_fallback,
            estimated_cost=result.cost,
            input_excerpt=excerpt(user_input),
            output_excerpt=excerpt(result.content),
        )


def _usage_cost(usage: Any) -> float:
    if usage is None:
        return 0.0
    extra = getattr(usage, "model_extra", None) or {}
    value = extra.get("cost", getattr(usage, "cost", None))
    try:
        return float(value) if value is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _strip_code_fence(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()
