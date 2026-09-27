import httpx
from openai import AuthenticationError

from app.services.ingestion.extract import IngestionError
from app.services.llm_gateway import LLMUnavailableError
from app.workers.consumer import error_payload


def test_ingestion_error_keeps_its_business_code() -> None:
    assert error_payload(IngestionError("scanned_pdf", "no text layer")) == {
        "code": "SCANNED_PDF",
        "message": "no text layer",
    }


def test_llm_errors_are_reported_as_llm_unavailable() -> None:
    assert error_payload(LLMUnavailableError("answer: all models failed"))["code"] == "LLM_UNAVAILABLE"


def test_provider_error_code_attribute_is_not_mistaken_for_a_business_code() -> None:
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/embeddings")
    response = httpx.Response(401, request=request, json={"error": {"message": "bad key", "code": 401}})
    exc = AuthenticationError("Error code: 401", response=response, body={"message": "bad key", "code": 401})
    payload = error_payload(exc)
    assert payload["code"] == "PROVIDER_ERROR"
    assert "AuthenticationError" in payload["message"]


def test_unknown_errors_are_generic() -> None:
    assert error_payload(RuntimeError("boom"))["code"] == "JOB_FAILED"
