from fastapi import Depends, FastAPI

from app.api import admin, chat, documents, forecast, jobs, tax
from app.auth import require_internal_jwt
from app.config import get_settings, validate_settings

settings = get_settings()
validate_settings(settings)
app = FastAPI(title=settings.app_name, version="0.2.0")

# Every /ai route requires the internal JWT issued by Spring Boot; /health stays public for probes.
protected = [Depends(require_internal_jwt)]
for module in (chat, documents, tax, forecast, jobs, admin):
    app.include_router(module.router, dependencies=protected)


@app.get("/health", tags=["operational"])
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.app_env}
