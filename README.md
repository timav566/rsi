# ResearchGym

ResearchGym is a local-first environment for studying post-training on small,
executable ML research tasks. The first milestone is intentionally small:

- define and validate a task from a versioned `task.toml` manifest;
- execute an experiment locally with immutable run artifacts;
- enforce a per-episode experiment budget;
- run the same smoke workload in a network-blocked Modal Sandbox;
- keep the environment API compatible with a later TRL `environment_factory` adapter.

The repository does **not** provision GCP, databases, queues, or object storage. Local
files are the source of truth until the task and trajectory schemas stabilize.

## Quick start

Python 3.11–3.14 is supported.

```bash
make bootstrap
source .venv/bin/activate
make check
make smoke
```

The smoke run writes provenance, logs, and metrics under `.researchgym/runs/`.
That directory is intentionally ignored by Git.

Without installing dependencies, the standard-library core and tests can run with:

```bash
make test
make smoke
```

## First research task

`tasks/two_moons` is the first code-edit benchmark candidate. Its PyTorch runtime is
kept out of the core environment and runs in a hardened, CPU-only Docker image. Build
the image, exercise its isolation and contract probes, and reproduce the Day 1
calibration report with:

```bash
make two-moons-calibrate
```

The command is opt-in because it requires Docker and downloads the pinned CPU wheel
on the first build. It is not part of CI.

## CLI

```bash
researchgym list tasks
researchgym validate tasks/smoke_lr
researchgym run tasks/smoke_lr --param learning_rate=0.03 --param seed=7
researchgym show .researchgym/runs/<run-id>
```

`tasks/smoke_lr` is an infrastructure test, not an evaluation task. It simulates a
small stochastic training run in less than a second so the complete experiment
contract can be tested without a GPU.

## Modal

Modal is optional. No Modal resources are created during local setup.

```bash
make modal-setup
make modal-smoke
```

The Modal smoke command runs the same task in a resource-limited Sandbox with
outbound networking disabled. A separate opt-in command checks that the pinned
Qwen/TRL stack can load `Qwen/Qwen3-0.6B` on a T4:

```bash
make modal-qwen-smoke
```

The first Qwen invocation downloads the model and can take several minutes. It is
not part of CI.

## Layout

```text
src/researchgym/        task schema, environment API, local executor, CLI
tasks/                  versioned executable task fixtures
benchmarks/             author-owned calibration harnesses and reference solutions
infra/modal/            optional Modal Sandbox and Qwen smoke apps
infra/docker/           task-specific local sandbox images
configs/                model and training configuration
docs/                   architecture decisions and deferred GCP setup
tests/                  local contract tests
```

## Publish to GitHub

The intended repository is `timav566/researchgym`. Authenticate GitHub CLI as
that account, choose public or private visibility, and publish from the repository
root:

```bash
gh auth logout -h github.com -u tim-strala
gh auth login -h github.com -p https -w
gh auth status

git config user.name "Timofei Vasilevskii"
git config user.email "timav566@users.noreply.github.com"
git add .
git commit -m "chore: bootstrap ResearchGym environment"

# Choose exactly one visibility flag.
gh repo create timav566/researchgym --private --source=. --remote=origin --push
# gh repo create timav566/researchgym --public --source=. --remote=origin --push
```

Using the repository-scoped noreply address prevents the initial commit from
inheriting an unrelated global work email.

## Current boundary

The initial environment exposes experiment launch, metric lookup, and run
comparison. Repository inspection/editing and hidden clean-room verification will
be added with the first real tasks. Keeping those out of the bootstrap prevents a
toy implementation from hardening into the public API prematurely.
