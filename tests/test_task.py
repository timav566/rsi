from __future__ import annotations

import unittest
from pathlib import Path

from researchgym.task import TaskValidationError, load_task


TASK_DIR = Path(__file__).resolve().parents[1] / "tasks" / "smoke_lr"


class TaskSpecTest(unittest.TestCase):
    def test_loads_and_normalizes_defaults(self) -> None:
        task = load_task(TASK_DIR)

        self.assertEqual(task.task_id, "smoke.lr-tuning")
        self.assertEqual(task.normalize_parameters({}), {"learning_rate": 0.001, "seed": 0})
        self.assertEqual(len(task.digest()), 64)

    def test_rejects_unknown_and_out_of_range_parameters(self) -> None:
        task = load_task(TASK_DIR)

        with self.assertRaises(TaskValidationError):
            task.normalize_parameters({"unknown": 1})
        with self.assertRaises(TaskValidationError):
            task.normalize_parameters({"learning_rate": 2.0})


if __name__ == "__main__":
    unittest.main()

