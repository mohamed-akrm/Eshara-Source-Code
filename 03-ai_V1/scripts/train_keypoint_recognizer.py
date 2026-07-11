from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.ml.datasets import (  # noqa: E402
    SignKeypointDataset,
    read_keypoint_index,
    save_label_encoder,
)
from app.ml.keypoint_model import KeypointSequenceClassifier, infer_lengths  # noqa: E402


DEFAULT_PROCESSED_DIR = ROOT_DIR / "data" / "processed"
DEFAULT_MODELS_DIR = ROOT_DIR / "models"
MODEL_VERSION = "keypoint_gru_v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a keypoint-sequence sign recognizer.")
    parser.add_argument("--keypoint-index", type=Path, default=DEFAULT_PROCESSED_DIR / "keypoint_index.csv")
    parser.add_argument("--models-dir", type=Path, default=DEFAULT_MODELS_DIR)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--num-classes", type=int, default=None)
    parser.add_argument("--max-frames", type=int, default=40)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    return parser.parse_args()


def main() -> None:
    import torch
    from torch import nn
    from torch.utils.data import DataLoader

    args = parse_args()
    device = resolve_device(args.device)
    all_rows = read_keypoint_index(args.keypoint_index)
    if not all_rows:
        raise ValueError(f"No rows found in {args.keypoint_index}")

    train_dataset = SignKeypointDataset(args.keypoint_index, split="train", max_frames=args.max_frames)
    eval_split = "val" if any(row["split"] == "val" for row in all_rows) else "test"
    eval_dataset = SignKeypointDataset(args.keypoint_index, split=eval_split, max_frames=args.max_frames)
    if len(train_dataset) == 0:
        raise ValueError("No training samples found in keypoint_index.csv")
    if len(eval_dataset) == 0:
        eval_dataset = train_dataset
        eval_split = "train"

    sample_x, _sample_y = train_dataset[0]
    input_dim = int(sample_x.shape[-1])
    inferred_classes = max(int(row["class_id"]) for row in all_rows) + 1
    num_classes = args.num_classes or inferred_classes
    if num_classes < inferred_classes:
        raise ValueError(f"--num-classes={num_classes} is smaller than indexed classes={inferred_classes}")

    model = KeypointSequenceClassifier(input_dim=input_dim, num_classes=num_classes).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()
    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True)
    eval_loader = DataLoader(eval_dataset, batch_size=args.batch_size, shuffle=False)

    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        for x, y in train_loader:
            x = x.to(device)
            y = y.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(x, infer_lengths(x))
            loss = criterion(logits, y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * x.shape[0]

        metrics = evaluate_model(model, eval_loader, device=device, num_classes=num_classes)
        avg_loss = total_loss / len(train_dataset)
        print(
            f"epoch {epoch:03d}/{args.epochs} "
            f"loss={avg_loss:.4f} {eval_split}_accuracy={metrics['accuracy']:.4f} "
            f"{eval_split}_macro_f1={metrics['macro_f1']:.4f}"
        )

    final_metrics = evaluate_model(model, eval_loader, device=device, num_classes=num_classes)
    args.models_dir.mkdir(parents=True, exist_ok=True)
    model_path = args.models_dir / "sign_keypoint_model.pt"
    label_encoder_path = args.models_dir / "label_encoder.json"
    metrics_path = args.models_dir / "training_metrics.json"

    torch.save(
        {
            "state_dict": model.state_dict(),
            "config": model.config(),
            "model_version": MODEL_VERSION,
            "max_frames": args.max_frames,
            "feature_dim": input_dim,
        },
        model_path,
    )
    save_label_encoder(
        label_encoder_path,
        all_rows,
        model_version=MODEL_VERSION,
        max_frames=args.max_frames,
        feature_dim=input_dim,
    )
    metrics_payload = {
        "model_version": MODEL_VERSION,
        "eval_split": eval_split,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.learning_rate,
        **final_metrics,
    }
    metrics_path.write_text(json.dumps(metrics_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"accuracy: {final_metrics['accuracy']:.4f}")
    print(f"macro F1: {final_metrics['macro_f1']:.4f}")
    print(f"top-1 accuracy: {final_metrics['top1_accuracy']:.4f}")
    print(f"top-5 accuracy: {final_metrics['top5_accuracy']:.4f}")
    print(f"saved model: {model_path}")
    print(f"saved label encoder: {label_encoder_path}")
    print(f"saved metrics: {metrics_path}")


def resolve_device(device_arg: str):
    import torch

    if device_arg == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return torch.device(device_arg)


def evaluate_model(model, loader, device, num_classes: int) -> dict[str, float]:
    import numpy as np
    import torch
    from sklearn.metrics import accuracy_score, f1_score

    model.eval()
    y_true: list[int] = []
    y_pred: list[int] = []
    top1_correct = 0
    top5_correct = 0
    total = 0
    with torch.no_grad():
        for x, y in loader:
            x = x.to(device)
            y = y.to(device)
            logits = model(x, infer_lengths(x))
            predictions = logits.argmax(dim=1)
            k = min(5, logits.shape[1])
            topk = logits.topk(k=k, dim=1).indices
            top1_correct += int((predictions == y).sum().item())
            top5_correct += int((topk == y.unsqueeze(1)).any(dim=1).sum().item())
            total += int(y.numel())
            y_true.extend(y.cpu().tolist())
            y_pred.extend(predictions.cpu().tolist())

    if total == 0:
        return {"accuracy": 0.0, "macro_f1": 0.0, "top1_accuracy": 0.0, "top5_accuracy": 0.0}
    labels = list(range(num_classes))
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
        "top1_accuracy": float(top1_correct / total),
        "top5_accuracy": float(top5_correct / total),
    }


if __name__ == "__main__":
    main()
