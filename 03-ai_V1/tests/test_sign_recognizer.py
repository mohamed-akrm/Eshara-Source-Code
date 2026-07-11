import asyncio
import json
from io import BytesIO
from pathlib import Path

import pytest
from starlette.datastructures import Headers, UploadFile

import numpy as np
from app.ml.keypoint_extraction import HAND_FEATURES, KEYPOINT_FEATURE_DIM, KeypointExtractionResult, POSE_FEATURES
from app.models.schemas import SignRecognitionResponse
from app.services.sign_features import FEATURE_VECTOR_LENGTH
from app.services.sign_recognizer import TrainableSignRecognizer


class FakeProbabilityClassifier:
    classes_ = ["class_a", "class b", "class_c"]

    def predict_proba(self, x):
        return [[0.15, 0.7, 0.15]]


class HighConfidenceClassifier:
    classes_ = ["class_a", "class b", "class_c"]

    def predict_proba(self, x):
        return [[0.05, 0.9, 0.05]]


class LowConfidenceClassifier:
    classes_ = ["class_a", "class b", "class_c"]

    def predict_proba(self, x):
        return [[0.4, 0.35, 0.25]]


class SmallMarginClassifier:
    classes_ = ["class_a", "class b", "class_c"]

    def predict_proba(self, x):
        return [[0.85, 0.76, 0.05]]


class NumericProbabilityClassifier:
    classes_ = ["0001", "0002", "0003"]

    def predict_proba(self, x):
        return [[0.05, 0.9, 0.05]]


class NumericFallbackClassifier:
    classes_ = ["0009", "0010", "0011"]

    def predict_proba(self, x):
        return [[0.8, 0.15, 0.05]]


class HighConfidenceKeypointModel:
    def __call__(self, x):
        import torch

        return torch.tensor([[0.1, 3.4, 0.2]], dtype=torch.float32, device=x.device)


def make_upload(filename: str, content_type: str, payload: bytes = b"video") -> UploadFile:
    return UploadFile(
        file=BytesIO(payload),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


def keypoint_label_encoder() -> dict[str, object]:
    return {
        "model_version": "test_keypoint_model",
        "max_frames": 40,
        "labels": [
            {"class_id": 0, "label": "0001"},
            {"class_id": 1, "label": "0002"},
            {"class_id": 2, "label": "0003"},
        ],
    }


def keypoint_result(hand_detection_ratio: float, frames_used: int = 40) -> KeypointExtractionResult:
    keypoints = np.zeros((40, KEYPOINT_FEATURE_DIM), dtype=np.float32)
    hand_frames = round(frames_used * hand_detection_ratio)
    if frames_used:
        keypoints[:frames_used, :POSE_FEATURES] = 0.2
    if hand_frames:
        keypoints[:hand_frames, POSE_FEATURES : POSE_FEATURES + HAND_FEATURES] = 0.5
    quality = {
        "frames_read": frames_used,
        "frames_used": frames_used,
        "frames_with_any_hand": hand_frames,
        "frames_with_left_hand": hand_frames,
        "frames_with_right_hand": 0,
        "hand_detection_ratio": hand_frames / max(frames_used, 1),
        "pose_detection_ratio": 1.0 if frames_used else 0.0,
        "nonzero_feature_ratio": float(np.count_nonzero(keypoints) / keypoints.size),
        "feature_variance": float(np.var(keypoints)),
    }
    return KeypointExtractionResult(keypoints=keypoints, quality=quality)


def make_keypoint_recognizer(
    tmp_path: Path,
    keypoint_quality: KeypointExtractionResult,
    monkeypatch,
) -> TrainableSignRecognizer:
    torch = pytest.importorskip("torch")
    model_path = tmp_path / "sign_keypoint_model.pt"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "label_encoder.json"
    label_map_path.write_text(json.dumps(keypoint_label_encoder()), encoding="utf-8")
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        sign_label_map_path=tmp_path / "missing_sign_label_map.csv",
        keypoint_extractor=lambda path, max_frames=40: keypoint_quality,
        device="cpu",
    )
    monkeypatch.setattr(
        recognizer,
        "_load_keypoint_artifacts",
        lambda: (HighConfidenceKeypointModel(), keypoint_label_encoder(), torch.device("cpu")),
    )
    return recognizer


def test_validate_video_accepts_webm_suffix(tmp_path: Path) -> None:
    recognizer = TrainableSignRecognizer(model_path=tmp_path / "missing.pt")

    validation = asyncio.run(
        recognizer.validate_video(make_upload("camera_recording.webm", "application/octet-stream"))
    )

    assert validation.suffix == ".webm"
    assert validation.content_type == "application/octet-stream"


def test_validate_video_accepts_webm_content_type_without_suffix(tmp_path: Path) -> None:
    recognizer = TrainableSignRecognizer(model_path=tmp_path / "missing.pt")

    validation = asyncio.run(recognizer.validate_video(make_upload("camera_recording", "video/webm")))

    assert validation.suffix == ".webm"
    assert validation.content_type == "video/webm"


