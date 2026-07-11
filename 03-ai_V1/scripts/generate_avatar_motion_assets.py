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

from app.services.avatar_generator import DEFAULT_AVATAR_MOTION_DICTIONARY_PATH, DEFAULT_DICTIONARY_PATH  # noqa: E402
from app.services.class_map_pipeline import to_project_relative_path  # noqa: E402


DEFAULT_INPUT_DIR = ROOT_DIR / "data" / "clips"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "data" / "avatar_motions"
DEFAULT_FPS = 30
DEFAULT_WIDTH = 720
DEFAULT_HEIGHT = 720
POSE_LANDMARKS = 33
HAND_LANDMARKS = 21
VIDEO_EXTENSIONS = {".mp4"}


@dataclass(frozen=True)
class AvatarMotionJob:
    source_path: Path
    output_path: Path
    gloss: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate MediaPipe Motion Avatar assets from existing real-person MP4 clips."
    )
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS)
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    parser.add_argument("--height", type=int, default=DEFAULT_HEIGHT)
    parser.add_argument("--include-face", action="store_true")
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY_PATH)
    parser.add_argument("--avatar-motion-dictionary", type=Path, default=DEFAULT_AVATAR_MOTION_DICTIONARY_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = generate_avatar_motion_assets(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        fps=args.fps,
        width=args.width,
        height=args.height,
        include_face=args.include_face,
        dictionary_path=args.dictionary,
        avatar_motion_dictionary_path=args.avatar_motion_dictionary,
    )
    print("MediaPipe Motion Avatar asset generation complete.")
    print(f"source clips found: {summary['source_clips']}")
    print(f"motion assets created: {summary['motion_assets_created']}")
    print(f"clips skipped: {summary['clips_skipped']}")
    print(f"avatar motion dictionary: {summary['avatar_motion_dictionary_path']}")


def generate_avatar_motion_assets(
    input_dir: Path = DEFAULT_INPUT_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    fps: int = DEFAULT_FPS,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    include_face: bool = False,
    dictionary_path: Path = DEFAULT_DICTIONARY_PATH,
    avatar_motion_dictionary_path: Path = DEFAULT_AVATAR_MOTION_DICTIONARY_PATH,
) -> dict[str, object]:
    if fps <= 0:
        raise ValueError("fps must be a positive integer.")
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive integers.")
    if not input_dir.exists():
        raise FileNotFoundError(f"Input clip directory not found: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    jobs = build_avatar_motion_jobs(input_dir, output_dir, dictionary_path)
    created_jobs: list[AvatarMotionJob] = []
    skipped = 0

    for job in jobs:
        try:
            extract_motion_asset(
                source_path=job.source_path,
                output_path=job.output_path,
                gloss=job.gloss,
                fps=fps,
                width=width,
                height=height,
                include_face=include_face,
            )
            created_jobs.append(job)
            print(f"created {job.gloss}: {job.output_path}")
        except Exception as exc:
            skipped += 1
            print(f"skipped {job.source_path} because {exc}")

    write_avatar_motion_dictionary(
        dictionary_path=dictionary_path,
        avatar_motion_dictionary_path=avatar_motion_dictionary_path,
        created_jobs=created_jobs,
    )
    return {
        "source_clips": len(jobs),
        "motion_assets_created": len(created_jobs),
        "clips_skipped": skipped,
        "avatar_motion_dictionary_path": str(avatar_motion_dictionary_path),
    }


def build_avatar_motion_jobs(input_dir: Path, output_dir: Path, dictionary_path: Path) -> list[AvatarMotionJob]:
    clip_gloss_lookup = load_clip_gloss_lookup(dictionary_path)
    output_names: set[str] = set()
    jobs: list[AvatarMotionJob] = []

    for source_path in sorted(input_dir.iterdir(), key=lambda path: path.name):
        if not source_path.is_file() or source_path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        gloss = clip_gloss_lookup.get(resolve_path(source_path), source_path.stem)
        output_name = unique_output_name(safe_clip_name(gloss), output_names)
        jobs.append(
            AvatarMotionJob(
                source_path=source_path,
                output_path=output_dir / f"{output_name}.json",
                gloss=gloss,
            )
        )
    return jobs


def extract_motion_asset(
    source_path: Path,
    output_path: Path,
    gloss: str,
    fps: int,
    width: int,
    height: int,
    include_face: bool,
) -> None:
    import cv2

    Holistic = load_mediapipe_holistic()
    capture = cv2.VideoCapture(str(source_path))
    frames: list[dict[str, object]] = []
    try:
        if not capture.isOpened():
            raise ValueError(f"Could not open video: {source_path}")

        source_fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0) or float(fps)
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        output_frame_count = max(1, int(round((frame_count / source_fps) * fps))) if frame_count else 0

        with Holistic(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            enable_segmentation=False,
            refine_face_landmarks=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        ) as holistic:
            if output_frame_count:
                for output_index in range(output_frame_count):
                    source_index = min(frame_count - 1, int(round((output_index / fps) * source_fps)))
                    capture.set(cv2.CAP_PROP_POS_FRAMES, source_index)
                    ok, frame = capture.read()
                    frames.append(
                        motion_frame_from_image(
                            frame if ok else None,
                            holistic,
                            cv2,
                            t=output_index / fps,
                            include_face=include_face,
                        )
                    )
            else:
                output_index = 0
                while True:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    frames.append(
                        motion_frame_from_image(
                            frame,
                            holistic,
                            cv2,
                            t=output_index / fps,
                            include_face=include_face,
                        )
                    )
                    output_index += 1
    finally:
        capture.release()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(
            {
                "gloss": gloss,
                "source_clip": to_project_relative_path(source_path),
                "fps": fps,
                "width": width,
                "height": height,
                "frames": frames,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def motion_frame_from_image(
    frame_bgr: object | None,
    holistic: object,
    cv2: object,
    t: float,
    include_face: bool,
) -> dict[str, object]:
    if frame_bgr is None:
        return {
            "t": round(t, 6),
            "pose": zero_landmarks(POSE_LANDMARKS, 4),
            "left_hand": zero_landmarks(HAND_LANDMARKS, 3),
            "right_hand": zero_landmarks(HAND_LANDMARKS, 3),
        }

    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    results = holistic.process(frame_rgb)
    output: dict[str, object] = {
        "t": round(t, 6),
        "pose": landmarks_to_values(getattr(results, "pose_landmarks", None), POSE_LANDMARKS, include_visibility=True),
        "left_hand": landmarks_to_values(getattr(results, "left_hand_landmarks", None), HAND_LANDMARKS),
        "right_hand": landmarks_to_values(getattr(results, "right_hand_landmarks", None), HAND_LANDMARKS),
    }
    if include_face:
        output["face"] = landmarks_to_values(getattr(results, "face_landmarks", None), None)
    return output


def landmarks_to_values(landmarks: object | None, count: int | None, include_visibility: bool = False) -> list[list[float]]:
    if landmarks is None:
        return zero_landmarks(count or 0, 4 if include_visibility else 3)

    values_per_landmark = 4 if include_visibility else 3
    landmark_items = list(getattr(landmarks, "landmark", []))
    if count is not None:
        landmark_items = landmark_items[:count]

    values: list[list[float]] = []
    for landmark in landmark_items:
        item = [
            round(float(getattr(landmark, "x", 0.0)), 6),
            round(float(getattr(landmark, "y", 0.0)), 6),
            round(float(getattr(landmark, "z", 0.0)), 6),
        ]
        if include_visibility:
            item.append(round(float(getattr(landmark, "visibility", 1.0)), 6))
        values.append(item)

    if count is not None:
        values.extend(zero_landmarks(count - len(values), values_per_landmark))
    return values


def zero_landmarks(count: int, values_per_landmark: int) -> list[list[float]]:
    return [[0.0] * values_per_landmark for _ in range(max(0, count))]


def write_avatar_motion_dictionary(
    dictionary_path: Path,
    avatar_motion_dictionary_path: Path,
    created_jobs: list[AvatarMotionJob],
) -> None:
    dictionary = load_dictionary(dictionary_path)
    if not dictionary:
        dictionary = {
            job.gloss: {"gloss": job.gloss, "avatar_motion_path": to_project_relative_path(job.output_path)}
            for job in created_jobs
        }
    else:
        add_motion_paths_to_dictionary(dictionary, created_jobs)

    avatar_motion_dictionary_path.parent.mkdir(parents=True, exist_ok=True)
    avatar_motion_dictionary_path.write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def add_motion_paths_to_dictionary(dictionary: dict[str, object], created_jobs: list[AvatarMotionJob]) -> None:
    source_to_motion = {
        resolve_path(job.source_path): to_project_relative_path(job.output_path) for job in created_jobs
    }
    gloss_to_motion = {job.gloss: to_project_relative_path(job.output_path) for job in created_jobs}

    for value in dictionary.values():
        if not isinstance(value, dict):
            continue

        motion_path = None
        for gloss in extract_glosses(value):
            motion_path = gloss_to_motion.get(gloss)
            if motion_path:
                break

        if motion_path is None:
            raw_clip_path = value.get("clip_path") or value.get("clip")
            if raw_clip_path:
                motion_path = source_to_motion.get(resolve_project_path(str(raw_clip_path)))

        if motion_path:
            value["avatar_motion_path"] = motion_path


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


def load_mediapipe_holistic() -> type:
    try:
        from mediapipe.python.solutions.holistic import Holistic

        return Holistic
    except Exception:
        try:
            import mediapipe as mp

            return mp.solutions.holistic.Holistic
        except Exception as fallback_error:
            raise RuntimeError(
                "Could not import MediaPipe Holistic. Install a compatible mediapipe version "
                "with Holistic support."
            ) from fallback_error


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
