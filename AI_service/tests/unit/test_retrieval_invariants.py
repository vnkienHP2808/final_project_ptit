"""Spec 8: every chat query on LegalChunk applies validity_filters, so `staged` drafts can never leak through a
secondary path added later."""

import ast
from pathlib import Path

PERSISTENCE = Path(__file__).parents[2] / "app" / "infrastructure" / "persistence"
CHAT_QUERY_FILES = ("chunk_repository.py", "form_repository.py")
# ended_filters: the pinned VAT reduction after it ended (plan 2026-11-22 item 4), same status rules
VALIDITY = {"validity_filters", "build_filters", "ended_filters"}


def _mentions_legal_chunk(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == "LegalChunk") or (
        isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "LegalChunk"
    )


def _calls(node: ast.AST, names: set[str]) -> bool:
    return any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in names for n in ast.walk(node)
    )


def chat_queries() -> dict[str, ast.AST]:
    found = {}
    for name in CHAT_QUERY_FILES:
        tree = ast.parse((PERSISTENCE / name).read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            if any(
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id == "select"
                and any(_mentions_legal_chunk(arg) for arg in n.args)
                for n in ast.walk(function)
            ):
                found[f"{name}:{function.name}"] = function
    return found


def test_every_chat_query_on_legal_chunk_applies_validity_filters():
    checked = chat_queries()
    assert len(checked) >= 9, sorted(checked)  # must not pass by finding nothing after a refactor
    missing = sorted(name for name, function in checked.items() if not _calls(function, VALIDITY))
    assert not missing, f"LegalChunk queries without validity_filters/build_filters: {missing}"


def test_validity_filters_still_read_only_active_chunks_of_active_documents():
    source = (PERSISTENCE / "chunk_repository.py").read_text(encoding="utf-8")
    body = source.split("def validity_filters", 1)[1].split("\ndef ", 1)[0]
    assert 'LegalChunk.status == "active"' in body and 'LegalDocument.status == "active"' in body


def test_ended_filters_keep_the_status_rules_of_validity_filters():
    source = (PERSISTENCE / "chunk_repository.py").read_text(encoding="utf-8")
    body = source.split("def ended_filters", 1)[1].split("\ndef ", 1)[0]
    assert 'LegalChunk.status == "active"' in body and 'LegalDocument.status == "active"' in body
