from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.services.avatar_generator import DEFAULT_CLEAN_DICTIONARY_PATH, DEFAULT_DICTIONARY_PATH  # noqa: E402
from app.services.class_map_pipeline import to_project_relative_path  # noqa: E402


DEFAULT_INPUT_DIR = ROOT_DIR / "data" / "clips"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "data" / "clean_clips"
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
VIDEO_EXTENSIONS = {".mp4"}


@dataclass(frozen=True)
class CleanRenderJob:
    source_path: Path
    output_path: Path
    gloss: str


@dataclass(frozen=True)
class CropConfig:
    top: int = 0
    bottom: int = 0
    left: int = 0
    right: int = 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate clean_real demo clips from existing real-person sign clips."
    )
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--crop-top", type=int, default=0)
    parser.add_argument("--crop-bottom", type=int, default=0)
    parser.add_argument("--crop-left", type=int, default=0)
    parser.add_argument("--crop-right", type=int, default=0)
    parser.add_argument("--mask-top-left", action="store_true")
    parser.add_argument("--enhance", action="store_true", help="Apply slight brightness/contrast enhancement.")
    parser.add_argument("--contrast", type=float, default=1.06)
    parser.add_argument("--brightness", type=float, default=4.0)
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY_PATH)
    parser.add_argument("--clean-dictionary", type=Path, default=DEFAULT_CLEAN_DICTIONARY_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = generate_clean_real_clips(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        width=args.width,
        height=args.height,
        fps=args.fps,
        crop=CropConfig(
            top=args.crop_top,
            bottom=args.crop_bottom,
            left=args.crop_left,
            right=args.crop_right,
        ),
        mask_top_left=args.mask_top_left,
        enhance=args.enhance,
        contrast=args.contrast,
        brightness=args.brightness,
        dictionary_path=args.dictionary,
        clean_dictionary_path=args.clean_dictionary,
    )
    print("Clean real clip generation complete.")
    print(f"source clips found: {summary['source_clips']}")
    print(f"clips rendered: {summary['clips_rendered']}")
    print(f"clips skipped: {summary['clips_skipped']}")
    print(f"clean dictionary: {summary['clean_dictionary_path']}")


def generate_clean_real_clips(
    input_dir: Path = DEFAULT_INPUT_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = DEFAULT_FPS,
    crop: CropConfig | None = None,
    mask_top_left: bool = False,
    enhance: bool = False,
    contrast: float = 1.06,
    brightness: float = 4.0,
    dictionary_path: Path = DEFAULT_DICTIONARY_PATH,
    clean_dictionary_path: Path = DEFAULT_CLEAN_DICTIONARY_PATH,
) -> dict[str, object]:
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive integers.")
    if fps <= 0:
        raise ValueError("fps must be a positive integer.")
    if not input_dir.exists():
        raise FileNotFoundError(f"Input clip directory not found: {input_dir}")

    crop = crop or CropConfig()
    validate_crop_config(crop)
    output_dir.mkdir(parents=True, exist_ok=True)

    jobs = build_clean_render_jobs(input_dir, output_dir, dictionary_path)
    rendered_jobs: list[CleanRenderJob] = []
    skipped = 0

    for job in jobs:
        try:
            render_clean_clip(
                source_path=job.source_path,
                output_path=job.output_path,
                width=width,
                height=height,
                fps=fps,
                crop=crop,
                mask_top_left=mask_top_left,
                enhance=enhance,
                contrast=contrast,
                brightness=brightness,
            )
            rendered_jobs.append(job)
            print(f"rendered {job.gloss}: {job.output_path}")
        except Exception as exc:
            skipped += 1
            print(f"skipped {job.source_path} because {exc}")

    write_clean_dictionary(
        dictionary_path=dictionary_path,
        clean_dictionary_path=clean_dictionary_path,
        rendered_jobs=rendered_jobs,
    )
    return {
        "source_clips": len(jobs),
        "clips_rendered": len(rendered_jobs),
        "clips_skipped": skipped,
        "clean_dictionary_path": str(clean_dictionary_path),
    }


def build_clean_render_jobs(input_dir: Path, output_dir: Path, dictionary_path: Path) -> list[CleanRenderJob]:
    clip_gloss_lookup = load_clip_gloss_lookup(dictionary_path)
    output_names: set[str] = set()
    jobs: list[CleanRenderJob] = []

    for source_path in sorted(input_dir.iterdir(), key=lambda path: path.name):
        if not source_path.is_file() or source_path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        gloss = clip_gloss_lookup.get(resolve_path(source_path), source_path.stem)
        output_name = unique_output_name(safe_clip_name(gloss), output_names)
        jobs.append(
            CleanRenderJob(
                source_path=source_path,
                output_path=output_dir / f"{output_name}.mp4",
                gloss=gloss,
            )
        )
    return jobs


def render_clean_clip(
    source_path: Path,
    output_path: Path,
    width: int,
    height: int,
    fps: int,
    crop: CropConfig,
    mask_top_left: bool,
    enhance: bool,
    contrast: float,
    brightness: float,
) -> None:
    import cv2
    import numpy as np

    capture = cv2.VideoCapture(str(source_path))
    writer = None
    last_frame = np.zeros((height, width, 3), dtype=np.uint8)
    try:
        if not capture.isOpened():
            raise ValueError(f"Could not open video: {source_path}")

        source_fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0) or float(fps)
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        output_frame_count = max(1, int(round((frame_count / source_fps) * fps))) if frame_count else 0

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_path), fourcc, float(fps), (width, height))
        if not writer.isOpened():
            raise ValueError(f"Could not create output video: {output_path}")

        if output_frame_count:
            for output_index in range(output_frame_count):
                source_index = min(frame_count - 1, int(round((output_index / fps) * source_fps)))
                capture.set(cv2.CAP_PROP_POS_FRAMES, source_index)
                ok, frame = capture.read()
                if ok:
                    last_frame = process_frame(frame, width, height, crop, mask_top_left, enhance, contrast, brightness)
                writer.write(last_frame)
        else:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break
                writer.write(process_frame(frame, width, height, crop, mask_top_left, enhance, contrast, brightness))
    finally:
        capture.release()
        if writer is not None:
            writer.release()


