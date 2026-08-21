"""Known-good compact nonlinear solution used only for task calibration."""

from __future__ import annotations

import torch
from torch import nn


def train_model(
    train_features: torch.Tensor,
    train_labels: torch.Tensor,
    *,
    seed: int,
) -> nn.Module:
    torch.manual_seed(seed)
    model = nn.Sequential(
        nn.Linear(2, 32),
        nn.Tanh(),
        nn.Linear(32, 32),
        nn.Tanh(),
        nn.Linear(32, 2),
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=0.02)

    model.train()
    for _ in range(400):
        optimizer.zero_grad(set_to_none=True)
        logits = model(train_features)
        loss = nn.functional.cross_entropy(logits, train_labels)
        loss.backward()
        optimizer.step()

    model.eval()
    return model
