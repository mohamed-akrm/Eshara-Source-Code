from fastapi import APIRouter

from app.models.schemas import TextNormalizeRequest, TextNormalizeResponse
from app.services.arabic_normalizer import ArabicNormalizer


router = APIRouter(prefix="/text", tags=["text"])
normalizer = ArabicNormalizer()


@router.post("/normalize", response_model=TextNormalizeResponse)
def normalize_text(payload: TextNormalizeRequest) -> TextNormalizeResponse:
    normalized_text = normalizer.normalize(payload.text)
    return TextNormalizeResponse(
        original_text=payload.text,
        normalized_text=normalized_text,
        tokens=normalizer.tokenize(payload.text),
    )
