"""Small dependency-free command-line interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from researchgym.executor import LocalExecutor, load_result
from researchgym.task import TaskValidationError, load_task, task_summary


def _parameter(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("parameters must use NAME=VALUE")
    name, raw = value.split("=", 1)
    if not name:
        raise argparse.ArgumentTypeError("parameter name cannot be empty")
    return name, raw


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="researchgym")
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="list task manifests")
    list_parser.add_argument("tasks_root", nargs="?", default="tasks")

    validate_parser = subparsers.add_parser("validate", help="validate a task")
    validate_parser.add_argument("task_dir")

    run_parser = subparsers.add_parser("run", help="run one local experiment")
    run_parser.add_argument("task_dir")
    run_parser.add_argument("--param", action="append", default=[], type=_parameter)
    run_parser.add_argument("--runs-dir", default=".researchgym/runs")

    show_parser = subparsers.add_parser("show", help="show a stored run")
    show_parser.add_argument("run_dir")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "list":
            manifests = sorted(Path(args.tasks_root).glob("*/task.toml"))
            for manifest in manifests:
                task = load_task(manifest.parent)
                print(f"{task.task_id}\t{manifest.parent}")
            return 0

        if args.command == "validate":
            print(task_summary(load_task(args.task_dir)))
            return 0

        if args.command == "run":
            parameters: dict[str, Any] = dict(args.param)
            result = LocalExecutor(args.runs_dir).run(load_task(args.task_dir), parameters)
            print(json.dumps(result.__dict__, indent=2, sort_keys=True))
            return 0 if result.status == "completed" else 1

        if args.command == "show":
            print(json.dumps(load_result(args.run_dir), indent=2, sort_keys=True))
            return 0
    except (TaskValidationError, OSError) as exc:
        print(f"error: {exc}")
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

