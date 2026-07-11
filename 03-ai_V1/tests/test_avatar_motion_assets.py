import json
from pathlib import Path

from scripts.generate_avatar_motion_assets import (
    AvatarMotionJob,
    build_avatar_motion_jobs,
    write_avatar_motion_dictionary,
)


def test_avatar_motion_jobs_name_output_by_gloss_when_dictionary_matches_clip(tmp_path: Path) -> None:
    input_dir = tmp_path / "clips"
    output_dir = tmp_path / "avatar_motions"
    input_dir.mkdir()
    output_dir.mkdir()
    source_clip = input_dir / "source_class.mp4"
    source_clip.write_bytes(b"demo")
    dictionary_path = tmp_path / "dictionary.json"
    dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)}}),
        encoding="utf-8",
    )

    jobs = build_avatar_motion_jobs(input_dir, output_dir, dictionary_path)

    assert len(jobs) == 1
    assert jobs[0].gloss == "HELLO"
    assert jobs[0].output_path == output_dir / "HELLO.json"


def test_write_avatar_motion_dictionary_adds_avatar_motion_path_to_matching_entries(tmp_path: Path) -> None:
    source_clip = tmp_path / "clips" / "source_class.mp4"
    motion_path = tmp_path / "avatar_motions" / "HELLO.json"
    source_clip.parent.mkdir()
    motion_path.parent.mkdir()
    source_clip.write_bytes(b"demo")
    motion_path.write_text('{"gloss":"HELLO","frames":[]}', encoding="utf-8")
    dictionary_path = tmp_path / "dictionary.json"
    avatar_motion_dictionary_path = tmp_path / "avatar_motion_dictionary.json"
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

    write_avatar_motion_dictionary(
        dictionary_path=dictionary_path,
        avatar_motion_dictionary_path=avatar_motion_dictionary_path,
        created_jobs=[
            AvatarMotionJob(source_path=source_clip, output_path=motion_path, gloss="HELLO"),
        ],
    )

    motion_dictionary = json.loads(avatar_motion_dictionary_path.read_text(encoding="utf-8"))
    assert motion_dictionary["مرحبا"]["avatar_motion_path"].endswith("HELLO.json")
    assert motion_dictionary["HELLO"]["avatar_motion_path"].endswith("HELLO.json")
    assert motion_dictionary["مرحبا"]["clip_path"] == str(source_clip)
