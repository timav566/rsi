# Initial architecture decisions

## Local files first

Task manifests, workspaces, run metadata, logs, and metrics live on the local
filesystem. This makes schema changes cheap and keeps early debugging independent
of cloud credentials.

The path `.researchgym/runs/<run-id>/` is the immutable unit of provenance:

```text
result.json
stdout.log
stderr.log
workspace/
output/
```

`result.json` records the normalized parameters, rendered command, task-content
digest, timestamps, status, metrics, and primary metric definition.

## Environment boundary

`ResearchEnvironment` owns episode state and exposes three operations:

- `launch_experiment`
- `get_metrics`
- `compare_runs`

That surface can later be exposed as TRL environment tools without coupling the
task schema to TRL. Repository read/write tools and the clean-room verifier are
deferred until their threat model is specified.

## Modal boundary

Modal is an execution backend, not the system of record. The initial Modal app
runs an experiment in a Sandbox with:

- outbound networking blocked;
- bounded CPU and memory;
- a hard timeout;
- no injected credentials;
- task code copied into the image.

The Qwen smoke app is deliberately separate because it installs large training
dependencies, allocates a T4, and downloads a model. It uses a Modal Volume only
as a Hugging Face download cache.

## Deferred choices

- GCP project, Artifact Registry, and Cloud Storage
- distributed queue and worker autoscaling
- hosted metadata database
- trajectory serialization and retention
- hidden verifier packaging
- Docker-in-Docker or microVM isolation for agent-edited repositories
- W&B or MLflow

Each should be introduced only after a local workload requires it.

