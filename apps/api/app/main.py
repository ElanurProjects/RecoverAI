
import os
import uuid

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import Base, engine

import app.domain.models

from app.api.auth import router as auth_router
from app.api.secure_incidents import router as incidents_router
from app.api.risk import router as risk_router
from app.api.recovery import router as recovery_router
from app.api.services import router as services_router
from app.api.service_inventory import router as inventory_router
from app.api.service_admin import router as service_admin_router
from app.api.recovery_plan import router as recovery_plan_router
from app.api.disaster import router as disaster_router
from app.api.resilience import router as resilience_router
from app.api.reports import router as reports_router
from app.api.audit import router as audit_router
from app.api.regions import router as regions_router
from app.api.recovery_inventory import (
    router as recovery_inventory_router,
)
from app.api.batch_recovery import (
    router as batch_recovery_router,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def get_allowed_origins() -> list[str]:
    configured_origins = os.getenv(
        "RECOVERAI_CORS_ORIGINS",
        "",
    )

    if not configured_origins.strip():
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]

    origins = [
        origin.strip().rstrip("/")
        for origin in configured_origins.split(",")
        if origin.strip()
    ]

    if "*" in origins:
        raise RuntimeError(
            "Wildcard CORS origins are not allowed "
            "when credentials are enabled."
        )

    return origins


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="RecoverAI",
    description=(
        "AI-Powered Disaster Recovery & "
        "Intelligent Risk Management System"
    ),
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
        "HEAD",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "X-Request-ID",
    ],
    expose_headers=[
        "Retry-After",
        "X-Request-ID",
    ],
    max_age=600,
)


@app.middleware("http")
async def security_headers_middleware(request, call_next):
    request_id = request.headers.get("X-Request-ID")

    if not request_id or len(request_id) > 100:
        request_id = str(uuid.uuid4())

    response = await call_next(request)

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = (
        "strict-origin-when-cross-origin"
    )
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    response.headers["Cache-Control"] = "no-store"

    if os.getenv(
        "RECOVERAI_ENABLE_HSTS",
        "false",
    ).lower() == "true":
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )

    return response


app.include_router(auth_router)
app.include_router(incidents_router)
app.include_router(risk_router)
app.include_router(recovery_router)
app.include_router(services_router)
app.include_router(inventory_router)
app.include_router(service_admin_router)
app.include_router(recovery_plan_router)
app.include_router(disaster_router)
app.include_router(resilience_router)
app.include_router(reports_router)
app.include_router(audit_router)
app.include_router(regions_router)
app.include_router(recovery_inventory_router)
app.include_router(batch_recovery_router)


@app.get("/")
def root():
    return {
        "name": "RecoverAI",
        "version": "1.0.0",
        "purpose": "Disaster Recovery and Risk Management",
        "status": "operational",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
