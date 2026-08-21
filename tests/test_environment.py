from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from researchgym.environment import BudgetExceededError, ResearchEnvironment
from researchgym.executor import LocalExecutor
from researchgym.task import load_task


TASK_DIR = Path(__file__).resolve().parents[1] / "tasks" / "smoke_lr"


class EnvironmentTest(unittest.TestCase):
    def test_local_run_records_metrics_and_provenance(self) -> None:
        task = load_task(TASK_DIR)
        with tempfile.TemporaryDirectory() as temporary_directory:
            environment = ResearchEnvironment(task, LocalExecutor(temporary_directory))
            run_id = environment.launch_experiment(learning_rate=0.03, seed=7)
            metrics = environment.get_metrics(run_id)

            self.assertGreater(metrics["validation_accuracy"], 0.88)
            result_path = Path(temporary_directory) / run_id / "result.json"
            provenance = json.loads(result_path.read_text())
            self.assertEqual(provenance["status"], "completed")
            self.assertEqual(provenance["task_digest"], task.digest())
            self.assertEqual(environment.experiments_remaining, 5)

    def test_enforces_episode_budget(self) -> None:
        task = load_task(TASK_DIR)
        with tempfile.TemporaryDirectory() as temporary_directory:
            environment = ResearchEnvironment(task, LocalExecutor(temporary_directory))
            for seed in range(task.max_experiments):
                environment.launch_experiment(seed=seed)

            with self.assertRaises(BudgetExceededError):
                environment.launch_experiment(seed=999)


if __name__ == "__main__":
    unittest.main()

