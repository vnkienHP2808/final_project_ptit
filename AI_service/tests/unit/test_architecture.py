"""Enforce dependency boundaries as modules are extended."""

import ast
from importlib import import_module
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"
LEGACY = (
    "app.api",
    "app.services",
    "app.graphs",
    "app.repositories",
    "app.models",
    "app.dependencies",
    "app.db",
    "app.redis_client",
    "app.storage",
    "app.tools",
    "app.tracing",
)
IO = (
    "app.infrastructure",
    "app.bootstrap",
    "app.entrypoints",
    "fastapi",
    "sqlalchemy",
    "redis",
    "minio",
    "openai",
    "typesafe_sdk",
)


def imports(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            yield node.module
        elif isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)


def matches(name, prefixes):
    return any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes)


def test_canonical_code_does_not_depend_on_compatibility_imports():
    violations = []
    for folder in ("modules", "infrastructure", "entrypoints", "shared", "workers"):
        for path in (APP / folder).rglob("*.py"):
            violations.extend(f"{path.relative_to(APP)} -> {name}" for name in imports(path) if matches(name, LEGACY))
    assert not violations, "\n".join(violations)


def test_domain_application_and_workflows_do_not_import_io_adapters():
    paths = list((APP / "shared").rglob("*.py"))
    for path in (APP / "modules").rglob("*.py"):
        if any(part in {"domain", "application", "workflows"} for part in path.parts):
            paths.append(path)
        elif path.name in {"pipeline.py", "service.py", "retrieval.py", "ports.py", "admin_service.py"}:
            paths.append(path)
    violations = [f"{path.relative_to(APP)} -> {name}" for path in paths for name in imports(path) if matches(name, IO)]
    assert not violations, "\n".join(violations)


def test_feature_modules_do_not_import_each_other():
    violations = []
    for path in (APP / "modules").rglob("*.py"):
        feature = path.relative_to(APP / "modules").parts[0]
        for name in imports(path):
            parts = name.split(".")
            if len(parts) >= 3 and parts[:2] == ["app", "modules"] and parts[2] != feature:
                violations.append(f"{path.relative_to(APP)} -> {name}")
    assert not violations, "\n".join(violations)


def test_infrastructure_does_not_import_entrypoints_or_bootstrap():
    violations = [
        f"{path.relative_to(APP)} -> {name}"
        for path in (APP / "infrastructure").rglob("*.py")
        for name in imports(path)
        if matches(name, ("app.entrypoints", "app.bootstrap", "fastapi"))
    ]
    assert not violations, "\n".join(violations)


@pytest.mark.parametrize(
    ("legacy", "canonical"),
    [
        ("app.dependencies", "app.bootstrap"),
        ("app.db", "app.infrastructure.persistence.database"),
        ("app.models.ai_tables", "app.infrastructure.persistence.models"),
        ("app.services.llm_gateway", "app.infrastructure.llm.gateway"),
        ("app.graphs.tax_qa.graph", "app.modules.tax_qa.workflows.graph"),
        ("app.graphs.tax_qa.nodes", "app.modules.tax_qa.workflows.nodes"),
        ("app.services.ingestion.extract", "app.modules.ingestion.extract"),
    ],
)
def test_compatibility_imports_share_identity(legacy, canonical):
    # Dependency overrides, monkeypatches and exception identity must work across both paths.
    assert import_module(legacy) is import_module(canonical)
