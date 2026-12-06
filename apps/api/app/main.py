from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.incidents import router as incidents_router
from app.api.risk import router as risk_router
from app.api.recovery import router as recovery_router

app = FastAPI(
    title="RecoverAI",
    description="AI-Powered Disaster Recovery & Intelligent Risk Management System",
    version="0.4.0",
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

app.include_router(incidents_router)
app.include_router(risk_router)
app.include_router(recovery_router)


@app.get("/")
def root():
    return {
        "project": "RecoverAI",
        "message": "Disaster Recovery Intelligence Platform",
        "status": "operational",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "recoverai-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }