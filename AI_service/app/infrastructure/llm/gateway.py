"""Single integration point for LLM providers: OpenAI-compatible client (OpenRouter by default),
per-task model routes with fallback, retry with backoff, structured output and tracing.
"""

import asyncio
import base64
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar

import httpx
from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    DefaultAsyncHttpxClient,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.shared.errors import LLMError as LLMError
from app.shared.errors import LLMOutputError as LLMOutputError
from app.shared.errors import LLMUnavailableError as LLMUnavailableError
from app.shared.tracing import TraceContext, excerpt

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class ModelRoute:
    primary: str
    fallback: str | None
    timeout_seconds: int
    # Without a cap OpenRouter reserves the model's maximum (e.g. 64k for Claude) against the key's balance and
    # answers 402 when several calls are in flight. Generous, because thinking models count their reasoning too.
    max_tokens: int | None = None


@dataclass(slots=True)
class LLMCallResult:
    model: str
    content: str
    input_tokens: int
    output_tokens: int
    used_fallback: bool
    duration_ms: int
    cost: float = 0.0
    cached_input_tokens: int = 0  # prompt-cache reads reported by the provider (billed at a discount)
    calls: int = 1  # HTTP completions behind this result; a schema repair is one more full-prompt call
    # One entry per HTTP completion: which provider served it, how long it took and how fast it generated.
    call_details: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)  # {"id", "name", "arguments"} when the model called tools


@dataclass(frozen=True, slots=True)
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text as the model wrote it; the caller validates it against the tool's parameters


@dataclass(slots=True)
class ToolStep:
    """One model turn of a tool-calling loop: either the tools it called (with the assistant message the next turn
    must carry) or its final answer parsed into the schema."""
    calls: list[ToolCall]
    message: dict[str, Any] | None
    parsed: Any = None


def build_routes(settings: Settings) -> dict[str, ModelRoute]:
    return {
        "intent": ModelRoute(settings.model_intent, settings.model_fallback_fast, 5, 2000),
        # 8 s: Luna took p50 4.2 s and p90 5.6 s, and one single call in 69 took longer (MODEL_REPLACE_20261208)
        "rewrite": ModelRoute(settings.model_rewrite, settings.model_fallback_fast, 8, 3000),
        # spec 2026-12-08-store-figures-design: which of the shop's figures a question asks
        "business_data": ModelRoute(settings.model_business_data, settings.model_fallback_fast, 5, 2000),
        "case_plan": ModelRoute(settings.model_rewrite, settings.model_fallback_fast, 10, 2000),
        "clarify": ModelRoute(settings.model_intent, settings.model_fallback_fast, 5, 2000),
        "tag_document": ModelRoute(settings.model_intent, settings.model_fallback_fast, 20, 6000),
        "answer": ModelRoute(settings.model_answer, settings.model_answer_fallback, 25, 12000),
        "conversation": ModelRoute(settings.model_conversation, settings.model_conversation_fallback, 20, 2000),
        "software_help": ModelRoute(settings.model_software_help, settings.model_fallback_fast, 10, 2000),
        "verify": ModelRoute(settings.model_verify, settings.model_fallback_lite, 20, 8000),
        "missing_info": ModelRoute(settings.model_missing_info, settings.model_fallback_lite, 20, 8000),
        "classify": ModelRoute(settings.model_classify, settings.model_fallback_lite, 30, 8000),
        # Ghép cột nhập sản phẩm: Java chờ 15 s, nên mỗi model tối đa 6 s
        "map_columns": ModelRoute(settings.model_classify, settings.model_fallback_lite, 6, 4000),
        # Đọc file nhập sản phẩm (Đợt 3): Java chờ tối đa 60 s, nên mỗi model tối đa 20 s (chính + dự phòng = 40 s)
        "extract_products": ModelRoute(settings.model_classify, settings.model_fallback_lite, 20, 12000),
        # Đợt 4: ảnh chụp, trang PDF scan; mỗi trang một lượt, không chia nhỏ được như chữ. Đo 28/11: ảnh 60 dòng mất
        # 20,5 s (~82 token/dòng, ~244 token/s), nên ảnh 100 dòng (giới hạn) cần ~35 s. 40 s vẫn dưới mức Java chờ 60 s
        "extract_products_image": ModelRoute(settings.model_vision, settings.model_vision_fallback, 40, 12000),
        # Hỏi về file đính kèm (spec 2026-11-30-chat-file-attachments §3): chép nguyên văn một trang ảnh; cả lượt đọc
        # file có hạn 50 s (proxy Java chờ upload 60 s)
        "transcribe_file_image": ModelRoute(settings.model_vision, settings.model_vision_fallback, 40, 12000),
        # PDF scan văn bản pháp luật khi nạp (21/12/2026): worker chạy nền, không có proxy chờ; một trang A4 dày chữ
        # khoảng 700–1.000 từ
        "transcribe_legal_page": ModelRoute(settings.model_vision, settings.model_vision_fallback, 90, 16000),
        "evaluate": ModelRoute(settings.model_evaluate, settings.model_fallback_strong, 90, 16000),
        "summary": ModelRoute(settings.model_summary, settings.model_fallback_fast, 15, 6000),
        "explain": ModelRoute(settings.model_explain, settings.model_fallback_lite, 30, 8000),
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
        # The SDK's pool drops an idle connection after 5 s; a user rarely sends the next message that fast.
        http_client=DefaultAsyncHttpxClient(limits=httpx.Limits(
            max_connections=1000, max_keepalive_connections=100, keepalive_expiry=settings.llm_keepalive_seconds)),
    )


