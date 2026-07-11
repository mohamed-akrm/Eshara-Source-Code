from __future__ import annotations

import csv
import os
import json
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from fastapi import UploadFile

from app.ml.keypoint_extraction import (
    DEFAULT_MAX_FRAMES,
    build_keypoint_quality_report,
    extract_keypoints_with_quality_from_sample,
)
from app.services.sign_features import (
    DEFAULT_CLASS_MAP_PATH,
    ClassMetadata,
    extract_video_feature_vector,
    load_class_map,
    load_label_metadata,
    resolve_class_metadata,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_KEYPOINT_MODEL_PATH = ROOT_DIR / "models" / "sign_keypoint_model.pt"
DEFAULT_KEYPOINT_LABEL_ENCODER_PATH = ROOT_DIR / "models" / "label_encoder.json"
DEFAULT_LEGACY_MODEL_PATH = ROOT_DIR / "models" / "sign_classifier.joblib"
DEFAULT_LEGACY_LABEL_MAP_PATH = ROOT_DIR / "models" / "sign_label_map.json"
DEFAULT_SIGN_LABEL_MAP_PATH = ROOT_DIR / "data" / "sign_label_map.csv"
DEFAULT_EGYPTIAN_SIGN_LABEL_MAP_PATH = ROOT_DIR / "data" / "egyptian_sign_label_map.csv"
DEFAULT_KARSL_CLASS_MAP_PATH = ROOT_DIR / "data" / "karsl_class_map.csv"
DEFAULT_DEBUG_UPLOAD_DIR = ROOT_DIR / "outputs" / "debug_uploads"
DEFAULT_MODEL_PATH = DEFAULT_KEYPOINT_MODEL_PATH
DEFAULT_LABEL_MAP_PATH = DEFAULT_KEYPOINT_LABEL_ENCODER_PATH
EGYPTIAN_MODEL_VERSION = "egyptian_random_forest_mediapipe_hands_v1"
KARSL_MODEL_VERSION = "karsl_keypoint_gru_v1"
DEBUG_UPLOADS_ENV = "ESHARA_SAVE_DEBUG_UPLOADS"
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".webm", ".mkv"}
ALLOWED_CONTENT_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/x-msvideo",
    "video/webm",
    "video/x-matroska",
    "application/octet-stream",
}
CONTENT_TYPE_SUFFIXES = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/x-msvideo": ".avi",
    "video/webm": ".webm",
    "video/x-matroska": ".mkv",
}
MAX_VIDEO_BYTES = 50 * 1024 * 1024
MODEL_MISSING_VERSION = "untrained"
PREDICTION_FAILED_VERSION = "unknown"
DEFAULT_CONFIDENCE_THRESHOLD = 0.45
HIGH_CONFIDENCE_THRESHOLD = 0.80
LOW_CONFIDENCE_THRESHOLD = 0.50
MIN_TOP_MARGIN = 0.15
MIN_HAND_DETECTION_RATIO = 0.30
MIN_KEYPOINT_FRAMES_USED = 8


@dataclass(frozen=True)
class VideoValidation:
    filename: str
    content_type: str
    size_bytes: int
    suffix: str


