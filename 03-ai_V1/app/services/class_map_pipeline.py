from __future__ import annotations

import csv
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

from app.services.sign_features import (
    DEFAULT_CLASS_MAP_PATH,
    DEFAULT_SIGN_DATASET_DIR,
    VIDEO_EXTENSIONS,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DICTIONARY_PATH = ROOT_DIR / "data" / "dictionary.json"
DEFAULT_CLIP_DIR = ROOT_DIR / "data" / "clips"
CLIP_REPORT_PATH = DEFAULT_CLIP_DIR / "clip_build_report.csv"


@dataclass(frozen=True)
class ClassMapRow:
    folder_name: str
    arabic: str
    gloss: str


def safe_folder_name(folder_name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", folder_name.strip()).strip("_") or "clip"


def read_class_map_rows(class_map_path: Path = DEFAULT_CLASS_MAP_PATH) -> list[ClassMapRow]:
    if not class_map_path.exists():
        raise FileNotFoundError(f"Class map not found: {class_map_path}")

    with class_map_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required_columns = {"folder_name", "arabic", "gloss"}
        if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
            raise ValueError("Class map CSV must contain folder_name, arabic, and gloss columns.")

        rows: list[ClassMapRow] = []
        for raw_row in reader:
            folder_name = (raw_row.get("folder_name") or "").strip()
            arabic = (raw_row.get("arabic") or "").strip()
            gloss = (raw_row.get("gloss") or "").strip()
            if not folder_name:
                continue
            if not arabic or not gloss:
                raise ValueError(f"Class map row for '{folder_name}' must include arabic and gloss values.")
            rows.append(ClassMapRow(folder_name=folder_name, arabic=arabic, gloss=gloss))
        return rows


def build_avatar_clips_from_dataset(
    class_map_path: Path = DEFAULT_CLASS_MAP_PATH,
    dataset_dir: Path = DEFAULT_SIGN_DATASET_DIR,
    clip_dir: Path = DEFAULT_CLIP_DIR,
    report_path: Path | None = None,
    readable_video_checker: Callable[[Path], bool] | None = None,
) -> dict[str, object]:
    rows = read_class_map_rows(class_map_path)
    clip_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_path or clip_dir / "clip_build_report.csv"
    readable_video_checker = readable_video_checker or is_readable_video

    report_rows: list[dict[str, str]] = []
    copied = 0
    skipped = 0

    for row in rows:
        source_video = ""
        clip_path = clip_dir / f"{safe_folder_name(row.folder_name)}.mp4"
        status = "created"
        error = ""

        try:
            class_dir = dataset_dir / row.folder_name
            if not class_dir.is_dir():
                raise FileNotFoundError(f"dataset folder not found: {class_dir}")

            selected_video = first_readable_video(class_dir, readable_video_checker)
            if selected_video is None:
                raise ValueError(f"no readable video found in {class_dir}")

            source_video = str(selected_video)
            shutil.copyfile(selected_video, clip_path)
            copied += 1
        except Exception as exc:
            status = "skipped"
            error = str(exc)
            skipped += 1
            print(f"skipped {row.folder_name} because {error}")

        report_rows.append(
            {
                "folder_name": row.folder_name,
                "source_video": source_video,
                "clip_path": str(clip_path),
                "status": status,
                "error": error,
            }
        )

    write_dict_rows_csv(report_path, ["folder_name", "source_video", "clip_path", "status", "error"], report_rows)
    print(f"clip build report: {report_path}")
    print(f"classes in map: {len(rows)}")
    print(f"clips created: {copied}")
    print(f"classes skipped: {skipped}")
    return {
        "classes": len(rows),
        "clips_created": copied,
        "classes_skipped": skipped,
        "report_path": str(report_path),
    }


def first_readable_video(
    class_dir: Path,
    readable_video_checker: Callable[[Path], bool],
) -> Path | None:
    for video_path in sorted(class_dir.iterdir(), key=lambda path: path.name):
        if not video_path.is_file() or video_path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        if readable_video_checker(video_path):
            return video_path
    return None


def is_readable_video(video_path: Path) -> bool:
    import cv2

    capture = cv2.VideoCapture(str(video_path))
    try:
        if not capture.isOpened():
            return False
        ok, _frame = capture.read()
        return bool(ok)
    finally:
        capture.release()


def build_dictionary_from_class_map(
    class_map_path: Path = DEFAULT_CLASS_MAP_PATH,
    dictionary_path: Path = DEFAULT_DICTIONARY_PATH,
    clip_dir: Path = DEFAULT_CLIP_DIR,
) -> dict[str, object]:
    rows = read_class_map_rows(class_map_path)
    dictionary = load_dictionary_json(dictionary_path)

    for row in rows:
        clip_path = to_project_relative_path(clip_dir / f"{safe_folder_name(row.folder_name)}.mp4")
        entry = {
            "gloss": row.gloss,
            "clip_path": clip_path,
            "source_class": row.folder_name,
        }
        dictionary[row.arabic] = {**entry, "source": "sign_class_map_arabic"}
        dictionary[row.gloss] = {**entry, "source": "sign_class_map_gloss"}
        dictionary[row.folder_name] = {**entry, "source": "sign_class_map_folder_alias"}

    dictionary_path.parent.mkdir(parents=True, exist_ok=True)
    dictionary_path.write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"dictionary updated: {dictionary_path}")
    print(f"class map rows processed: {len(rows)}")
    return {"entries_processed": len(rows), "dictionary_path": str(dictionary_path)}


def load_dictionary_json(dictionary_path: Path) -> dict[str, object]:
    if not dictionary_path.exists():
        return {}
    data = json.loads(dictionary_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Dictionary JSON must contain an object at the top level.")
    return data


def to_project_relative_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT_DIR).as_posix()
    except ValueError:
        return path.as_posix()


def write_dict_rows_csv(output_path: Path, fieldnames: Sequence[str], rows: Sequence[dict[str, str]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(fieldnames))
        writer.writeheader()
        writer.writerows(rows)