def test_validate_video_accepts_webm_content_type_with_codecs(tmp_path: Path) -> None:
    recognizer = TrainableSignRecognizer(model_path=tmp_path / "missing.pt")

    validation = asyncio.run(recognizer.validate_video(make_upload("camera_recording.bin", "video/webm;codecs=vp8")))

    assert validation.suffix == ".webm"
    assert validation.content_type == "video/webm"


def test_validate_video_rejects_unsupported_format(tmp_path: Path) -> None:
    recognizer = TrainableSignRecognizer(model_path=tmp_path / "missing.pt")

    with pytest.raises(ValueError, match="supported video format"):
        asyncio.run(recognizer.validate_video(make_upload("notes.txt", "text/plain")))


def test_sign_recognizer_returns_model_missing_when_classifier_is_absent(tmp_path: Path) -> None:
    recognizer = TrainableSignRecognizer(
        model_path=tmp_path / "missing.joblib",
        label_map_path=tmp_path / "missing_label_map.json",
        class_map_path=tmp_path / "missing_class_map.csv",
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )

    result = recognizer.recognize_video_path(tmp_path / "video.mp4")

    assert result["status"] == "model_missing"
    assert result["recognized_class"] is None
    assert result["top_candidates"] == []


def test_debug_upload_saving_is_disabled_by_default(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ESHARA_SAVE_DEBUG_UPLOADS", raising=False)
    debug_upload_dir = tmp_path / "debug_uploads"
    recognizer = TrainableSignRecognizer(
        model_path=tmp_path / "missing.pt",
        debug_upload_dir=debug_upload_dir,
    )

    result = asyncio.run(
        recognizer.recognize_upload(make_upload("camera_recording.webm", "video/webm", payload=b"debug-video"))
    )

    assert result["status"] == "model_missing"
    assert "debug_upload_path" not in result
    assert not debug_upload_dir.exists()


def test_debug_upload_saving_writes_original_payload_when_enabled(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ESHARA_SAVE_DEBUG_UPLOADS", "1")
    debug_upload_dir = tmp_path / "debug_uploads"
    recognizer = TrainableSignRecognizer(
        model_path=tmp_path / "missing.pt",
        debug_upload_dir=debug_upload_dir,
    )

    result = asyncio.run(
        recognizer.recognize_upload(make_upload("my recording.webm", "video/webm", payload=b"debug-video"))
    )

    saved_files = list((debug_upload_dir / "generic").glob("*_my_recording.webm"))
    assert result["status"] == "model_missing"
    assert len(saved_files) == 1
    assert saved_files[0].read_bytes() == b"debug-video"
    assert result["debug_upload_path"] == str(saved_files[0])


def test_good_keypoint_quality_allows_prediction(monkeypatch, tmp_path: Path) -> None:
    recognizer = make_keypoint_recognizer(tmp_path, keypoint_result(hand_detection_ratio=0.9), monkeypatch)

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.webm"))

    assert response.status == "recognized"
    assert response.recognized_class == "0002"
    assert response.confidence_level == "high"
    assert response.keypoint_quality is not None
    assert response.keypoint_quality.hand_detection_ratio == 0.9
    assert response.top_candidates


def test_poor_hand_detection_returns_low_quality_video(monkeypatch, tmp_path: Path) -> None:
    recognizer = make_keypoint_recognizer(tmp_path, keypoint_result(hand_detection_ratio=0.1), monkeypatch)

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.webm"))

    assert response.status == "low_quality_video"
    assert response.recognized_class is None
    assert response.confidence_level == "low"
    assert response.uncertainty_reason == "poor_keypoint_detection"
    assert response.message == "Hand landmarks were not detected clearly. Please record again with the hand visible."
    assert response.keypoint_quality is not None
    assert response.keypoint_quality.hand_detection_ratio == 0.1
    assert response.top_candidates == []


def test_too_few_keypoint_frames_returns_low_quality_video(monkeypatch, tmp_path: Path) -> None:
    recognizer = make_keypoint_recognizer(
        tmp_path,
        keypoint_result(hand_detection_ratio=1.0, frames_used=3),
        monkeypatch,
    )

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.webm"))

    assert response.status == "low_quality_video"
    assert response.keypoint_quality is not None
    assert response.keypoint_quality.frames_used == 3


def test_sign_recognizer_prediction_response_schema(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps(
            {
                "model_version": "test_model_v1",
                "classes": [
                    {"class_name": "class_a", "arabic_text": "class_a", "gloss": "class_a"},
                    {"class_name": "class b", "arabic_text": "label map text", "gloss": "LABEL_MAP_GLOSS"},
                    {"class_name": "class_c", "arabic_text": "class_c", "gloss": "class_c"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    class_map_path = tmp_path / "sign_class_map.csv"
    class_map_path.write_text(
        "folder_name,arabic,gloss\nclass b,نص من الخريطة,MAP_GLOSS\n",
        encoding="utf-8",
    )
    video_path = tmp_path / "video.mp4"
    video_path.write_bytes(b"video")
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=class_map_path,
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: FakeProbabilityClassifier())

    result = recognizer.recognize_video_path(video_path)
    response = SignRecognitionResponse(**result)

    assert response.status == "recognized_uncertain"
    assert response.recognized_class == "class b"
    assert response.arabic_text == "نص من الخريطة"
    assert response.recognized_gloss == "MAP_GLOSS"
    assert response.confidence == 0.7
    assert response.confidence_level == "medium"
    assert response.uncertainty_reason == "confidence_below_threshold"
    assert len(response.top_candidates) == 3
    assert response.model_version == "test_model_v1"


def test_sign_recognizer_high_confidence_status_is_recognized(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: HighConfidenceClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.mp4"))

    assert response.status == "recognized"
    assert response.confidence_level == "high"
    assert response.uncertainty_reason is None
    assert response.recognized_class == "class b"
    assert response.confidence == 0.9


def test_sign_recognizer_medium_confidence_status_is_recognized_uncertain(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: FakeProbabilityClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.mp4"))

    assert response.status == "recognized_uncertain"
    assert response.confidence_level == "medium"
    assert response.uncertainty_reason == "confidence_below_threshold"
    assert response.confidence == 0.7


def test_sign_recognizer_low_confidence_status_is_low_confidence(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    video_path = tmp_path / "video.mp4"
    video_path.write_bytes(b"video")
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
        confidence_threshold=0.45,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: LowConfidenceClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(video_path))

    assert response.status == "low_confidence"
    assert response.recognized_class == "class_a"
    assert response.confidence_level == "low"
    assert response.uncertainty_reason == "confidence_below_threshold_and_top_candidates_close"
    assert response.confidence == 0.4
    assert len(response.top_candidates) == 3


def test_sign_recognizer_small_margin_status_is_recognized_uncertain(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: SmallMarginClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.mp4"))

    assert response.status == "recognized_uncertain"
    assert response.confidence_level == "medium"
    assert response.uncertainty_reason == "top_candidates_close"
    assert response.confidence == 0.85
    assert len(response.top_candidates) == 3


def test_sign_label_map_applies_mapping_when_found(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    sign_label_map_path = tmp_path / "sign_label_map.csv"
    sign_label_map_path.write_text(
        "class_name,arabic_text,gloss\n0002,مرحبا,HELLO\n",
        encoding="utf-8",
    )
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        sign_label_map_path=sign_label_map_path,
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: NumericProbabilityClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.mp4"))

    assert response.status == "recognized"
    assert response.recognized_class == "0002"
    assert response.arabic_text == "مرحبا"
    assert response.recognized_gloss == "HELLO"
    assert response.confidence_level == "high"
    assert response.uncertainty_reason is None


def test_sign_label_map_falls_back_when_mapping_missing(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    sign_label_map_path = tmp_path / "sign_label_map.csv"
    sign_label_map_path.write_text(
        "class_name,arabic_text,gloss\n0002,مرحبا,HELLO\n",
        encoding="utf-8",
    )
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        sign_label_map_path=sign_label_map_path,
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: NumericFallbackClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.mp4"))

    assert response.status == "recognized"
    assert response.recognized_class == "0009"
    assert response.arabic_text == "0009"
    assert response.recognized_gloss == "0009"


def test_sign_label_map_applies_to_top_candidates(monkeypatch, tmp_path: Path) -> None:
    model_path = tmp_path / "sign_classifier.joblib"
    model_path.write_bytes(b"exists")
    label_map_path = tmp_path / "sign_label_map.json"
    label_map_path.write_text(
        json.dumps({"model_version": "test_model_v1", "classes": []}),
        encoding="utf-8",
    )
    sign_label_map_path = tmp_path / "sign_label_map.csv"
    sign_label_map_path.write_text(
        "class_name,arabic_text,gloss\n"
        "0001,واحد,ONE\n"
        "0002,اثنان,TWO\n"
        "0003,ثلاثة,THREE\n",
        encoding="utf-8",
    )
    recognizer = TrainableSignRecognizer(
        model_path=model_path,
        label_map_path=label_map_path,
        class_map_path=tmp_path / "missing_class_map.csv",
        sign_label_map_path=sign_label_map_path,
        feature_extractor=lambda path: [0.0] * FEATURE_VECTOR_LENGTH,
    )
    monkeypatch.setattr(recognizer, "_load_model", lambda: NumericProbabilityClassifier())

    response = SignRecognitionResponse(**recognizer.recognize_video_path(tmp_path / "video.mp4"))

    candidates_by_class = {candidate.class_name: candidate for candidate in response.top_candidates}
    assert candidates_by_class["0001"].arabic_text == "واحد"
    assert candidates_by_class["0001"].gloss == "ONE"
    assert candidates_by_class["0002"].arabic_text == "اثنان"
    assert candidates_by_class["0002"].gloss == "TWO"
    assert candidates_by_class["0003"].arabic_text == "ثلاثة"
    assert candidates_by_class["0003"].gloss == "THREE"
