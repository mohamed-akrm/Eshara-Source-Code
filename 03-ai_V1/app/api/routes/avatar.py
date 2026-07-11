from fastapi import APIRouter

from app.models.schemas import AvatarGenerateRequest, AvatarGenerateResponse
from app.services.avatar_generator import AvatarGenerator


router = APIRouter(prefix="/avatar", tags=["avatar"])
avatar_generator = AvatarGenerator()


@router.post("/generate", response_model=AvatarGenerateResponse)
def generate_avatar(payload: AvatarGenerateRequest) -> AvatarGenerateResponse:
    return AvatarGenerateResponse(
        **avatar_generator.generate(payload.gloss_sequence, payload.job_id, render_mode=payload.render_mode)
    )
