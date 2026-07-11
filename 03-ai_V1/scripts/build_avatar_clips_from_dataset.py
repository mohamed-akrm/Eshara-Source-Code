from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.services.class_map_pipeline import (  # noqa: E402
    DEFAULT_CLIP_DIR,
    build_avatar_clips_from_dataset,
)
from app.services.sign_features import DEFAULT_CLASS_MAP_PATH, DEFAULT_SIGN_DATASET_DIR  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build avatar MP4 clips from mapped dataset folders.")
    parser.add_argument("--class-map", type=Path, default=DEFAULT_CLASS_MAP_PATH)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_SIGN_DATASET_DIR)
    parser.add_argument("--clip-dir", type=Path, default=DEFAULT_CLIP_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    build_avatar_clips_from_dataset(
        class_map_path=args.class_map,
        dataset_dir=args.dataset_dir,
        clip_dir=args.clip_dir,
    )


if __name__ == "__main__":
    main()
