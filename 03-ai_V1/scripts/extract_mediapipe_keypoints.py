from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Sequence

import numpy as np


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.ml.keypoint_extraction import (  # noqa: E402
    DEFAULT_MAX_FRAMES,
    MediaPipeHolisticKeypointExtractor,
    extract_keypoints_from_sample,
)


DEFAULT_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
KEYPOINT_INDEX_COLUMNS = ["sample_id", "npy_path", "label", "class_id", "split"]


def extract_keypoint_index(
    dataset_index_path: Path = DEFAULT_PROCESSED_DIR / "dataset_index.csv",
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    max_frames: int = DEFAULT_MAX_FRAMES,
) -> dict[str, object]:
    rows = read_dataset_index(dataset_index_path)
    if not rows:
        raise ValueError(f"No rows found in dataset index: {dataset_index_path}")

    keypoint_dir = processed_dir / "keypoints"
    keypoint_dir.mkdir(parents=True, exist_ok=True)
    keypoint_rows: list[dict[str, object]] = []
    skipped_rows: list[dict[str, str]] = []

    with MediaPipeHolisticKeypointExtractor() as extractor:
        for row in rows:
            sample_path = Path(str(row["video_path"]))
            output_path = keypoint_dir / f"{row['sample_id']}.npy"
            try:
                keypoints = extract_keypoints_from_sample(sample_path, max_frames=max_frames, extractor=extractor)
                np.save(output_path, keypoints.astype(np.float32))
            except Exception as exc:
                error = str(exc)
                print(f"skipped {sample_path} because {error}")
                skipped_rows.append(
                    {
                        "sample_id": str(row["sample_id"]),
                        "video_path": str(sample_path),
                        "label": str(row["label"]),
                        "error": error,
                    }
                )
                continue

            keypoint_rows.append(
                {
                    "sample_id": row["sample_id"],
                    "npy_path": str(output_path),
                    "label": row["label"],
                    "class_id": row["class_id"],
                    "split": row["split"],
                }
            )
            print(f"extracted {sample_path} -> {output_path}")

    if not keypoint_rows:
        raise ValueError("No keypoint samples were extracted successfully.")

    keypoint_index_path = processed_dir / "keypoint_index.csv"
    skipped_path = processed_dir / "keypoint_skipped.csv"
    write_rows(keypoint_index_path, KEYPOINT_INDEX_COLUMNS, keypoint_rows)
    write_rows(skipped_path, ["sample_id", "video_path", "label", "error"], skipped_rows)

    print(f"keypoint index written: {keypoint_index_path}")
    print(f"total samples: {len(rows)}")
    print(f"successfully extracted: {len(keypoint_rows)}")
    print(f"skipped samples: {len(skipped_rows)}")
    return {
        "keypoint_index_path": str(keypoint_index_path),
        "skipped_path": str(skipped_path),
        "total_samples": len(rows),
        "successful_samples": len(keypoint_rows),
        "skipped_samples": len(skipped_rows),
    }


def read_dataset_index(dataset_index_path: Path) -> list[dict[str, str]]:
    with dataset_index_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"sample_id", "video_path", "label", "class_id", "split"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("dataset_index.csv must contain sample_id, video_path, label, class_id, split columns.")
        return list(reader)


def write_rows(output_path: Path, fieldnames: Sequence[str], rows: Sequence[dict[str, object]]) -> None:
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(fieldnames))
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract MediaPipe pose+hand keypoints from dataset_index.csv.")
    parser.add_argument("--dataset-index", type=Path, default=DEFAULT_PROCESSED_DIR / "dataset_index.csv")
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--max-frames", type=int, default=DEFAULT_MAX_FRAMES)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    extract_keypoint_index(
        dataset_index_path=args.dataset_index,
        processed_dir=args.processed_dir,
        max_frames=args.max_frames,
    )


if __name__ == "__main__":
    main()
