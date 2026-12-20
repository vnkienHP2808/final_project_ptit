from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse

from app.auth import require_internal_jwt, validate_role_policy
from app.config import get_settings, validate_settings
from app.entrypoints import admin, jobs
from app.entrypoints.errors import install_error_handlers
from app.entrypoints.lifespan import lifespan
from app.modules.calculators import api as calculators
from app.modules.ingestion import api as documents
from app.modules.ingestion import suggestions_api as suggestions
from app.modules.product_import import api as product_import
from app.modules.tax_alert import api as tax
from app.modules.tax_qa import actions_api as actions
from app.modules.tax_qa import api as chat

settings = get_settings()
validate_settings(settings)
validate_role_policy(settings)
app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
install_error_handlers(app)

# Every /ai route requires the internal JWT issued by Spring Boot; /health stays public for probes.
protected = [Depends(require_internal_jwt)]
# suggestions before documents: /ai/documents/{document_id} would read "suggestions" as an id
for module in (chat, actions, suggestions, documents, tax, jobs, admin, calculators, product_import):
    app.include_router(module.router, dependencies=protected)
app.include_router(documents.audit_router, dependencies=protected)  # GET /ai/admin/audit (legal_read)


@app.get("/health", tags=["operational"])
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.app_env}


@app.get("/ready", tags=["operational"])
async def ready() -> JSONResponse:
    # Deliberately narrow: this checks local embedding readiness, not provider credit or legal answer quality.
    local = settings.embedding_provider == "local"
    warmed = bool(getattr(app.state, "embedding_ready", False))
    is_ready = warmed or not local
    return JSONResponse(
        {
            "status": "ready" if is_ready else "not_ready",
            "scope": "embedding",
            "local_model_warmed": warmed,
            "warmup_ms": getattr(app.state, "embedding_warmup_ms", None),
            "connection_warmup": getattr(app.state, "connection_warmup", None),
        },
        status_code=200 if is_ready else 503,
    )
