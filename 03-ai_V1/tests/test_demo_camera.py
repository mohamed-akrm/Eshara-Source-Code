from fastapi.testclient import TestClient

from app.main import app


def test_camera_demo_page_is_served() -> None:
    client = TestClient(app)

    response = client.get("/demo/camera")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "getUserMedia" in response.text
    assert "MediaRecorder" in response.text
    assert "Start Recording" in response.text
    assert "Stop Recording" in response.text
    assert "Keep both hands visible." in response.text
    assert "Put hands in the center of the frame." in response.text
    assert "Avoid strong light behind you." in response.text
    assert "Start with hands visible before making the sign." in response.text
    assert "Hands were not detected clearly. Move closer and keep your hands visible in the center." in response.text
    assert "/sign/recognize" in response.text
    assert "confidence_level" in response.text
    assert "top_candidates" in response.text
    assert "keypoint_quality" in response.text
    assert "frames_read" in response.text
    assert "frames_used" in response.text
    assert "frames_with_any_hand" in response.text
    assert "hand_detection_ratio" in response.text
    assert "nonzero_feature_ratio" in response.text
    assert "feature_variance" in response.text
