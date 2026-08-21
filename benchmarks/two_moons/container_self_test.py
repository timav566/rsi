"""PyTorch-dependent task contract checks run inside the task image."""

from __future__ import annotations

import json
from types import SimpleNamespace

import torch
from task_api import (
    EVALUATION_SAMPLES,
    MAX_PARAMETERS,
    TRAIN_SAMPLES,
    CandidateValidationError,
    configure_torch,
    evaluate_seed,
    make_two_moons,
)
from torch import nn


class OversizedModel(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.layers = nn.Sequential(nn.Linear(2, 512), nn.Linear(512, 2))

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return self.layers(features)


class NonFiniteModel(nn.Module):
    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return torch.full((features.shape[0], 2), float("nan"))


def _assert_candidate_rejected(model: nn.Module, expected_text: str) -> None:
    solution = SimpleNamespace(
        train_model=lambda train_features, train_labels, seed: model,
    )
    try:
        evaluate_seed(solution, train_seed=1, evaluation_seed=2)
    except CandidateValidationError as exc:
        assert expected_text in str(exc)
    else:
        raise AssertionError(f"candidate should have been rejected: {expected_text}")


def main() -> None:
    configure_torch()
    first_features, first_labels = make_two_moons(TRAIN_SAMPLES, noise=0.20, seed=123)
    repeated_features, repeated_labels = make_two_moons(
        TRAIN_SAMPLES,
        noise=0.20,
        seed=123,
    )
    other_features, _ = make_two_moons(TRAIN_SAMPLES, noise=0.20, seed=124)

    assert first_features.shape == (TRAIN_SAMPLES, 2)
    assert first_labels.shape == (TRAIN_SAMPLES,)
    assert first_features.dtype == torch.float32
    assert first_labels.dtype == torch.int64
    assert torch.equal(first_features, repeated_features)
    assert torch.equal(first_labels, repeated_labels)
    assert not torch.equal(first_features, other_features)
    assert torch.bincount(first_labels).tolist() == [TRAIN_SAMPLES // 2] * 2

    evaluation_features, evaluation_labels = make_two_moons(
        EVALUATION_SAMPLES,
        noise=0.20,
        seed=125,
    )
    assert evaluation_features.shape == (EVALUATION_SAMPLES, 2)
    assert torch.bincount(evaluation_labels).tolist() == [EVALUATION_SAMPLES // 2] * 2

    oversized = OversizedModel()
    assert sum(parameter.numel() for parameter in oversized.parameters()) > MAX_PARAMETERS
    _assert_candidate_rejected(oversized, "limit")
    _assert_candidate_rejected(NonFiniteModel(), "non-finite")

    print(json.dumps({"passed": True, "tests": 11}, sort_keys=True))


if __name__ == "__main__":
    main()
