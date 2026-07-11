from fastapi import APIRouter

from app.models.schemas import SignPlanRequest, SignPlanResponse
from app.services.sign_planner import SignPlanner


router = APIRouter(tags=["sign-plan"])
planner = SignPlanner()


@router.post("/sign-plan", response_model=SignPlanResponse)
def create_sign_plan(payload: SignPlanRequest) -> SignPlanResponse:
    return SignPlanResponse(**planner.plan(payload.text))
