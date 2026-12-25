"""The unified platform keeps AI internal and credentials in the environment."""

import re
import tomllib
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
    assert (env["REDIS_CONNECT_TIMEOUT_S"], env["REDIS_COMMAND_TIMEOUT_S"]) == (
        "${REDIS_CONNECT_TIMEOUT_S:-0.5}", "${REDIS_COMMAND_TIMEOUT_S:-1.0}")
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
            key = f"TAX_QA_{flag}_ENABLED"
            # AI_<key> in .env wins, then <key> (the name used outside Docker), then on
            assert env[key] == f"${{AI_{key}:-${{{key}:-true}}}}", (name, flag)


def test_questions_about_attached_files_can_be_turned_off_in_docker():
    # .env.example names the flag; without this line CHAT_FILES_ENABLED=false never reached the containers
    for name in ("ai-service", "ai-worker"):
        assert services()[name]["environment"].get("CHAT_FILES_ENABLED") == (
            "${AI_CHAT_FILES_ENABLED:-${CHAT_FILES_ENABLED:-true}}"), name


def test_docker_ranks_passages_with_jev_by_default():
    # 09/12: ENABLE_JEV never reached the containers, so each law question ranked 30 passages on the CPU, hit the 30 s
    # limit and kept the unranked order; the next question waited for that CPU work (53 s before it started)
    for name in ("ai-service", "ai-worker"):
        assert services()[name]["environment"].get("ENABLE_JEV") == "${AI_ENABLE_JEV:-${ENABLE_JEV:-true}}", name
    example = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert "ENABLE_JEV=true" in example  # copied to .env, this line wins over the default above


def test_both_images_install_the_jev_library():
    # 09/12: with ENABLE_JEV=true every law question ended at "Lớp quyết định JEV hiện chưa khả dụng": the SDK is an
    # optional extra, so requirements.txt does not have it
    service = ROOT / "AI_service"
    project = tomllib.loads((service / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    [sdk] = project["optional-dependencies"]["jev"]
    for name in ("Dockerfile", "Dockerfile.platform"):
        assert f'pip install --no-cache-dir "{sdk}"' in (service / name).read_text(encoding="utf-8"), name


def test_the_image_installs_every_dependency_of_the_project():
    # both Dockerfiles install requirements.txt, not pyproject.toml: 09/12 openpyxl was missing there, and the API
    # imports it on startup. Regenerate with the command in the file's first lines.
    def name(requirement: str) -> str:
        return re.match(r"[\w.-]+", requirement)[0].lower().replace("_", "-")

    service = ROOT / "AI_service"
    declared = tomllib.loads((service / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    installed = {name(line) for line in (service / "requirements.txt").read_text(encoding="utf-8").splitlines()
                 if line and not line.startswith(("#", " "))}
    assert {name(d) for d in declared} <= installed


def test_erp_tax_inputs_load_after_the_seed_and_ship_with_ai_init():
    """Spec 2026-11-16 §3: the payroll totals view comes after the full seed on a new volume, and ai-init (which
    creates ai_reader later) runs it again so the grants apply."""
    from scripts.bootstrap_platform_ai import ERP_MIGRATIONS, INPUT_TABLES

    mounts = [v.split(":")[1] for v in services()["postgres"]["volumes"] if "docker-entrypoint-initdb.d" in v]
    assert mounts.index("/docker-entrypoint-initdb.d/07-ai-tax-inputs.sql") > mounts.index(
        "/docker-entrypoint-initdb.d/02-seed.sql")
    assert mounts == sorted(mounts)  # the entrypoint runs them in name order: the list reads in that order
    dockerfile = (ROOT / "AI_service/Dockerfile.platform").read_text(encoding="utf-8")
    ignore = (ROOT / "AI_service/Dockerfile.platform.dockerignore").read_text(encoding="utf-8")
    for migration in ERP_MIGRATIONS:
        name = migration.split("/")[1]
        assert f"COPY db/migrations/{name} ./{migration}" in dockerfile
        assert f"!db/migrations/{name}" in ignore
    assert {"ai_payroll_monthly", "supplier_payments"} <= set(INPUT_TABLES) and "payrolls" not in INPUT_TABLES


def test_ai_runs_agent_prompt_v10_with_its_tools_by_default():
    # v10 (19/12, Báo cáo 9.151): v9 + gaps only for what was asked, related gaps apart; same tools
    for name in ("ai-service", "ai-worker"):
        env = services()[name]["environment"]
        key = "TAX_QA_AGENT_PROMPT_VERSION"
        assert env[key] == f"${{AI_{key}:-${{{key}:-v10}}}}"
        assert all(tool in env["TAX_QA_AGENT_TOOLS"] for tool in ("search_web", "propose_product_tax"))


def test_ai_runs_tax_scope_v7_with_law_words_by_default():
    # Báo cáo 9.116 (10/12): the multi-tax review, items searched in the law's words, on when deployed; v6 since 19/12
    # (the version every golden v2 RAGAS run used), v7 since 22/12 (§9.158: a question on the rate of one item)
    for name in ("ai-service", "ai-worker"):
        env = services()[name]["environment"]
        for key, value in (("TAX_QA_AGENT_TAX_SCOPE", "true"), ("TAX_QA_AGENT_TAX_SCOPE_PROMPT_VERSION", "v7"),
                           ("TAX_QA_AGENT_TAX_SCOPE_LAW_WORDS", "true"), ("TAX_QA_AGENT_CASE_SOURCES", "true"),
                           ("TAX_QA_REWRITE_LEGAL_QUERY", "true"),
                           ("TAX_QA_PROMPTS_WITHOUT_TEST_EXAMPLES", "true")):
            assert env[key] == f"${{AI_{key}:-${{{key}:-{value}}}}}"
