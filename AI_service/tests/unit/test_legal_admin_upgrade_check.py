"""The read-only pre-upgrade check blocks statuses that the new CHECK constraints of 0008 would reject."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "check_legal_admin_upgrade.py"


def load():
    spec = importlib.util.spec_from_file_location("check_legal_admin_upgrade", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_known_statuses_pass_and_unknown_ones_block():
    evaluate = load().evaluate
    ok, lines = evaluate({"active": 280}, {"active": 14704, "archived": 12, "superseded": 3})
    assert ok and lines[-1] == "OK"
    ok, lines = evaluate({"active": 1, "draft": 2}, {"active": 1, "deleted": 4})
    assert not ok and lines[-1] == "BLOCKED"
    assert any("draft" in line for line in lines) and any("deleted" in line for line in lines)


def test_active_chunks_without_a_version_block():
    evaluate = load().evaluate
    ok, lines = evaluate({"active": 1}, {"active": 5}, active_chunks_without_version=2)
    assert not ok and any("document_version_id" in line for line in lines)
    ok, _ = evaluate({"active": 1}, {"active": 5}, active_chunks_without_version=0)
    assert ok
