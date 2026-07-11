import json
from pathlib import Path

from scripts.generate_clean_real_clips import (
    CleanRenderJob,
    build_clean_render_jobs,
    write_clean_dictionary,
)


def test_clean_render_jobs_name_output_by_gloss_when_dictionary_matches_clip(tmp_path: Path) -> None:
    input_dir = tmp_path / "clips"
    output_dir = tmp_path / "clean_clips"
    input_dir.mkdir()
    output_dir.mkdir()
    source_clip = input_dir / "source_class.mp4"
    source_clip.write_bytes(b"demo")
    dictionary_path = tmp_path / "dictionary.json"
    dictionary_path.write_text(
        json.dumps({"مرحبا": {"gloss": "HELLO", "clip_path": str(source_clip)}}),
        encoding="utf-8",
    )

    jobs = build_clean_render_jobs(input_dir, output_dir, dictionary_path)

    assert len(jobs) == 1
    assert jobs[0].gloss == "HELLO"
    assert jobs[0].output_path == output_dir / "HELLO.mp4"


def test_write_clean_dictionary_adds_clean_clip_path_to_matching_gloss_entries(tmp_path: Path) -> None:
    source_clip = tmp_path / "clips" / "source_class.mp4"
    clean_clip = tmp_path / "clean_clips" / "HELLO.mp4"
    source_clip.parent.mkdir()
    clean_clip.parent.mkdir()
    source_clip.write_bytes(b"demo")
    clean_clip.write_bytes(b"clean")
    dictionary_path = tmp_path / "dictionary.json"
    clean_dictionary_path = tmp_path / "clean_dictionary.json"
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

    write_clean_dictionary(
        dictionary_path=dictionary_path,
        clean_dictionary_path=clean_dictionary_path,
        rendered_jobs=[
            CleanRenderJob(source_path=source_clip, output_path=clean_clip, gloss="HELLO"),
        ],
    )

    clean_dictionary = json.loads(clean_dictionary_path.read_text(encoding="utf-8"))
    assert clean_dictionary["مرحبا"]["clean_clip_path"].endswith("HELLO.mp4")
    assert clean_dictionary["HELLO"]["clean_clip_path"].endswith("HELLO.mp4")
    assert clean_dictionary["مرحبا"]["clip_path"] == str(source_clip)
