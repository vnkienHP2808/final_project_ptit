"""The platform overlay never publishes AI ports or inlines secrets (spec 7.1)."""

from pathlib import Path

import yaml

OVERLAY = Path(__file__).parents[2] / "deploy" / "docker-compose.platform.yml"
SECRET_WORDS = ("SECRET", "PASSWORD", "API_KEY", "ACCESS_KEY", "SECRET_KEY")


def services() -> dict:
    return yaml.safe_load(OVERLAY.read_text(encoding="utf-8"))["services"]


def test_overlay_services_and_internal_only_ports():
    svc = services()
    assert {"ai-postgres", "ai-service", "ai-worker", "backend"} <= set(svc)
    for name in ("ai-postgres", "ai-service", "ai-worker"):
        assert "ports" not in svc[name], name
    assert svc["ai-postgres"]["image"] == "pgvector/pgvector:pg16"
    assert svc["ai-worker"]["command"] == ["python", "-m", "app.workers.consumer"]
    assert svc["backend"]["environment"]["AI_BASE_URL"] == "http://ai-service:8000"


def test_ai_environment_points_at_platform_services_and_references_secrets():
    env = services()["ai-service"]["environment"]
    assert env["SPRING_BOOT_CALLBACK_URL"] == "http://backend:8080/internal/ai/callback"
    assert env["REDIS_URL"] == "redis://redis:6379/0" and env["MINIO_ENDPOINT"] == "minio:9000"
    assert "@postgres:5432/" in env["ERP_READ_DATABASE_URL"] and "@ai-postgres:5432/ai" in env["DATABASE_URL"]
    assert env["ALLOW_SERVICE_PRINCIPALS"] == "false"
    for key, value in env.items():
        if any(word in key for word in SECRET_WORDS) or "_URL" in key and "@" in str(value):
            assert "${" in str(value), f"{key} must come from the environment"
