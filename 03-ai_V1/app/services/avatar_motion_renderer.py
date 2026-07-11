from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
DEFAULT_FPS = 30
UPPER_BODY_POSE_INDICES = {0, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24}


class AvatarMotionRenderer:
    """MediaPipe Motion Avatar Rendering from precomputed landmark JSON assets."""

    def __init__(
        self,
        width: int = DEFAULT_WIDTH,
        height: int = DEFAULT_HEIGHT,
        fps: int = DEFAULT_FPS,
        background: str = "black",
        hand_zoom_boxes: bool = True,
    ) -> None:
        self.width = width
        self.height = height
        self.fps = fps
        self.background = background
        self.hand_zoom_boxes = hand_zoom_boxes

    def render_sequence(self, motion_paths: Sequence[Path], output_path: Path) -> None:
        import cv2

        if not motion_paths:
            raise ValueError("At least one avatar motion asset is required.")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        first_motion = load_motion_asset(motion_paths[0])
        fps = int(first_motion.get("fps") or self.fps)
        writer = cv2.VideoWriter(
            str(output_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            float(fps),
            (self.width, self.height),
        )
        if not writer.isOpened():
            raise ValueError(f"Could not create avatar motion video: {output_path}")

        try:
            self._write_motion(writer, first_motion)
            for motion_path in motion_paths[1:]:
                self._write_motion(writer, load_motion_asset(motion_path))
        finally:
            writer.release()

    def _write_motion(self, writer: object, motion: dict[str, Any]) -> None:
        frames = motion.get("frames") or []
        if not isinstance(frames, list):
            raise ValueError("Avatar motion asset must contain a frames list.")
        for frame in frames:
            if isinstance(frame, dict):
                writer.write(self.render_frame(frame))

    def render_frame(self, frame: dict[str, Any]) -> object:
        import cv2
        import numpy as np

        canvas = make_canvas(self.background, self.width, self.height)
        focus_box = build_focus_box(frame, self.width / self.height)
        colors = skeleton_colors(self.background)

        pose = normalize_landmark_values(frame.get("pose"), expected_values=4)
        left_hand = normalize_landmark_values(frame.get("left_hand"), expected_values=3)
        right_hand = normalize_landmark_values(frame.get("right_hand"), expected_values=3)

        pose_points = transformed_points(pose, focus_box, self.width, self.height, min_visibility=0.25)
        left_points = transformed_points(left_hand, focus_box, self.width, self.height)
        right_points = transformed_points(right_hand, focus_box, self.width, self.height)

        pose_connections, hand_connections = load_mediapipe_connections()
        draw_connections(canvas, pose_points, pose_connections, colors["pose"], thickness=1)
        draw_connections(canvas, left_points, hand_connections, colors["left_hand"], thickness=4)
        draw_connections(canvas, right_points, hand_connections, colors["right_hand"], thickness=4)
        draw_points(canvas, pose_points, colors["pose_point"], radius=2)
        draw_points(canvas, left_points, colors["left_hand"], radius=6)
        draw_points(canvas, right_points, colors["right_hand"], radius=6)

        if self.hand_zoom_boxes:
            draw_hand_panel(canvas, left_hand, x=16, hand_color=colors["left_hand"], background=self.background)
            draw_hand_panel(
                canvas,
                right_hand,
                x=max(16, self.width - min(220, self.height // 3) - 16),
                hand_color=colors["right_hand"],
                background=self.background,
            )

        return canvas


def load_motion_asset(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Avatar motion asset must be a JSON object: {path}")
    return data


def make_canvas(background: str, width: int, height: int) -> object:
    import numpy as np

    value = 255 if background == "white" else 0
    return np.full((height, width, 3), value, dtype=np.uint8)


def build_focus_box(frame: dict[str, Any], aspect_ratio: float) -> tuple[float, float, float, float]:
    points: list[tuple[float, float]] = []
    pose = normalize_landmark_values(frame.get("pose"), expected_values=4)
    for index, values in enumerate(pose):
        if index in UPPER_BODY_POSE_INDICES and landmark_has_signal(values, min_visibility=0.25):
            points.append((values[0], values[1]))

    for values in normalize_landmark_values(frame.get("left_hand"), expected_values=3):
        if landmark_has_signal(values):
            points.append((values[0], values[1]))
    for values in normalize_landmark_values(frame.get("right_hand"), expected_values=3):
        if landmark_has_signal(values):
            points.append((values[0], values[1]))

    if not points:
        return (0.0, 0.0, 1.0, 1.0)

    min_x = min(point[0] for point in points)
    max_x = max(point[0] for point in points)
    min_y = min(point[1] for point in points)
    max_y = max(point[1] for point in points)
    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2
    box_width = max((max_x - min_x) * 1.34, 0.20)
    box_height = max((max_y - min_y) * 1.34, 0.20)

    if box_width / box_height < aspect_ratio:
        box_width = box_height * aspect_ratio
    else:
        box_height = box_width / aspect_ratio

    return (center_x - box_width / 2, center_y - box_height / 2, box_width, box_height)


def transformed_points(
    landmarks: list[list[float]],
    focus_box: tuple[float, float, float, float],
    width: int,
    height: int,
    min_visibility: float = 0.0,
) -> list[tuple[int, int] | None]:
    left, top, box_width, box_height = focus_box
    output: list[tuple[int, int] | None] = []
    for values in landmarks:
        if not landmark_has_signal(values, min_visibility=min_visibility):
            output.append(None)
            continue
        x = int(round(((values[0] - left) / max(box_width, 1e-6)) * width))
        y = int(round(((values[1] - top) / max(box_height, 1e-6)) * height))
        output.append((x, y))
    return output


def draw_connections(
    canvas: object,
    points: list[tuple[int, int] | None],
    connections: object,
    color: tuple[int, int, int],
    thickness: int,
) -> None:
    import cv2

    for start, end in connections:
        if start < len(points) and end < len(points) and points[start] is not None and points[end] is not None:
            cv2.line(canvas, points[start], points[end], color, thickness=thickness, lineType=cv2.LINE_AA)


def draw_points(canvas: object, points: list[tuple[int, int] | None], color: tuple[int, int, int], radius: int) -> None:
    import cv2

    for point in points:
        if point is not None:
            cv2.circle(canvas, point, radius + 1, (255, 255, 255), thickness=1, lineType=cv2.LINE_AA)
            cv2.circle(canvas, point, radius, color, thickness=-1, lineType=cv2.LINE_AA)


def draw_hand_panel(
    canvas: object,
    landmarks: list[list[float]],
    x: int,
    hand_color: tuple[int, int, int],
    background: str,
) -> None:
    import cv2

    if not any(landmark_has_signal(values) for values in landmarks):
        return

    height, width = canvas.shape[:2]
    size = min(220, max(120, height // 3))
    y = max(12, (height - size) // 2)
    x = min(max(12, x), max(12, width - size - 12))
    fill_color = (18, 18, 18) if background == "black" else (238, 238, 238)
    border_color = (120, 120, 120) if background == "black" else (90, 90, 90)
    cv2.rectangle(canvas, (x, y), (x + size, y + size), fill_color, thickness=-1)
    cv2.rectangle(canvas, (x, y), (x + size, y + size), border_color, thickness=2)

    hand_frame = {"left_hand": landmarks}
    focus_box = build_focus_box(hand_frame, aspect_ratio=1.0)
    points = transformed_points(landmarks, focus_box, size - 12, size - 12)
    shifted = [(None if point is None else (point[0] + x + 6, point[1] + y + 6)) for point in points]
    _pose_connections, hand_connections = load_mediapipe_connections()
    draw_connections(canvas, shifted, hand_connections, hand_color, thickness=3)
    draw_points(canvas, shifted, hand_color, radius=4)


def normalize_landmark_values(value: object, expected_values: int) -> list[list[float]]:
    if not isinstance(value, list):
        return []
    output: list[list[float]] = []
    for item in value:
        if not isinstance(item, list):
            continue
        numeric = [float(part) for part in item[:expected_values]]
        numeric.extend([0.0] * (expected_values - len(numeric)))
        output.append(numeric)
    return output


def landmark_has_signal(values: list[float], min_visibility: float = 0.0) -> bool:
    if len(values) >= 4 and values[3] < min_visibility:
        return False
    return len(values) >= 2 and (abs(values[0]) > 1e-8 or abs(values[1]) > 1e-8)


def skeleton_colors(background: str) -> dict[str, tuple[int, int, int]]:
    if background == "white":
        return {
            "pose": (70, 70, 70),
            "pose_point": (20, 20, 20),
            "left_hand": (20, 120, 20),
            "right_hand": (150, 80, 20),
        }
    return {
        "pose": (210, 210, 210),
        "pose_point": (245, 245, 245),
        "left_hand": (70, 230, 120),
        "right_hand": (80, 180, 255),
    }


def load_mediapipe_connections() -> tuple[object, object]:
    try:
        from mediapipe.python.solutions.hands import HAND_CONNECTIONS
        from mediapipe.python.solutions.holistic import POSE_CONNECTIONS

        return POSE_CONNECTIONS, HAND_CONNECTIONS
    except Exception:
        import mediapipe as mp

        return mp.solutions.holistic.POSE_CONNECTIONS, mp.solutions.hands.HAND_CONNECTIONS
