from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from threading import Lock


DEFAULT_STT_MODEL_SIZE = "base"
DEFAULT_STT_DEVICE = "cpu"
DEFAULT_STT_COMPUTE_TYPE = "int8"
DEFAULT_STT_LANGUAGE = "ar"
STT_MODEL_SIZE_ENV = "ESHARA_STT_MODEL_SIZE"


class SpeechToTextError(RuntimeError):
    """Base class for controlled STT errors."""


class SpeechToTextModelUnavailableError(SpeechToTextError):
    """Raised when faster-whisper or the configured model cannot be loaded."""


class SpeechToTextTranscriptionError(SpeechToTextError):
    """Raised when transcription fails after the model is available."""


@dataclass(frozen=True)
class SpeechToTextResult:
    transcript: str
    confidence: float | None
    model_version: str
    language: str


_model_cache: dict[tuple[str, str, str], object] = {}
_model_lock = Lock()


def transcribe_arabic_audio(audio_path: str) -> SpeechToTextResult:
    path = Path(audio_path)
    if not path.exists():
        raise SpeechToTextTranscriptionError(f"Audio file not found: {audio_path}")

    model_size = os.getenv(STT_MODEL_SIZE_ENV, DEFAULT_STT_MODEL_SIZE).strip() or DEFAULT_STT_MODEL_SIZE
    model = _load_model(model_size)

    try:
        segments, info = model.transcribe(str(path), language=DEFAULT_STT_LANGUAGE, task="transcribe")
        transcript = " ".join(segment.text.strip() for segment in segments if segment.text and segment.text.strip())
    except SpeechToTextError:
        raise
    except Exception as exc:
        raise SpeechToTextTranscriptionError(f"Arabic speech transcription failed: {exc}") from exc

    return SpeechToTextResult(
        transcript=transcript.strip(),
        confidence=_extract_confidence(info),
        model_version=f"faster-whisper-{model_size}",
        language=DEFAULT_STT_LANGUAGE,
    )


def _load_model(model_size: str) -> object:
    cache_key = (model_size, DEFAULT_STT_DEVICE, DEFAULT_STT_COMPUTE_TYPE)
    with _model_lock:
        if cache_key in _model_cache:
            return _model_cache[cache_key]

        try:
            from faster_whisper import WhisperModel
        except Exception as exc:
            raise SpeechToTextModelUnavailableError(
                "faster-whisper is required for Arabic speech transcription but is not installed."
            ) from exc

        try:
            model = WhisperModel(
                model_size,
                device=DEFAULT_STT_DEVICE,
                compute_type=DEFAULT_STT_COMPUTE_TYPE,
            )
        except Exception as exc:
            raise SpeechToTextModelUnavailableError(
                f"Could not load faster-whisper model '{model_size}'."
            ) from exc

        _model_cache[cache_key] = model
        return model


def _extract_confidence(info: object) -> float | None:
    probability = getattr(info, "language_probability", None)
    if probability is None:
        return None
    try:
        return float(probability)
    except (TypeError, ValueError):
        return None
