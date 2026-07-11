from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.models.schemas import (
    AudioToAvatarResponse,
    SpeechToTextMetadata,
    SpeechVideoToAvatarResponse,
    TextToAvatarRequest,
    TextToAvatarResponse,
)
from app.services.arabic_normalizer import ArabicNormalizer
from app.services.avatar_generator import AvatarGenerator
from app.services.media_utils import (
    AudioConversionError,
    AudioExtractionError,
    EmptyUploadError,
    FFmpegMissingError,
    MediaProcessingError,
    MissingUploadError,
    UnsupportedMediaTypeError,
    UploadTooLargeError,
    cleanup_files,
    convert_audio_to_wav,
    extract_audio_from_video,
    save_upload_file_temporarily,
    validate_upload_extension,
    validate_upload_size,
)
from app.services.sign_planner import SignPlanner
from app.services.speech_to_text import (
    SpeechToTextError,
    SpeechToTextModelUnavailableError,
    SpeechToTextResult,
    SpeechToTextTranscriptionError,
    transcribe_arabic_audio,
)
from app.services.text_to_avatar import TextToAvatarService


ROOT_DIR = Path(__file__).resolve().parents[3]
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".webm"}
AUDIO_EXTENSIONS_REQUIRING_WAV_CONVERSION = {".ogg", ".webm"}
SPEECH_VIDEO_EXTENSIONS = {".mp4", ".mov"}
MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_SPEECH_VIDEO_BYTES = 50 * 1024 * 1024
TEMP_AUDIO_DIR = ROOT_DIR / "outputs" / "temp" / "audio"
TEMP_CONVERTED_AUDIO_DIR = ROOT_DIR / "outputs" / "temp" / "converted_audio"
TEMP_SPEECH_VIDEO_DIR = ROOT_DIR / "outputs" / "temp" / "speech_video"
TEMP_EXTRACTED_AUDIO_DIR = ROOT_DIR / "outputs" / "temp" / "extracted_audio"

router = APIRouter(prefix="/convert", tags=["conversion"])
normalizer = ArabicNormalizer()
planner = SignPlanner(normalizer=normalizer)
avatar_generator = AvatarGenerator()
text_to_avatar_service = TextToAvatarService(
    normalizer=normalizer,
    planner=planner,
    avatar_generator=avatar_generator,
)


@router.post("/text-to-avatar", response_model=TextToAvatarResponse)
def convert_text_to_avatar(payload: TextToAvatarRequest) -> TextToAvatarResponse:
    return text_to_avatar_service.convert_text_to_avatar(
        payload.text,
        payload.job_id,
        render_mode=payload.render_mode,
    ).avatar


@router.post("/audio-to-avatar", response_model=AudioToAvatarResponse)
async def convert_audio_to_avatar(
    file: UploadFile | None = File(default=None),
    language: str = Form(default="ar"),
    render_mode: Literal["real", "skeleton", "clean_real", "avatar"] = Form(default="real"),
) -> AudioToAvatarResponse:
    temp_audio_path: Path | None = None
    converted_audio_path: Path | None = None
    try:
        _validate_upload_metadata(file, AUDIO_EXTENSIONS, MAX_AUDIO_BYTES)
        assert file is not None
        temp_audio_path = await save_upload_file_temporarily(file, TEMP_AUDIO_DIR)
        validate_upload_size(temp_audio_path.stat().st_size, MAX_AUDIO_BYTES)
        stt_audio_path = temp_audio_path
        if temp_audio_path.suffix.lower() in AUDIO_EXTENSIONS_REQUIRING_WAV_CONVERSION:
            converted_audio_path = TEMP_CONVERTED_AUDIO_DIR / f"{temp_audio_path.stem}.wav"
            stt_audio_path = convert_audio_to_wav(temp_audio_path, converted_audio_path)
        stt_result = transcribe_arabic_audio(str(stt_audio_path))
        return _convert_transcript_response(
            stt_result,
            input_type="audio",
            requested_language=language,
            render_mode=render_mode,
        )
    except HTTPException:
        raise
    except Exception as exc:
        _raise_controlled_http_error(exc)
        raise
    finally:
        cleanup_files([path for path in [temp_audio_path, converted_audio_path] if path is not None])


