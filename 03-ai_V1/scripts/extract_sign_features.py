from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.services.sign_features import (  # noqa: E402
    DEFAULT_SIGN_DATASET_DIR,
    DEFAULT_SIGN_FEATURES_DIR,
    extract_dataset_features,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract MediaPipe hand landmarks from sign videos.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_SIGN_DATASET_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_SIGN_FEATURES_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = extract_dataset_features(dataset_dir=args.dataset_dir, output_dir=args.output_dir)
    print("feature extraction complete")
    print(f"classes: {summary['num_classes']}")
    print(f"total videos found: {summary['total_videos']}")
    print(f"successfully extracted: {summary['successful_videos']}")
    print(f"skipped videos: {summary['skipped_videos']}")
    print(f"feature length: {summary['feature_length']}")
    print(f"output: {summary['output_dir']}")
    print(f"skipped report: {summary['skipped_videos_path']}")


if __name__ == "__main__":
    main()
