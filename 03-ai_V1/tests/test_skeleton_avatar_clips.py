import json
from types import SimpleNamespace
from pathlib import Path

from scripts.generate_skeleton_avatar_clips import (
    build_focus_box,
    SkeletonRenderJob,
    build_render_jobs,
    transform_landmark_list,
    write_avatar_dictionary,
)


def test_skeleton_render_jobs_name_output_by_gloss_when_dictionary_matches_clip(tmp_path: Path) -> None:
    input_dir = tmp_path / "clips"
    output_dir = tmp_path / "avatar_clips"
    input_dir.mkdir()
    output_dir.mkdir()
    source_clip = input_dir / "source_class.mp4"
    source_clip.write_bytes(b"demo")
    dictionary_path = tmp_path / "dictionary.json"
    dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)}}),
        encoding="utf-8",
    )

    jobs = build_render_jobs(input_dir, output_dir, dictionary_path)

    assert len(jobs) == 1
    assert jobs[0].gloss == "HELLO"
    assert jobs[0].output_path == output_dir / "HELLO.mp4"


def test_write_avatar_dictionary_adds_avatar_clip_path_to_matching_gloss_entries(tmp_path: Path) -> None:
    source_clip = tmp_path / "clips" / "source_class.mp4"
    avatar_clip = tmp_path / "avatar_clips" / "HELLO.mp4"
    source_clip.parent.mkdir()
    avatar_clip.parent.mkdir()
    source_clip.write_bytes(b"demo")
    avatar_clip.write_bytes(b"skeleton")
    dictionary_path = tmp_path / "dictionary.json"
    avatar_dictionary_path = tmp_path / "avatar_dictionary.json"
    dictionary_path.write_text(
        json.dumps(
            {
                "مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)},
                "HELLO": {"gloss": "HELLO", "clip_path": str(source_clip)},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    write_avatar_dictionary(
        dictionary_path=dictionary_path,
        avatar_dictionary_path=avatar_dictionary_path,
        rendered_jobs=[
            SkeletonRenderJob(source_path=source_clip, output_path=avatar_clip, gloss="HELLO"),
        ],
    )

    avatar_dictionary = json.loads(avatar_dictionary_path.read_text(encoding="utf-8"))
    assert avatar_dictionary["مرحبا"]["avatar_clip_path"].endswith("HELLO.mp4")
    assert avatar_dictionary["HELLO"]["avatar_clip_path"].endswith("HELLO.mp4")
    assert avatar_dictionary["مرحبا"]["clip_path"] == str(source_clip)


def test_focus_box_centers_detected_upper_body_and_hands() -> None:
    left_hand = make_landmark_list([(0.62, 0.34), (0.70, 0.40), (0.74, 0.48)])
    right_hand = make_landmark_list([(0.34, 0.35), (0.28, 0.42), (0.25, 0.50)])
    pose = make_landmark_list([(0.50, 0.18), (0.50, 0.95)])
    results = SimpleNamespace(
        pose_landmarks=pose,
        left_hand_landmarks=left_hand,
        right_hand_landmarks=right_hand,
    )

    focus_box = build_focus_box(results, aspect_ratio=1.0, padding=0.34, scale=1.25)
    transformed_left = transform_landmark_list(left_hand, focus_box)

    transformed_x = [landmark.x for landmark in transformed_left.landmark]
    transformed_y = [landmark.y for landmark in transformed_left.landmark]

    assert focus_box.width < 1.0
    assert 0.45 < focus_box.left + (focus_box.width / 2) < 0.55
    assert all(0.0 <= value <= 1.0 for value in transformed_x)
    assert all(0.0 <= value <= 1.0 for value in transformed_y)


def make_landmark_list(points: list[tuple[float, float]]) -> object:
    from mediapipe.framework.formats import landmark_pb2

    landmark_list = landmark_pb2.NormalizedLandmarkList()
    for x, y in points:
        landmark = landmark_list.landmark.add()
        landmark.x = x
        landmark.y = y
        landmark.z = 0.0
    return landmark_list
