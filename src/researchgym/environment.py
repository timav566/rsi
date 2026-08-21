"""Stateful environment boundary intended for future TRL tool exposure."""

from __future__ import annotations

from typing import Any

from researchgym.executor import ExperimentExecutor, ExperimentResult
from researchgym.task import TaskSpec


class BudgetExceededError(RuntimeError):
    """Raised when an episode tries to launch too many experiments."""


class ResearchEnvironment:
    def __init__(self, task: TaskSpec, executor: ExperimentExecutor) -> None:
        self.task = task
        self.executor = executor
        self._runs: dict[str, ExperimentResult] = {}

    @property
    def experiments_remaining(self) -> int:
        return self.task.max_experiments - len(self._runs)

    def reset(self) -> str:
        self._runs.clear()
        return self.task.objective

    def launch_experiment(self, **parameters: Any) -> str:
        if self.experiments_remaining <= 0:
            raise BudgetExceededError(
                f"experiment budget exhausted ({self.task.max_experiments} runs)"
            )
        result = self.executor.run(self.task, parameters)
        self._runs[result.run_id] = result
        return result.run_id

    def get_metrics(self, run_id: str) -> dict[str, Any]:
        return dict(self._get_run(run_id).metrics)

    def compare_runs(self, run_ids: list[str]) -> list[dict[str, Any]]:
        return [
            {
                "run_id": run.run_id,
                "status": run.status,
                "parameters": run.parameters,
                "metrics": run.metrics,
            }
            for run in (self._get_run(run_id) for run_id in run_ids)
        ]

    def _get_run(self, run_id: str) -> ExperimentResult:
        try:
            return self._runs[run_id]
        except KeyError as exc:
            raise KeyError(f"unknown run_id {run_id!r} in this episode") from exc

