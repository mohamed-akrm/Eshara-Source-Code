from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.routes import convert
from app.main import app
from app.models.schemas import SignPlanResponse, TextToAvatarResponse
from app.services.media_utils import AudioExtractionError
from app.services.speech_to_text import SpeechToTextResult
from app.services.text_to_avatar import TextToAvatarConversionResult


client = TestClient(app)


def conversion_result(transcript: str, job_id: str) -> TextToAvatarConversionResult:
    sign_plan = SignPlanResponse(
        normalized_text=transcript,
        gloss_sequence=["I", "WANT"],
        items=[
            {"text": "انا", "glosses": ["I"], "source": "dictionary"},
            {"text": "اريد", "glosses": ["WANT"], "source": "dictionary"},
        ],
        missing_tokens=[],
        strategy="test_strategy",
    )
    avatar = TextToAvatarResponse(
        job_id=job_id,
        status="completed",
        original_text=transcript,
        normalized_text=transcript,
        gloss_sequence=["I", "WANT"],
        missing_tokens=[],
        avatar_output_path=str(Path("outputs") / job_id / "avatar.mp4"),
        missing_clips=[],
        message="ok",
    )
    return TextToAvatarConversionResult(avatar=avatar, sign_plan=sign_plan)


def test_audio_to_avatar_rejects_invalid_audio_extension() -> None:
    response = client.post(
        "/convert/audio-to-avatar",
        files={"file": ("speech.txt", b"not audio", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Unsupported file extension. Supported extensions: .m4a, .mp3, .ogg, .wav, .webm."
    )


def test_speech_video_to_avatar_rejects_invalid_video_extension() -> None:
    response = client.post(
        "/convert/speech-video-to-avatar",
        files={"file": ("speech.avi", b"video", "video/x-msvideo")},
    )

    assert response.status_code == 400
    assert "Supported extensions" in response.json()["detail"]


def test_audio_to_avatar_missing_file_returns_controlled_error() -> None:
    response = client.post("/convert/audio-to-avatar")

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded file is required."


def test_audio_to_avatar_empty_transcript_returns_error(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(convert, "TEMP_AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(
        convert,
        "transcribe_arabic_audio",
        lambda audio_path: SpeechToTextResult(
            transcript="",
            confidence=None,
            model_version="test-stt",
            language="ar",
        ),
    )

    response = client.post(
        "/convert/audio-to-avatar",
        files={"file": ("speech.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Speech transcript is empty."
    assert list((tmp_path / "audio").glob("*")) == []


def test_speech_video_to_avatar_video_extraction_failure_returns_error(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(convert, "TEMP_SPEECH_VIDEO_DIR", tmp_path / "speech_video")
    monkeypatch.setattr(convert, "TEMP_EXTRACTED_AUDIO_DIR", tmp_path / "extracted_audio")

    def fail_extract(video_path: Path, output_audio_path: Path) -> Path:
        raise AudioExtractionError("Could not extract clear audio from this video.")

    monkeypatch.setattr(convert, "extract_audio_from_video", fail_extract)

    response = client.post(
        "/convert/speech-video-to-avatar",
        files={"file": ("speech.mp4", b"video", "video/mp4")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Could not extract clear audio from this video."
    assert list((tmp_path / "speech_video").glob("*")) == []


def test_audio_to_avatar_calls_text_pipeline_after_transcription(monkeypatch, tmp_path: Path) -> None:
    transcript = "انا اريد"
    monkeypatch.setattr(convert, "TEMP_AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(
        convert,
        "transcribe_arabic_audio",
        lambda audio_path: SpeechToTextResult(
            transcript=transcript,
            confidence=0.86,
            model_version="faster-whisper-test",
            language="ar",
        ),
    )

    def fake_convert_text_to_avatar(
        text: str,
        job_id: str,
        render_mode: str = "real",
    ) -> TextToAvatarConversionResult:
        assert text == transcript
        assert job_id.startswith("audio_")
        assert render_mode == "real"
        return conversion_result(text, job_id)

    monkeypatch.setattr(convert.text_to_avatar_service, "convert_text_to_avatar", fake_convert_text_to_avatar)

    response = client.post(
        "/convert/audio-to-avatar",
        files={"file": ("speech.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["input_type"] == "audio"
    assert body["transcript"] == transcript
    assert body["stt"]["confidence"] == 0.86
    assert body["avatar"]["status"] == "completed"
    assert body["sign_plan"]["gloss_sequence"] == ["I", "WANT"]


def test_audio_to_avatar_passes_skeleton_render_mode(monkeypatch, tmp_path: Path) -> None:
    transcript = "انا اريد"
    monkeypatch.setattr(convert, "TEMP_AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(
        convert,
        "transcribe_arabic_audio",
        lambda audio_path: SpeechToTextResult(
            transcript=transcript,
            confidence=0.86,
            model_version="faster-whisper-test",
            language="ar",
        ),
    )

    def fake_convert_text_to_avatar(
        text: str,
        job_id: str,
        render_mode: str = "real",
    ) -> TextToAvatarConversionResult:
        assert text == transcript
        assert job_id.startswith("audio_")
        assert render_mode == "skeleton"
        return conversion_result(text, job_id)

    monkeypatch.setattr(convert.text_to_avatar_service, "convert_text_to_avatar", fake_convert_text_to_avatar)

    response = client.post(
        "/convert/audio-to-avatar",
        data={"render_mode": "skeleton"},
        files={"file": ("speech.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 200
    assert response.json()["avatar"]["status"] == "completed"


def test_audio_to_avatar_passes_clean_real_render_mode(monkeypatch, tmp_path: Path) -> None:
    transcript = "انا اريد"
    monkeypatch.setattr(convert, "TEMP_AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(
        convert,
        "transcribe_arabic_audio",
        lambda audio_path: SpeechToTextResult(
            transcript=transcript,
            confidence=0.86,
            model_version="faster-whisper-test",
            language="ar",
        ),
    )

    def fake_convert_text_to_avatar(
        text: str,
        job_id: str,
        render_mode: str = "real",
    ) -> TextToAvatarConversionResult:
        assert text == transcript
        assert job_id.startswith("audio_")
        assert render_mode == "clean_real"
        return conversion_result(text, job_id)

    monkeypatch.setattr(convert.text_to_avatar_service, "convert_text_to_avatar", fake_convert_text_to_avatar)

    response = client.post(
        "/convert/audio-to-avatar",
        data={"render_mode": "clean_real"},
        files={"file": ("speech.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 200
    assert response.json()["avatar"]["status"] == "completed"


def test_audio_to_avatar_passes_avatar_render_mode(monkeypatch, tmp_path: Path) -> None:
    transcript = "انا اريد"
    monkeypatch.setattr(convert, "TEMP_AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(
        convert,
        "transcribe_arabic_audio",
        lambda audio_path: SpeechToTextResult(
            transcript=transcript,
            confidence=0.86,
            model_version="faster-whisper-test",
            language="ar",
        ),
    )

    def fake_convert_text_to_avatar(
        text: str,
        job_id: str,
        render_mode: str = "real",
    ) -> TextToAvatarConversionResult:
        assert text == transcript
        assert job_id.startswith("audio_")
        assert render_mode == "avatar"
        return conversion_result(text, job_id)

    monkeypatch.setattr(convert.text_to_avatar_service, "convert_text_to_avatar", fake_convert_text_to_avatar)

    response = client.post(
        "/convert/audio-to-avatar",
        data={"render_mode": "avatar"},
        files={"file": ("speech.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 200
    assert response.json()["avatar"]["status"] == "completed"


@pytest.mark.parametrize(
    ("filename", "content_type"),
    [
        ("speech.ogg", "audio/ogg"),
        ("speech.webm", "audio/webm"),
    ],
)
def test_audio_to_avatar_accepts_mobile_audio_formats_and_converts_to_wav(
    monkeypatch,
    tmp_path: Path,
    filename: str,
    content_type: str,
) -> None:
    transcript = "انا اريد"
    monkeypatch.setattr(convert, "TEMP_AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(convert, "TEMP_CONVERTED_AUDIO_DIR", tmp_path / "converted_audio")

    def fake_convert_audio_to_wav(audio_path: Path, output_audio_path: Path) -> Path:
        assert audio_path.suffix in {".ogg", ".webm"}
        assert output_audio_path.suffix == ".wav"
        output_audio_path.parent.mkdir(parents=True, exist_ok=True)
        output_audio_path.write_bytes(b"wav")
        return output_audio_path

    def fake_transcribe(audio_path: str) -> SpeechToTextResult:
        assert Path(audio_path).suffix == ".wav"
        return SpeechToTextResult(
            transcript=transcript,
            confidence=0.8,
            model_version="faster-whisper-test",
            language="ar",
        )

    monkeypatch.setattr(convert, "convert_audio_to_wav", fake_convert_audio_to_wav)
    monkeypatch.setattr(convert, "transcribe_arabic_audio", fake_transcribe)
    monkeypatch.setattr(
        convert.text_to_avatar_service,
        "convert_text_to_avatar",
        lambda text, job_id, render_mode="real": conversion_result(text, job_id),
    )

    response = client.post(
        "/convert/audio-to-avatar",
        files={"file": (filename, b"audio", content_type)},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["input_type"] == "audio"
    assert body["transcript"] == transcript
    assert list((tmp_path / "audio").glob("*")) == []
    assert list((tmp_path / "converted_audio").glob("*")) == []


def test_speech_video_to_avatar_calls_text_pipeline_after_transcription(monkeypatch, tmp_path: Path) -> None:
    transcript = "انا اريد"
    monkeypatch.setattr(convert, "TEMP_SPEECH_VIDEO_DIR", tmp_path / "speech_video")
    monkeypatch.setattr(convert, "TEMP_EXTRACTED_AUDIO_DIR", tmp_path / "extracted_audio")

    def fake_extract(video_path: Path, output_audio_path: Path) -> Path:
        output_audio_path.parent.mkdir(parents=True, exist_ok=True)
        output_audio_path.write_bytes(b"wav")
        return output_audio_path

    monkeypatch.setattr(convert, "extract_audio_from_video", fake_extract)
    monkeypatch.setattr(
        convert,
        "transcribe_arabic_audio",
        lambda audio_path: SpeechToTextResult(
            transcript=transcript,
            confidence=None,
            model_version="faster-whisper-test",
            language="ar",
        ),
    )

    def fake_convert_text_to_avatar(
        text: str,
        job_id: str,
        render_mode: str = "real",
    ) -> TextToAvatarConversionResult:
        assert text == transcript
        assert job_id.startswith("speech_video_")
        assert render_mode == "real"
        return conversion_result(text, job_id)

    monkeypatch.setattr(convert.text_to_avatar_service, "convert_text_to_avatar", fake_convert_text_to_avatar)

    response = client.post(
        "/convert/speech-video-to-avatar",
        files={"file": ("speech.mp4", b"video", "video/mp4")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["input_type"] == "speech_video"
    assert body["transcript"] == transcript
    assert body["stt"]["model_version"] == "faster-whisper-test"
    assert body["avatar"]["status"] == "completed"
    assert list((tmp_path / "speech_video").glob("*")) == []
    assert list((tmp_path / "extracted_audio").glob("*")) == []