@router.post("/speech-video-to-avatar", response_model=SpeechVideoToAvatarResponse)
async def convert_speech_video_to_avatar(
    file: UploadFile | None = File(default=None),
    language: str = Form(default="ar"),
    render_mode: Literal["real", "skeleton", "clean_real", "avatar"] = Form(default="real"),
) -> SpeechVideoToAvatarResponse:
    temp_video_path: Path | None = None
    extracted_audio_path: Path | None = None
    try:
        _validate_upload_metadata(file, SPEECH_VIDEO_EXTENSIONS, MAX_SPEECH_VIDEO_BYTES)
        assert file is not None
        temp_video_path = await save_upload_file_temporarily(file, TEMP_SPEECH_VIDEO_DIR)
        validate_upload_size(temp_video_path.stat().st_size, MAX_SPEECH_VIDEO_BYTES)
        extracted_audio_path = TEMP_EXTRACTED_AUDIO_DIR / f"{temp_video_path.stem}.wav"
        extract_audio_from_video(temp_video_path, extracted_audio_path)
        stt_result = transcribe_arabic_audio(str(extracted_audio_path))
        return _convert_transcript_response(
            stt_result,
            input_type="speech_video",
            requested_language=language,
            render_mode=render_mode,
        )
    except HTTPException:
        raise
    except Exception as exc:
        _raise_controlled_http_error(exc)
        raise
    finally:
        cleanup_files([path for path in [temp_video_path, extracted_audio_path] if path is not None])


def _validate_upload_metadata(
    file: UploadFile | None,
    allowed_extensions: set[str],
    max_bytes: int,
) -> None:
    if file is None:
        raise MissingUploadError("Uploaded file is required.")
    validate_upload_extension(file.filename or "", allowed_extensions)
    size = getattr(file, "size", None)
    if size is not None:
        validate_upload_size(int(size), max_bytes)


def _convert_transcript_response(
    stt_result: SpeechToTextResult,
    input_type: Literal["audio", "speech_video"],
    requested_language: str,
    render_mode: Literal["real", "skeleton", "clean_real", "avatar"] = "real",
) -> AudioToAvatarResponse | SpeechVideoToAvatarResponse:
    transcript = stt_result.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=422, detail="Speech transcript is empty.")

    job_id = f"{input_type}_{uuid4().hex}"
    conversion = text_to_avatar_service.convert_text_to_avatar(transcript, job_id, render_mode=render_mode)
    if conversion.avatar.status == "stitching_failed":
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Avatar generation failed.")

    payload = {
        "status": "success",
        "input_type": input_type,
        "transcript": transcript,
        "stt": SpeechToTextMetadata(
            language=stt_result.language or requested_language,
            confidence=stt_result.confidence,
            model_version=stt_result.model_version,
        ),
        "avatar": conversion.avatar,
        "sign_plan": conversion.sign_plan,
    }
    if input_type == "audio":
        return AudioToAvatarResponse(**payload)
    return SpeechVideoToAvatarResponse(**payload)


def _raise_controlled_http_error(exc: Exception) -> None:
    if isinstance(exc, MissingUploadError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is required.") from exc
    if isinstance(exc, EmptyUploadError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.") from exc
    if isinstance(exc, UnsupportedMediaTypeError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if isinstance(exc, UploadTooLargeError):
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    if isinstance(exc, FFmpegMissingError):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    if isinstance(exc, AudioExtractionError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if isinstance(exc, AudioConversionError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if isinstance(exc, SpeechToTextModelUnavailableError):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    if isinstance(exc, SpeechToTextTranscriptionError):
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="STT failed.") from exc
    if isinstance(exc, (MediaProcessingError, SpeechToTextError)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Conversion failed.") from exc
