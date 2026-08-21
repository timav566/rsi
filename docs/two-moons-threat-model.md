# Two-moons task threat model

## Boundary

Qwen inference runs locally and produces text patches. Model inference is trusted not
to execute those patches by itself. The task's `solution.py` becomes untrusted as soon
as an agent can edit it, and every import or execution of that file must happen in the
task container.

The Week 1 Docker boundary is intended for a local, single-user research prototype.
It protects the host from routine mistakes and unsophisticated hostile code; it is not
a production multi-tenant boundary or a claim of resistance to container escapes.

## Assets

- The host filesystem, user credentials, Docker socket, and network access must not be
  reachable from candidate code.
- The task manifest, public experiment harness, visible seeds, and starting solution
  are public to the agent.
- Reserved seed pairs and author reference solutions remain outside the agent-visible
  workspace. They are calibration inputs in Day 1 and become verifier inputs in Day 4.
- Public metrics are experiment feedback. They are not authoritative final scores.

## Controls

Calibration mounts only a temporary directory containing `solution.py`, read-only, at
`/workspace`. The container runs as UID/GID 65532 with no network, no capabilities,
`no-new-privileges`, a read-only root filesystem, a bounded tmpfs, and explicit CPU,
memory, process, and wall-clock limits. The image contains trusted task runtime code
and receives no host environment variables or secrets other than a fixed Python hash
seed.

Candidate output is treated as untrusted. The runtime checks the returned object,
trainable parameter count, training duration, output shape, and finite logits before
computing accuracy. A crash, timeout, invalid model, or hard-limit violation scores
zero during calibration.

## Known limitations and deferred work

The public experiment imports candidate code into the same Python process as its
visible evaluator, so a malicious candidate may forge public feedback. That does not
grant a final score and will be replaced by the independent Day 4 verifier, which must
compute labels and scores outside the candidate container.

Docker Desktop is not sufficient for arbitrary multi-tenant adversaries. If the
project later accepts externally supplied tasks or users, execution should move to a
dedicated Linux worker or managed microVM boundary. Firecracker is intentionally not
part of the local macOS prototype.
