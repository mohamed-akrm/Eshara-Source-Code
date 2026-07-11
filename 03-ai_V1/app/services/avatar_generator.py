from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_CLIP_DIR = ROOT_DIR / "data" / "clips"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "outputs"
DEFAULT_DICTIONARY_PATH = ROOT_DIR / "data" / "dictionary.json"
DEFAULT_AVATAR_DICTIONARY_PATH = ROOT_DIR / "data" / "avatar_dictionary.json"
DEFAULT_CLEAN_DICTIONARY_PATH = ROOT_DIR / "data" / "clean_dictionary.json"
DEFAULT_AVATAR_MOTION_DICTIONARY_PATH = ROOT_DIR / "data" / "avatar_motion_dictionary.json"
AVATAR_RESOLUTION = (1280, 720)
AVATAR_FPS = 30
AVATAR_PIXEL_FORMAT = "yuv420p"
DEFAULT_CROSSFADE_SECONDS = 0.15
CROSSFADE_ENV = "ESHARA_AVATAR_CROSSFADE_SECONDS"
CLEAN_DEBUG_OVERLAY_ENV = "ESHARA_AVATAR_CLEAN_DEBUG_OVERLAY"
RenderMode = Literal["real", "skeleton", "clean_real", "avatar"]


class AvatarGenerator:
    def __init__(
        self,
        clip_dir: Path = DEFAULT_CLIP_DIR,
        output_dir: Path = DEFAULT_OUTPUT_DIR,
        dictionary_path: Path = DEFAULT_DICTIONARY_PATH,
        avatar_dictionary_path: Path | None = None,
        clean_dictionary_path: Path | None = None,
        avatar_motion_dictionary_path: Path | None = None,
        avatar_motion_renderer: object | None = None,
    ) -> None:
        self.clip_dir = clip_dir
        self.output_dir = output_dir
        self.dictionary_path = dictionary_path
        self.avatar_motion_renderer = avatar_motion_renderer
        self.avatar_dictionary_path = (
            avatar_dictionary_path
            if avatar_dictionary_path is not None
            else DEFAULT_AVATAR_DICTIONARY_PATH
            if dictionary_path == DEFAULT_DICTIONARY_PATH
            else None
        )
        self.avatar_motion_dictionary_path = (
            avatar_motion_dictionary_path
            if avatar_motion_dictionary_path is not None
            else DEFAULT_AVATAR_MOTION_DICTIONARY_PATH
            if dictionary_path == DEFAULT_DICTIONARY_PATH
            else None
        )
        self.clean_dictionary_path = (
            clean_dictionary_path
            if clean_dictionary_path is not None
            else DEFAULT_CLEAN_DICTIONARY_PATH
            if dictionary_path == DEFAULT_DICTIONARY_PATH
            else None
        )

    def generate(
        self,
        gloss_sequence: list[str],
        job_id: str | None = None,
        render_mode: RenderMode = "real",
    ) -> dict[str, object]:
        safe_job_id = self._safe_job_id(job_id or str(uuid4()))
        job_dir = self.output_dir / safe_job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        output_path = job_dir / "avatar.mp4"

        if render_mode == "avatar":
            return self._generate_motion_avatar(gloss_sequence, safe_job_id, output_path)

        clip_lookup = self._load_dictionary_clip_lookup(render_mode=render_mode)
        clip_paths = [self._resolve_clip_path(gloss, clip_lookup) for gloss in gloss_sequence]
        missing = [gloss for gloss, path in zip(gloss_sequence, clip_paths, strict=True) if not path.exists()]

        if missing:
            return {
                "job_id": safe_job_id,
                "status": "missing_clips",
                "output_path": None,
                "missing_clips": missing,
                "message": "Avatar generation is ready, but one or more MP4 clips are missing.",
            }

        try:
            self._stitch_clips(clip_paths, output_path)
        except Exception as exc:
            return {
                "job_id": safe_job_id,
                "status": "stitching_failed",
                "output_path": None,
                "missing_clips": [],
                "message": f"MP4 clip stitching failed: {exc}",
            }

        return {
            "job_id": safe_job_id,
            "status": "completed",
            "output_path": str(output_path),
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    def _generate_motion_avatar(
        self,
        gloss_sequence: list[str],
        safe_job_id: str,
        output_path: Path,
    ) -> dict[str, object]:
        motion_lookup = self._load_dictionary_motion_lookup()
        motion_paths = [motion_lookup.get(gloss) for gloss in gloss_sequence]

        if all(path is not None and path.exists() for path in motion_paths):
            try:
                self._get_avatar_motion_renderer().render_sequence([path for path in motion_paths if path], output_path)
            except Exception as exc:
                return {
                    "job_id": safe_job_id,
                    "status": "stitching_failed",
                    "output_path": None,
                    "missing_clips": [],
                    "message": f"MediaPipe Motion Avatar rendering failed: {exc}",
                }

            return {
                "job_id": safe_job_id,
                "status": "completed",
                "output_path": str(output_path),
                "missing_clips": [],
                "message": "MediaPipe Motion Avatar MP4 generated successfully.",
            }

        clip_lookup = self._load_dictionary_clip_lookup(render_mode="avatar")
        clip_paths = [self._resolve_clip_path(gloss, clip_lookup) for gloss in gloss_sequence]
        missing = [gloss for gloss, path in zip(gloss_sequence, clip_paths, strict=True) if not path.exists()]
        if missing:
            return {
                "job_id": safe_job_id,
                "status": "missing_clips",
                "output_path": None,
                "missing_clips": missing,
                "message": "Avatar generation is ready, but one or more MP4 clips are missing.",
            }

        try:
            self._stitch_clips(clip_paths, output_path)
        except Exception as exc:
            return {
                "job_id": safe_job_id,
                "status": "stitching_failed",
                "output_path": None,
                "missing_clips": [],
                "message": f"MP4 clip stitching failed: {exc}",
            }

        return {
            "job_id": safe_job_id,
            "status": "completed",
            "output_path": str(output_path),
            "missing_clips": [],
            "message": "Avatar MP4 generated successfully.",
        }

    def _get_avatar_motion_renderer(self) -> object:
        if self.avatar_motion_renderer is not None:
            return self.avatar_motion_renderer
        from app.services.avatar_motion_renderer import AvatarMotionRenderer

        self.avatar_motion_renderer = AvatarMotionRenderer()
        return self.avatar_motion_renderer

    def _stitch_clips(self, clip_paths: list[Path], output_path: Path) -> None:
        try:
            from moviepy import VideoFileClip, concatenate_videoclips
        except ImportError:
            from moviepy.editor import VideoFileClip, concatenate_videoclips

        source_clips = []
        normalized_clips = []
        final_clip = None
        try:
            source_clips = [VideoFileClip(str(path)) for path in clip_paths]
            normalized_clips = [self._normalize_clip(clip) for clip in source_clips]
            final_clip = self._concatenate_clips(
                normalized_clips,
                concatenate_videoclips=concatenate_videoclips,
                crossfade_seconds=self._crossfade_seconds(),
            )
            final_clip.write_videofile(
                str(output_path),
                fps=AVATAR_FPS,
                codec="libx264",
                audio=False,
                ffmpeg_params=["-pix_fmt", AVATAR_PIXEL_FORMAT],
                logger=None,
            )
        finally:
            self._close_clips([final_clip, *normalized_clips, *source_clips])

    def _normalize_clip(self, clip: object) -> object:
        normalized = self._without_audio(clip)
        normalized = self._resize_clip(normalized, AVATAR_RESOLUTION)
        if self._clean_debug_overlay_enabled():
            normalized = self._mask_debug_overlay(normalized)
        return self._with_fps(normalized, AVATAR_FPS)

    def _concatenate_clips(
        self,
        clips: list[object],
        concatenate_videoclips: object,
        crossfade_seconds: float,
    ) -> object:
        if crossfade_seconds > 0 and len(clips) > 1:
            try:
                return self._concatenate_with_crossfade(clips, concatenate_videoclips, crossfade_seconds)
            except Exception:
                pass
        return self._concatenate_plain(clips, concatenate_videoclips)

    def _concatenate_with_crossfade(
        self,
        clips: list[object],
        concatenate_videoclips: object,
        crossfade_seconds: float,
    ) -> object:
        faded_clips = [clips[0]]
        for clip in clips[1:]:
            faded_clips.append(self._apply_crossfade_in(clip, crossfade_seconds))
        return concatenate_videoclips(faded_clips, method="compose", padding=-crossfade_seconds)

    @staticmethod
    def _concatenate_plain(clips: list[object], concatenate_videoclips: object) -> object:
        return concatenate_videoclips(clips, method="compose")

    @staticmethod
    def _without_audio(clip: object) -> object:
        if hasattr(clip, "without_audio"):
            return clip.without_audio()
        if hasattr(clip, "set_audio"):
            return clip.set_audio(None)
        return clip

    @staticmethod
    def _resize_clip(clip: object, size: tuple[int, int]) -> object:
        if hasattr(clip, "resized"):
            return clip.resized(new_size=size)
        if hasattr(clip, "resize"):
            return clip.resize(newsize=size)
        return clip

    @staticmethod
    def _with_fps(clip: object, fps: int) -> object:
        if hasattr(clip, "with_fps"):
            return clip.with_fps(fps)
        if hasattr(clip, "set_fps"):
            return clip.set_fps(fps)
        return clip

    @staticmethod
    def _apply_crossfade_in(clip: object, duration: float) -> object:
        if hasattr(clip, "crossfadein"):
            return clip.crossfadein(duration)
        if hasattr(clip, "with_effects"):
            try:
                from moviepy.video.fx import CrossFadeIn
            except ImportError:
                from moviepy.video.fx.CrossFadeIn import CrossFadeIn

            return clip.with_effects([CrossFadeIn(duration)])
        if hasattr(clip, "fx"):
            from moviepy.video.fx.all import crossfadein

            return clip.fx(crossfadein, duration)
        return clip

    @staticmethod
    def _mask_debug_overlay(clip: object) -> object:
        try:
            from moviepy import ColorClip, CompositeVideoClip
        except ImportError:
            from moviepy.editor import ColorClip, CompositeVideoClip

        overlay_width = min(320, AVATAR_RESOLUTION[0])
        overlay_height = min(96, AVATAR_RESOLUTION[1])
        duration = getattr(clip, "duration", None)
        overlay = ColorClip(size=(overlay_width, overlay_height), color=(0, 0, 0), duration=duration)
        if hasattr(overlay, "with_position"):
            overlay = overlay.with_position((0, 0))
        elif hasattr(overlay, "set_position"):
            overlay = overlay.set_position((0, 0))
        return CompositeVideoClip([clip, overlay], size=AVATAR_RESOLUTION)

    @staticmethod
    def _crossfade_seconds() -> float:
        raw_value = os.getenv(CROSSFADE_ENV, str(DEFAULT_CROSSFADE_SECONDS)).strip()
        try:
            return max(0.0, float(raw_value))
        except ValueError:
            return DEFAULT_CROSSFADE_SECONDS

    @staticmethod
    def _clean_debug_overlay_enabled() -> bool:
        return os.getenv(CLEAN_DEBUG_OVERLAY_ENV, "").strip().lower() in {"1", "true", "yes", "on"}

    @staticmethod
    def _close_clips(clips: list[object | None]) -> None:
        closed_ids: set[int] = set()
        for clip in clips:
            if clip is None or id(clip) in closed_ids or not hasattr(clip, "close"):
                continue
            closed_ids.add(id(clip))
            clip.close()

    @staticmethod
    def _safe_job_id(job_id: str) -> str:
        return re.sub(r"[^a-zA-Z0-9_-]", "_", job_id).strip("_") or str(uuid4())

    @staticmethod
    def _safe_clip_name(gloss: str) -> str:
        return re.sub(r"[^a-zA-Z0-9_-]", "_", gloss.strip().upper()).strip("_")

    def _resolve_clip_path(self, gloss: str, clip_lookup: dict[str, Path]) -> Path:
        return clip_lookup.get(gloss) or self.clip_dir / f"{self._safe_clip_name(gloss)}.mp4"

    def _load_dictionary_clip_lookup(self, render_mode: RenderMode = "real") -> dict[str, Path]:
        lookup: dict[str, Path] = {}
        for dictionary in self._load_dictionaries(render_mode=render_mode):
            for value in dictionary.values():
                if not isinstance(value, dict):
                    continue
                clip_path, should_override = self._select_clip_path(value, render_mode=render_mode)
                if clip_path is None:
                    continue
                for gloss in self._extract_glosses(value):
                    if should_override:
                        lookup[gloss] = clip_path
                    else:
                        lookup.setdefault(gloss, clip_path)
        return lookup

    def _load_dictionaries(self, render_mode: RenderMode = "real") -> list[dict[str, object]]:
        paths = [self.dictionary_path]
        if render_mode == "skeleton" and self.avatar_dictionary_path is not None:
            paths.append(self.avatar_dictionary_path)
        if render_mode in {"clean_real", "avatar"} and self.clean_dictionary_path is not None:
            paths.append(self.clean_dictionary_path)

        dictionaries: list[dict[str, object]] = []
        for path in paths:
            if not path.exists():
                continue
            try:
                dictionary = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(dictionary, dict):
                dictionaries.append(dictionary)
        return dictionaries

    def _select_clip_path(self, value: dict[str, Any], render_mode: RenderMode = "real") -> tuple[Path | None, bool]:
        fallback_path = self._resolve_dictionary_path(value.get("clip_path") or value.get("clip"))
        preferred_path = None

        if render_mode == "skeleton":
            preferred_path = self._resolve_dictionary_path(value.get("avatar_clip_path"))
        elif render_mode in {"clean_real", "avatar"}:
            preferred_path = self._resolve_dictionary_path(value.get("clean_clip_path"))

        if preferred_path is not None:
            if preferred_path.exists():
                return preferred_path, True
            if fallback_path is None:
                return preferred_path, False

        return fallback_path, False

    def _load_dictionary_motion_lookup(self) -> dict[str, Path]:
        lookup: dict[str, Path] = {}
        for dictionary in self._load_motion_dictionaries():
            for value in dictionary.values():
                if not isinstance(value, dict):
                    continue
                motion_path = self._resolve_dictionary_path(value.get("avatar_motion_path"))
                if motion_path is None or not motion_path.exists():
                    continue
                for gloss in self._extract_glosses(value):
                    lookup[gloss] = motion_path
        return lookup

    def _load_motion_dictionaries(self) -> list[dict[str, object]]:
        paths = [self.dictionary_path]
        if self.avatar_motion_dictionary_path is not None:
            paths.append(self.avatar_motion_dictionary_path)

        dictionaries: list[dict[str, object]] = []
        for path in paths:
            if not path.exists():
                continue
            try:
                dictionary = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(dictionary, dict):
                dictionaries.append(dictionary)
        return dictionaries

    @staticmethod
    def _resolve_dictionary_path(raw_path: object) -> Path | None:
        if not raw_path:
            return None
        path = Path(str(raw_path))
        if not path.is_absolute():
            path = ROOT_DIR / path
        return path

    @staticmethod
    def _extract_glosses(value: dict[str, Any]) -> list[str]:
        glosses = value.get("glosses")
        if isinstance(glosses, list):
            return [str(gloss) for gloss in glosses]
        gloss = value.get("gloss")
        if gloss:
            return [str(gloss)]
        return []
