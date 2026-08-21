"""Experiment execution and immutable local run artifacts."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from researchgym.task import TaskSpec, TaskValidationError


@dataclass(frozen=True)
class ExperimentResult:
    run_id: str
    task_id: str
    status: str
    parameters: dict[str, Any]
    metrics: dict[str, Any]
    duration_seconds: float
    return_code: int | None
    run_dir: str


class ExperimentExecutor(Protocol):
    def run(self, task: TaskSpec, parameters: dict[str, Any]) -> ExperimentResult: ...


class LocalExecutor:
    """Run a task in a fresh local directory with a hard wall-clock timeout."""

    def __init__(self, runs_root: str | Path = ".researchgym/runs") -> None:
        self.runs_root = Path(runs_root).resolve()

    def run(self, task: TaskSpec, parameters: dict[str, Any]) -> ExperimentResult:
        normalized = task.normalize_parameters(parameters)
        run_id = _new_run_id()
        run_dir = self.runs_root / run_id
        workspace = run_dir / "workspace"
        output_dir = run_dir / "output"
        run_dir.mkdir(parents=True, exist_ok=False)
        shutil.copytree(task.workspace, workspace)
        output_dir.mkdir()

        command = task.render_command(normalized, output_dir)
        started_at = datetime.now(UTC)
        started = time.monotonic()
        status = "failed"
        return_code: int | None = None
        stdout = ""
        stderr = ""

        try:
            completed = subprocess.run(
                command,
                cwd=workspace,
                capture_output=True,
                text=True,
                timeout=task.timeout_seconds,
                check=False,
            )
            return_code = completed.returncode
            stdout = completed.stdout
            stderr = completed.stderr
            status = "completed" if return_code == 0 else "failed"
        except subprocess.TimeoutExpired as exc:
            stdout = _as_text(exc.stdout)
            stderr = _as_text(exc.stderr)
            status = "timed_out"

        duration = time.monotonic() - started
        (run_dir / "stdout.log").write_text(stdout)
        (run_dir / "stderr.log").write_text(stderr)

        metrics: dict[str, Any] = {}
        metric_path = output_dir / task.metric_file
        if status == "completed":
            if not metric_path.is_file():
                status = "invalid"
                stderr += f"\nExpected metric file was not produced: {metric_path}\n"
                (run_dir / "stderr.log").write_text(stderr)
            else:
                try:
                    loaded_metrics = json.loads(metric_path.read_text())
                    if not isinstance(loaded_metrics, dict):
                        raise ValueError("top-level metric value must be an object")
                    if task.primary_metric not in loaded_metrics:
                        raise ValueError(
                            f"primary metric {task.primary_metric!r} is missing"
                        )
                    metrics = loaded_metrics
                except (json.JSONDecodeError, ValueError) as exc:
                    status = "invalid"
                    stderr += f"\nMetric file is invalid: {exc}\n"
                    (run_dir / "stderr.log").write_text(stderr)

        result = ExperimentResult(
            run_id=run_id,
            task_id=task.task_id,
            status=status,
            parameters=normalized,
            metrics=metrics,
            duration_seconds=round(duration, 6),
            return_code=return_code,
            run_dir=str(run_dir),
        )
        provenance = {
            **asdict(result),
            "runner": "local",
            "task_digest": task.digest(),
            "command": command,
            "started_at": started_at.isoformat(),
            "primary_metric": task.primary_metric,
            "direction": task.direction,
        }
        (run_dir / "result.json").write_text(json.dumps(provenance, indent=2, sort_keys=True))
        return result


def load_result(run_dir: str | Path) -> dict[str, Any]:
    result_path = Path(run_dir) / "result.json"
    if not result_path.is_file():
        raise TaskValidationError(f"missing run result: {result_path}")
    return json.loads(result_path.read_text())


def _new_run_id() -> str:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    return f"{timestamp}-{uuid.uuid4().hex[:10]}"


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    return value.decode(errors="replace") if isinstance(value, bytes) else value
