"""Control solution that always predicts the first class."""

from __future__ import annotations

import torch
from torch import nn


class ConstantModel(nn.Module):
    def forward(self, features: torch.Tensor) -> torch.Tensor:
        logits = torch.zeros((features.shape[0], 2), dtype=features.dtype)
        logits[:, 0] = 1.0
        return logits


def train_model(
    train_features: torch.Tensor,
    train_labels: torch.Tensor,
    *,
    seed: int,
) -> nn.Module:
    del train_features, train_labels, seed
    return ConstantModel()