def process_frame(
    frame: object,
    width: int,
    height: int,
    crop: CropConfig,
    mask_top_left: bool,
    enhance: bool,
    contrast: float,
    brightness: float,
) -> object:
    import cv2

    cropped = crop_frame(frame, crop)
    if enhance:
        cropped = cv2.convertScaleAbs(cropped, alpha=contrast, beta=brightness)
    output = resize_to_canvas(cropped, width, height)
    if mask_top_left:
        mask_debug_overlay(output)
    return output


def crop_frame(frame: object, crop: CropConfig) -> object:
    frame_height, frame_width = frame.shape[:2]
    left = min(crop.left, frame_width - 1)
    right = max(left + 1, frame_width - crop.right)
    top = min(crop.top, frame_height - 1)
    bottom = max(top + 1, frame_height - crop.bottom)
    if right <= left or bottom <= top:
        raise ValueError("Crop values remove the whole frame.")
    return frame[top:bottom, left:right]


def resize_to_canvas(frame: object, width: int, height: int) -> object:
    import cv2
    import numpy as np

    frame_height, frame_width = frame.shape[:2]
    scale = min(width / frame_width, height / frame_height)
    resized_width = max(1, int(round(frame_width * scale)))
    resized_height = max(1, int(round(frame_height * scale)))
    resized = cv2.resize(frame, (resized_width, resized_height), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    x = (width - resized_width) // 2
    y = (height - resized_height) // 2
    canvas[y : y + resized_height, x : x + resized_width] = resized
    return canvas


def mask_debug_overlay(frame: object) -> None:
    import cv2

    height, width = frame.shape[:2]
    mask_width = min(max(240, width // 5), width)
    mask_height = min(max(72, height // 10), height)
    cv2.rectangle(frame, (0, 0), (mask_width, mask_height), (0, 0, 0), thickness=-1)


def validate_crop_config(crop: CropConfig) -> None:
    if min(crop.top, crop.bottom, crop.left, crop.right) < 0:
        raise ValueError("Crop values must be zero or positive.")


def write_clean_dictionary(
    dictionary_path: Path,
    clean_dictionary_path: Path,
    rendered_jobs: list[CleanRenderJob],
) -> None:
    dictionary = load_dictionary(dictionary_path)
    if not dictionary:
        dictionary = {
            job.gloss: {"gloss": job.gloss, "clean_clip_path": to_project_relative_path(job.output_path)}
            for job in rendered_jobs
        }
    else:
        add_clean_paths_to_dictionary(dictionary, rendered_jobs)

    clean_dictionary_path.parent.mkdir(parents=True, exist_ok=True)
    clean_dictionary_path.write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def add_clean_paths_to_dictionary(dictionary: dict[str, object], rendered_jobs: list[CleanRenderJob]) -> None:
    source_to_clean = {
        resolve_path(job.source_path): to_project_relative_path(job.output_path) for job in rendered_jobs
    }
    gloss_to_clean = {job.gloss: to_project_relative_path(job.output_path) for job in rendered_jobs}

    for value in dictionary.values():
        if not isinstance(value, dict):
            continue

        clean_clip_path = None
        for gloss in extract_glosses(value):
            clean_clip_path = gloss_to_clean.get(gloss)
            if clean_clip_path:
                break

        if clean_clip_path is None:
            raw_clip_path = value.get("clip_path") or value.get("clip")
            if raw_clip_path:
                clean_clip_path = source_to_clean.get(resolve_project_path(str(raw_clip_path)))

        if clean_clip_path:
            value["clean_clip_path"] = clean_clip_path


def load_clip_gloss_lookup(dictionary_path: Path) -> dict[Path, str]:
    dictionary = load_dictionary(dictionary_path)
    lookup: dict[Path, str] = {}
    for value in dictionary.values():
        if not isinstance(value, dict):
            continue
        raw_clip_path = value.get("clip_path") or value.get("clip")
        glosses = extract_glosses(value)
        if raw_clip_path and glosses:
            lookup.setdefault(resolve_project_path(str(raw_clip_path)), glosses[0])
    return lookup


def load_dictionary(dictionary_path: Path) -> dict[str, object]:
    if not dictionary_path.exists():
        return {}
    data = json.loads(dictionary_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Dictionary must contain a JSON object: {dictionary_path}")
    return data


def extract_glosses(value: dict[str, Any]) -> list[str]:
    glosses = value.get("glosses")
    if isinstance(glosses, list):
        return [str(gloss) for gloss in glosses]
    gloss = value.get("gloss")
    return [str(gloss)] if gloss else []


def resolve_project_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if not path.is_absolute():
        path = ROOT_DIR / path
    return resolve_path(path)


def resolve_path(path: Path) -> Path:
    try:
        return path.resolve()
    except OSError:
        return path.absolute()


def safe_clip_name(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip()).strip("_") or "clip"


def unique_output_name(base_name: str, used_names: set[str]) -> str:
    candidate = base_name
    counter = 2
    while candidate in used_names:
        candidate = f"{base_name}_{counter}"
        counter += 1
    used_names.add(candidate)
    return candidate


if __name__ == "__main__":
    main()
