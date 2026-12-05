from datetime import datetime, timezone

from fastapi import FastAPI

from app.api.incidents import router as incidents_router
from app.api.risk import router as risk_router

app = FastAPI(
    title="RecoverAI",
    description="AI-Powered Disaster Recovery & Intelligent Risk Management System",
    version="0.3.0",
)

app.include_router(incidents_router)
app.include_router(risk_router)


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