class TrainableSignRecognizer:
    """Offline sign recognizer backed by the keypoint sequence model, with legacy RF support."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        label_map_path: Path = DEFAULT_LABEL_MAP_PATH,
        class_map_path: Path = DEFAULT_CLASS_MAP_PATH,
        sign_label_map_path: Path = DEFAULT_SIGN_LABEL_MAP_PATH,
        debug_upload_dir: Path = DEFAULT_DEBUG_UPLOAD_DIR,
        dataset_profile: str = "generic",
        model_version: str | None = None,
        allow_null_arabic_text: bool = False,
        model_missing_message: str | None = None,
        feature_extractor: Callable[[Path], list[float]] = extract_video_feature_vector,
        keypoint_extractor: Callable[..., object] = extract_keypoints_with_quality_from_sample,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        top_k: int = 5,
        device: str = "cpu",
    ) -> None:
        self.model_path = model_path
        self.label_map_path = label_map_path
        self.class_map_path = class_map_path
        self.sign_label_map_path = sign_label_map_path
        self.debug_upload_dir = debug_upload_dir
        self.dataset_profile = dataset_profile
        self.model_version = model_version
        self.allow_null_arabic_text = allow_null_arabic_text
        self.model_missing_message = model_missing_message
        self.feature_extractor = feature_extractor
        self.keypoint_extractor = keypoint_extractor
        self.confidence_threshold = confidence_threshold
        self.top_k = top_k
        self.device = device
        self._keypoint_artifacts: tuple[object, dict[str, object], object] | None = None
        self._sign_label_map_cache: dict[str, ClassMetadata] | None = None

    async def validate_video(self, file: UploadFile) -> VideoValidation:
        filename = file.filename or ""
        suffix = Path(filename).suffix.lower()
        content_type = _normalize_content_type(file.content_type)

        if suffix not in ALLOWED_VIDEO_EXTENSIONS and content_type not in ALLOWED_CONTENT_TYPES:
            raise ValueError("Uploaded file must be a supported video format.")

        payload = await file.read()
        await file.seek(0)

        if not payload:
            raise ValueError("Uploaded video is empty.")
        if len(payload) > MAX_VIDEO_BYTES:
            raise ValueError("Uploaded video is too large for the prototype recognizer.")

        return VideoValidation(
            filename=filename,
            content_type=content_type,
            size_bytes=len(payload),
            suffix=_preferred_video_suffix(suffix, content_type),
        )

    async def recognize_upload(self, file: UploadFile) -> dict[str, object]:
        validation = await self.validate_video(file)

        payload = await file.read()
        await file.seek(0)
        debug_upload_path = self._save_debug_upload_if_enabled(payload, validation)

        if not self.model_path.exists():
            response = self._model_missing_response()
            return self._with_debug_upload_path(response, debug_upload_path)

        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=validation.suffix) as temp_file:
                temp_file.write(payload)
                temp_path = Path(temp_file.name)
            response = self.recognize_video_path(temp_path)
            return self._with_debug_upload_path(response, debug_upload_path)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

    def recognize_video_path(self, video_path: Path) -> dict[str, object]:
        if not self.model_path.exists():
            return self._model_missing_response()

        if self.model_path.suffix == ".joblib":
            return self._recognize_legacy_video_path(video_path)

        return self._recognize_keypoint_video_path(video_path)

    def _recognize_keypoint_video_path(self, video_path: Path) -> dict[str, object]:
        try:
            import torch

            model, label_encoder, device = self._load_keypoint_artifacts()
            max_frames = int(label_encoder.get("max_frames") or DEFAULT_MAX_FRAMES)
            keypoints, quality = self._extract_keypoints_with_quality(video_path, max_frames=max_frames)
            if self._is_low_quality_keypoints(quality, max_frames=max_frames):
                return self._low_quality_keypoint_response(
                    quality=quality,
                    model_version=self._resolved_model_version(
                        str(label_encoder.get("model_version") or PREDICTION_FAILED_VERSION)
                    ),
                )

            x = torch.as_tensor(keypoints, dtype=torch.float32, device=device).unsqueeze(0)
            with torch.no_grad():
                logits = model(x)
                probabilities = torch.softmax(logits, dim=1)[0].detach().cpu()

            labels_by_id = {
                int(item["class_id"]): str(item["label"])
                for item in label_encoder.get("labels", [])
            }
            if not labels_by_id:
                raise ValueError("label_encoder.json does not contain labels.")

            top_k = min(self.top_k, len(labels_by_id), int(probabilities.numel()))
            top_indices = torch.topk(probabilities, k=top_k).indices.tolist()
            class_map = load_class_map(self.class_map_path)
            top_candidates = [
                self._candidate(
                    class_name=labels_by_id[int(class_id)],
                    confidence=float(probabilities[int(class_id)].item()),
                    class_map=class_map,
                    label_metadata={},
                    class_id=int(class_id),
                )
                for class_id in top_indices
                if int(class_id) in labels_by_id
            ]
            if not top_candidates:
                raise ValueError("Model did not return any candidate classes.")

            return self._prediction_response(
                top_candidates=top_candidates,
                model_version=self._resolved_model_version(
                    str(label_encoder.get("model_version") or PREDICTION_FAILED_VERSION)
                ),
                high_confidence_message="Sign recognized using the trained keypoint sequence model.",
                keypoint_quality=quality,
            )
        except Exception as exc:
            return {
                "dataset_profile": self.dataset_profile,
                "status": "prediction_failed",
                "recognized_class": None,
                "class_id": None,
                "recognized_gloss": None,
                "arabic_text": None,
                "confidence": 0.0,
                "confidence_level": None,
                "uncertainty_reason": None,
                "top_candidates": [],
                "keypoint_quality": None,
                "model_version": self._resolved_model_version(PREDICTION_FAILED_VERSION),
                "message": f"Sign prediction failed: {exc}",
            }

    def _recognize_legacy_video_path(self, video_path: Path) -> dict[str, object]:
        try:
            model = self._load_model()
            label_map_data = self._load_label_map_data()
            model_version = self._resolved_model_version(
                str(label_map_data.get("model_version") or PREDICTION_FAILED_VERSION)
            )
            label_metadata = load_label_metadata(self.label_map_path)
            class_map = load_class_map(self.class_map_path)
            feature_vector = self.feature_extractor(video_path)
            top_candidates = self._predict_top_candidates(
                model=model,
                feature_vector=feature_vector,
                class_map=class_map,
                label_metadata=label_metadata,
            )
            if not top_candidates:
                raise ValueError("Classifier did not return any candidate classes.")

            return self._prediction_response(
                top_candidates=top_candidates,
                model_version=model_version,
                high_confidence_message="Sign recognized using the trained landmark classifier.",
            )
        except Exception as exc:
            return {
                "dataset_profile": self.dataset_profile,
                "status": "prediction_failed",
                "recognized_class": None,
                "class_id": None,
                "recognized_gloss": None,
                "arabic_text": None,
                "confidence": 0.0,
                "confidence_level": None,
                "uncertainty_reason": None,
                "top_candidates": [],
                "keypoint_quality": None,
                "model_version": self._resolved_model_version(PREDICTION_FAILED_VERSION),
                "message": f"Sign prediction failed: {exc}",
            }

    def _predict_top_candidates(
        self,
        model: object,
        feature_vector: list[float],
        class_map: dict[str, ClassMetadata],
        label_metadata: dict[str, ClassMetadata],
    ) -> list[dict[str, object]]:
        import numpy as np

        x = np.asarray([feature_vector], dtype=float)
        if hasattr(model, "predict_proba") and hasattr(model, "classes_"):
            probabilities = model.predict_proba(x)[0]
            class_names = [str(class_name) for class_name in model.classes_]
            ranked_indices = sorted(
                range(len(class_names)),
                key=lambda index: float(probabilities[index]),
                reverse=True,
            )[:3]
            return [
                self._candidate(
                    class_name=class_names[index],
                    confidence=float(probabilities[index]),
                    class_map=class_map,
                    label_metadata=label_metadata,
                )
                for index in ranked_indices
            ]

        predicted_class = str(model.predict(x)[0])
        return [
            self._candidate(
                class_name=predicted_class,
                confidence=1.0,
                class_map=class_map,
                label_metadata=label_metadata,
            )
        ]

    def _prediction_response(
        self,
        top_candidates: list[dict[str, object]],
        model_version: str,
        high_confidence_message: str,
        keypoint_quality: dict[str, int | float] | None = None,
    ) -> dict[str, object]:
        best = top_candidates[0]
        status_info = self._confidence_status(top_candidates)
        return {
            "dataset_profile": self.dataset_profile,
            "status": status_info["status"],
            "recognized_class": best["class_name"],
            "class_id": best.get("class_id"),
            "recognized_gloss": best["gloss"],
            "arabic_text": best["arabic_text"],
            "confidence": float(best["confidence"]),
            "confidence_level": status_info["confidence_level"],
            "uncertainty_reason": status_info["uncertainty_reason"],
            "top_candidates": top_candidates,
            "keypoint_quality": keypoint_quality,
            "model_version": model_version,
            "message": (
                high_confidence_message
                if status_info["status"] == "recognized"
                else str(status_info["message"])
            ),
        }

    @staticmethod
    def _confidence_status(top_candidates: list[dict[str, object]]) -> dict[str, object]:
        top1 = float(top_candidates[0]["confidence"])
        top2 = float(top_candidates[1]["confidence"]) if len(top_candidates) > 1 else 0.0
        margin = top1 - top2
        confidence_below_high = top1 < HIGH_CONFIDENCE_THRESHOLD
        candidates_close = margin < MIN_TOP_MARGIN

        if top1 >= HIGH_CONFIDENCE_THRESHOLD and not candidates_close:
            return {
                "status": "recognized",
                "confidence_level": "high",
                "uncertainty_reason": None,
                "message": "Sign recognized with high confidence.",
            }

        if top1 < LOW_CONFIDENCE_THRESHOLD:
            confidence_level = "low"
            status = "low_confidence"
        else:
            confidence_level = "medium"
            status = "recognized_uncertain"

        if confidence_below_high and candidates_close:
            reason = "confidence_below_threshold_and_top_candidates_close"
        elif candidates_close:
            reason = "top_candidates_close"
        else:
            reason = "confidence_below_threshold"

        return {
            "status": status,
            "confidence_level": confidence_level,
            "uncertainty_reason": reason,
            "message": "Prediction is uncertain. Review top candidates.",
        }

    def _candidate(
        self,
        class_name: str,
        confidence: float,
        class_map: dict[str, ClassMetadata],
        label_metadata: dict[str, ClassMetadata],
        class_id: int | None = None,
    ) -> dict[str, object]:
        metadata = self._resolve_display_metadata(class_name, class_map, label_metadata)
        return {
            "class_name": metadata.class_name,
            "class_id": class_id,
            "arabic_text": metadata.arabic_text,
            "gloss": metadata.gloss,
            "confidence": max(0.0, min(1.0, confidence)),
        }

    def _resolve_display_metadata(
        self,
        class_name: str,
        class_map: dict[str, ClassMetadata],
        label_metadata: dict[str, ClassMetadata],
    ) -> ClassMetadata:
        sign_label_map = self._load_sign_label_map()
        if class_name in sign_label_map:
            return sign_label_map[class_name]
        metadata = resolve_class_metadata(
            class_name,
            class_map=class_map,
            label_metadata=label_metadata,
        )
        if self.allow_null_arabic_text and metadata.arabic_text == class_name:
            return ClassMetadata(
                class_name=metadata.class_name,
                arabic_text=None,
                gloss=metadata.gloss,
            )
        return metadata

    def _load_sign_label_map(self) -> dict[str, ClassMetadata]:
        if self._sign_label_map_cache is not None:
            return self._sign_label_map_cache
        if not self.sign_label_map_path.exists():
            self._sign_label_map_cache = {}
            return self._sign_label_map_cache

        with self.sign_label_map_path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required_columns = {"class_name", "arabic_text", "gloss"}
            if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
                raise ValueError("sign_label_map.csv must contain class_name, arabic_text, and gloss columns.")

            mapping: dict[str, ClassMetadata] = {}
            for row in reader:
                class_name = (row.get("class_name") or "").strip()
                if not class_name:
                    continue
                raw_arabic_text = (row.get("arabic_text") or "").strip()
                arabic_text = raw_arabic_text or (None if self.allow_null_arabic_text else class_name)
                gloss = (row.get("gloss") or "").strip() or class_name
                mapping[class_name] = ClassMetadata(
                    class_name=class_name,
                    arabic_text=arabic_text,
                    gloss=gloss,
                )
            self._sign_label_map_cache = mapping
            return self._sign_label_map_cache

    def _load_model(self) -> object:
        import joblib

        return joblib.load(self.model_path)

    def _load_label_map_data(self) -> dict[str, object]:
        if not self.label_map_path.exists():
            return {}
        return json.loads(self.label_map_path.read_text(encoding="utf-8"))

    def _load_keypoint_artifacts(self) -> tuple[object, dict[str, object], object]:
        if self._keypoint_artifacts is not None:
            return self._keypoint_artifacts

        import torch

        from app.ml.keypoint_model import KeypointSequenceClassifier

        label_encoder = json.loads(self.label_map_path.read_text(encoding="utf-8"))
        checkpoint = torch.load(self.model_path, map_location=self.device)
        config = dict(checkpoint["config"])
        model = KeypointSequenceClassifier(**config)
        model.load_state_dict(checkpoint["state_dict"])
        device = torch.device(self.device)
        model.to(device)
        model.eval()
        self._keypoint_artifacts = (model, label_encoder, device)
        return self._keypoint_artifacts

    def _resolved_model_version(self, fallback: str) -> str:
        return self.model_version or fallback

    def _model_missing_response(self) -> dict[str, object]:
        return {
            "dataset_profile": self.dataset_profile,
            "status": "model_missing",
            "recognized_class": None,
            "class_id": None,
            "recognized_gloss": None,
            "arabic_text": None,
            "confidence": 0.0,
            "confidence_level": None,
            "uncertainty_reason": None,
            "top_candidates": [],
            "keypoint_quality": None,
            "model_version": self._resolved_model_version(MODEL_MISSING_VERSION),
            "message": self.model_missing_message
            or "Sign recognition model is not trained yet. Train the selected recognizer before retrying.",
        }

    def _extract_keypoints_with_quality(
        self,
        video_path: Path,
        max_frames: int,
    ) -> tuple[object, dict[str, int | float]]:
        result = self.keypoint_extractor(video_path, max_frames=max_frames)
        if hasattr(result, "keypoints") and hasattr(result, "quality"):
            return result.keypoints, dict(result.quality)
        if isinstance(result, tuple) and len(result) == 2:
            keypoints, quality = result
            return keypoints, dict(quality)

        import numpy as np

        keypoints = np.asarray(result, dtype=np.float32)
        if keypoints.ndim == 1:
            keypoints = keypoints.reshape(1, -1)
        frames_used = min(int(len(keypoints)), max_frames)
        quality = build_keypoint_quality_report(
            keypoints[:frames_used],
            keypoints,
            frames_read=frames_used,
        )
        return keypoints, quality

    @staticmethod
    def _is_low_quality_keypoints(quality: dict[str, int | float], max_frames: int) -> bool:
        hand_detection_ratio = float(quality.get("hand_detection_ratio") or 0.0)
        frames_used = int(quality.get("frames_used") or 0)
        min_frames_used = min(MIN_KEYPOINT_FRAMES_USED, max_frames)
        return hand_detection_ratio < MIN_HAND_DETECTION_RATIO or frames_used < min_frames_used

    def _low_quality_keypoint_response(
        self,
        quality: dict[str, int | float],
        model_version: str,
    ) -> dict[str, object]:
        return {
            "dataset_profile": self.dataset_profile,
            "status": "low_quality_video",
            "recognized_class": None,
            "class_id": None,
            "recognized_gloss": None,
            "arabic_text": None,
            "confidence": 0.0,
            "confidence_level": "low",
            "uncertainty_reason": "poor_keypoint_detection",
            "top_candidates": [],
            "keypoint_quality": quality,
            "model_version": model_version,
            "message": "Hand landmarks were not detected clearly. Please record again with the hand visible.",
        }

    def _save_debug_upload_if_enabled(self, payload: bytes, validation: VideoValidation) -> str | None:
        if os.getenv(DEBUG_UPLOADS_ENV) != "1":
            return None

        profile_dir = self.debug_upload_dir / self.dataset_profile
        profile_dir.mkdir(parents=True, exist_ok=True)
        output_path = profile_dir / _debug_upload_filename(validation)
        output_path.write_bytes(payload)
        print(f"[debug-upload] saved {self.dataset_profile} upload to {output_path}")
        return str(output_path)

    @staticmethod
    def _with_debug_upload_path(
        response: dict[str, object],
        debug_upload_path: str | None,
    ) -> dict[str, object]:
        if debug_upload_path is not None:
            response["debug_upload_path"] = debug_upload_path
        return response


class EgyptianSignRecognizer(TrainableSignRecognizer):
    """Recognition profile for the Egyptian demo dataset under data/sign_dataset."""

    def __init__(self, **overrides: object) -> None:
        config: dict[str, object] = {
            "model_path": DEFAULT_LEGACY_MODEL_PATH,
            "label_map_path": DEFAULT_LEGACY_LABEL_MAP_PATH,
            "class_map_path": DEFAULT_CLASS_MAP_PATH,
            "sign_label_map_path": DEFAULT_EGYPTIAN_SIGN_LABEL_MAP_PATH,
            "dataset_profile": "egyptian",
            "model_version": EGYPTIAN_MODEL_VERSION,
            "allow_null_arabic_text": False,
            "model_missing_message": (
                "Egyptian sign recognizer model is missing. "
                "Run scripts/extract_sign_features.py and scripts/train_sign_classifier.py."
            ),
            "top_k": 3,
        }
        config.update(overrides)
        super().__init__(**config)


class KarslSignRecognizer(TrainableSignRecognizer):
    """Recognition profile for the KArSL-style keypoint sequence model."""

    def __init__(self, **overrides: object) -> None:
        config: dict[str, object] = {
            "model_path": DEFAULT_KEYPOINT_MODEL_PATH,
            "label_map_path": DEFAULT_KEYPOINT_LABEL_ENCODER_PATH,
            "class_map_path": DEFAULT_KARSL_CLASS_MAP_PATH,
            "sign_label_map_path": DEFAULT_SIGN_LABEL_MAP_PATH,
            "dataset_profile": "karsl",
            "model_version": KARSL_MODEL_VERSION,
            "allow_null_arabic_text": True,
            "model_missing_message": (
                "KArSL sign recognizer model is missing. "
                "Run scripts/prepare_karsl_dataset.py, scripts/extract_mediapipe_keypoints.py, "
                "and scripts/train_keypoint_recognizer.py."
            ),
        }
        config.update(overrides)
        super().__init__(**config)


def _normalize_content_type(content_type: str | None) -> str:
    return (content_type or "application/octet-stream").split(";", maxsplit=1)[0].strip().lower()


def _preferred_video_suffix(suffix: str, content_type: str) -> str:
    if suffix in ALLOWED_VIDEO_EXTENSIONS:
        return suffix
    return CONTENT_TYPE_SUFFIXES.get(content_type, ".mp4")


def _debug_upload_filename(validation: VideoValidation) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    original_path = Path(validation.filename)
    original_stem = original_path.stem if validation.filename else "upload"
    safe_stem = "".join(
        character if character.isalnum() or character in {".", "-", "_"} else "_"
        for character in original_stem
    ).strip("._")
    if not safe_stem:
        safe_stem = "upload"
    return f"{timestamp}_{safe_stem}{validation.suffix}"
