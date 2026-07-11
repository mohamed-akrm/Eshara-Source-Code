from __future__ import annotations

import torch
from torch import nn


class KeypointSequenceClassifier(nn.Module):
    def __init__(
        self,
        input_dim: int,
        num_classes: int,
        hidden_size: int = 128,
        num_layers: int = 2,
        dropout: float = 0.3,
        rnn_type: str = "gru",
        bidirectional: bool = True,
    ) -> None:
        super().__init__()
        if rnn_type.lower() not in {"gru", "lstm"}:
            raise ValueError("rnn_type must be 'gru' or 'lstm'.")

        self.input_dim = input_dim
        self.num_classes = num_classes
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.dropout_value = dropout
        self.rnn_type = rnn_type.lower()
        self.bidirectional = bidirectional

        rnn_cls = nn.GRU if self.rnn_type == "gru" else nn.LSTM
        self.input_norm = nn.LayerNorm(input_dim)
        self.rnn = rnn_cls(
            input_size=input_dim,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
            bidirectional=bidirectional,
        )
        output_dim = hidden_size * (2 if bidirectional else 1)
        self.classifier = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(output_dim, num_classes),
        )

    def forward(self, x: torch.Tensor, lengths: torch.Tensor | None = None) -> torch.Tensor:
        if x.ndim != 3:
            raise ValueError("Expected input shape (batch, frames, features).")
        if lengths is None:
            lengths = infer_lengths(x)
        lengths = lengths.to(device=x.device).clamp(min=1, max=x.shape[1]).long()

        x = self.input_norm(x)
        output, _hidden = self.rnn(x)
        batch_indices = torch.arange(x.shape[0], device=x.device)
        last_indices = lengths - 1
        pooled = output[batch_indices, last_indices]
        return self.classifier(pooled)

    def config(self) -> dict[str, object]:
        return {
            "input_dim": self.input_dim,
            "num_classes": self.num_classes,
            "hidden_size": self.hidden_size,
            "num_layers": self.num_layers,
            "dropout": self.dropout_value,
            "rnn_type": self.rnn_type,
            "bidirectional": self.bidirectional,
        }


def infer_lengths(x: torch.Tensor) -> torch.Tensor:
    nonzero_frames = x.abs().sum(dim=-1).gt(0)
    return nonzero_frames.sum(dim=1).clamp(min=1)
