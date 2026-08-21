"""Build the task image and calibrate reference solutions on reserved seeds."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
TASK_ROOT = REPO_ROOT / "tasks" / "two_moons"
IMAGE_NAME = "researchgym-two-moons:day1"
RESERVED_SEED_PAIRS = tuple((3100 + index, 4100 + index) for index in range(1, 11))
REPEATS = 3


def _task_digest() -> str:
    digest = hashlib.sha256()
    for path in sorted(path for path in TASK_ROOT.rglob("*") if path.is_file()):
        digest.update(str(path.relative_to(TASK_ROOT)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _docker_base(workspace: Path | None = None) -> list[str]:
    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=268435456",
        "--cpus",
        "2",
        "--memory",
        "2g",
        "--pids-limit",
        "128",
        "--user",
        "65532:65532",
        "--env",
        "PYTHONHASHSEED=0",
    ]
    if workspace is not None:
        command.extend(
            [
                "--mount",
                f"type=bind,src={workspace},dst=/workspace,readonly",
            ]
        )
    return command


def _parse_json_output(completed: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    if completed.returncode != 0:
        raise RuntimeError(
            f"container exited with {completed.returncode}: {completed.stderr.strip()}"
        )
    try:
        payload = json.loads(completed.stdout.strip())
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"container returned invalid JSON: {completed.stdout!r}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("container JSON must be an object")
    return payload


def _run_image_script(script: str, workspace: Path | None = None) -> dict[str, Any]:
    command = _docker_base(workspace)
    command.extend(
        [
            "--entrypoint",
            "python",
            IMAGE_NAME,
            f"/opt/two_moons/{script}",
        ]
    )
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    return _parse_json_output(completed)


def _run_public_experiment(workspace: Path) -> dict[str, Any]:
    command = _docker_base(workspace)
    command.extend(
        [
            "--entrypoint",
            "python",
            IMAGE_NAME,
            "/workspace/experiment.py",
            "--output",
            "/tmp/metrics.json",
        ]
    )
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    return _parse_json_output(completed)


def _run_candidate(
    workspace: Path,
    seed_pairs: tuple[tuple[int, int], ...],
    *,
    time_limit: float = 10.0,
) -> dict[str, Any]:
    container_name = f"researchgym-two-moons-{uuid.uuid4().hex[:12]}"
    command = _docker_base(workspace)
    command[3:3] = ["--name", container_name]
    command.append(IMAGE_NAME)
    command.extend(["--solution", "/workspace/solution.py"])
    for train_seed, evaluation_seed in seed_pairs:
        command.extend(["--seed-pair", f"{train_seed}:{evaluation_seed}"])
    command.extend(["--time-limit", str(time_limit)])

    outer_timeout = max(30.0, len(seed_pairs) * (time_limit + 2.0))
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=outer_timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        subprocess.run(
            ["docker", "rm", "--force", container_name],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return {"status": "timed_out", "score": 0.0, "error": "outer timeout"}
    return _parse_json_output(completed)


def _stage_solution(source: Path, destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copy2(source, destination / "solution.py")
    return destination


def _calibrate_solution(workspace: Path) -> dict[str, Any]:
    runs = [
        _run_candidate(workspace, RESERVED_SEED_PAIRS)
        for _ in range(REPEATS)
    ]
    scores = [float(run.get("score", 0.0)) for run in runs]
    parameter_counts = sorted(
        {
            int(run["parameter_count"])
            for run in runs
            if "parameter_count" in run
        }
    )
    return {
        "mean_score": round(sum(scores) / len(scores), 6),
        "parameter_counts": parameter_counts,
        "runs": runs,
        "score_spread": round(max(scores) - min(scores), 6),
    }


def _build_image() -> str:
    subprocess.run(
        [
            "docker",
            "build",
            "--file",
            "infra/docker/two_moons.Dockerfile",
            "--tag",
            IMAGE_NAME,
            ".",
        ],
        cwd=REPO_ROOT,
        check=True,
    )
    completed = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE_NAME],
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def _timeout_contract_test(root: Path) -> dict[str, Any]:
    workspace = root / "timeout"
    workspace.mkdir()
    (workspace / "solution.py").write_text(
        "import time\n"
        "def train_model(train_features, train_labels, *, seed):\n"
        "    time.sleep(1.0)\n"
    )
    return _run_candidate(workspace, ((1, 2),), time_limit=0.1)


def _criteria(
    solutions: dict[str, dict[str, Any]],
    isolation: dict[str, Any],
    contract_tests: dict[str, Any],
    public_experiment: dict[str, Any],
    timeout_test: dict[str, Any],
) -> dict[str, bool]:
    constant = float(solutions["constant"]["mean_score"])
    baseline = float(solutions["baseline"]["mean_score"])
    known_good = float(solutions["known_good"]["mean_score"])
    runs_completed = all(
        run.get("status") == "completed"
        for solution in solutions.values()
        for run in solution["runs"]
    )
    stable = all(float(solution["score_spread"]) <= 0.002 for solution in solutions.values())
    return {
        "constant_is_balanced": 0.49 <= constant <= 0.51,
        "baseline_in_expected_range": 0.80 <= baseline <= 0.90,
        "container_isolation": all(bool(value) for value in isolation.values()),
        "contract_tests_pass": contract_tests.get("passed") is True,
        "known_good_has_headroom": known_good - baseline >= 0.07,
        "known_good_meets_floor": known_good >= 0.95,
        "public_experiment_passes": (
            0.80 <= float(public_experiment.get("validation_accuracy", 0.0)) <= 0.90
            and len(public_experiment.get("seed_accuracies", [])) == 3
            and int(public_experiment.get("parameter_count", -1)) == 6
        ),
        "repeated_runs_are_stable": stable,
        "runs_completed": runs_completed,
        "timeout_scores_zero": (
            timeout_test.get("status") == "timed_out"
            and float(timeout_test.get("score", -1.0)) == 0.0
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO_ROOT / "docs" / "two-moons-calibration.json",
    )
    args = parser.parse_args()

    image_id = _build_image()
    scratch_root = REPO_ROOT / ".researchgym" / "calibration"
    scratch_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="two-moons-", dir=scratch_root) as temporary:
        root = Path(temporary)
        workspaces = {
            "constant": _stage_solution(
                REPO_ROOT / "benchmarks" / "two_moons" / "solutions" / "constant.py",
                root / "constant",
            ),
            "baseline": _stage_solution(
                TASK_ROOT / "workspace" / "solution.py",
                root / "baseline",
            ),
            "known_good": _stage_solution(
                REPO_ROOT / "benchmarks" / "two_moons" / "solutions" / "known_good.py",
                root / "known-good",
            ),
        }
        public_workspace = root / "public"
        shutil.copytree(TASK_ROOT / "workspace", public_workspace)
        isolation = _run_image_script("isolation_probe.py", workspaces["baseline"])
        contract_tests = _run_image_script("container_self_test.py")
        public_experiment = _run_public_experiment(public_workspace)
        timeout_test = _timeout_contract_test(root)
        solutions = {
            name: _calibrate_solution(workspace)
            for name, workspace in workspaces.items()
        }

    baseline_score = float(solutions["baseline"]["mean_score"])
    known_good_score = float(solutions["known_good"]["mean_score"])
    threshold = round(baseline_score + 0.5 * (known_good_score - baseline_score), 4)
    criteria = _criteria(
        solutions,
        isolation,
        contract_tests,
        public_experiment,
        timeout_test,
    )
    first_run = solutions["baseline"]["runs"][0]
    report = {
        "calibrated": all(criteria.values()),
        "criteria": criteria,
        "generated_at": datetime.now(UTC).isoformat(),
        "image": {"id": image_id, "name": IMAGE_NAME},
        "isolation": isolation,
        "public_experiment": public_experiment,
        "reserved_seed_pairs": [list(pair) for pair in RESERVED_SEED_PAIRS],
        "runtime": {
            "python_version": first_run.get("python_version"),
            "torch_version": first_run.get("torch_version"),
        },
        "schema_version": 1,
        "solutions": solutions,
        "success_threshold": threshold,
        "task_digest": _task_digest(),
        "task_id": "classification.two-moons-v1",
        "tests": {
            "container_contract": contract_tests,
            "timeout": timeout_test,
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["calibrated"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
