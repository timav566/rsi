"""Run the local smoke task inside a restricted Modal Sandbox."""

from __future__ import annotations

import json
from pathlib import Path

import modal

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = REPO_ROOT / "tasks" / "smoke_lr" / "workspace"

app = modal.App("researchgym-environment")
image = modal.Image.debian_slim(python_version="3.12").add_local_dir(
    str(WORKSPACE), remote_path="/task", copy=True
)


@app.local_entrypoint()
def main(learning_rate: float = 0.03, seed: int = 7) -> None:
    command = (
        "python",
        "/task/experiment.py",
        "--learning-rate",
        str(learning_rate),
        "--seed",
        str(seed),
        "--output",
        "/tmp/researchgym/metrics.json",
    )
    sandbox = modal.Sandbox.create(
        *command,
        app=app,
        image=image,
        timeout=120,
        cpu=(0.5, 2.0),
        memory=(512, 2048),
        block_network=True,
    )
    stdout = sandbox.stdout.read()
    stderr = sandbox.stderr.read()
    sandbox.wait()
    result = {
        "return_code": sandbox.returncode,
        "stdout": stdout,
        "stderr": stderr,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    if sandbox.returncode != 0:
        raise RuntimeError(f"sandbox experiment failed with code {sandbox.returncode}")

