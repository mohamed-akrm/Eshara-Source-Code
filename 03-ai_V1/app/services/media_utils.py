from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile


FFMPEG_PATH_ENV = "ESHARA_FFMPEG_PATH"
FFMPEG_NOT_FOUND_MESSAGE = "FFmpeg is required for speech-video processing but was not found."


class MediaProcessingError(ValueError):
    """Base class for controlled media-processing errors."""


class MissingUploadError(MediaProcessingError):
    pass


class EmptyUploadError(MediaProcessingError):
    pass


class UnsupportedMediaTypeError(MediaProcessingError):
    pass


class UploadTooLargeError(MediaProcessingError):
    pass


class FFmpegMissingError(MediaProcessingError):
    pass


class AudioExtractionError(MediaProcessingError):
    pass


class AudioConversionError(MediaProcessingError):
    pass


def get_file_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def validate_upload_extension(filename: str, allowed_extensions: set[str]) -> None:
    if not filename:
        raise MissingUploadError("Uploaded file is required.")
    extension = get_file_extension(filename)
    if extension not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions))
        raise UnsupportedMediaTypeError(f"Unsupported file extension. Supported extensions: {allowed}.")


def validate_upload_size(size_bytes: int, max_bytes: int) -> None:
    if size_bytes <= 0:
        raise EmptyUploadError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        raise UploadTooLargeError("Uploaded file is too large.")


async def save_upload_file_temporarily(upload_file: UploadFile, target_dir: Path) -> Path:
    if upload_file is None or not upload_file.filename:
        raise MissingUploadError("Uploaded file is required.")

    target_dir.mkdir(parents=True, exist_ok=True)
    extension = get_file_extension(upload_file.filename)
    safe_stem = _safe_stem(Path(upload_file.filename).stem)
    output_path = target_dir / f"{safe_stem}_{uuid4().hex}{extension}"

    await upload_file.seek(0)
    with output_path.open("wb") as output:
        while True:
            chunk = await upload_file.read(1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
    await upload_file.seek(0)

    return output_path


def extract_audio_from_video(video_path: Path, output_audio_path: Path) -> Path:
    ffmpeg_path = resolve_ffmpeg_path()

    output_audio_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_path,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(output_audio_path),
    ]

    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise AudioExtractionError("Could not extract clear audio from this video.") from exc

    if completed.returncode != 0 or not output_audio_path.exists() or output_audio_path.stat().st_size == 0:
        cleanup_files([output_audio_path])
        raise AudioExtractionError("Could not extract clear audio from this video.")

    return output_audio_path


def convert_audio_to_wav(audio_path: Path, output_audio_path: Path) -> Path:
    ffmpeg_path = resolve_ffmpeg_path()

    output_audio_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_path,
        "-y",
        "-i",
        str(audio_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(output_audio_path),
    ]

    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise AudioConversionError("Could not convert this audio file to WAV.") from exc

    if completed.returncode != 0 or not output_audio_path.exists() or output_audio_path.stat().st_size == 0:
        cleanup_files([output_audio_path])
        raise AudioConversionError("Could not convert this audio file to WAV.")

    return output_audio_path


def resolve_ffmpeg_path() -> str:
    configured_path = os.getenv(FFMPEG_PATH_ENV)
    if configured_path:
        selected = str(Path(configured_path).expanduser())
        print(f"[ffmpeg] using {selected}")
        return selected

    path_candidate = shutil.which("ffmpeg")
    if path_candidate:
        print(f"[ffmpeg] using {path_candidate}")
        return path_candidate

    for candidate in _winget_ffmpeg_candidates():
        if candidate.is_file():
            selected = str(candidate)
            print(f"[ffmpeg] using {selected}")
            return selected

    raise FFmpegMissingError(FFMPEG_NOT_FOUND_MESSAGE)


def _winget_ffmpeg_candidates() -> list[Path]:
    local_app_data = os.getenv("LOCALAPPDATA")
    if not local_app_data:
        username = os.getenv("USERNAME")
        if not username:
            return []
        local_app_data = str(Path("C:/Users") / username / "AppData" / "Local")

    pattern = str(Path(local_app_data) / "Microsoft" / "WinGet" / "Packages" / "*" / "ffmpeg*" / "bin" / "ffmpeg.exe")
    return [Path(path) for path in glob.glob(pattern)]


def cleanup_files(paths: list[Path]) -> None:
    for path in paths:
        try:
            if path.exists() and path.is_file():
                path.unlink()
        except OSError:
            continue


def _safe_stem(stem: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", stem).strip("_")
    return safe or "upload"
