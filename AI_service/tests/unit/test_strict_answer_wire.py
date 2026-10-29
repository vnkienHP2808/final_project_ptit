"""Prevent provider-side invalid_json_schema before a real generation is billed."""

import json

import httpx
import respx

from app.infrastructure.llm.gateway import response_format_for
from app.modules.tax_qa.workflows.statement_answer import StatementAnswerResult
from tests.conftest import TEST_BASE_URL, chat_completion_json


def assert_strict_objects(value):
    if isinstance(value, dict):
        if value.get("type") == "object":
            assert value["additionalProperties"] is False
            assert set(value["required"]) == set(value["properties"])
        for child in value.values():
            assert_strict_objects(child)
    elif isinstance(value, list):
        for child in value:
            assert_strict_objects(child)


def test_statement_answer_schema_closes_root_and_nested_objects_and_requires_all_fields():
    wire = response_format_for(StatementAnswerResult)["json_schema"]
    assert wire["strict"] is True
    assert_strict_objects(wire["schema"])
    assert wire["schema"]["properties"]["missing_field"]["anyOf"][-1]["type"] == "null"


@respx.mock
async def test_gateway_sends_valid_strict_wire_to_provider(gateway):
    def provider(request):
        wire = json.loads(request.content)["response_format"]["json_schema"]
        assert wire["strict"] is True
        assert_strict_objects(wire["schema"])
        return httpx.Response(200, json=chat_completion_json(json.dumps({
            "statements": [], "caveats": [], "confidence": .2, "insufficient_context": False,
            "needs_clarification": True, "missing_field": "product_form"})))

    route = respx.post(TEST_BASE_URL + "/chat/completions").mock(side_effect=provider)
    result = await gateway.structured_completion("answer", "test", "test", StatementAnswerResult)
    assert result.missing_field == "product_form"
    assert route.call_count == 1
