# Week 1 plan: one trustworthy research episode

**Working window:** 24-28 August 2026 (five working days)

## Objective

Move ResearchGym from a parameter-only synthetic smoke test to one small but real
research task that can be exercised end to end. By Friday, a scripted researcher
must be able to inspect an editable workspace, make a bounded change, run up to the
task budget, submit a final workspace, and receive a score from an independent
verifier. The complete episode must be reproducible and leave a useful trajectory.

The purpose of the week is to validate the environment contract and its safety
boundary. It is not to train a model yet.

## Definition of done

Week 1 is complete only when all of the following are true:

- One CPU-scale code-edit task has a versioned public brief, deterministic baseline,
  fixed experiment budget, and hidden final evaluation.
- The baseline, a deliberately weak change, and a known-good change produce the
  expected score ordering on repeated clean runs.
- A fresh scripted episode completes without manual changes outside the environment
  API and improves on the baseline by a threshold fixed before the final run.
- Every agent-controlled process runs in a hardened Docker container with outbound
  networking disabled, no injected credentials, a hard timeout, and explicit CPU,
  memory, and process limits. `LocalExecutor` remains documented and tested as a
  trusted-development backend only.
- The verifier runs on a clean copy, owns its private inputs outside the agent-visible
  workspace, and recomputes the final score rather than trusting experiment output.
- An episode produces a versioned event trace plus immutable run evidence: task and
  workspace digests, normalized inputs, commands, timestamps, status, logs, metrics,
  budget state, and final verifier result.
- Resetting the task restores an identical starting digest. Repeating a run with the
  same seed produces the same score, or stays within a tolerance declared by the task.
- The local CI gate is green, the existing smoke task still works, and the real task
  passes through the local Docker sandbox. Modal parity is optional this week.

## Week-one isolation decision

Run the small Qwen model locally on CPU; model inference does not itself require a
sandbox. Only code produced or edited by the model crosses the untrusted-execution
boundary, and that code must run inside Docker.

The experiment container must run as a non-root user with no network, no added Linux
capabilities, `no-new-privileges`, a read-only root filesystem, a writable temporary
filesystem, explicit CPU/memory/PID limits, and only the episode workspace mounted.
Never mount the Docker socket, home directory, repository root, credentials, or hidden
verifier inputs. Build the image from trusted project-owned files; the agent may edit
task files but not the image definition or container launch arguments.

Docker is sufficient for a local single-user prototype and protects against ordinary
mistakes and unsophisticated hostile code. It is not the final boundary for arbitrary
multi-tenant workloads. Firecracker is deferred because it requires a Linux/KVM host
and cannot run natively on the current macOS machine. If stronger isolation becomes a
requirement, use a managed microVM service or a dedicated Linux worker rather than
adding nested local virtualization during Week 1.

## Default task choice

Start with a tiny code-edit ML task that runs on CPU in under 30 seconds. The public
workspace should contain a small training program and visible development data; the
hidden verifier should evaluate the submitted program on held-out seeds or examples.
Prefer a dependency-light classifier or optimizer over a full transformer task.

The candidate is accepted on Day 1 only if it satisfies this rubric:

- a baseline is deterministic and completes comfortably inside the timeout;
- at least two legitimate improvement strategies exist;
- the objective cannot be solved by merely printing or editing a metric file;
- hidden evaluation is meaningfully different from the visible experiment while
  remaining representative of it;
- a known-good solution demonstrates headroom without requiring a GPU; and
- all task inputs can be packaged for offline execution.

If no candidate meets the rubric by noon on Day 1, use a small, generated binary
classification task with hidden seeds. Do not spend the week searching for a more
impressive benchmark.

## Execution plan

### Day 1 — Freeze the contract and choose the task

**Work**

- Capture the current baseline with `make check` and `make smoke`.
- Write a one-page task brief: objective, public inputs, editable paths, experiment
  feedback, hidden evaluation, budget, timeout, reproducibility tolerance, and the
  baseline/improvement threshold.
- Select and run the baseline, weak, and known-good implementations at least three
  times each. Record score spread and wall-clock time.
- Write the initial threat model. Separate trusted task authoring, agent-visible
  workspace, sandbox execution, and private verification.
- Settle the week-one semantics:
  - validation failures before execution do not consume experiment budget;
  - an experiment consumes budget once sandbox execution starts, regardless of its
    terminal status;
  - experiment metrics are feedback, while only the verifier assigns the final score;
  - the trace is append-only and schema-versioned; and
  - failed, timed-out, and invalid runs retain the same minimum provenance as
    successful runs.

**Exit gate**

The task brief and threat model are reviewable, the known-good solution clears the
predeclared threshold, and no unresolved design choice blocks schema work.

### Day 2 — Define schemas and provenance

**Work**

- Extend the task contract only as needed for an editable public workspace and an
  independent verifier. Private verifier material must not be placed beneath a path
  copied to the agent workspace.
- Define a small versioned episode record and JSONL event schema. Required event
  families are episode start/reset, workspace read, patch application, experiment
  request/result, final submission, verifier result, and episode termination.
- Put task digest, starting workspace digest, sequence number, budget state, and
  relevant run identifiers on the trace so ordering and provenance are unambiguous.
- Harden manifest and result validation: safe relative paths, declared placeholders,
  finite numeric primary metrics, supported schema versions, positive budgets, and
  actionable validation errors.
- Add fixture-driven tests for every accepted and rejected schema case before adding
  the task-specific logic.

**Exit gate**

Both the original smoke task and the new task validate; malformed manifests, metric
files, paths, and trace events fail deterministically with focused tests.

### Day 3 — Add the bounded workspace and sandbox boundary

