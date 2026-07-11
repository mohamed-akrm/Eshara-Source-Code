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

from app.services.avatar_generator import DEFAULT_AVATAR_DICTIONARY_PATH, DEFAULT_DICTIONARY_PATH  # noqa: E402
from app.services.class_map_pipeline import to_project_relative_path  # noqa: E402


DEFAULT_INPUT_DIR = ROOT_DIR / "data" / "clips"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "data" / "avatar_clips"
VIDEO_EXTENSIONS = {".mp4"}
UPPER_BODY_POSE_INDICES = {0, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24}
DEFAULT_FOCUS_PADDING = 0.34
DEFAULT_UPPER_BODY_SCALE = 1.25
DEFAULT_HAND_ZOOM_SIZE = 180


@dataclass(frozen=True)
class SkeletonRenderJob:
    source_path: Path
    output_path: Path
    gloss: str


@dataclass(frozen=True)
class FocusBox:
    left: float
    top: float
    width: float
    height: float


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Skeleton Avatar Rendering: convert real-person sign clips into clean skeleton avatar clips."
    )
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--background", choices=("black", "white"), default="black")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--focus-padding", type=float, default=DEFAULT_FOCUS_PADDING)
    parser.add_argument("--upper-body-scale", type=float, default=DEFAULT_UPPER_BODY_SCALE)
    parser.add_argument("--hand-zoom-boxes", action="store_true")
    parser.add_argument("--hand-zoom-size", type=int, default=DEFAULT_HAND_ZOOM_SIZE)
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY_PATH)
    parser.add_argument("--avatar-dictionary", type=Path, default=DEFAULT_AVATAR_DICTIONARY_PATH)
    parser.add_argument(
        "--update-dictionary",
        action="store_true",
        help="Also write avatar_clip_path values back into the main dictionary file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = generate_skeleton_avatar_clips(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        background=args.background,
        width=args.width,
        height=args.height,
        fps=args.fps,
        focus_padding=args.focus_padding,
        upper_body_scale=args.upper_body_scale,
        hand_zoom_boxes=args.hand_zoom_boxes,
        hand_zoom_size=args.hand_zoom_size,
        dictionary_path=args.dictionary,
        avatar_dictionary_path=args.avatar_dictionary,
        update_dictionary=args.update_dictionary,
    )
    print("Skeleton Avatar Rendering complete.")
    print(f"source clips found: {summary['source_clips']}")
    print(f"clips rendered: {summary['clips_rendered']}")
    print(f"clips skipped: {summary['clips_skipped']}")
    print(f"avatar dictionary: {summary['avatar_dictionary_path']}")


