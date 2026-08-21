from __future__ import annotations

import ast
import unittest
from pathlib import Path

from benchmarks.two_moons.calibrate import RESERVED_SEED_PAIRS
from researchgym.task import load_task

REPO_ROOT = Path(__file__).resolve().parents[1]
TASK_DIR = REPO_ROOT / "tasks" / "two_moons"
WORKSPACE = TASK_DIR / "workspace"


def _literal_assignment(path: Path, name: str) -> object:
    module = ast.parse(path.read_text())
    for node in module.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return ast.literal_eval(node.value)
    raise AssertionError(f"assignment {name!r} was not found in {path}")


class TwoMoonsContractTest(unittest.TestCase):
    def test_manifest_uses_existing_schema_and_budget(self) -> None:
        task = load_task(TASK_DIR)

        self.assertEqual(task.task_id, "classification.two-moons-v1")
        self.assertEqual(task.max_experiments, 6)
        self.assertEqual(task.timeout_seconds, 30)
        self.assertEqual(task.parameters, {})
        self.assertEqual(task.primary_metric, "validation_accuracy")

    def test_solution_exposes_the_single_editable_interface(self) -> None:
        solution_path = WORKSPACE / "solution.py"
        module = ast.parse(solution_path.read_text())
        functions = {
            node.name: node
            for node in module.body
            if isinstance(node, ast.FunctionDef)
        }

        train_model = functions["train_model"]
        self.assertEqual(
            [argument.arg for argument in train_model.args.args],
            ["train_features", "train_labels"],
        )
        self.assertEqual(
            [argument.arg for argument in train_model.args.kwonlyargs],
            ["seed"],
        )
        self.assertEqual(
            sorted(path.name for path in WORKSPACE.glob("*.py")),
            ["experiment.py", "solution.py", "task_api.py"],
        )

    def test_visible_and_reserved_seeds_are_disjoint(self) -> None:
        visible_pairs = _literal_assignment(WORKSPACE / "task_api.py", "VISIBLE_SEED_PAIRS")
        visible_seeds = {seed for pair in visible_pairs for seed in pair}
        reserved_seeds = {seed for pair in RESERVED_SEED_PAIRS for seed in pair}

        self.assertEqual(len(visible_pairs), 3)
        self.assertEqual(len(RESERVED_SEED_PAIRS), 10)
        self.assertTrue(visible_seeds.isdisjoint(reserved_seeds))

    def test_task_image_pins_runtime_without_core_dependency(self) -> None:
        dockerfile = (REPO_ROOT / "infra" / "docker" / "two_moons.Dockerfile").read_text()
        pyproject = (REPO_ROOT / "pyproject.toml").read_text()

        self.assertIn("FROM python:3.12-slim", dockerfile)
        self.assertIn("ARG TORCH_VERSION=2.13.0", dockerfile)
        self.assertEqual(pyproject.count('"torch==2.13.0"'), 1)


if __name__ == "__main__":
    unittest.main()
