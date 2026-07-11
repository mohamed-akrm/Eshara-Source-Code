from __future__ import annotations

import csv
import json
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol, Sequence


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SIGN_DATASET_DIR = ROOT_DIR / "data" / "sign_dataset"
DEFAULT_SIGN_FEATURES_DIR = ROOT_DIR / "data" / "sign_features"
DEFAULT_CLASS_MAP_PATH = ROOT_DIR / "data" / "sign_class_map.csv"
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".webm", ".mkv"}
SAMPLE_FRAMES = 30
MAX_HANDS = 2
HAND_LANDMARKS = 21
LANDMARK_VALUES = 3
FRAME_FEATURE_LENGTH = MAX_HANDS * HAND_LANDMARKS * LANDMARK_VALUES
FEATURE_VECTOR_LENGTH = SAMPLE_FRAMES * FRAME_FEATURE_LENGTH


@dataclass(frozen=True)
class VideoSample:
    video_path: Path
    class_name: str


@dataclass(frozen=True)
class ClassMetadata:
    class_name: str
    arabic_text: str | None
    gloss: str


class FrameLandmarkExtractor(Protocol):
    def extract_frame_features(self, frame_bgr: object) -> list[float]:
        ...


def discover_dataset_videos(dataset_dir: Path = DEFAULT_SIGN_DATASET_DIR) -> list[VideoSample]:
    if not dataset_dir.exists():
        return []

    samples: list[VideoSample] = []
    for class_dir in sorted((path for path in dataset_dir.iterdir() if path.is_dir()), key=lambda path: path.name):
        for video_path in sorted(class_dir.iterdir(), key=lambda path: path.name):
            if video_path.is_file() and video_path.suffix.lower() in VIDEO_EXTENSIONS:
                samples.append(VideoSample(video_path=video_path, class_name=class_dir.name))
    return samples


def load_class_map(class_map_path: Path = DEFAULT_CLASS_MAP_PATH) -> dict[str, ClassMetadata]:
    if not class_map_path.exists():
        return {}

    with class_map_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required_columns = {"folder_name", "arabic", "gloss"}
        if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
            raise ValueError("Class map CSV must contain folder_name, arabic, and gloss columns.")

        mapping: dict[str, ClassMetadata] = {}
        for row in reader:
            folder_name = (row.get("folder_name") or "").strip()
            if not folder_name:
                continue
            arabic_text = (row.get("arabic") or "").strip() or folder_name
            gloss = (row.get("gloss") or "").strip() or folder_name
            mapping[folder_name] = ClassMetadata(
                class_name=folder_name,
                arabic_text=arabic_text,
                gloss=gloss,
            )
        return mapping


def load_label_metadata(label_map_path: Path) -> dict[str, ClassMetadata]:
    if not label_map_path.exists():
        return {}

    data = json.loads(label_map_path.read_text(encoding="utf-8"))
    classes = data.get("classes", [])
    metadata: dict[str, ClassMetadata] = {}
    for item in classes:
        class_name = str(item["class_name"])
        metadata[class_name] = ClassMetadata(
            class_name=class_name,
            arabic_text=str(item.get("arabic_text") or class_name),
            gloss=str(item.get("gloss") or class_name),
        )
    return metadata


def resolve_class_metadata(
    class_name: str,
    class_map: dict[str, ClassMetadata] | None = None,
    label_metadata: dict[str, ClassMetadata] | None = None,
) -> ClassMetadata:
    if class_map and class_name in class_map:
        return class_map[class_name]
    if label_metadata and class_name in label_metadata:
        return label_metadata[class_name]
    return ClassMetadata(class_name=class_name, arabic_text=class_name, gloss=class_name)


def build_fixed_feature_vector(
    frame_features: Sequence[Sequence[float]],
    sample_frames: int = SAMPLE_FRAMES,
    frame_feature_length: int = FRAME_FEATURE_LENGTH,
) -> list[float]:
    vector: list[float] = []
    for frame_index in range(sample_frames):
        if frame_index < len(frame_features):
            current = list(frame_features[frame_index])[:frame_feature_length]
            current.extend([0.0] * (frame_feature_length - len(current)))
            vector.extend(current)
        else:
            vector.extend([0.0] * frame_feature_length)
    return vector


