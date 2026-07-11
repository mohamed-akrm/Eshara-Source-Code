from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


class TextNormalizeRequest(BaseModel):
    text: str = Field(..., min_length=1, examples=["إِنَّ السَّلَامَ عليكم!"])


class TextNormalizeResponse(BaseModel):
    original_text: str
    normalized_text: str
    tokens: list[str]


class SignPlanRequest(BaseModel):
    text: str = Field(..., min_length=1, examples=["السلام عليكم أنا أريد ماء"])


class SignPlanItem(BaseModel):
    text: str
    glosses: list[str]
    source: Literal["dictionary", "missing"]


class SignPlanResponse(BaseModel):
    normalized_text: str
    gloss_sequence: list[str]
    items: list[SignPlanItem]
    missing_tokens: list[str]
    strategy: str


class AvatarGenerateRequest(BaseModel):
    gloss_sequence: list[str] = Field(..., min_length=1, examples=[["HELLO", "I", "WANT", "WATER"]])
    job_id: str | None = Field(default=None, min_length=1)
    render_mode: Literal["real", "skeleton", "clean_real", "avatar"] = "real"


class AvatarGenerateResponse(BaseModel):
    job_id: str
    status: Literal["completed", "missing_clips", "stitching_failed"]
    output_path: str | None
    missing_clips: list[str]
    message: str


class TextToAvatarRequest(BaseModel):
    job_id: str = Field(..., min_length=1, examples=["demo_text_001"])
    text: str = Field(..., min_length=1, examples=["انا اريد الذهاب الى المدرسة"])
    render_mode: Literal["real", "skeleton", "clean_real", "avatar"] = "real"


class TextToAvatarResponse(BaseModel):
    job_id: str
    status: Literal["completed", "missing_tokens", "missing_clips", "stitching_failed"]
    original_text: str
    normalized_text: str
    gloss_sequence: list[str]
    missing_tokens: list[str]
    avatar_output_path: str | None
    missing_clips: list[str]
    message: str


class SpeechToTextMetadata(BaseModel):
    language: str
    confidence: float | None = Field(default=None, ge=0, le=1)
    model_version: str


class AudioToAvatarResponse(BaseModel):
    status: Literal["success"]
    input_type: Literal["audio"]
    transcript: str
    stt: SpeechToTextMetadata
    avatar: TextToAvatarResponse
    sign_plan: SignPlanResponse


class SpeechVideoToAvatarResponse(BaseModel):
    status: Literal["success"]
    input_type: Literal["speech_video"]
    transcript: str
    stt: SpeechToTextMetadata
    avatar: TextToAvatarResponse
    sign_plan: SignPlanResponse


class SignRecognitionCandidate(BaseModel):
    class_name: str
    class_id: int | None = None
    arabic_text: str | None
    gloss: str
    confidence: float = Field(..., ge=0, le=1)


class KeypointQualityReport(BaseModel):
    frames_read: int = Field(..., ge=0)
    frames_used: int = Field(..., ge=0)
    frames_with_any_hand: int = Field(..., ge=0)
    frames_with_left_hand: int = Field(..., ge=0)
    frames_with_right_hand: int = Field(..., ge=0)
    hand_detection_ratio: float = Field(..., ge=0, le=1)
    pose_detection_ratio: float | None = Field(default=None, ge=0, le=1)
    nonzero_feature_ratio: float = Field(..., ge=0, le=1)
    feature_variance: float = Field(..., ge=0)


class SignRecognitionResponse(BaseModel):
    dataset_profile: Literal["egyptian", "karsl", "generic"] = "generic"
    status: Literal[
        "model_missing",
        "recognized",
        "recognized_uncertain",
        "low_confidence",
        "low_quality_video",
        "prediction_failed",
    ]
    recognized_class: str | None
    class_id: int | None = None
    recognized_gloss: str | None
    arabic_text: str | None
    confidence: float = Field(..., ge=0, le=1)
    confidence_level: Literal["high", "medium", "low"] | None = None
    uncertainty_reason: Literal[
        "confidence_below_threshold",
        "top_candidates_close",
        "confidence_below_threshold_and_top_candidates_close",
        "poor_keypoint_detection",
    ] | None = None
    top_candidates: list[SignRecognitionCandidate]
    keypoint_quality: KeypointQualityReport | None = None
    debug_upload_path: str | None = None
    model_version: str
    message: str
