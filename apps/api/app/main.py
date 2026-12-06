
from contextlib import asynccontextmanager
from datetime import datetime, timezone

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
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
