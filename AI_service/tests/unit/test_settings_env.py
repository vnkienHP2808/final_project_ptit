"""One .env at the repository root for the whole project (13/11): the AI reads it after its own legacy
AI_service/.env, so the root file wins; AI MinIO settings have AI_ names because the backend's MINIO_* differ."""

from app.config import ENV_FILES, PROJECT_ROOT, SERVICE_ROOT, Settings


def test_the_root_env_is_read_last_so_it_wins():
    assert ENV_FILES == (SERVICE_ROOT / ".env", PROJECT_ROOT / ".env")
    assert (PROJECT_ROOT / "docker-compose.yml").exists() and (SERVICE_ROOT / "app").is_dir()


def test_root_values_override_the_legacy_file(tmp_path):
    legacy, root = tmp_path / "legacy.env", tmp_path / "root.env"
    legacy.write_text("APP_NAME=old\nREDIS_URL=redis://legacy:1/0\n", encoding="utf-8")
    root.write_text("APP_NAME=new\n", encoding="utf-8")
    settings = Settings(_env_file=(legacy, root))
    assert settings.app_name == "new" and settings.redis_url == "redis://legacy:1/0"


def test_ai_minio_names_win_over_the_backends(tmp_path):
    root = tmp_path / "root.env"
    root.write_text("MINIO_BUCKET=smallbiz-attachments\nAI_MINIO_BUCKET=legal-docs\n"
                    "MINIO_ENDPOINT=http://minio:9000\nAI_MINIO_ENDPOINT=localhost:9000\n"
                    "MINIO_ACCESS_KEY=be\nAI_MINIO_ACCESS_KEY=ai\nMINIO_SECRET_KEY=be-s\nAI_MINIO_SECRET_KEY=ai-s\n",
                    encoding="utf-8")
    s = Settings(_env_file=root)
    assert (s.minio_bucket, s.minio_endpoint, s.minio_access_key, s.minio_secret_key) == (
        "legal-docs", "localhost:9000", "ai", "ai-s")


def test_the_old_minio_names_still_work_and_fields_can_be_passed_directly(tmp_path):
    legacy = tmp_path / "legacy.env"
    legacy.write_text("MINIO_BUCKET=legal-docs-old\n", encoding="utf-8")
    assert Settings(_env_file=legacy).minio_bucket == "legal-docs-old"
    assert Settings(_env_file=None, minio_bucket="x").minio_bucket == "x"
