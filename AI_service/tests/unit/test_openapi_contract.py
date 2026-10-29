"""docs/integration/openapi.json must match the running app (spec 8)."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "export_openapi.py"


def load():
    spec = importlib.util.spec_from_file_location("export_openapi", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_openapi_matches_app():
    module = load()
    assert module.OUTPUT.exists(), "run: python scripts/export_openapi.py"
    assert module.OUTPUT.read_text(encoding="utf-8") == module.render()


def test_contract_lists_the_new_endpoints():
    paths = __import__("json").loads(load().render())["paths"]
    assert {"/ai/chat/sessions", "/ai/chat/review-queue", "/ai/jobs"} <= set(paths)
    review = paths["/ai/chat/{session_id}/expert-review"]["post"]
    assert "reviewer_id" not in str(review)


def test_contract_lists_the_legal_admin_endpoints():
    paths = __import__("json").loads(load().render())["paths"]
    assert {
        "/ai/documents",
        "/ai/documents/{document_id}",
        "/ai/documents/{document_id}/versions",
        "/ai/documents/{document_id}/relations",
        "/ai/documents/{document_id}/versions/{version_id}/publish",
        "/ai/documents/{document_id}/versions/{version_id}/preview",
        "/ai/documents/{document_id}/chunks",
        "/ai/admin/audit",
    } <= set(paths)
    assert {"get", "patch", "delete"} <= set(paths["/ai/documents/{document_id}"])
    assert {"get", "post"} <= set(paths["/ai/documents"])
