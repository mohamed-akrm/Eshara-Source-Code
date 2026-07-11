from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.services.sign_features import (  # noqa: E402
    DEFAULT_CLASS_MAP_PATH,
    DEFAULT_SIGN_FEATURES_DIR,
    FEATURE_VECTOR_LENGTH,
    SAMPLE_FRAMES,
    load_class_map,
    resolve_class_metadata,
)


DEFAULT_MODELS_DIR = ROOT_DIR / "models"
MODEL_VERSION = "random_forest_mediapipe_hands_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a RandomForest sign classifier.")
    parser.add_argument("--features-dir", type=Path, default=DEFAULT_SIGN_FEATURES_DIR)
    parser.add_argument("--models-dir", type=Path, default=DEFAULT_MODELS_DIR)
    parser.add_argument("--class-map", type=Path, default=DEFAULT_CLASS_MAP_PATH)
    return parser.parse_args()


def main() -> None:
    import joblib
    import pandas as pd
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
    from sklearn.model_selection import train_test_split

    args = parse_args()
    features_path = args.features_dir / "features.csv"
    labels_path = args.features_dir / "labels.csv"

    if not features_path.exists() or not labels_path.exists():
        raise FileNotFoundError("Run scripts/extract_sign_features.py before training.")

    features = pd.read_csv(features_path)
    labels = pd.read_csv(labels_path)
    if len(features) != len(labels):
        raise ValueError("features.csv and labels.csv must contain the same number of rows.")

    y = labels["class_name"].astype(str)
    class_counts = y.value_counts()
    if (class_counts < 2).any():
        too_small = ", ".join(class_counts[class_counts < 2].index.tolist())
        raise ValueError(f"Each class needs at least 2 videos for stratified training: {too_small}")

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    classifier = RandomForestClassifier(
        n_estimators=300,
        random_state=42,
        class_weight="balanced",
        n_jobs=-1,
    )
    classifier.fit(x_train, y_train)
    predictions = classifier.predict(x_test)

    accuracy = accuracy_score(y_test, predictions)
    report = classification_report(y_test, predictions, zero_division=0)
    matrix = confusion_matrix(y_test, predictions, labels=classifier.classes_)

    print(f"number of classes: {y.nunique()}")
    print(f"number of videos: {len(labels)}")
    print(f"train size: {len(x_train)}")
    print(f"test size: {len(x_test)}")
    print(f"accuracy: {accuracy:.4f}")
    print("classification report:")
    print(report)
    print("confusion matrix:")
    print(matrix)

    args.models_dir.mkdir(parents=True, exist_ok=True)
    model_path = args.models_dir / "sign_classifier.joblib"
    label_map_path = args.models_dir / "sign_label_map.json"
    joblib.dump(classifier, model_path)

    class_map = load_class_map(args.class_map)
    classes = []
    for class_name in sorted(y.unique().tolist()):
        metadata = resolve_class_metadata(class_name, class_map=class_map)
        classes.append(
            {
                "class_name": metadata.class_name,
                "arabic_text": metadata.arabic_text,
                "gloss": metadata.gloss,
            }
        )

    label_map_path.write_text(
        json.dumps(
            {
                "model_version": MODEL_VERSION,
                "feature_length": FEATURE_VECTOR_LENGTH,
                "sample_frames": SAMPLE_FRAMES,
                "classes": classes,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"saved model: {model_path}")
    print(f"saved label map: {label_map_path}")


if __name__ == "__main__":
    main()