def langsmith_enabled(settings: Settings) -> bool:
    return bool(settings.langsmith_tracing and settings.langsmith_api_key)


def traced_client(client: AsyncOpenAI, settings: Settings) -> AsyncOpenAI:
    """Wrap the client so each chat completion is a LangSmith run under the flow's root run
    (app.shared.langsmith_tracing). The gateway's own retries, fallback and ai_traces rows are unchanged."""
    from langsmith.wrappers import wrap_openai

    from app.shared import langsmith_tracing

    langsmith_tracing.activate(settings.langsmith_api_key, settings.langsmith_project, settings.langsmith_endpoint,
                               hide_inputs=settings.langsmith_hide_inputs,
                               hide_outputs=settings.langsmith_hide_outputs)
    return wrap_openai(client, chat_name="openrouter_chat")


def keyed_list_schema(wire_schema: dict[str, Any], keyed: dict[str, tuple[str, int]]) -> dict[str, Any]:
    """Send a list that needs exactly one entry per known ID as an object with one required key per ID.
    Every strict provider enforces required keys; none reliably enforces "N items, each ID once" (Gemini rejects
    long bounded arrays, Anthropic supports minItems 0/1 only). Live 28/10 the checker returned claim_evidence=[]
    in 4 of 5 turns. The model's validator turns the object back into the list."""
    import copy

    wire_schema = copy.deepcopy(wire_schema)
    defs = wire_schema.setdefault("$defs", {})
    for list_field, (prefix, count) in keyed.items():
        if count == 0:
            continue  # an empty list is the only valid value; an object without properties is rejected by Gemini
        array = wire_schema["properties"][list_field]
        item = array["items"]
        body = copy.deepcopy(defs[item["$ref"].rsplit("/", 1)[1]] if "$ref" in item else item)
        body["properties"].pop("item_id", None)
        body["required"] = [k for k in body.get("required", []) if k != "item_id"]
        name = f"{list_field}_body"
        defs[name] = body
        wire_schema["properties"][list_field] = {
            "type": "object", "additionalProperties": False,
            "description": f"Đúng một verdict cho mỗi {prefix}: key {prefix}_<ID> là item_id",
            "properties": {f"{prefix}_{i}": {"$ref": f"#/$defs/{name}"} for i in range(1, count + 1)},
            "required": [f"{prefix}_{i}" for i in range(1, count + 1)]}
    return wire_schema


