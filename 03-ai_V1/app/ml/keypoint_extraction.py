from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, Sequence

import numpy as np


DEFAULT_MAX_FRAMES = 40
POSE_LANDMARKS = 33
HAND_LANDMARKS = 21
POSE_VALUES = 4
HAND_VALUES = 3
POSE_FEATURES = POSE_LANDMARKS * POSE_VALUES
HAND_FEATURES = HAND_LANDMARKS * HAND_VALUES
KEYPOINT_FEATURE_DIM = POSE_FEATURES + (2 * HAND_FEATURES)
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


@dataclass(frozen=True)
class KeypointExtractionResult:
    keypoints: np.ndarray
    quality: dict[str, int | float]


class FrameKeypointExtractor(Protocol):
    def extract_frame_keypoints(self, frame_bgr: object) -> np.ndarray:
        ...


def is_video_path(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS


def is_frame_dir(path: Path) -> bool:
    return path.is_dir() and any(child.is_file() and child.suffix.lower() in IMAGE_EXTENSIONS for child in path.iterdir())


def sorted_frame_paths(frame_dir: Path) -> list[Path]:
    return sorted(
        (path for path in frame_dir.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS),
        key=lambda path: path.name,
    )


def sampled_indices(length: int, max_frames: int = DEFAULT_MAX_FRAMES) -> list[int]:
    if max_frames <= 0:
        return []
    if length <= 1:
        return [0] * max_frames
    if max_frames == 1:
        return [length // 2]
    last_index = length - 1
    return [round(index * last_index / (max_frames - 1)) for index in range(max_frames)]


def sample_or_pad_sequence(
    sequence: Sequence[Sequence[float]] | np.ndarray,
    max_frames: int = DEFAULT_MAX_FRAMES,
    feature_dim: int = KEYPOINT_FEATURE_DIM,
) -> np.ndarray:
    array = np.asarray(sequence, dtype=np.float32)
    if array.size == 0:
        return np.zeros((max_frames, feature_dim), dtype=np.float32)
    if array.ndim == 1:
        array = array.reshape(1, -1)

    fixed = np.zeros((max_frames, feature_dim), dtype=np.float32)
    if len(array) >= max_frames:
        selected = array[sampled_indices(len(array), max_frames)]
    else:
        selected = array

    frames_to_copy = min(len(selected), max_frames)
    features_to_copy = min(selected.shape[1], feature_dim)
    fixed[:frames_to_copy, :features_to_copy] = selected[:frames_to_copy, :features_to_copy]
    return fixed


class MediaPipeHolisticKeypointExtractor:
    def __init__(self) -> None:
        self._cv2 = None
        self._holistic = None

    def __enter__(self) -> "MediaPipeHolisticKeypointExtractor":
        import cv2

        Holistic = _load_mediapipe_holistic_class()
        self._cv2 = cv2
        self._holistic = Holistic(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            enable_segmentation=False,
            refine_face_landmarks=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        if self._holistic is not None:
            self._holistic.close()

    def extract_frame_keypoints(self, frame_bgr: object) -> np.ndarray:
        if self._cv2 is None or self._holistic is None:
            raise RuntimeError("MediaPipeHolisticKeypointExtractor must be used as a context manager.")
        frame_rgb = self._cv2.cvtColor(frame_bgr, self._cv2.COLOR_BGR2RGB)
        results = self._holistic.process(frame_rgb)
        return holistic_results_to_keypoints(results)


def _load_mediapipe_holistic_class() -> type:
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
                "that provides mediapipe.python.solutions.holistic.Holistic or mp.solutions.holistic.Holistic."
            ) from fallback_error


def holistic_results_to_keypoints(results: object) -> np.ndarray:
    pose = _landmarks_to_values(
        getattr(results, "pose_landmarks", None),
        count=POSE_LANDMARKS,
        values=("x", "y", "z", "visibility"),
    )
    left_hand = _landmarks_to_values(
        getattr(results, "left_hand_landmarks", None),
        count=HAND_LANDMARKS,
        values=("x", "y", "z"),
    )
    right_hand = _landmarks_to_values(
        getattr(results, "right_hand_landmarks", None),
        count=HAND_LANDMARKS,
        values=("x", "y", "z"),
    )
    return np.asarray([*pose, *left_hand, *right_hand], dtype=np.float32)


def _landmarks_to_values(landmarks: object, count: int, values: tuple[str, ...]) -> list[float]:
    if landmarks is None:
        return [0.0] * count * len(values)

    output: list[float] = []
    landmark_items = list(getattr(landmarks, "landmark", []))[:count]
    for landmark in landmark_items:
        for value_name in values:
            output.append(float(getattr(landmark, value_name, 0.0)))
    output.extend([0.0] * (count * len(values) - len(output)))
    return output[: count * len(values)]


def extract_keypoints_from_sample(
    sample_path: Path,
    max_frames: int = DEFAULT_MAX_FRAMES,
    extractor: FrameKeypointExtractor | None = None,
) -> np.ndarray:
    return extract_keypoints_with_quality_from_sample(
        sample_path,
        max_frames=max_frames,
        extractor=extractor,
    ).keypoints


def extract_keypoints_with_quality_from_sample(
    sample_path: Path,
    max_frames: int = DEFAULT_MAX_FRAMES,
    extractor: FrameKeypointExtractor | None = None,
) -> KeypointExtractionResult:
    if is_video_path(sample_path):
        return extract_keypoints_with_quality_from_video(sample_path, max_frames=max_frames, extractor=extractor)
    if sample_path.is_dir():
        return extract_keypoints_with_quality_from_frame_dir(sample_path, max_frames=max_frames, extractor=extractor)
    raise ValueError(f"Unsupported sample path: {sample_path}")


def extract_keypoints_from_video(
    video_path: Path,
    max_frames: int = DEFAULT_MAX_FRAMES,
    extractor: FrameKeypointExtractor | None = None,
) -> np.ndarray:
    return extract_keypoints_with_quality_from_video(
        video_path,
        max_frames=max_frames,
        extractor=extractor,
    ).keypoints


def extract_keypoints_with_quality_from_video(
    video_path: Path,
    max_frames: int = DEFAULT_MAX_FRAMES,
    extractor: FrameKeypointExtractor | None = None,
) -> KeypointExtractionResult:
    import cv2

    owns_extractor = extractor is None
    context = MediaPipeHolisticKeypointExtractor() if extractor is None else None
    active_extractor = extractor
    if context is not None:
        active_extractor = context.__enter__()

    capture = cv2.VideoCapture(str(video_path))
    frame_keypoints: list[np.ndarray] = []
    frames_read = 0
    try:
        if not capture.isOpened():
            raise ValueError(f"Could not open video: {video_path}")
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if frame_count > 0:
            for frame_index in sampled_indices(frame_count, max_frames):
                capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                ok, frame = capture.read()
                if ok and active_extractor is not None:
                    frames_read += 1
                    frame_keypoints.append(active_extractor.extract_frame_keypoints(frame))
        else:
            while len(frame_keypoints) < max_frames:
                ok, frame = capture.read()
                if not ok:
                    break
                if active_extractor is not None:
                    frames_read += 1
                    frame_keypoints.append(active_extractor.extract_frame_keypoints(frame))
    finally:
        capture.release()
        if owns_extractor and context is not None:
            context.__exit__(None, None, None)

    keypoints = sample_or_pad_sequence(frame_keypoints, max_frames=max_frames)
    return KeypointExtractionResult(
        keypoints=keypoints,
        quality=build_keypoint_quality_report(frame_keypoints, keypoints, frames_read=frames_read),
    )


def extract_keypoints_from_frame_dir(
    frame_dir: Path,
    max_frames: int = DEFAULT_MAX_FRAMES,
    extractor: FrameKeypointExtractor | None = None,
) -> np.ndarray:
    return extract_keypoints_with_quality_from_frame_dir(
        frame_dir,
        max_frames=max_frames,
        extractor=extractor,
    ).keypoints


def extract_keypoints_with_quality_from_frame_dir(
    frame_dir: Path,
    max_frames: int = DEFAULT_MAX_FRAMES,
    extractor: FrameKeypointExtractor | None = None,
) -> KeypointExtractionResult:
    import cv2

    frame_paths = sorted_frame_paths(frame_dir)
    if not frame_paths:
        raise ValueError(f"No frame images found in {frame_dir}")

    selected_paths = [frame_paths[index] for index in sampled_indices(len(frame_paths), min(max_frames, len(frame_paths)))]
    owns_extractor = extractor is None
    context = MediaPipeHolisticKeypointExtractor() if extractor is None else None
    active_extractor = extractor
    if context is not None:
        active_extractor = context.__enter__()

    frame_keypoints: list[np.ndarray] = []
    frames_read = 0
    try:
        for frame_path in selected_paths:
            frame = cv2.imread(str(frame_path))
            if frame is not None and active_extractor is not None:
                frames_read += 1
                frame_keypoints.append(active_extractor.extract_frame_keypoints(frame))
    finally:
        if owns_extractor and context is not None:
            context.__exit__(None, None, None)

    keypoints = sample_or_pad_sequence(frame_keypoints, max_frames=max_frames)
    return KeypointExtractionResult(
        keypoints=keypoints,
        quality=build_keypoint_quality_report(frame_keypoints, keypoints, frames_read=frames_read),
    )


def build_keypoint_quality_report(
    frame_keypoints: Sequence[Sequence[float]] | np.ndarray,
    fixed_keypoints: np.ndarray,
    frames_read: int,
) -> dict[str, int | float]:
    raw = np.asarray(frame_keypoints, dtype=np.float32)
    if raw.size == 0:
        raw = np.zeros((0, KEYPOINT_FEATURE_DIM), dtype=np.float32)
    if raw.ndim == 1:
        raw = raw.reshape(1, -1)

    frames_used = int(len(raw))
    frames_with_left_hand = _count_frames_with_signal(raw, POSE_FEATURES, POSE_FEATURES + HAND_FEATURES)
    frames_with_right_hand = _count_frames_with_signal(
        raw,
        POSE_FEATURES + HAND_FEATURES,
        POSE_FEATURES + (2 * HAND_FEATURES),
    )
    frames_with_any_hand = int(
        sum(
            _row_has_signal(row, POSE_FEATURES, POSE_FEATURES + HAND_FEATURES)
            or _row_has_signal(row, POSE_FEATURES + HAND_FEATURES, POSE_FEATURES + (2 * HAND_FEATURES))
            for row in raw
        )
    )
    frames_with_pose = _count_frames_with_signal(raw, 0, POSE_FEATURES)
    denominator = max(frames_used, 1)
    fixed = np.asarray(fixed_keypoints, dtype=np.float32)

    return {
        "frames_read": int(frames_read),
        "frames_used": frames_used,
        "frames_with_any_hand": frames_with_any_hand,
        "frames_with_left_hand": frames_with_left_hand,
        "frames_with_right_hand": frames_with_right_hand,
        "hand_detection_ratio": float(frames_with_any_hand / denominator),
        "pose_detection_ratio": float(frames_with_pose / denominator),
        "nonzero_feature_ratio": float(np.count_nonzero(fixed) / fixed.size) if fixed.size else 0.0,
        "feature_variance": float(np.var(fixed)) if fixed.size else 0.0,
    }


def _count_frames_with_signal(array: np.ndarray, start: int, end: int) -> int:
    return int(sum(_row_has_signal(row, start, end) for row in array))


def _row_has_signal(row: np.ndarray, start: int, end: int) -> bool:
    return bool(np.any(np.abs(row[start:end]) > 1e-8))
