"""check() reads only counts from a real database."""

import importlib.util
from pathlib import Path

import pytest

from tests.integration.test_ingestion_retrieval import add_document, pipeline

pytestmark = pytest.mark.integration
SCRIPT = Path(__file__).parents[2] / "scripts" / "check_legal_admin_upgrade.py"


def load():
    spec = importlib.util.spec_from_file_location("check_legal_admin_upgrade", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_check_reads_status_counts(engine, session_factory, tmp_path):
    document_id = await add_document(session_factory)
    await pipeline(session_factory, tmp_path).run(document_id)
    ok, lines = await load().check(engine)
    assert ok, lines
    assert "legal_documents by status: {'active': 1}" in lines
