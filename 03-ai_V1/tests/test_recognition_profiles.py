from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import recognition
from app.main import app
from app.services.sign_recognizer import (
    DEFAULT_KEYPOINT_MODEL_PATH,
    DEFAULT_LEGACY_MODEL_PATH,
    EGYPTIAN_MODEL_VERSION,
    KARSL_MODEL_VERSION,
    EgyptianSignRecognizer,
    KarslSignRecognizer,
)


def recognition_payload(dataset_profile: str) -> dict[str, object]:
    return {
        "dataset_profile": dataset_profile,
        "status": "recognized",
        "recognized_class": "class_one",
        "class_id": None,
        "recognized_gloss": "CLASS_ONE",
        "arabic_text": "نص",
        "confidence": 0.91,
        "confidence_level": "high",
        "uncertainty_reason": None,
        "top_candidates": [
            {
                "class_name": "class_one",
                "class_id": None,
                "arabic_text": "نص",
                "gloss": "CLASS_ONE",
                "confidence": 0.91,
            }
        ],
        "keypoint_quality": None,
        "model_version": EGYPTIAN_MODEL_VERSION if dataset_profile == "egyptian" else KARSL_MODEL_VERSION,
        "message": "ok",
    }


def test_default_sign_recognize_uses_egyptian_profile(monkeypatch) -> None:
    async def fake_egyptian_upload(file):
        return recognition_payload("egyptian")

    monkeypatch.setattr(recognition.egyptian_recognizer, "recognize_upload", fake_egyptian_upload)
    client = TestClient(app)

    response = client.post("/sign/recognize", files={"file": ("sample.webm", b"video", "video/webm")})

    assert response.status_code == 200
    body = response.json()
    assert body["dataset_profile"] == "egyptian"
    assert body["model_version"] == EGYPTIAN_MODEL_VERSION
    assert "debug_upload_path" not in body


def test_explicit_egyptian_endpoint_returns_egyptian_profile(monkeypatch) -> None:
    async def fake_egyptian_upload(file):
        return recognition_payload("egyptian")

    monkeypatch.setattr(recognition.egyptian_recognizer, "recognize_upload", fake_egyptian_upload)
    client = TestClient(app)

    response = client.post("/sign/recognize/egyptian", files={"file": ("sample.webm", b"video", "video/webm")})

    assert response.status_code == 200
    assert response.json()["dataset_profile"] == "egyptian"


def test_karsl_endpoint_returns_karsl_profile(monkeypatch) -> None:
    async def fake_karsl_upload(file):
        payload = recognition_payload("karsl")
        payload["arabic_text"] = None
        payload["top_candidates"][0]["arabic_text"] = None
        return payload

    monkeypatch.setattr(recognition.karsl_recognizer, "recognize_upload", fake_karsl_upload)
    client = TestClient(app)

    response = client.post("/sign/recognize/karsl", files={"file": ("sample.webm", b"video", "video/webm")})

    assert response.status_code == 200
    body = response.json()
    assert body["dataset_profile"] == "karsl"
    assert body["arabic_text"] is None
    assert body["top_candidates"][0]["arabic_text"] is None


def test_profile_recognizers_use_separate_model_paths() -> None:
    assert recognition.egyptian_recognizer.model_path == DEFAULT_LEGACY_MODEL_PATH
    assert recognition.karsl_recognizer.model_path == DEFAULT_KEYPOINT_MODEL_PATH


def test_missing_egyptian_model_returns_egyptian_model_missing(tmp_path: Path) -> None:
    recognizer = EgyptianSignRecognizer(model_path=tmp_path / "missing_sign_classifier.joblib")

    result = recognizer.recognize_video_path(tmp_path / "video.webm")

    assert result["dataset_profile"] == "egyptian"
    assert result["status"] == "model_missing"
    assert result["model_version"] == EGYPTIAN_MODEL_VERSION


def test_missing_karsl_model_returns_karsl_model_missing(tmp_path: Path) -> None:
    recognizer = KarslSignRecognizer(model_path=tmp_path / "missing_sign_keypoint_model.pt")

    result = recognizer.recognize_video_path(tmp_path / "video.webm")

    assert result["dataset_profile"] == "karsl"
    assert result["status"] == "model_missing"
    assert result["model_version"] == KARSL_MODEL_VERSION


def test_default_recognize_debug_upload_saves_under_egyptian_profile(monkeypatch, tmp_path: Path) -> None:
    debug_upload_dir = tmp_path / "debug_uploads"
    monkeypatch.setenv("ESHARA_SAVE_DEBUG_UPLOADS", "1")
    monkeypatch.setattr(
        recognition,
        "egyptian_recognizer",
        EgyptianSignRecognizer(
            model_path=tmp_path / "missing_sign_classifier.joblib",
            debug_upload_dir=debug_upload_dir,
        ),
    )
    client = TestClient(app)

    response = client.post("/sign/recognize", files={"file": ("camera demo.webm", b"webm-video", "video/webm")})

    saved_files = list((debug_upload_dir / "egyptian").glob("*_camera_demo.webm"))
    body = response.json()
    assert response.status_code == 200
    assert body["dataset_profile"] == "egyptian"
    assert body["status"] == "model_missing"
    assert len(saved_files) == 1
    assert saved_files[0].read_bytes() == b"webm-video"
    assert body["debug_upload_path"] == str(saved_files[0])


def test_karsl_debug_upload_saves_under_karsl_profile(monkeypatch, tmp_path: Path) -> None:
    debug_upload_dir = tmp_path / "debug_uploads"
    monkeypatch.setenv("ESHARA_SAVE_DEBUG_UPLOADS", "1")
    monkeypatch.setattr(
        recognition,
        "karsl_recognizer",
        KarslSignRecognizer(
            model_path=tmp_path / "missing_sign_keypoint_model.pt",
            debug_upload_dir=debug_upload_dir,
        ),
    )
    client = TestClient(app)

    response = client.post("/sign/recognize/karsl", files={"file": ("camera demo.webm", b"webm-video", "video/webm")})

    saved_files = list((debug_upload_dir / "karsl").glob("*_camera_demo.webm"))
    body = response.json()
    assert response.status_code == 200
    assert body["dataset_profile"] == "karsl"
    assert body["status"] == "model_missing"
    assert len(saved_files) == 1
    assert saved_files[0].read_bytes() == b"webm-video"
    assert body["debug_upload_path"] == str(saved_files[0])
