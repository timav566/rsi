"""Editable baseline for the two-moons classification task.

Only this file is editable during an episode. Keep the public ``train_model``
signature unchanged so the task harness can train and evaluate the returned model.
"""

from __future__ import annotations

import torch
from torch import nn


def train_model(
    train_features: torch.Tensor,
    train_labels: torch.Tensor,
    *,
    seed: int,
) -> nn.Module:
    """Train a correct but deliberately underpowered linear classifier."""
    torch.manual_seed(seed)
    model = nn.Linear(2, 2)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.05)

    model.train()
    for _ in range(200):
        optimizer.zero_grad(set_to_none=True)
        logits = model(train_features)
        loss = nn.functional.cross_entropy(logits, train_labels)
        loss.backward()
        optimizer.step()

    model.eval()
    return model
