from pathlib import Path

from fastapi.testclient import TestClient

from app.api.routes import convert
from app.main import app


client = TestClient(app)


def test_text_to_avatar_success(monkeypatch, tmp_path: Path) -> None:
    output_path = tmp_path / "avatar.mp4"

    def fake_generate(
        gloss_sequence: list[str],
        job_id: str | None = None,
        render_mode: str = "real",
    ) -> dict[str, object]:
        assert job_id == "demo_text_001"
        assert gloss_sequence == ["I", "WANT", "GO", "SCHOOL"]
        assert render_mode == "real"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": str(output_path),
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(convert.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/convert/text-to-avatar",
        json={"job_id": "demo_text_001", "text": "انا اريد الذهاب الى المدرسة"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == "demo_text_001"
    assert body["status"] == "completed"
    assert body["original_text"] == "انا اريد الذهاب الى المدرسة"
    assert body["normalized_text"] == "انا اريد الذهاب الى المدرسة"
    assert body["gloss_sequence"] == ["I", "WANT", "GO", "SCHOOL"]
    assert body["missing_tokens"] == []
    assert body["avatar_output_path"] == str(output_path)
    assert body["missing_clips"] == []


def test_text_to_avatar_passes_skeleton_render_mode(monkeypatch, tmp_path: Path) -> None:
    output_path = tmp_path / "avatar.mp4"

    def fake_generate(
        gloss_sequence: list[str],
        job_id: str | None = None,
        render_mode: str = "real",
    ) -> dict[str, object]:
        assert job_id == "demo_text_skeleton"
        assert gloss_sequence == ["I", "WANT", "GO", "SCHOOL"]
        assert render_mode == "skeleton"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": str(output_path),
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(convert.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/convert/text-to-avatar",
        json={
            "job_id": "demo_text_skeleton",
            "text": "انا اريد الذهاب الى المدرسة",
            "render_mode": "skeleton",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["avatar_output_path"] == str(output_path)


def test_text_to_avatar_passes_clean_real_render_mode(monkeypatch, tmp_path: Path) -> None:
    output_path = tmp_path / "avatar.mp4"

    def fake_generate(
        gloss_sequence: list[str],
        job_id: str | None = None,
        render_mode: str = "real",
    ) -> dict[str, object]:
        assert job_id == "demo_text_clean"
        assert gloss_sequence == ["I", "WANT", "GO", "SCHOOL"]
        assert render_mode == "clean_real"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": str(output_path),
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(convert.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/convert/text-to-avatar",
        json={
            "job_id": "demo_text_clean",
            "text": "انا اريد الذهاب الى المدرسة",
            "render_mode": "clean_real",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["avatar_output_path"] == str(output_path)


def test_text_to_avatar_passes_avatar_render_mode(monkeypatch, tmp_path: Path) -> None:
    output_path = tmp_path / "avatar.mp4"

    def fake_generate(
        gloss_sequence: list[str],
        job_id: str | None = None,
        render_mode: str = "real",
    ) -> dict[str, object]:
        assert job_id == "demo_text_avatar"
        assert gloss_sequence == ["I", "WANT", "GO", "SCHOOL"]
        assert render_mode == "avatar"
        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": str(output_path),
            "missing_clips": [],
            "message": "MediaPipe Motion Avatar MP4 generated successfully.",
        }

    monkeypatch.setattr(convert.avatar_generator, "generate", fake_generate)

    response = client.post(
        "/convert/text-to-avatar",
        json={
            "job_id": "demo_text_avatar",
            "text": "انا اريد الذهاب الى المدرسة",
            "render_mode": "avatar",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["avatar_output_path"] == str(output_path)


def test_text_to_avatar_returns_missing_tokens_without_generating_avatar(monkeypatch) -> None:
    def fail_generate(
        gloss_sequence: list[str],
        job_id: str | None = None,
        render_mode: str = "real",
    ) -> dict[str, object]:
        raise AssertionError("Avatar generation should not run when tokens are missing.")

    monkeypatch.setattr(convert.avatar_generator, "generate", fail_generate)

    response = client.post(
        "/convert/text-to-avatar",
        json={"job_id": "demo_text_002", "text": "انا اريد الذهاب الى المستشفى"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == "demo_text_002"
    assert body["status"] == "missing_tokens"
    assert body["gloss_sequence"] == ["I", "WANT", "GO"]
    assert body["missing_tokens"] == ["المستشفى"]
    assert body["avatar_output_path"] is None
    assert body["missing_clips"] == []