def response_format_for(schema: type[BaseModel]) -> dict[str, Any]:
    strict = bool(getattr(schema, "provider_strict_json", False))
    if strict:
        # Match the SDK's structured-output wire contract, including nested
        # objects and required nullable/defaulted fields. Pydantic's ordinary
        # JSON Schema alone is not a valid OpenAI strict response schema.
        from openai.lib._pydantic import to_strict_json_schema

        wire_schema = to_strict_json_schema(schema)
    else:
        wire_schema = schema.model_json_schema()
    if keyed := getattr(schema, "keyed_lists", None):
        wire_schema = keyed_list_schema(wire_schema, keyed)
    if omit := getattr(schema, "wire_omit_fields", None):
        # Fields the backend derives itself (the model's before-validator fills them) are not asked for.
        import copy

        wire_schema = copy.deepcopy(wire_schema)
        for def_name, names in omit.items():
            body = wire_schema.get("$defs", {}).get(def_name)
            if body is None:
                continue
            for name in names:
                body.get("properties", {}).pop(name, None)
            if "required" in body:
                body["required"] = [k for k in body["required"] if k not in names]
    if getattr(schema, "provider_compact_schema", False):
        # Gemini rejects deeply nested bounded arrays as "too many states".
        # Keep JSON types/required/enums on the wire. Pydantic still enforces
        # every original bound and provenance rule, including on schema repair.
        def compact(value):
            if isinstance(value, list):
                return [compact(v) for v in value]
            if isinstance(value, dict):
                result = {k: compact(v) for k, v in value.items() if k not in {
                    "title", "description", "minItems", "maxItems", "minLength", "maxLength",
                    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "default"}}
                if result.get("type") == "object" and "properties" in result:
                    result["required"] = list(result["properties"])
                return result
            return value
        wire_schema = compact(wire_schema)
    if order := getattr(schema, "wire_field_order", ()):
        # Models write JSON in schema key order (OpenAI: output follows the schema's key order; Anthropic: in
        # schema order). Put the decision first so the content is written after it, not before it is made:
        # live 28/10 statements=[] followed by a "resolved" case was most schema repairs.
        properties = wire_schema.get("properties", {})
        keys = [k for k in order if k in properties] + [k for k in properties if k not in order]
        wire_schema = {**wire_schema, "properties": {k: properties[k] for k in keys}}
        if "required" in wire_schema:
            wire_schema["required"] = [k for k in keys if k in wire_schema["required"]]
    return {
        "type": "json_schema",
        "json_schema": {
            "name": schema.__name__,
            "strict": strict,
            "schema": wire_schema,
        },
    }


def function_tool(tool: Any) -> dict[str, Any]:
    """A tool (name, description, pydantic parameter model) as an OpenAI-compatible function with a strict schema;
    a dict is taken as already in that form."""
    if isinstance(tool, dict):
        return tool
    from openai.lib._pydantic import to_strict_json_schema

    return {"type": "function", "function": {"name": tool.name, "description": tool.description,
                                             "parameters": to_strict_json_schema(tool.parameters), "strict": True}}


PROVIDER_ORDER = {
    "anthropic/": ["Anthropic", "Google Vertex", "Amazon Bedrock"],
    "openai/": ["OpenAI", "Azure"],
    "deepseek/": ["Fireworks", "Together", "DeepInfra"],
}
OPEN_MODEL_QUANTIZATIONS = ["bf16", "fp16", "fp8"]  # never route open models to int4/int8 sub-providers
# Reasoning models sent without temperature, with the effort they get instead. nano: cheap smoke tests;
# luna answers and haiku-5.5 checks under the 55 s chat deadline, so low rather than the provider default.
NO_TEMPERATURE_REASONING = {"openai/gpt-5-nano": "minimal", "openai/gpt-6-luna": "low",
                            "anthropic/claude-haiku-5.5": "low"}