def sampled_frame_indices(frame_count: int, sample_frames: int = SAMPLE_FRAMES) -> list[int]:
    if sample_frames <= 0:
        return []
    if frame_count <= 1:
        return [0] * sample_frames
    last_index = frame_count - 1
    if sample_frames == 1:
        return [last_index // 2]
    return [round(index * last_index / (sample_frames - 1)) for index in range(sample_frames)]


class MediaPipeHandsExtractor:
    def __init__(self, max_hands: int = MAX_HANDS) -> None:
        self.max_hands = max_hands
        self._hands = None
        self._cv2 = None

    def __enter__(self) -> "MediaPipeHandsExtractor":
        import cv2

        Hands = _load_mediapipe_hands_class()
        self._cv2 = cv2
        self._hands = Hands(
            static_image_mode=False,
            max_num_hands=self.max_hands,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        if self._hands is not None:
            self._hands.close()

    def extract_frame_features(self, frame_bgr: object) -> list[float]:
        if self._hands is None or self._cv2 is None:
            raise RuntimeError("MediaPipeHandsExtractor must be used as a context manager.")

        frame_rgb = self._cv2.cvtColor(frame_bgr, self._cv2.COLOR_BGR2RGB)
        results = self._hands.process(frame_rgb)
        return _hands_result_to_features(results)


def _load_mediapipe_hands_class() -> type:
    try:
        from mediapipe.python.solutions.hands import Hands

        return Hands
    except Exception as direct_import_error:
        try:
            import mediapipe as mp

            Hands = mp.solutions.hands.Hands
            return Hands
        except Exception as fallback_error:
            raise RuntimeError(
                "Could not import MediaPipe Hands. The installed mediapipe package is missing "
                "both mediapipe.python.solutions.hands.Hands and mp.solutions.hands.Hands. "
                "Install a compatible mediapipe version, then rerun feature extraction."
            ) from fallback_error


def _hands_result_to_features(results: object) -> list[float]:
    hand_slots = [[0.0] * (HAND_LANDMARKS * LANDMARK_VALUES) for _ in range(MAX_HANDS)]
    used_slots: set[int] = set()
    hands = getattr(results, "multi_hand_landmarks", None) or []
    handedness = getattr(results, "multi_handedness", None) or []

    for hand_index, hand_landmarks in enumerate(hands[:MAX_HANDS]):
        slot = _slot_for_hand(hand_index, handedness, used_slots)
        used_slots.add(slot)
        values: list[float] = []
        for landmark in hand_landmarks.landmark[:HAND_LANDMARKS]:
            values.extend([float(landmark.x), float(landmark.y), float(landmark.z)])
        values.extend([0.0] * (HAND_LANDMARKS * LANDMARK_VALUES - len(values)))
        hand_slots[slot] = values[: HAND_LANDMARKS * LANDMARK_VALUES]

    return [value for hand in hand_slots for value in hand]


def _slot_for_hand(hand_index: int, handedness: object, used_slots: set[int]) -> int:
    if hand_index < len(handedness):
        classifications = getattr(handedness[hand_index], "classification", [])
        if classifications:
            label = getattr(classifications[0], "label", "")
            preferred_slot = 0 if label == "Left" else 1 if label == "Right" else None
            if preferred_slot is not None and preferred_slot not in used_slots:
                return preferred_slot

    for slot in range(MAX_HANDS):
        if slot not in used_slots:
            return slot
    return min(hand_index, MAX_HANDS - 1)


def extract_video_feature_vector(
    video_path: Path,
    sample_frames: int = SAMPLE_FRAMES,
    extractor: FrameLandmarkExtractor | None = None,
) -> list[float]:
    import cv2

    owns_extractor = extractor is None
    context = MediaPipeHandsExtractor() if extractor is None else None
    active_extractor = extractor
    if context is not None:
        active_extractor = context.__enter__()

    capture = cv2.VideoCapture(str(video_path))
    frame_features: list[list[float]] = []
    try:
        if not capture.isOpened():
            raise ValueError(f"Could not open video: {video_path}")

        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if frame_count > 0:
            for frame_index in sampled_frame_indices(frame_count, sample_frames):
                capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                ok, frame = capture.read()
                if ok and active_extractor is not None:
                    frame_features.append(active_extractor.extract_frame_features(frame))
                else:
                    frame_features.append([0.0] * FRAME_FEATURE_LENGTH)
        else:
            while len(frame_features) < sample_frames:
                ok, frame = capture.read()
                if not ok:
                    break
                if active_extractor is not None:
                    frame_features.append(active_extractor.extract_frame_features(frame))
    finally:
        capture.release()
        if owns_extractor and context is not None:
            context.__exit__(None, None, None)

    return build_fixed_feature_vector(frame_features, sample_frames=sample_frames)


def extract_dataset_features(
    dataset_dir: Path = DEFAULT_SIGN_DATASET_DIR,
    output_dir: Path = DEFAULT_SIGN_FEATURES_DIR,
    video_feature_extractor: Callable[..., list[float]] | None = None,
    hands_extractor_factory: Callable[[], AbstractContextManager[FrameLandmarkExtractor]] | None = None,
) -> dict[str, object]:
    samples = discover_dataset_videos(dataset_dir)
    if not samples:
        raise ValueError(f"No sign videos found under {dataset_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)
    feature_rows: list[list[float]] = []
    label_rows: list[dict[str, str]] = []
    skipped_rows: list[dict[str, str]] = []
    video_feature_extractor = video_feature_extractor or extract_video_feature_vector
    hands_extractor_factory = hands_extractor_factory or MediaPipeHandsExtractor

    with hands_extractor_factory() as extractor:
        for sample in samples:
            try:
                feature_rows.append(video_feature_extractor(sample.video_path, extractor=extractor))
            except Exception as exc:
                error = str(exc)
                print(f"skipped {sample.video_path} because {error}")
                skipped_rows.append(
                    {
                        "video_path": str(sample.video_path),
                        "class_name": sample.class_name,
                        "error": error,
                    }
                )
                continue

            label_rows.append({"video_path": str(sample.video_path), "class_name": sample.class_name})
            print(f"extracted {sample.video_path}")

    _write_features_csv(output_dir / "features.csv", feature_rows)
    _write_dict_rows_csv(output_dir / "labels.csv", ["video_path", "class_name"], label_rows)
    _write_dict_rows_csv(output_dir / "skipped_videos.csv", ["video_path", "class_name", "error"], skipped_rows)

    class_names = sorted({row["class_name"] for row in label_rows})
    (output_dir / "class_names.json").write_text(
        json.dumps(class_names, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("feature extraction summary")
    print(f"total videos found: {len(samples)}")
    print(f"successfully extracted: {len(feature_rows)}")
    print(f"skipped videos: {len(skipped_rows)}")
    print(f"number of classes: {len(class_names)}")

    if not feature_rows:
        raise ValueError(f"No videos were successfully extracted. See {output_dir / 'skipped_videos.csv'} for errors.")

    return {
        "num_classes": len(class_names),
        "total_videos": len(samples),
        "successful_videos": len(feature_rows),
        "skipped_videos": len(skipped_rows),
        "feature_length": FEATURE_VECTOR_LENGTH,
        "output_dir": str(output_dir),
        "skipped_videos_path": str(output_dir / "skipped_videos.csv"),
    }


def _write_features_csv(output_path: Path, feature_rows: Sequence[Sequence[float]]) -> None:
    feature_columns = [f"f_{index:04d}" for index in range(FEATURE_VECTOR_LENGTH)]
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(feature_columns)
        for row in feature_rows:
            current = list(row)[:FEATURE_VECTOR_LENGTH]
            current.extend([0.0] * (FEATURE_VECTOR_LENGTH - len(current)))
            writer.writerow(current)


def _write_dict_rows_csv(output_path: Path, fieldnames: list[str], rows: Sequence[dict[str, str]]) -> None:
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