**Work**

- Add the minimum workspace operations needed for the first task: list files, read a
  UTF-8 text file, and apply a patch. Do not expose a general host shell in week one.
- Enforce an editable-path allowlist, path containment, symlink rejection, file and
  patch size limits, and stable error responses. Record every operation in the trace.
- Make reset create a fresh workspace from the versioned task source and verify its
  digest before the episode begins.
- Route execution of agent-modified files through the bounded sandbox. Keep the local
  subprocess backend available only for trusted author-controlled fixtures.
- Ensure timeout handling terminates the full process tree and that every terminal
  status writes logs and a result record.
- Test traversal attempts, absolute paths, symlinks, oversized patches, non-zero exit,
  timeout, missing metrics, malformed metrics, and budget exhaustion.

**Exit gate**

A scripted client can reset, inspect, patch, and run the workspace entirely through
the environment API, while the adversarial path and execution tests all pass.

### Day 4 — Build and calibrate independent verification

**Work**

- Implement the chosen task and package all public execution inputs for offline use.
- Run the verifier against a clean submitted-workspace copy with private seeds or data
  mounted separately and read-only.
- Make the verifier ignore agent-authored metric files and recompute its score from
  observable task behavior.
- Exercise obvious attacks: forged metrics, reads outside the workspace, hidden-input
  discovery, output-path replacement, seed overfitting, deletion of required files,
  excessive output, hangs, and attempted network access.
- Re-run baseline, weak, and known-good submissions on the frozen verifier. Lock the
  acceptance threshold and store the calibration evidence.

**Exit gate**

The verifier gives stable, correctly ordered scores; the known-good submission passes
the frozen threshold; and the tested bypasses fail closed without exposing secrets.

### Day 5 — Prove the episode and close the week

**Work**

- Run at least three fresh end-to-end scripted episodes from clean resets. One should
  succeed, one should include a failed or invalid experiment, and one should exhaust
  the experiment budget.
- Confirm trace ordering, digests, budget accounting, terminal statuses, and final
  scores directly from the stored artifacts.
- Run the new task through the hardened local Docker path with networking blocked.
  If time permits, run the same task once through Modal as a portability check, but
  do not make remote credentials or availability part of the Week 1 gate.
- Add a single documented local command for the complete week-one acceptance suite,
  while retaining fast unit tests for CI.
- Update architecture and task-authoring notes with decisions actually implemented,
  not speculative cloud design.
- Write a short evidence report containing commands, artifact locations, scores,
  timings, limitations, and the recommended Week 2 decision.

**Exit gate**

All definition-of-done checks pass from a clean checkout, evidence is reviewable, and
the team makes an explicit go/no-go decision on collecting demonstrations in Week 2.

## Test matrix

The acceptance suite should cover these boundaries rather than merely increase the
test count:

| Boundary | Required evidence |
| --- | --- |
| Task contract | Valid manifests load; bad versions, budgets, paths, and placeholders fail |
| Workspace | Reset is clean; traversal, symlinks, and disallowed edits are rejected |
| Budget | Started failures count; pre-execution validation failures do not |
| Execution | Success, non-zero exit, timeout, and process cleanup are recorded |
| Metrics | Missing, malformed, non-object, non-finite, and absent-primary metrics fail |
| Provenance | Task/workspace digests, commands, inputs, logs, and timestamps are present |
| Trace | Events are ordered, versioned, append-only, and tied to the episode and runs |
| Verification | Final score is recomputed on a clean copy with private inputs |
| Isolation | No network, credentials, host paths, or private verifier data reach the task |
| Regression | Existing CLI, smoke task, lint, unit tests, and CI continue to pass |

## Scope guardrails

Explicitly defer the following:

- Qwen fine-tuning, TRL integration, reward design, or evaluation of a learned agent;
- multiple real benchmarks or a generalized benchmark marketplace;
- GCP, hosted databases, queues, autoscaling, Artifact Registry, W&B, or MLflow;
- production-grade multi-tenant isolation and arbitrary shell access;
- distributed episodes, resume across machines, and long-term artifact retention; and
- premature abstraction of task-specific behavior that has only one implementation.

## Priority and cut line

This is an aggressive but workable five-day plan only if the implementation stays
narrow. If work slips, preserve the task, trace, sandbox boundary, clean verifier,
and their tests. Cut generic CLI polish, reusable task-authoring helpers, trace replay,
and support for a second execution backend first. It is acceptable for the first real
task adapter to contain task-specific code; it is not acceptable to run agent-edited
code unsandboxed or to let experiment output determine the final score.

## Risks and controls

- **Task selection consumes the week.** Timebox it to noon on Day 1 and fall back to
  the generated classification task.
- **The task rewards verifier gaming.** Keep experiment feedback separate from final
  scoring, use private inputs, and calibrate with adversarial submissions.
- **Local execution is mistaken for isolation.** Label `LocalExecutor` as trusted-only
  and require the sandbox for all agent-modified code.
- **The trajectory schema freezes too early.** Version a minimal event envelope and
  keep task-specific payloads extensible; do not design a training dataset yet.
- **Container hardening is incomplete.** Centralize and test the Docker launch policy;
  never accept container arguments or mounts from an agent-controlled workspace.
- **The known-good solution overfits the verifier.** Freeze public/hidden splits and
  acceptance thresholds before the final end-to-end run.

## Week 2 decision gate

Proceed to demonstration collection and a TRL adapter only if the task produces
stable scores, traces contain enough information to reconstruct decisions, and the
sandbox/verifier boundary survives the week-one adversarial checks. Otherwise, spend
Week 2 fixing the contract or benchmark rather than training on unreliable episodes.
