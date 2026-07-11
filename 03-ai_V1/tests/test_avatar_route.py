from fastapi.testclient import TestClient

from app.api.routes import avatar
from app.main import app


client = TestClient(app)


def test_avatar_generate_defaults_to_real_render_mode(monkeypatch) -> None:
    def fake_generate(gloss_sequence: list[str], job_id: str | None = None, render_mode: str = "real") -> dict[str, object]:
        assert gloss_sequence == ["HELLO"]
        assert job_id == "demo"
        assert render_mode == "real"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": "outputs/demo/avatar.mp4",
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(avatar.avatar_generator, "generate", fake_generate)

    response = client.post("/avatar/generate", json={"job_id": "demo", "gloss_sequence": ["HELLO"]})

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_avatar_generate_accepts_skeleton_render_mode(monkeypatch) -> None:
    def fake_generate(gloss_sequence: list[str], job_id: str | None = None, render_mode: str = "real") -> dict[str, object]:
        assert gloss_sequence == ["HELLO"]
        assert job_id == "demo"
        assert render_mode == "skeleton"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": "outputs/demo/avatar.mp4",
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(avatar.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/avatar/generate",
        json={"job_id": "demo", "gloss_sequence": ["HELLO"], "render_mode": "skeleton"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_avatar_generate_accepts_clean_real_render_mode(monkeypatch) -> None:
    def fake_generate(gloss_sequence: list[str], job_id: str | None = None, render_mode: str = "real") -> dict[str, object]:
        assert gloss_sequence == ["HELLO"]
        assert job_id == "demo"
        assert render_mode == "clean_real"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": "outputs/demo/avatar.mp4",
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(avatar.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/avatar/generate",
        json={"job_id": "demo", "gloss_sequence": ["HELLO"], "render_mode": "clean_real"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_avatar_generate_accepts_avatar_render_mode(monkeypatch) -> None:
    def fake_generate(gloss_sequence: list[str], job_id: str | None = None, render_mode: str = "real") -> dict[str, object]:
        assert gloss_sequence == ["HELLO"]
        assert job_id == "demo"
        assert render_mode == "avatar"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": "outputs/demo/avatar.mp4",
            "missing_clips": [],
            "message": "MediaPipe Motion Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(avatar.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/avatar/generate",
        json={"job_id": "demo", "gloss_sequence": ["HELLO"], "render_mode": "avatar"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
