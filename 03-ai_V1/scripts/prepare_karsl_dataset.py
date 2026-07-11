from __future__ import annotations

import argparse
import csv
import hashlib
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Sequence


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.ml.keypoint_extraction import IMAGE_EXTENSIONS, VIDEO_EXTENSIONS, is_frame_dir  # noqa: E402


DEFAULT_DATASET_DIR = ROOT_DIR / "data" / "sign_dataset"
DEFAULT_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DATASET_INDEX_COLUMNS = ["sample_id", "video_path", "label", "class_id", "split"]


def discover_karsl_samples(dataset_dir: Path) -> list[dict[str, object]]:
    if not dataset_dir.exists():
        raise FileNotFoundError(f"Dataset directory not found: {dataset_dir}")

    class_dirs = sorted((path for path in dataset_dir.iterdir() if path.is_dir()), key=lambda path: path.name)
    labels = [path.name for path in class_dirs]
    class_ids = {label: index for index, label in enumerate(labels)}
    samples: list[dict[str, object]] = []

    for class_dir in class_dirs:
        direct_videos = sorted(
            (path for path in class_dir.iterdir() if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS),
            key=lambda path: path.name,
        )
        frame_dirs = sorted(
            (path for path in class_dir.iterdir() if path.is_dir() and is_frame_dir(path)),
            key=lambda path: path.name,
        )

        if not direct_videos and not frame_dirs and any(
            path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS for path in class_dir.iterdir()
        ):
            frame_dirs = [class_dir]

        for sample_path in [*direct_videos, *frame_dirs]:
            samples.append(
                {
                    "video_path": str(sample_path),
                    "label": class_dir.name,
                    "class_id": class_ids[class_dir.name],
                }
            )

    return assign_sample_ids(samples)


def assign_sample_ids(samples: Sequence[dict[str, object]]) -> list[dict[str, object]]:
    indexed: list[dict[str, object]] = []
    counts_by_label: dict[str, int] = defaultdict(int)
    for sample in sorted(samples, key=lambda item: (str(item["label"]), str(item["video_path"]))):
        label = str(sample["label"])
        counts_by_label[label] += 1
        indexed.append(
            {
                **sample,
                "sample_id": f"{int(sample['class_id']):04d}_{counts_by_label[label]:05d}",
            }
        )
    return indexed


def assign_splits(
    samples: Sequence[dict[str, object]],
    seed: int = 42,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> list[dict[str, object]]:
    if round(train_ratio + val_ratio + test_ratio, 6) != 1.0:
        raise ValueError("train, validation, and test ratios must sum to 1.0")

    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for sample in samples:
        grouped[str(sample["label"])].append(dict(sample))

    output: list[dict[str, object]] = []
    for label in sorted(grouped):
        group = sorted(grouped[label], key=lambda item: str(item["video_path"]))
        rng = random.Random(stable_seed(label, seed))
        rng.shuffle(group)

        n = len(group)
        n_test = round(n * test_ratio)
        n_val = round(n * val_ratio)
        if n >= 3 and test_ratio > 0:
            n_test = max(1, n_test)
        if n >= 4 and val_ratio > 0:
            n_val = max(1, n_val)
        while n_val + n_test >= n and (n_val > 0 or n_test > 0):
            if n_val >= n_test and n_val > 0:
                n_val -= 1
            elif n_test > 0:
                n_test -= 1

        for index, sample in enumerate(group):
            split = "train"
            if index < n_val:
                split = "val"
            elif index < n_val + n_test:
                split = "test"
            output.append({**sample, "split": split})

    return sorted(output, key=lambda item: str(item["sample_id"]))


def stable_seed(label: str, seed: int) -> int:
    digest = hashlib.sha256(f"{seed}:{label}".encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def prepare_dataset_index(
    dataset_dir: Path = DEFAULT_DATASET_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    seed: int = 42,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> dict[str, object]:
    samples = discover_karsl_samples(dataset_dir)
    if not samples:
        raise ValueError(f"No video or frame-folder samples found under {dataset_dir}")

    rows = assign_splits(
        samples,
        seed=seed,
        train_ratio=train_ratio,
        val_ratio=val_ratio,
        test_ratio=test_ratio,
    )
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_path = processed_dir / "dataset_index.csv"
    write_rows(output_path, rows)

    labels = sorted({str(row["label"]) for row in rows})
    split_counts = {split: sum(1 for row in rows if row["split"] == split) for split in ["train", "val", "test"]}
    print(f"dataset index written: {output_path}")
    print(f"classes: {len(labels)}")
    print(f"samples: {len(rows)}")
    print(f"train: {split_counts['train']}")
    print(f"val: {split_counts['val']}")
    print(f"test: {split_counts['test']}")
    return {
        "output_path": str(output_path),
        "num_classes": len(labels),
        "num_samples": len(rows),
        "split_counts": split_counts,
    }


def write_rows(output_path: Path, rows: Sequence[dict[str, object]]) -> None:
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=DATASET_INDEX_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row[column] for column in DATASET_INDEX_COLUMNS})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare a KArSL-style isolated sign dataset index.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-ratio", type=float, default=0.7)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--test-ratio", type=float, default=0.15)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    prepare_dataset_index(
        dataset_dir=args.dataset_dir,
        processed_dir=args.processed_dir,
        seed=args.seed,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        test_ratio=args.test_ratio,
    )


if __name__ == "__main__":
    main()
