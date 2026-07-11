from pathlib import Path

import pytest

from app.services import media_utils
from app.services.media_utils import FFmpegMissingError, resolve_ffmpeg_path


def test_resolve_ffmpeg_path_uses_environment_variable(monkeypatch, tmp_path: Path) -> None:
    configured = tmp_path / "custom_ffmpeg.exe"
    monkeypatch.setenv("ESHARA_FFMPEG_PATH", str(configured))

    assert resolve_ffmpeg_path() == str(configured)


def test_resolve_ffmpeg_path_uses_path_lookup(monkeypatch) -> None:
    monkeypatch.delenv("ESHARA_FFMPEG_PATH", raising=False)
    monkeypatch.setattr(media_utils.shutil, "which", lambda name: "C:/tools/ffmpeg/bin/ffmpeg.exe")

    assert resolve_ffmpeg_path() == "C:/tools/ffmpeg/bin/ffmpeg.exe"


def test_resolve_ffmpeg_path_uses_winget_fallback(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ESHARA_FFMPEG_PATH", raising=False)
    monkeypatch.setattr(media_utils.shutil, "which", lambda name: None)
    ffmpeg_path = tmp_path / "Microsoft" / "WinGet" / "Packages" / "Gyan.FFmpeg" / "ffmpeg-7" / "bin" / "ffmpeg.exe"
    ffmpeg_path.parent.mkdir(parents=True)
    ffmpeg_path.write_bytes(b"")
    monkeypatch.setattr(media_utils, "_winget_ffmpeg_candidates", lambda: [ffmpeg_path])

    assert resolve_ffmpeg_path() == str(ffmpeg_path)


def test_resolve_ffmpeg_path_raises_when_missing(monkeypatch) -> None:
    monkeypatch.delenv("ESHARA_FFMPEG_PATH", raising=False)
    monkeypatch.setattr(media_utils.shutil, "which", lambda name: None)
    monkeypatch.setattr(media_utils, "_winget_ffmpeg_candidates", lambda: [])

    with pytest.raises(FFmpegMissingError, match="FFmpeg is required"):
        resolve_ffmpeg_path()
