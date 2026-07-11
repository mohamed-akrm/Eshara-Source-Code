from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from app.models.schemas import SignRecognitionResponse
from app.services.sign_recognizer import EgyptianSignRecognizer, KarslSignRecognizer


router = APIRouter(prefix="/sign", tags=["sign-recognition"])
egyptian_recognizer = EgyptianSignRecognizer()
karsl_recognizer = KarslSignRecognizer()
recognizer = egyptian_recognizer


async def _recognize_with_profile(file: UploadFile, recognizer_profile: object) -> JSONResponse:
    try:
        result = await recognizer_profile.recognize_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    response = SignRecognitionResponse(**result)
    body = response.model_dump(mode="json")
    if "debug_upload_path" not in result:
        body.pop("debug_upload_path", None)
    return JSONResponse(content=body)


@router.post(
    "/recognize",
    response_model=SignRecognitionResponse,
    summary="Recognize an Egyptian Sign Language video",
    description=(
        "Backward-compatible default recognizer. Uses the Egyptian dataset profile, "
        "data/sign_dataset, data/sign_class_map.csv, models/sign_classifier.joblib, "
        "and models/sign_label_map.json."
    ),
)
async def recognize_sign(file: UploadFile = File(...)) -> JSONResponse:
    return await _recognize_with_profile(file, egyptian_recognizer)


@router.post(
    "/recognize/egyptian",
    response_model=SignRecognitionResponse,
    summary="Recognize an Egyptian Sign Language video",
    description=(
        "Uses the Egyptian demo recognizer trained from data/sign_dataset with "
        "models/sign_classifier.joblib and models/sign_label_map.json."
    ),
)
async def recognize_egyptian_sign(file: UploadFile = File(...)) -> JSONResponse:
    return await _recognize_with_profile(file, egyptian_recognizer)


@router.post(
    "/recognize/karsl",
    response_model=SignRecognitionResponse,
    summary="Recognize a KArSL-style isolated sign video",
    description=(
        "Uses the KArSL keypoint GRU recognizer trained from data/raw/karsl_subset "
        "via data/processed, models/sign_keypoint_model.pt, and models/label_encoder.json."
    ),
)
async def recognize_karsl_sign(file: UploadFile = File(...)) -> JSONResponse:
    return await _recognize_with_profile(file, karsl_recognizer)
