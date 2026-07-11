from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.services.class_map_pipeline import (  # noqa: E402
    DEFAULT_CLIP_DIR,
    DEFAULT_DICTIONARY_PATH,
    build_dictionary_from_class_map,
)
from app.services.sign_features import DEFAULT_CLASS_MAP_PATH  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update data/dictionary.json from data/sign_class_map.csv.")
    parser.add_argument("--class-map", type=Path, default=DEFAULT_CLASS_MAP_PATH)
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY_PATH)
    parser.add_argument("--clip-dir", type=Path, default=DEFAULT_CLIP_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    build_dictionary_from_class_map(
        class_map_path=args.class_map,
        dictionary_path=args.dictionary,
        clip_dir=args.clip_dir,
    )


if __name__ == "__main__":
    main()
