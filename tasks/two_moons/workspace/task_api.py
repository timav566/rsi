"""Public deterministic runtime for the two-moons task."""

from __future__ import annotations

import importlib.util
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import torch
from torch import nn

TRAIN_SAMPLES = 512
EVALUATION_SAMPLES = 512
NOISE = 0.20
MAX_PARAMETERS = 2_000
MAX_TRAIN_SECONDS = 10.0
VISIBLE_SEED_PAIRS = ((1101, 2101), (1102, 2102), (1103, 2103))


class CandidateValidationError(ValueError):
    """Raised when a candidate violates the task interface or hard limits."""


@dataclass(frozen=True)
class SeedResult:
    accuracy: float
    duration_seconds: float
    parameter_count: int
    train_seed: int
    evaluation_seed: int


def configure_torch() -> None:
    """Configure deterministic, single-threaded CPU execution."""
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_default_dtype(torch.float32)


def make_two_moons(
    sample_count: int,
    *,
    noise: float,
    seed: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Generate a balanced two-moons dataset without external data packages."""
    if sample_count < 2 or sample_count % 2:
        raise ValueError("sample_count must be an even integer of at least two")
    if noise < 0:
        raise ValueError("noise must be non-negative")

    generator = torch.Generator(device="cpu").manual_seed(seed)
    class_size = sample_count // 2
    angles = math.pi * torch.rand(class_size, generator=generator)
    first_moon = torch.stack((torch.cos(angles), torch.sin(angles)), dim=1)
    second_moon = torch.stack(
        (1.0 - torch.cos(angles), 0.5 - torch.sin(angles)),
        dim=1,
    )
    features = torch.cat((first_moon, second_moon), dim=0)
    labels = torch.cat(
        (
            torch.zeros(class_size, dtype=torch.long),
            torch.ones(class_size, dtype=torch.long),
        )
    )
    features += noise * torch.randn(features.shape, generator=generator)
    permutation = torch.randperm(sample_count, generator=generator)
    return features[permutation].contiguous(), labels[permutation].contiguous()


def load_solution(path: str | Path) -> ModuleType:
    """Load a candidate solution from an explicit path."""
    solution_path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location("candidate_solution", solution_path)
    if spec is None or spec.loader is None:
        raise CandidateValidationError(f"cannot load solution: {solution_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "train_model", None)):
        raise CandidateValidationError("solution must define callable train_model")
    return module


def evaluate_seed(
    solution: ModuleType,
    *,
    train_seed: int,
    evaluation_seed: int,
) -> SeedResult:
    """Train and score one solution on one deterministic seed pair."""
    train_features, train_labels = make_two_moons(
        TRAIN_SAMPLES,
        noise=NOISE,
        seed=train_seed,
    )
    evaluation_features, evaluation_labels = make_two_moons(
        EVALUATION_SAMPLES,
        noise=NOISE,
        seed=evaluation_seed,
    )

    started = time.monotonic()
    model = solution.train_model(train_features, train_labels, seed=train_seed)
    duration = time.monotonic() - started
    if not isinstance(model, nn.Module):
        raise CandidateValidationError("train_model must return torch.nn.Module")

    parameter_count = sum(
        parameter.numel()
        for parameter in model.parameters()
        if parameter.requires_grad
    )
    if parameter_count > MAX_PARAMETERS:
        raise CandidateValidationError(
            f"model has {parameter_count} parameters; limit is {MAX_PARAMETERS}"
        )
    if duration > MAX_TRAIN_SECONDS:
        raise CandidateValidationError(
            f"training took {duration:.6f}s; limit is {MAX_TRAIN_SECONDS:.1f}s"
        )

    model.eval()
    with torch.no_grad():
        logits = model(evaluation_features)
    expected_shape = (EVALUATION_SAMPLES, 2)
    if not isinstance(logits, torch.Tensor) or tuple(logits.shape) != expected_shape:
        raise CandidateValidationError(
            f"model must return logits with shape {expected_shape}, got "
            f"{getattr(logits, 'shape', None)}"
        )
    if not torch.isfinite(logits).all().item():
        raise CandidateValidationError("model returned non-finite logits")

    predictions = logits.argmax(dim=1)
    accuracy = (predictions == evaluation_labels).float().mean().item()
    return SeedResult(
        accuracy=round(float(accuracy), 6),
        duration_seconds=round(duration, 6),
        parameter_count=parameter_count,
        train_seed=train_seed,
        evaluation_seed=evaluation_seed,
    )


def aggregate_results(results: list[SeedResult]) -> dict[str, Any]:
    if not results:
        raise ValueError("at least one seed result is required")
    parameter_counts = {result.parameter_count for result in results}
    if len(parameter_counts) != 1:
        raise CandidateValidationError("candidate parameter count changed across seeds")
    return {
        "validation_accuracy": round(
            sum(result.accuracy for result in results) / len(results),
            6,
        ),
        "seed_accuracies": [result.accuracy for result in results],
        "parameter_count": parameter_counts.pop(),
        "duration_seconds": round(
            sum(result.duration_seconds for result in results),
            6,
        ),
        "seed_results": [asdict(result) for result in results],
    }