# A fixed seed where temperature cannot be set: the same request then tends to the same decision (OpenAI/Azure
# endpoints, best effort, not a guarantee). With require_parameters, providers without seed are skipped.
SEEDED_MODELS = {"openai/gpt-6-luna"}
LLM_SEED = 2026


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
        self.langsmith = client is None and langsmith_enabled(self.settings)
        self.client = client or make_client(self.settings)
        if self.langsmith:
            self.client = traced_client(self.client, self.settings)
        self.routes = build_routes(self.settings)
        self.backoff_base = backoff_base

    # ------------------------------------------------------------------ public API

    async def warm_connection(self) -> int:
        """Open the pooled HTTPS connection with a free request (OpenRouter GET /key: no model, no tokens) and return
        its status. Any status will do: the handshake is what the first chat would otherwise wait for."""
        # The SDK imports its chat module on first use: about 0.7 s, measured in CONNECTION_WARMUP_20261113.
        _ = self.client.chat.completions
        try:
            response = await self.client.get("/key", cast_to=httpx.Response, options={
                "timeout": self.settings.connection_warmup_timeout_seconds})
        except APIStatusError as exc:
            return exc.status_code
        return response.status_code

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
        images: list[bytes] | None = None,
    ) -> T:
        content: str | list[dict[str, Any]] = user
        if images:
            # ảnh gửi sau phần chữ, dạng data URL (JPEG đã bỏ EXIF); trace chỉ ghi phần chữ (`user`)
            urls = ["data:image/jpeg;base64," + base64.b64encode(image).decode() for image in images]
            content = [{"type": "text", "text": user},
                       *({"type": "image_url", "image_url": {"url": url}} for url in urls)]
        messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        response_format = response_format_for(schema)
        result = await self._call(task, messages, response_format, temperature)
        return await self._parse(task, messages, result, schema, response_format, temperature, trace, node_name,
                                 prompt_version, user)

    async def tool_completion(
        self,
        task: str,
        messages: list[dict[str, Any]],
        tools: list[Any],
        schema: type[T],
        tool_choice: str = "auto",
        trace: TraceContext | None = None,
        node_name: str | None = None,
        prompt_version: str | None = None,
        temperature: float = 0.0,
    ) -> ToolStep:
        """One turn of a native tool-calling loop (spec 2026-11-18-agent-tools): the model either calls tools or
        answers in `schema` (strict JSON, repaired once like structured_completion). With tool_choice "none" a tool
        call is not accepted: the content must be the answer."""
        response_format = response_format_for(schema)
        tools = [function_tool(t) for t in tools]
        result = await self._call(task, messages, response_format, temperature, tools=tools, tool_choice=tool_choice)
        last = str(messages[-1].get("content") or "")
        if result.tool_calls and tool_choice != "none":
            calls = [ToolCall(c["id"], c["name"], c["arguments"]) for c in result.tool_calls]
            message = {"role": "assistant", "content": result.content or None, "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in calls]}
            result.content = json.dumps({"tool_calls": result.tool_calls}, ensure_ascii=False)
            self._trace(trace, node_name or task, result, prompt_version, last)
            return ToolStep(calls=calls, message=message)
        parsed = await self._parse(task, messages, result, schema, response_format, temperature, trace, node_name,
                                   prompt_version, last, tools=tools, tool_choice="none")
        return ToolStep(calls=[], message=None, parsed=parsed)

    async def _parse(
        self,
        task: str,
        messages: list[dict[str, Any]],
        result: LLMCallResult,
        schema: type[T],
        response_format: dict[str, Any],
        temperature: float,
        trace: TraceContext | None,
        node_name: str | None,
        prompt_version: str | None,
        user: str,
        **call_options: Any,
    ) -> T:
        """The reply parsed into `schema`; an invalid reply gets one repair call (same tools, if any, not callable)."""
        try:
            parsed = schema.model_validate_json(_strip_code_fence(result.content))
        except (ValidationError, json.JSONDecodeError) as first_error:
            log.warning("structured output invalid for task=%s model=%s: %s", task, result.model, first_error)
            strict_contract = bool(getattr(schema, "provider_strict_json", False))
            repair_started = time.perf_counter()
            errors = (
                [{"loc": list(e["loc"]), "type": e["type"], "message": e["msg"][:300]}
                 for e in first_error.errors(include_input=False)][:12]
                if isinstance(first_error, ValidationError)
                else [{"type": "invalid_json"}]
            )

            def record_repair(outcome: str):
                if strict_contract and trace is not None:
                    trace.record(
                        "structured_output_repair",
                        repair_started,
                        prompt_version=prompt_version,
                        output_excerpt=json.dumps({"schema": schema.__name__, "outcome": outcome, "errors": errors}),
                    )

            repair_instruction = (
                "Đầu ra trước không hợp lệ theo schema JSON yêu cầu. Lỗi: "
                f"{str(first_error)[:400]}. Hãy trả lời lại CHỈ bằng một đối tượng JSON hợp lệ."
            )
            if strict_contract:
                repair_instruction += (
                    " Các field gốc bắt buộc có đúng tên và chữ hoa/thường: "
                    + ", ".join(schema.model_json_schema()["required"])
                    + ". Không thêm field khác; trả DỮ LIỆU theo schema, không chép JSON Schema, title hoặc type. "
                    "Giữ các yêu cầu đầu ra có thật trong câu hỏi, không xóa thành [] chỉ để vượt kiểm tra."
                )
            repair_messages = [
                *messages,
                {"role": "assistant", "content": result.content},
                {
                    "role": "user",
                    "content": repair_instruction,
                },
            ]
            try:
                repaired = await self._call(task, repair_messages, response_format, temperature, **call_options)
            except asyncio.CancelledError:
                # The caller gave up (product import: row limit, a failed chunk, the route deadline). The first call
                # already finished and was billed, so it still goes on the cost page.
                self._trace(trace, node_name or task, result, prompt_version, user)
                raise
            except LLMError:
                if strict_contract:
                    self._trace(trace, node_name or task, result, prompt_version, user)
                    record_repair("provider_error")
                raise
            result.input_tokens += repaired.input_tokens
            result.output_tokens += repaired.output_tokens
            result.content = repaired.content
            result.used_fallback = result.used_fallback or repaired.used_fallback
            result.cost += repaired.cost
            result.cached_input_tokens += repaired.cached_input_tokens
            result.calls += repaired.calls
            result.call_details += repaired.call_details
            result.duration_ms += repaired.duration_ms
            result.model = repaired.model
            try:
                parsed = schema.model_validate_json(_strip_code_fence(repaired.content))
            except (ValidationError, json.JSONDecodeError) as second_error:
                self._trace(trace, node_name or task, result, prompt_version, user)
                record_repair("schema_error")
                raise LLMOutputError(f"{task}: model output does not match {schema.__name__}") from second_error
            record_repair("repaired")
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

    async def stream_text(
        self,
        task: str,
        system: str,
        user: str,
        on_delta: Callable[[str], None],
        trace: TraceContext | None = None,
        node_name: str | None = None,
        prompt_version: str | None = None,
        temperature: float = 0.2,
    ) -> str:
        """Plain text handed to on_delta piece by piece as the model writes it, as chat products stream a reply.

        Before the first piece a failure moves to the next model at once (no backoff: the reader is waiting). After
        it the reader has already seen text from this model, so a broken stream raises instead of starting over.
        """
        route = self.routes[task]
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        candidates = [route.primary] + ([route.fallback] if route.fallback else [])
        started = time.perf_counter()
        last_error: Exception | None = None
        for index, model in enumerate(candidates):
            pieces: list[str] = []
            first_ms: int | None = None
            usage: Any = None
            provider: Any = None
            try:
                kwargs = self._kwargs(route, model, messages, None, temperature)
                self._name_run(kwargs, task, index > 0)
                kwargs["stream"] = True
                kwargs["stream_options"] = {"include_usage": True}
                stream = await self.client.chat.completions.create(**kwargs)
                async for chunk in stream:
                    extra = chunk.model_extra or {}
                    usage = chunk.usage or usage
                    provider = provider or extra.get("provider")
                    for choice in chunk.choices or []:
                        text = getattr(choice.delta, "content", None) if choice.delta else None
                        if text:
                            if first_ms is None:
                                first_ms = round((time.perf_counter() - started) * 1000)
                            pieces.append(text)
                            on_delta(text)
            except (APIError, LLMUnavailableError, httpx.HTTPError, json.JSONDecodeError) as exc:
                # APIError covers connection, timeout and status errors, and the SDK's own error for a chunk
                # that carries one.
                if pieces:
                    raise LLMUnavailableError(f"{task}: {model} stream broke after it started ({exc})") from exc
                last_error = exc
                log.warning("stream from model %s failed before any text (task=%s): %s", model, task, exc)
                continue
            content = "".join(pieces)
            if not content.strip():
                last_error = LLMUnavailableError(f"{task}: {model} streamed no text")
                continue
            duration_ms = round((time.perf_counter() - started) * 1000)
            output_tokens = getattr(usage, "completion_tokens", 0) or 0
            result = LLMCallResult(
                model=model,
                content=content,
                input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                output_tokens=output_tokens,
                used_fallback=index > 0,
                duration_ms=duration_ms,
                cost=_usage_cost(usage),
                cached_input_tokens=_cached_tokens(usage),
                call_details=[{"provider": str(provider)[:40] if provider else None, "duration_ms": duration_ms,
                               "first_text_ms": first_ms, "output_tokens": output_tokens,
                               "tokens_per_s": round(output_tokens / (duration_ms / 1000), 1) if duration_ms else None,
                               "output_chars": None}],
            )
            self._trace(trace, node_name or task, result, prompt_version, user)
            return content
        raise LLMUnavailableError(f"{task}: all models failed ({last_error})") from last_error

    # ------------------------------------------------------------------ internals

    def _name_run(self, kwargs: dict[str, Any], task: str, used_fallback: bool, attempt: int = 0) -> None:
        """Name the LangSmith run after the gateway task (the wrapped client takes `langsmith_extra`; the plain
        client would send it to the provider, so it is only added when tracing is on)."""
        if self.langsmith:
            kwargs["langsmith_extra"] = {"name": f"llm:{task}", "metadata": {
                "task": task, "used_fallback": used_fallback, "attempt": attempt}}

    def _kwargs(
        self,
        route: ModelRoute,
        model: str,
        messages: list[dict[str, Any]],
        response_format: dict[str, Any] | None,
        temperature: float,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = None,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "timeout": route.timeout_seconds,
        }
        # OpenRouter returns the billed cost in `usage.cost` when asked to.
        extra_body: dict[str, Any] = {
            "usage": {"include": True},
            "provider": build_provider_policy(model, self.settings.llm_data_collection),
        }
        if effort := NO_TEMPERATURE_REASONING.get(model):
            # No endpoint of these models accepts temperature; with require_parameters it filters out
            # every provider (gpt-6-luna: 404 "No endpoints found", 29/10).
            extra_body["reasoning"] = {"effort": effort, "exclude": True}
            if model in SEEDED_MODELS:
                kwargs["seed"] = LLM_SEED
        else:
            kwargs["temperature"] = temperature
        if model.startswith("deepseek/"):
            # Hybrid models think by default: on 28/10 thinking took ~90% of the output, truncated a
            # rewrite's JSON at max_tokens and doubled its latency. Every task here is schema-bound.
            extra_body["reasoning"] = {"enabled": False}
        if route.max_tokens:
            kwargs["max_tokens"] = route.max_tokens
        if response_format is not None:
            kwargs["response_format"] = response_format
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice or "auto"
        kwargs["extra_body"] = extra_body
        return kwargs

    async def _call(
        self,
        task: str,
        messages: list[dict[str, Any]],
        response_format: dict[str, Any] | None,
        temperature: float,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | None = None,
    ) -> LLMCallResult:
        route = self.routes[task]
        candidates = [route.primary] + ([route.fallback] if route.fallback else [])
        last_error: Exception | None = None
        started = time.perf_counter()
        for index, model in enumerate(candidates):
            used_fallback = index > 0
            for attempt in range(self.settings.llm_max_retries + 1):
                try:
                    kwargs = self._kwargs(route, model, messages, response_format, temperature, tools, tool_choice)
                    self._name_run(kwargs, task, used_fallback, attempt)
                    response = await self.client.chat.completions.create(**kwargs)
                    message = response.choices[0].message if response.choices else None
                    content = (message.content or "") if message else ""
                    tool_calls = [{"id": c.id, "name": c.function.name, "arguments": c.function.arguments or "{}"}
                                  for c in (getattr(message, "tool_calls", None) or [])
                                  if getattr(c, "function", None) is not None]
                    usage = response.usage
                    duration_ms = round((time.perf_counter() - started) * 1000)
                    output_tokens = getattr(usage, "completion_tokens", 0) or 0
                    provider = getattr(response, "provider", None) or (response.model_extra or {}).get("provider")
                    return LLMCallResult(
                        model=model,
                        content=content,
                        input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                        output_tokens=output_tokens,
                        used_fallback=used_fallback,
                        duration_ms=duration_ms,
                        cost=_usage_cost(usage),
                        cached_input_tokens=_cached_tokens(usage),
                        call_details=[{"provider": str(provider)[:40] if provider else None, "duration_ms": duration_ms,
                                       "output_tokens": output_tokens,
                                       "tokens_per_s": round(output_tokens / (duration_ms / 1000), 1)
                                       if duration_ms else None, "output_chars": _field_chars(content)}],
                        tool_calls=tool_calls,
                    )
                except APITimeoutError as exc:
                    # A stalled provider rarely recovers within the same call budget: go to the fallback model now,
                    # otherwise three waits on the primary use up the whole chat deadline.
                    last_error = exc
                    break
                except RateLimitError as exc:
                    last_error = exc
                    if index < len(candidates) - 1:
                        # 13/11: flash-lite has one provider on OpenRouter; when it is rate-limited upstream, two more
                        # tries and 1.5 s of backoff only delay the fallback (social replies took 5-7 s, not ~1.5 s).
                        break
                except APIConnectionError as exc:
                    last_error = exc
                except json.JSONDecodeError as exc:
                    # The HTTP body itself is not JSON (feedback 12/11 turn 10: OpenRouter answered 200 with one);
                    # transient like a dropped connection. Not the model's output, which _parse repairs instead.
                    last_error = exc
                    log.warning("response body from model %s is not JSON (task=%s)", model, task)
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
        # Its own event, so the existing ai_traces columns carry it without a migration: how many calls a node
        # really made and how much of its input the provider served from cache.
        trace.record("llm_usage", time.perf_counter(), model_name=result.model, output_excerpt=json.dumps({
            "node": node_name, "calls": result.calls, "input_tokens": result.input_tokens,
            "cached_input_tokens": result.cached_input_tokens, "call_details": result.call_details}))


def _field_chars(content: str) -> dict[str, int] | None:
    """Characters of output text per field name (all depths) plus the total, to see which part of a structured
    reply the output time goes to; the 500-char trace excerpt cannot show that (29/10: checker 1,300+ tokens)."""
    try:
        value = json.loads(_strip_code_fence(content))
    except (json.JSONDecodeError, TypeError):
        return None
    sizes: dict[str, int] = {"total": len(content)}

    def walk(node, key=None):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str) and key:
            sizes[key] = sizes.get(key, 0) + len(node)
    walk(value)
    return sizes


def _cached_tokens(usage: Any) -> int:
    details = getattr(usage, "prompt_tokens_details", None)
    if isinstance(details, dict):
        value = details.get("cached_tokens")
    else:
        value = getattr(details, "cached_tokens", None)
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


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
