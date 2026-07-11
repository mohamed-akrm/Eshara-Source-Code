from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Sequence

import numpy as np
import torch
from torch.utils.data import Dataset

from app.ml.keypoint_extraction import DEFAULT_MAX_FRAMES, KEYPOINT_FEATURE_DIM, sample_or_pad_sequence


class SignKeypointDataset(Dataset):
    def __init__(
        self,
        keypoint_index_path: Path,
        split: str | None = None,
        max_frames: int = DEFAULT_MAX_FRAMES,
    ) -> None:
        self.keypoint_index_path = keypoint_index_path
        self.max_frames = max_frames
        rows = read_keypoint_index(keypoint_index_path)
        if split is not None:
            rows = [row for row in rows if row["split"] == split]
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, torch.Tensor]:
        row = self.rows[index]
        keypoints = np.load(row["npy_path"]).astype(np.float32)
        keypoints = sample_or_pad_sequence(keypoints, max_frames=self.max_frames, feature_dim=keypoints.shape[-1])
        label = int(row["class_id"])
        return torch.from_numpy(keypoints), torch.tensor(label, dtype=torch.long)


def read_keypoint_index(keypoint_index_path: Path) -> list[dict[str, str]]:
    with keypoint_index_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"sample_id", "npy_path", "label", "class_id", "split"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("keypoint_index.csv must contain sample_id, npy_path, label, class_id, split columns.")
        return list(reader)


def build_label_encoder(rows: Sequence[dict[str, str]]) -> dict[str, object]:
    by_id: dict[int, str] = {}
    for row in rows:
        by_id[int(row["class_id"])] = row["label"]
    labels = [{"class_id": class_id, "label": by_id[class_id]} for class_id in sorted(by_id)]
    return {"labels": labels, "num_classes": len(labels)}


def save_label_encoder(
    output_path: Path,
    rows: Sequence[dict[str, str]],
    model_version: str,
    max_frames: int,
    feature_dim: int = KEYPOINT_FEATURE_DIM,
) -> dict[str, object]:
    encoder = build_label_encoder(rows)
    payload = {
        "model_version": model_version,
        "max_frames": max_frames,
        "feature_dim": feature_dim,
        **encoder,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def load_label_encoder(label_encoder_path: Path) -> dict[str, object]:
    return json.loads(label_encoder_path.read_text(encoding="utf-8"))
