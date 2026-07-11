from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.ml.datasets import SignKeypointDataset, load_label_encoder  # noqa: E402
from app.ml.keypoint_model import KeypointSequenceClassifier, infer_lengths  # noqa: E402
from scripts.train_keypoint_recognizer import evaluate_model, resolve_device  # noqa: E402


DEFAULT_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DEFAULT_MODELS_DIR = ROOT_DIR / "models"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the saved keypoint recognizer on a split.")
    parser.add_argument("--keypoint-index", type=Path, default=DEFAULT_PROCESSED_DIR / "keypoint_index.csv")
    parser.add_argument("--models-dir", type=Path, default=DEFAULT_MODELS_DIR)
    parser.add_argument("--split", default="test", choices=["train", "val", "test"])
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    return parser.parse_args()


def main() -> None:
    import torch
    from sklearn.metrics import confusion_matrix
    from torch.utils.data import DataLoader

    args = parse_args()
    model_path = args.models_dir / "sign_keypoint_model.pt"
    label_encoder_path = args.models_dir / "label_encoder.json"
    if not model_path.exists() or not label_encoder_path.exists():
        raise FileNotFoundError("Train the model before evaluation.")

    checkpoint = torch.load(model_path, map_location="cpu")
    config = checkpoint["config"]
    model = KeypointSequenceClassifier(**config)
    model.load_state_dict(checkpoint["state_dict"])
    device = resolve_device(args.device)
    model.to(device)
    model.eval()

    label_encoder = load_label_encoder(label_encoder_path)
    max_frames = int(label_encoder.get("max_frames") or checkpoint.get("max_frames") or 40)
    dataset = SignKeypointDataset(args.keypoint_index, split=args.split, max_frames=max_frames)
    if len(dataset) == 0:
        raise ValueError(f"No samples found for split '{args.split}'.")
    loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=False)
    metrics = evaluate_model(model, loader, device=device, num_classes=int(label_encoder["num_classes"]))

    y_true: list[int] = []
    y_pred: list[int] = []
    with torch.no_grad():
        for x, y in loader:
            x = x.to(device)
            logits = model(x, infer_lengths(x))
            y_true.extend(y.tolist())
            y_pred.extend(logits.argmax(dim=1).cpu().tolist())

    class_ids = [int(item["class_id"]) for item in label_encoder["labels"]]
    matrix = confusion_matrix(y_true, y_pred, labels=class_ids)
    confusion_path = args.models_dir / "confusion_matrix.csv"
    metrics_path = args.models_dir / "evaluation_metrics.json"
    write_confusion_matrix(confusion_path, matrix, label_encoder["labels"])
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"accuracy: {metrics['accuracy']:.4f}")
    print(f"macro F1: {metrics['macro_f1']:.4f}")
    print(f"top-1 accuracy: {metrics['top1_accuracy']:.4f}")
    print(f"top-5 accuracy: {metrics['top5_accuracy']:.4f}")
    print(f"saved confusion matrix: {confusion_path}")
    print(f"saved metrics: {metrics_path}")


def write_confusion_matrix(output_path: Path, matrix, labels: list[dict[str, object]]) -> None:
    names = [str(item["label"]) for item in labels]
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["label", *names])
        for label, row in zip(names, matrix, strict=True):
            writer.writerow([label, *row.tolist()])


if __name__ == "__main__":
    main()
