import sys
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

# Ensure monorepo root is importable for `services.worker.*`
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.core.telemetry import configure_telemetry, metrics
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.capture.router import router as capture_router
from app.modules.exports.router import router as exports_router
from app.modules.meetings.router import router as meetings_router
from app.modules.organizations.router import router as organizations_router
from app.modules.processing.router import router as processing_router
from app.modules.projects.router import router as projects_router
from app.modules.search.router import router as search_router
from app.modules.uploads.router import router as uploads_router
from app.modules.workflows.router import router as workflows_router

configure_logging()
configure_telemetry()
settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    openapi_url="/openapi.json",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"^(chrome|moz|ms-browser|safari-web)-extension://.*$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_correlation_middleware(request: Request, call_next) -> Response:
    req_id = request.headers.get("X-Request-Id") or f"req_{uuid4().hex[:16]}"
    tok = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
    finally:
        request_id_ctx.reset(tok)


register_exception_handlers(app)

api_prefix = settings.API_V1_PREFIX
app.include_router(auth_router, prefix=api_prefix)
app.include_router(organizations_router, prefix=api_prefix)
app.include_router(projects_router, prefix=api_prefix)
app.include_router(capture_router, prefix=api_prefix)
app.include_router(uploads_router, prefix=api_prefix)
app.include_router(meetings_router, prefix=api_prefix)
app.include_router(processing_router, prefix=api_prefix)
app.include_router(workflows_router, prefix=api_prefix)
app.include_router(exports_router, prefix=api_prefix)
app.include_router(search_router, prefix=api_prefix)
app.include_router(audit_router, prefix=api_prefix)


@app.get("/health/live", tags=["health"])
def health_live() -> dict[str, str]:
    return {"status": "alive", "service": settings.APP_NAME}


@app.get("/health/ready", tags=["health"])
def health_ready() -> dict:
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db_ok = True
        db.close()
    except Exception:
        db_ok = False
    return {
        "status": "ready" if db_ok else "degraded",
        "database": db_ok,
        "storage_backend": settings.STORAGE_BACKEND,
        "ai_provider": settings.AI_PROVIDER,
    }


@app.get("/metrics", tags=["health"])
def get_metrics() -> dict:
    return metrics.snapshot()
