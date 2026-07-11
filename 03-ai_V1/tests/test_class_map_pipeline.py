import csv
import json
from pathlib import Path

from app.services.class_map_pipeline import (
    build_avatar_clips_from_dataset,
    build_dictionary_from_class_map,
)
from app.services.sign_planner import SignPlanner


def test_build_dictionary_from_class_map_updates_existing_dictionary_without_removing_entries(tmp_path: Path) -> None:
    class_map_path = tmp_path / "sign_class_map.csv"
    class_map_path.write_text(
        "folder_name,arabic,gloss\n"
        "ehtrem nfsk,احترم نفسك,RESPECT_YOURSELF\n"
        "fe sark,في سرك متقولش لحد,KEEP_SECRET\n",
        encoding="utf-8",
    )
    dictionary_path = tmp_path / "dictionary.json"
    dictionary_path.write_text(
        json.dumps({"انا": {"gloss": "I"}}, ensure_ascii=False),
        encoding="utf-8",
    )
    clip_dir = tmp_path / "clips"

    build_dictionary_from_class_map(
        class_map_path=class_map_path,
        dictionary_path=dictionary_path,
        clip_dir=clip_dir,
    )

    dictionary = json.loads(dictionary_path.read_text(encoding="utf-8"))
    assert dictionary["انا"]["gloss"] == "I"
    assert dictionary["احترم نفسك"]["gloss"] == "RESPECT_YOURSELF"
    assert dictionary["احترم نفسك"]["clip_path"].endswith("ehtrem_nfsk.mp4")
    assert dictionary["RESPECT_YOURSELF"]["clip_path"].endswith("ehtrem_nfsk.mp4")
    assert dictionary["ehtrem nfsk"]["gloss"] == "RESPECT_YOURSELF"
    assert dictionary["في سرك متقولش لحد"]["gloss"] == "KEEP_SECRET"


def test_generated_dictionary_supports_longest_multiword_phrase_matching(tmp_path: Path) -> None:
    class_map_path = tmp_path / "sign_class_map.csv"
    class_map_path.write_text(
        "folder_name,arabic,gloss\nfe sark,في سرك متقولش لحد,KEEP_SECRET\n",
        encoding="utf-8",
    )
    dictionary_path = tmp_path / "dictionary.json"

    build_dictionary_from_class_map(
        class_map_path=class_map_path,
        dictionary_path=dictionary_path,
        clip_dir=tmp_path / "clips",
    )

    planner = SignPlanner(dictionary_path=dictionary_path)
    result = planner.plan("في سرك متقولش لحد")

    assert result["gloss_sequence"] == ["KEEP_SECRET"]
    assert result["missing_tokens"] == []
    assert result["items"][0]["text"] == "في سرك متقولش لحد"


def test_build_avatar_clips_from_dataset_copies_first_readable_video_and_reports_skips(tmp_path: Path) -> None:
    class_map_path = tmp_path / "sign_class_map.csv"
    class_map_path.write_text(
        "folder_name,arabic,gloss\nsource class,نص,SOURCE_GLOSS\nmissing class,غائب,MISSING\n",
        encoding="utf-8",
    )
    dataset_dir = tmp_path / "sign_dataset"
    class_dir = dataset_dir / "source class"
    class_dir.mkdir(parents=True)
    unreadable = class_dir / "a_unreadable.mp4"
    readable = class_dir / "b_readable.mp4"
    unreadable.write_bytes(b"bad")
    readable.write_bytes(b"good")
    clip_dir = tmp_path / "clips"

    summary = build_avatar_clips_from_dataset(
        class_map_path=class_map_path,
        dataset_dir=dataset_dir,
        clip_dir=clip_dir,
        readable_video_checker=lambda path: path.name == "b_readable.mp4",
    )

    assert summary["clips_created"] == 1
    assert summary["classes_skipped"] == 1
    assert (clip_dir / "source_class.mp4").read_bytes() == b"good"

    with (clip_dir / "clip_build_report.csv").open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["folder_name"] == "source class"
    assert rows[0]["source_video"] == str(readable)
    assert rows[0]["clip_path"] == str(clip_dir / "source_class.mp4")
    assert rows[0]["status"] == "created"
    assert rows[1]["folder_name"] == "missing class"
    assert rows[1]["status"] == "skipped"
