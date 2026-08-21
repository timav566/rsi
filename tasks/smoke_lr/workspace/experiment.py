"""Fast deterministic stand-in for a stochastic training experiment."""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--learning-rate", type=float, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    distance = math.log10(args.learning_rate) - math.log10(0.03)
    validation_accuracy = 0.68 + 0.22 * math.exp(-(distance**2) / 0.32)
    validation_accuracy += rng.uniform(-0.004, 0.004)
    validation_accuracy = round(min(validation_accuracy, 0.999), 6)
    metrics = {
        "validation_accuracy": validation_accuracy,
        "validation_loss": round(-math.log(validation_accuracy), 6),
        "learning_rate": args.learning_rate,
        "seed": args.seed,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(metrics, indent=2, sort_keys=True))
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()