def generate_skeleton_avatar_clips(
    input_dir: Path = DEFAULT_INPUT_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    background: str = "black",
    width: int = 720,
    height: int = 720,
    fps: int = 30,
    focus_padding: float = DEFAULT_FOCUS_PADDING,
    upper_body_scale: float = DEFAULT_UPPER_BODY_SCALE,
    hand_zoom_boxes: bool = False,
    hand_zoom_size: int = DEFAULT_HAND_ZOOM_SIZE,
    dictionary_path: Path = DEFAULT_DICTIONARY_PATH,
    avatar_dictionary_path: Path = DEFAULT_AVATAR_DICTIONARY_PATH,
    update_dictionary: bool = False,
) -> dict[str, object]:
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive integers.")
    if fps <= 0:
        raise ValueError("fps must be a positive integer.")
    if focus_padding < 0:
        raise ValueError("focus_padding must be zero or positive.")
    if upper_body_scale <= 0:
        raise ValueError("upper_body_scale must be a positive number.")
    if hand_zoom_size <= 0:
        raise ValueError("hand_zoom_size must be a positive integer.")
    if not input_dir.exists():
        raise FileNotFoundError(f"Input clip directory not found: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    jobs = build_render_jobs(input_dir, output_dir, dictionary_path)
    rendered_jobs: list[SkeletonRenderJob] = []
    skipped = 0

    for job in jobs:
        try:
            render_skeleton_clip(
                source_path=job.source_path,
                output_path=job.output_path,
                background=background,
                width=width,
                height=height,
                fps=fps,
                focus_padding=focus_padding,
                upper_body_scale=upper_body_scale,
                hand_zoom_boxes=hand_zoom_boxes,
                hand_zoom_size=hand_zoom_size,
            )
            rendered_jobs.append(job)
            print(f"rendered {job.gloss}: {job.output_path}")
        except Exception as exc:
            skipped += 1
            print(f"skipped {job.source_path} because {exc}")

    write_avatar_dictionary(
        dictionary_path=dictionary_path,
        avatar_dictionary_path=avatar_dictionary_path,
        rendered_jobs=rendered_jobs,
    )
    if update_dictionary:
        write_avatar_dictionary(
            dictionary_path=dictionary_path,
            avatar_dictionary_path=dictionary_path,
            rendered_jobs=rendered_jobs,
        )

    return {
        "source_clips": len(jobs),
        "clips_rendered": len(rendered_jobs),
        "clips_skipped": skipped,
        "avatar_dictionary_path": str(avatar_dictionary_path),
    }


def build_render_jobs(input_dir: Path, output_dir: Path, dictionary_path: Path) -> list[SkeletonRenderJob]:
    clip_gloss_lookup = load_clip_gloss_lookup(dictionary_path)
    output_names: set[str] = set()
    jobs: list[SkeletonRenderJob] = []

    for source_path in sorted(input_dir.iterdir(), key=lambda path: path.name):
        if not source_path.is_file() or source_path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        gloss = clip_gloss_lookup.get(resolve_path(source_path), source_path.stem)
        output_name = unique_output_name(safe_clip_name(gloss), output_names)
        jobs.append(
            SkeletonRenderJob(
                source_path=source_path,
                output_path=output_dir / f"{output_name}.mp4",
                gloss=gloss,
            )
        )
    return jobs


def render_skeleton_clip(
    source_path: Path,
    output_path: Path,
    background: str,
    width: int,
    height: int,
    fps: int,
    focus_padding: float,
    upper_body_scale: float,
    hand_zoom_boxes: bool,
    hand_zoom_size: int,
) -> None:
    import cv2

    Holistic, mp_drawing, pose_connections, hand_connections = load_mediapipe_rendering_tools()

    capture = cv2.VideoCapture(str(source_path))
    writer = None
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
                    writer.write(
                        render_frame(
                            frame if ok else None,
                            holistic,
                            mp_drawing,
                            pose_connections,
                            hand_connections,
                            background,
                            width,
                            height,
                            focus_padding,
                            upper_body_scale,
                            hand_zoom_boxes,
                            hand_zoom_size,
                        )
                    )
            else:
                while True:
                    ok, frame = capture.read()
                    if not ok:
                        break
                    writer.write(
                        render_frame(
                            frame,
                            holistic,
                            mp_drawing,
                            pose_connections,
                            hand_connections,
                            background,
                            width,
                            height,
                            focus_padding,
                            upper_body_scale,
                            hand_zoom_boxes,
                            hand_zoom_size,
                        )
                    )
    finally:
        capture.release()
        if writer is not None:
            writer.release()


def render_frame(
    frame_bgr: object | None,
    holistic: object,
    mp_drawing: object,
    pose_connections: object,
    hand_connections: object,
    background: str,
    width: int,
    height: int,
    focus_padding: float,
    upper_body_scale: float,
    hand_zoom_boxes: bool,
    hand_zoom_size: int,
) -> object:
    import cv2

    canvas = make_canvas(background, width, height)
    if frame_bgr is None:
        return canvas

    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    results = holistic.process(frame_rgb)
    draw_landmark_skeleton(
        canvas,
        results,
        mp_drawing,
        pose_connections,
        hand_connections,
        background,
        focus_padding=focus_padding,
        upper_body_scale=upper_body_scale,
        hand_zoom_boxes=hand_zoom_boxes,
        hand_zoom_size=hand_zoom_size,
    )
    return canvas


def draw_landmark_skeleton(
    canvas: object,
    results: object,
    mp_drawing: object,
    pose_connections: object,
    hand_connections: object,
    background: str,
    focus_padding: float = DEFAULT_FOCUS_PADDING,
    upper_body_scale: float = DEFAULT_UPPER_BODY_SCALE,
    hand_zoom_boxes: bool = False,
    hand_zoom_size: int = DEFAULT_HAND_ZOOM_SIZE,
) -> None:
    pose_color, left_color, right_color, point_color = skeleton_colors(background)
    pose_line_spec = mp_drawing.DrawingSpec(color=pose_color, thickness=1, circle_radius=1)
    pose_point_spec = mp_drawing.DrawingSpec(color=point_color, thickness=1, circle_radius=2)
    left_hand_spec = mp_drawing.DrawingSpec(color=left_color, thickness=4, circle_radius=5)
    right_hand_spec = mp_drawing.DrawingSpec(color=right_color, thickness=4, circle_radius=5)
    focus_box = build_focus_box(
        results,
        aspect_ratio=canvas.shape[1] / canvas.shape[0],
        padding=focus_padding,
        scale=upper_body_scale,
    )

    if getattr(results, "pose_landmarks", None) is not None:
        mp_drawing.draw_landmarks(
            canvas,
            transform_landmark_list(results.pose_landmarks, focus_box),
            pose_connections,
            landmark_drawing_spec=pose_point_spec,
            connection_drawing_spec=pose_line_spec,
        )
    if getattr(results, "left_hand_landmarks", None) is not None:
        mp_drawing.draw_landmarks(
            canvas,
            transform_landmark_list(results.left_hand_landmarks, focus_box),
            hand_connections,
            landmark_drawing_spec=left_hand_spec,
            connection_drawing_spec=left_hand_spec,
        )
    if getattr(results, "right_hand_landmarks", None) is not None:
        mp_drawing.draw_landmarks(
            canvas,
            transform_landmark_list(results.right_hand_landmarks, focus_box),
            hand_connections,
            landmark_drawing_spec=right_hand_spec,
            connection_drawing_spec=right_hand_spec,
        )

    if hand_zoom_boxes:
        draw_hand_zoom_boxes(
            canvas,
            results,
            mp_drawing,
            hand_connections,
            background,
            hand_zoom_size=hand_zoom_size,
        )


def build_focus_box(results: object, aspect_ratio: float, padding: float, scale: float) -> FocusBox:
    points = collect_focus_points(results)
    if not points:
        return FocusBox(left=0.0, top=0.0, width=1.0, height=max(1.0 / max(aspect_ratio, 1e-6), 1.0))

    min_x = min(point[0] for point in points)
    max_x = max(point[0] for point in points)
    min_y = min(point[1] for point in points)
    max_y = max(point[1] for point in points)
    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2
    core_width = max(max_x - min_x, 0.12)
    core_height = max(max_y - min_y, 0.12)

    padded_scale = max(1.02, (1 + (2 * padding)) / max(scale, 1e-6))
    box_width = max(core_width * padded_scale, core_width * 1.08)
    box_height = max(core_height * padded_scale, core_height * 1.08)
    box_width = max(box_width, 0.22)
    box_height = max(box_height, 0.22)

    current_aspect = box_width / box_height
    if current_aspect < aspect_ratio:
        box_width = box_height * aspect_ratio
    else:
        box_height = box_width / aspect_ratio

    return FocusBox(
        left=center_x - (box_width / 2),
        top=center_y - (box_height / 2),
        width=box_width,
        height=box_height,
    )


def collect_focus_points(results: object) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    pose_landmarks = getattr(getattr(results, "pose_landmarks", None), "landmark", [])
    for index, landmark in enumerate(pose_landmarks):
        if index in UPPER_BODY_POSE_INDICES and landmark_is_visible(landmark):
            points.append((float(landmark.x), float(landmark.y)))

    points.extend(landmark_points(getattr(results, "left_hand_landmarks", None)))
    points.extend(landmark_points(getattr(results, "right_hand_landmarks", None)))

    if not points:
        for landmark in pose_landmarks:
            if landmark_is_visible(landmark):
                points.append((float(landmark.x), float(landmark.y)))
    return points


def landmark_points(landmark_list: object | None) -> list[tuple[float, float]]:
    if landmark_list is None:
        return []
    return [
        (float(landmark.x), float(landmark.y))
        for landmark in getattr(landmark_list, "landmark", [])
        if landmark_is_visible(landmark)
    ]


def landmark_is_visible(landmark: object) -> bool:
    if landmark_has_field(landmark, "visibility") and getattr(landmark, "visibility", 1.0) < 0.35:
        return False
    if landmark_has_field(landmark, "presence") and getattr(landmark, "presence", 1.0) < 0.35:
        return False
    return True


def landmark_has_field(landmark: object, field_name: str) -> bool:
    if not hasattr(landmark, "HasField"):
        return hasattr(landmark, field_name)
    try:
        return bool(landmark.HasField(field_name))
    except ValueError:
        return False


def transform_landmark_list(landmark_list: object, focus_box: FocusBox) -> object:
    from mediapipe.framework.formats import landmark_pb2

    transformed = landmark_pb2.NormalizedLandmarkList()
    for landmark in getattr(landmark_list, "landmark", []):
        new_landmark = transformed.landmark.add()
        new_landmark.x = (float(landmark.x) - focus_box.left) / max(focus_box.width, 1e-6)
        new_landmark.y = (float(landmark.y) - focus_box.top) / max(focus_box.height, 1e-6)
        new_landmark.z = float(getattr(landmark, "z", 0.0))
        copy_optional_landmark_field(landmark, new_landmark, "visibility")
        copy_optional_landmark_field(landmark, new_landmark, "presence")
    return transformed


def copy_optional_landmark_field(source: object, target: object, field_name: str) -> None:
    if landmark_has_field(source, field_name):
        setattr(target, field_name, float(getattr(source, field_name)))


def draw_hand_zoom_boxes(
    canvas: object,
    results: object,
    mp_drawing: object,
    hand_connections: object,
    background: str,
    hand_zoom_size: int,
) -> None:
    import cv2

    frame_height, frame_width = canvas.shape[:2]
    box_size = min(hand_zoom_size, max(80, frame_height // 3), max(80, frame_width // 3))
    if box_size <= 0:
        return

    y = max(8, (frame_height - box_size) // 2)
    left_x = 12
    right_x = max(12, frame_width - box_size - 12)
    left_hand = getattr(results, "left_hand_landmarks", None)
    right_hand = getattr(results, "right_hand_landmarks", None)

    draw_single_hand_zoom_box(
        canvas,
        left_hand,
        x=left_x,
        y=y,
        size=box_size,
        mp_drawing=mp_drawing,
        hand_connections=hand_connections,
        background=background,
        hand_color=skeleton_colors(background)[1],
    )
    draw_single_hand_zoom_box(
        canvas,
        right_hand,
        x=right_x,
        y=y,
        size=box_size,
        mp_drawing=mp_drawing,
        hand_connections=hand_connections,
        background=background,
        hand_color=skeleton_colors(background)[2],
    )


def draw_single_hand_zoom_box(
    canvas: object,
    hand_landmarks: object | None,
    x: int,
    y: int,
    size: int,
    mp_drawing: object,
    hand_connections: object,
    background: str,
    hand_color: tuple[int, int, int],
) -> None:
    import cv2

    if hand_landmarks is None:
        return

    frame_height, frame_width = canvas.shape[:2]
    x = min(max(0, x), max(0, frame_width - size))
    y = min(max(0, y), max(0, frame_height - size))
    fill_color = (18, 18, 18) if background == "black" else (238, 238, 238)
    border_color = (120, 120, 120) if background == "black" else (90, 90, 90)
    cv2.rectangle(canvas, (x, y), (x + size, y + size), fill_color, thickness=-1)
    cv2.rectangle(canvas, (x, y), (x + size, y + size), border_color, thickness=2)

    roi = canvas[y + 4 : y + size - 4, x + 4 : x + size - 4]
    if roi.size == 0:
        return

    hand_box = build_landmark_focus_box(hand_landmarks, aspect_ratio=1.0, padding=0.24, scale=1.0)
    transformed_hand = transform_landmark_list(hand_landmarks, hand_box)
    hand_spec = mp_drawing.DrawingSpec(color=hand_color, thickness=3, circle_radius=4)
    mp_drawing.draw_landmarks(
        roi,
        transformed_hand,
        hand_connections,
        landmark_drawing_spec=hand_spec,
        connection_drawing_spec=hand_spec,
    )


def build_landmark_focus_box(
    landmark_list: object,
    aspect_ratio: float,
    padding: float,
    scale: float,
) -> FocusBox:
    points = landmark_points(landmark_list)
    if not points:
        return FocusBox(left=0.0, top=0.0, width=1.0, height=1.0)

    min_x = min(point[0] for point in points)
    max_x = max(point[0] for point in points)
    min_y = min(point[1] for point in points)
    max_y = max(point[1] for point in points)
    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2
    core_width = max(max_x - min_x, 0.04)
    core_height = max(max_y - min_y, 0.04)
    padded_scale = max(1.02, (1 + (2 * padding)) / max(scale, 1e-6))
    box_width = max(core_width * padded_scale, core_width * 1.08)
    box_height = max(core_height * padded_scale, core_height * 1.08)

    if box_width / box_height < aspect_ratio:
        box_width = box_height * aspect_ratio
    else:
        box_height = box_width / aspect_ratio

    return FocusBox(
        left=center_x - (box_width / 2),
        top=center_y - (box_height / 2),
        width=box_width,
        height=box_height,
    )


def make_canvas(background: str, width: int, height: int) -> object:
    import numpy as np

    value = 255 if background == "white" else 0
    return np.full((height, width, 3), value, dtype=np.uint8)


def skeleton_colors(background: str) -> tuple[tuple[int, int, int], ...]:
    if background == "white":
        return (70, 70, 70), (20, 120, 20), (150, 80, 20), (20, 20, 20)
    return (210, 210, 210), (70, 230, 120), (80, 180, 255), (245, 245, 245)


def load_mediapipe_rendering_tools() -> tuple[object, object, object, object]:
    try:
        from mediapipe.python.solutions import drawing_utils as mp_drawing
        from mediapipe.python.solutions.hands import HAND_CONNECTIONS
        from mediapipe.python.solutions.holistic import POSE_CONNECTIONS, Holistic

        return Holistic, mp_drawing, POSE_CONNECTIONS, HAND_CONNECTIONS
    except Exception:
        try:
            import mediapipe as mp

            return (
                mp.solutions.holistic.Holistic,
                mp.solutions.drawing_utils,
                mp.solutions.holistic.POSE_CONNECTIONS,
                mp.solutions.hands.HAND_CONNECTIONS,
            )
        except Exception as fallback_error:
            raise RuntimeError(
                "Could not import MediaPipe rendering tools. Install a compatible mediapipe version "
                "with Holistic, Hands connections, and drawing_utils support."
            ) from fallback_error


def write_avatar_dictionary(
    dictionary_path: Path,
    avatar_dictionary_path: Path,
    rendered_jobs: list[SkeletonRenderJob],
) -> None:
    dictionary = load_dictionary(dictionary_path)
    if not dictionary:
        dictionary = {
            job.gloss: {"gloss": job.gloss, "avatar_clip_path": to_project_relative_path(job.output_path)}
            for job in rendered_jobs
        }
    else:
        add_avatar_paths_to_dictionary(dictionary, rendered_jobs)

    avatar_dictionary_path.parent.mkdir(parents=True, exist_ok=True)
    avatar_dictionary_path.write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def add_avatar_paths_to_dictionary(dictionary: dict[str, object], rendered_jobs: list[SkeletonRenderJob]) -> None:
    source_to_avatar = {
        resolve_path(job.source_path): to_project_relative_path(job.output_path) for job in rendered_jobs
    }
    gloss_to_avatar = {job.gloss: to_project_relative_path(job.output_path) for job in rendered_jobs}

    for value in dictionary.values():
        if not isinstance(value, dict):
            continue

        avatar_clip_path = None
        for gloss in extract_glosses(value):
            avatar_clip_path = gloss_to_avatar.get(gloss)
            if avatar_clip_path:
                break

        if avatar_clip_path is None:
            raw_clip_path = value.get("clip_path") or value.get("clip")
            if raw_clip_path:
                avatar_clip_path = source_to_avatar.get(resolve_project_path(str(raw_clip_path)))

        if avatar_clip_path:
            value["avatar_clip_path"] = avatar_clip_path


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
