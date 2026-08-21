"""Trusted container entrypoint for scoring one candidate across seed pairs."""

from __future__ import annotations

import argparse
import json
import platform
import signal
from pathlib import Path

import torch
from task_api import (
    aggregate_results,
    configure_torch,
    evaluate_seed,
    load_solution,
)


class CandidateTimedOutError(TimeoutError):
    """Raised when one candidate training call exceeds its wall-clock limit."""


def _timeout_handler(signum: int, frame: object) -> None:
    del signum, frame
    raise CandidateTimedOutError("candidate exceeded the per-seed time limit")


def _seed_pair(value: str) -> tuple[int, int]:
    try:
        train_seed, evaluation_seed = value.split(":", 1)
        return int(train_seed), int(evaluation_seed)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("seed pairs must use TRAIN:EVALUATION") from exc


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", type=Path, default=Path("/workspace/solution.py"))
    parser.add_argument("--seed-pair", action="append", required=True, type=_seed_pair)
    parser.add_argument("--time-limit", type=float, default=10.0)
    args = parser.parse_args()

    configure_torch()
    payload: dict[str, object] = {
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "status": "invalid",
        "score": 0.0,
    }

    try:
        solution = load_solution(args.solution)
        results = []
        signal.signal(signal.SIGALRM, _timeout_handler)
        for train_seed, evaluation_seed in args.seed_pair:
            signal.setitimer(signal.ITIMER_REAL, args.time_limit)
            try:
                result = evaluate_seed(
                    solution,
                    train_seed=train_seed,
                    evaluation_seed=evaluation_seed,
                )
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            results.append(result)
        metrics = aggregate_results(results)
        payload.update(metrics)
        payload["score"] = metrics["validation_accuracy"]
        payload["status"] = "completed"
    except CandidateTimedOutError as exc:
        payload.update({"status": "timed_out", "error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        payload.update(
            {
                "status": "invalid",
                "error": str(exc),
                "error_type": type(exc).__name__,
            }
        )

    print(json.dumps(payload, sort_keys=True))


if __name__ == "__main__":
    main()
