"""The unified platform keeps AI internal and credentials in the environment."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
COMPOSE = ROOT / "docker-compose.yml"
SECRET_WORDS = ("SECRET", "PASSWORD", "API_KEY", "ACCESS_KEY", "SECRET_KEY")


def services() -> dict:
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))["services"]


def test_platform_services_and_internal_only_ai_ports():
    svc = services()
    assert {
        "postgres", "redis", "minio", "erp-images", "backend", "frontend",
        "ai-postgres", "ai-init", "ai-service", "ai-worker",
    } == set(svc)
    for name in ("ai-postgres", "ai-service", "ai-worker"):
        assert "ports" not in svc[name], name
    assert svc["ai-postgres"]["image"] == "pgvector/pgvector:pg16"
    assert svc["ai-worker"]["command"] == ["python", "-m", "app.workers.consumer"]
    assert svc["backend"]["environment"]["AI_BASE_URL"] == "${AI_BASE_URL:-http://ai-service:8000}"


def test_ai_environment_points_at_platform_services_and_references_secrets():
    env = services()["ai-service"]["environment"]
    assert env["SPRING_BOOT_CALLBACK_URL"] == "http://backend:8080/internal/ai/callback"
    assert env["REDIS_URL"] == "redis://redis:6379/0" and env["MINIO_ENDPOINT"] == "minio:9000"
    assert "@postgres:5432/" in env["ERP_READ_DATABASE_URL"] and "@ai-postgres:5432/ai" in env["DATABASE_URL"]
    assert env["ALLOW_SERVICE_PRINCIPALS"] == "false"
    for key, value in env.items():
        if any(word in key for word in SECRET_WORDS) or "_URL" in key and "@" in str(value):
            assert "${" in str(value), f"{key} must come from the environment"


MEASURED_FLAGS = ("EXPLANATION", "STATEMENT_GROUNDING", "CONVERSATION_MEMORY", "REQUEST_UNITS", "CASE_RESOLUTION",
                  "LATENCY_OPTIMIZATION", "PER_PART_DECISION", "CONTEXTUAL_CLARIFICATION", "AGENT_ANSWER", "VAT_RULES",
                  "CIT_CALCULATOR", "CONVERSATION_FAST_PATH")


def test_ai_runs_with_the_measured_tax_qa_flags_on_by_default():
    # 12/11 feedback came from a machine running with every flag off; the platform runs the configuration measured
    for name in ("ai-service", "ai-worker"):
        env = services()[name]["environment"]
        for flag in MEASURED_FLAGS:
            assert env[f"TAX_QA_{flag}_ENABLED"] == f"${{AI_TAX_QA_{flag}_ENABLED:-true}}", (name, flag)
