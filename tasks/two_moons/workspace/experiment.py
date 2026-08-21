"""Run public two-moons evaluation across the visible seed pairs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import solution
from task_api import VISIBLE_SEED_PAIRS, aggregate_results, configure_torch, evaluate_seed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    configure_torch()
    results = [
        evaluate_seed(
            solution,
            train_seed=train_seed,
            evaluation_seed=evaluation_seed,
        )
        for train_seed, evaluation_seed in VISIBLE_SEED_PAIRS
    ]
    metrics = aggregate_results(results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(metrics, indent=2, sort_keys=True))
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
