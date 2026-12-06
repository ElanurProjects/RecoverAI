
# RecoverAI - Tenant-Aware Disaster Simulation API

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.database import get_db
from app.domain.models import User
from app.services.disaster_simulation import simulate_disaster


router = APIRouter(
    prefix="/disaster",
    tags=["Disaster Simulation"],
)


class DisasterSimulationRequest(BaseModel):
    failed_services: list[str] = Field(
        min_length=1,
        max_length=50,
        description="Services that are unavailable in the scenario",
    )


@router.post("/simulate")
def run_disaster_simulation(
    request: DisasterSimulationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = simulate_disaster(
        db=db,
        tenant_id=current_user.tenant_id,
        failed_services=request.failed_services,
    )

    if result is None:
        raise HTTPException(
            status_code=400,
            detail="At least one failed service is required.",
        )

    if result["status"] == "invalid_scenario":
        raise HTTPException(
            status_code=422,
            detail=result,
        )

    return result
