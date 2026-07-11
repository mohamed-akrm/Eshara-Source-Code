import csv
import json
import sys
import types
from pathlib import Path

import pytest

import app.services.sign_features as sign_features
from app.services.sign_features import (
    FEATURE_VECTOR_LENGTH,
    FRAME_FEATURE_LENGTH,
    _load_mediapipe_hands_class,
    build_fixed_feature_vector,
    discover_dataset_videos,
    load_class_map,
)


def test_discover_dataset_videos_uses_folder_names_as_classes(tmp_path: Path) -> None:
    dataset_dir = tmp_path / "sign_dataset"
    first_class = dataset_dir / "class with space"
    second_class = dataset_dir / "class_two"
    first_class.mkdir(parents=True)
    second_class.mkdir(parents=True)
    (first_class / "video1.mp4").write_bytes(b"")
    (first_class / "video2.mov").write_bytes(b"")
    (second_class / "video3.avi").write_bytes(b"")
    (second_class / "ignore.txt").write_text("not a video", encoding="utf-8")

    samples = discover_dataset_videos(dataset_dir)

    assert [(sample.video_path.name, sample.class_name) for sample in samples] == [
        ("video1.mp4", "class with space"),
        ("video2.mov", "class with space"),
        ("video3.avi", "class_two"),
    ]


def test_load_class_map_preserves_folder_names_and_mapped_labels(tmp_path: Path) -> None:
    class_map_path = tmp_path / "sign_class_map.csv"
    class_map_path.write_text(
        "folder_name,arabic,gloss\nclass with space,نص عربي,GLOSS_VALUE\n",
        encoding="utf-8",
    )

    mapping = load_class_map(class_map_path)

    assert mapping["class with space"].class_name == "class with space"
    assert mapping["class with space"].arabic_text == "نص عربي"
    assert mapping["class with space"].gloss == "GLOSS_VALUE"


def test_feature_vector_has_stable_fixed_length_with_missing_frames() -> None:
    first_frame = [1.0] * FRAME_FEATURE_LENGTH

    vector = build_fixed_feature_vector([first_frame])

    assert len(vector) == FEATURE_VECTOR_LENGTH
    assert vector[:FRAME_FEATURE_LENGTH] == first_frame
    assert set(vector[FRAME_FEATURE_LENGTH:]) == {0.0}


def test_load_mediapipe_hands_class_falls_back_to_mp_solutions(monkeypatch) -> None:
    class FakeHands:
        pass

    for module_name in list(sys.modules):
        if module_name.startswith("mediapipe."):
            monkeypatch.delitem(sys.modules, module_name, raising=False)

    fake_mediapipe = types.ModuleType("mediapipe")
    fake_mediapipe.solutions = types.SimpleNamespace(
        hands=types.SimpleNamespace(Hands=FakeHands),
    )
    monkeypatch.setitem(sys.modules, "mediapipe", fake_mediapipe)

    assert _load_mediapipe_hands_class() is FakeHands


def test_load_mediapipe_hands_class_raises_clear_error_for_incompatible_package(monkeypatch) -> None:
    for module_name in list(sys.modules):
        if module_name.startswith("mediapipe."):
            monkeypatch.delitem(sys.modules, module_name, raising=False)

    monkeypatch.setitem(sys.modules, "mediapipe", types.ModuleType("mediapipe"))

    with pytest.raises(RuntimeError, match="Could not import MediaPipe Hands"):
        _load_mediapipe_hands_class()


def test_extract_dataset_features_skips_unreadable_videos(monkeypatch, tmp_path: Path, capsys) -> None:
    dataset_dir = tmp_path / "sign_dataset"
    class_dir = dataset_dir / "source class"
    class_dir.mkdir(parents=True)
    good_video = class_dir / "good.mp4"
    bad_video = class_dir / "bad.mp4"
    good_video.write_bytes(b"good")
    bad_video.write_bytes(b"bad")

    class FakeHandsContext:
        def __enter__(self):
            return object()

        def __exit__(self, exc_type, exc_value, traceback):
            return None

    def fake_extract_video_feature_vector(video_path: Path, extractor: object) -> list[float]:
        if video_path.name == "bad.mp4":
            raise ValueError("broken video")
        return [1.0] * FEATURE_VECTOR_LENGTH

    monkeypatch.setattr(sign_features, "MediaPipeHandsExtractor", FakeHandsContext)
    monkeypatch.setattr(sign_features, "extract_video_feature_vector", fake_extract_video_feature_vector)

    output_dir = tmp_path / "sign_features"
    summary = sign_features.extract_dataset_features(dataset_dir=dataset_dir, output_dir=output_dir)

    captured = capsys.readouterr()
    assert f"skipped {bad_video} because broken video" in captured.out
    assert "total videos found: 2" in captured.out
    assert "successfully extracted: 1" in captured.out
    assert "skipped videos: 1" in captured.out
    assert "number of classes: 1" in captured.out
    assert summary["total_videos"] == 2
    assert summary["successful_videos"] == 1
    assert summary["skipped_videos"] == 1
    assert summary["num_classes"] == 1

    with (output_dir / "labels.csv").open("r", encoding="utf-8", newline="") as file:
        label_rows = list(csv.DictReader(file))
    assert label_rows == [{"video_path": str(good_video), "class_name": "source class"}]

    with (output_dir / "skipped_videos.csv").open("r", encoding="utf-8", newline="") as file:
        skipped_rows = list(csv.DictReader(file))
    assert skipped_rows == [
        {
            "video_path": str(bad_video),
            "class_name": "source class",
            "error": "broken video",
        }
    ]

    with (output_dir / "class_names.json").open("r", encoding="utf-8") as file:
        assert json.load(file) == ["source class"]
