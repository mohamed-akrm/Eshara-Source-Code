import csv
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml.keypoint_extraction import KEYPOINT_FEATURE_DIM, sample_or_pad_sequence
from scripts.prepare_karsl_dataset import prepare_dataset_index


def test_prepare_karsl_dataset_index_preserves_labels_and_is_deterministic(tmp_path: Path) -> None:
    dataset_dir = tmp_path / "dataset"
    first_class = dataset_dir / "class one"
    second_class = dataset_dir / "class_two"
    first_class.mkdir(parents=True)
    second_class.mkdir(parents=True)
    for index in range(5):
        (first_class / f"sample_{index}.mp4").write_bytes(b"video")
    frame_sample = second_class / "frames_001"
    frame_sample.mkdir()
    (frame_sample / "0001.jpg").write_bytes(b"frame")

    processed_dir = tmp_path / "processed"
    first_summary = prepare_dataset_index(dataset_dir=dataset_dir, processed_dir=processed_dir, seed=123)
    first_index = (processed_dir / "dataset_index.csv").read_text(encoding="utf-8")
    second_summary = prepare_dataset_index(dataset_dir=dataset_dir, processed_dir=processed_dir, seed=123)
    second_index = (processed_dir / "dataset_index.csv").read_text(encoding="utf-8")

    assert first_summary == second_summary
    assert first_index == second_index
    with (processed_dir / "dataset_index.csv").open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert set(rows[0]) == {"sample_id", "video_path", "label", "class_id", "split"}
    assert {row["label"] for row in rows} == {"class one", "class_two"}
    assert {row["class_id"] for row in rows} == {"0", "1"}
    assert any(row["video_path"].endswith("frames_001") for row in rows)


def test_keypoint_tensor_shape_is_stable() -> None:
    short_sequence = np.ones((3, 8), dtype=np.float32)

    tensor = sample_or_pad_sequence(short_sequence, max_frames=40, feature_dim=KEYPOINT_FEATURE_DIM)

    assert tensor.shape == (40, KEYPOINT_FEATURE_DIM)
    assert np.allclose(tensor[:3, :8], 1.0)
    assert np.allclose(tensor[3:], 0.0)


def test_keypoint_model_forward_pass() -> None:
    torch = pytest.importorskip("torch")
    from app.ml.keypoint_model import KeypointSequenceClassifier

    model = KeypointSequenceClassifier(input_dim=KEYPOINT_FEATURE_DIM, num_classes=4, hidden_size=16, num_layers=1)
    x = torch.zeros((2, 40, KEYPOINT_FEATURE_DIM), dtype=torch.float32)
    x[:, :5, :10] = 1.0

    logits = model(x)

    assert tuple(logits.shape) == (2, 4)


def test_sign_recognize_api_returns_monkeypatched_prediction(monkeypatch) -> None:
    from app.api.routes import recognition

    async def fake_recognize_upload(file):
        return {
            "status": "recognized",
            "recognized_class": "class one",
            "class_id": 0,
            "recognized_gloss": "CLASS_ONE",
            "arabic_text": "class one",
            "confidence": 0.91,
            "top_candidates": [
                {
                    "class_name": "class one",
                    "class_id": 0,
                    "arabic_text": "class one",
                    "gloss": "CLASS_ONE",
                    "confidence": 0.91,
                }
            ],
            "model_version": "test_keypoint_model",
            "message": "ok",
        }

    monkeypatch.setattr(recognition.recognizer, "recognize_upload", fake_recognize_upload)
    client = TestClient(app)

    response = client.post("/sign/recognize", files={"file": ("sample.mp4", b"video", "video/mp4")})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "recognized"
    assert body["recognized_class"] == "class one"
    assert body["class_id"] == 0
    assert body["top_candidates"][0]["confidence"] == 0.91
