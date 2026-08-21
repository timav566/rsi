"""Versioned task manifests and parameter validation."""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class TaskValidationError(ValueError):
    """Raised when a task manifest or experiment request is invalid."""


@dataclass(frozen=True)
class ParameterSpec:
    name: str
    kind: str
    default: Any
    minimum: float | int | None = None
    maximum: float | int | None = None
    choices: tuple[Any, ...] = ()

    def coerce(self, value: Any) -> Any:
        try:
            if self.kind == "float":
                parsed = float(value)
            elif self.kind == "int":
                parsed = int(value)
            elif self.kind == "str":
                parsed = str(value)
            elif self.kind == "bool":
                if isinstance(value, bool):
                    parsed = value
                elif str(value).lower() in {"1", "true", "yes"}:
                    parsed = True
                elif str(value).lower() in {"0", "false", "no"}:
                    parsed = False
                else:
                    raise ValueError
            else:
                raise TaskValidationError(f"unsupported parameter type {self.kind!r}")
        except (TypeError, ValueError) as exc:
            raise TaskValidationError(
                f"parameter {self.name!r} must be of type {self.kind}"
            ) from exc

        if self.minimum is not None and parsed < self.minimum:
            raise TaskValidationError(
                f"parameter {self.name!r} must be >= {self.minimum}"
            )
        if self.maximum is not None and parsed > self.maximum:
            raise TaskValidationError(
                f"parameter {self.name!r} must be <= {self.maximum}"
            )
        if self.choices and parsed not in self.choices:
            raise TaskValidationError(
                f"parameter {self.name!r} must be one of {list(self.choices)!r}"
            )
        return parsed


@dataclass(frozen=True)
class TaskSpec:
    root: Path
    schema_version: int
    task_id: str
    title: str
    objective: str
    max_experiments: int
    timeout_seconds: int
    command: tuple[str, ...]
    metric_file: str
    primary_metric: str
    direction: str
    parameters: dict[str, ParameterSpec]

    @property
    def workspace(self) -> Path:
        return self.root / "workspace"

    def normalize_parameters(self, supplied: dict[str, Any]) -> dict[str, Any]:
        unknown = sorted(set(supplied) - set(self.parameters))
        if unknown:
            raise TaskValidationError(f"unknown parameters: {', '.join(unknown)}")

        normalized: dict[str, Any] = {}
        for name, spec in self.parameters.items():
            value = supplied.get(name, spec.default)
            normalized[name] = spec.coerce(value)
        return normalized

    def render_command(self, parameters: dict[str, Any], output_dir: Path) -> list[str]:
        values = {**parameters, "output_dir": str(output_dir)}
        try:
            return [part.format_map(values) for part in self.command]
        except KeyError as exc:
            raise TaskValidationError(
                f"command references undeclared placeholder {exc.args[0]!r}"
            ) from exc

    def digest(self) -> str:
        digest = hashlib.sha256()
        for path in sorted(p for p in self.root.rglob("*") if p.is_file()):
            digest.update(str(path.relative_to(self.root)).encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()


def load_task(task_dir: str | Path) -> TaskSpec:
    root = Path(task_dir).resolve()
    manifest_path = root / "task.toml"
    if not manifest_path.is_file():
        raise TaskValidationError(f"missing task manifest: {manifest_path}")
    if not (root / "workspace").is_dir():
        raise TaskValidationError(f"missing task workspace: {root / 'workspace'}")

    with manifest_path.open("rb") as handle:
        raw = tomllib.load(handle)

    try:
        experiment = raw["experiment"]
        budget = raw["budget"]
        parameter_data = raw.get("parameters", {})
        parameters = {
            name: ParameterSpec(
                name=name,
                kind=spec["type"],
                default=spec["default"],
                minimum=spec.get("min"),
                maximum=spec.get("max"),
                choices=tuple(spec.get("choices", [])),
            )
            for name, spec in parameter_data.items()
        }
        task = TaskSpec(
            root=root,
            schema_version=int(raw["schema_version"]),
            task_id=str(raw["id"]),
            title=str(raw["title"]),
            objective=str(raw["objective"]),
            max_experiments=int(budget["max_experiments"]),
            timeout_seconds=int(budget["timeout_seconds"]),
            command=tuple(str(part) for part in experiment["command"]),
            metric_file=str(experiment["metric_file"]),
            primary_metric=str(experiment["primary_metric"]),
            direction=str(experiment["direction"]),
            parameters=parameters,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise TaskValidationError(f"invalid task manifest {manifest_path}: {exc}") from exc

    if task.schema_version != 1:
        raise TaskValidationError(f"unsupported schema version: {task.schema_version}")
    if task.max_experiments < 1 or task.timeout_seconds < 1:
        raise TaskValidationError("task budgets must be positive")
    if task.direction not in {"maximize", "minimize"}:
        raise TaskValidationError("experiment.direction must be 'maximize' or 'minimize'")
    task.normalize_parameters({})
    task.render_command(task.normalize_parameters({}), Path("/tmp/researchgym-validation"))
    return task


def task_summary(task: TaskSpec) -> str:
    return json.dumps(
        {
            "id": task.task_id,
            "title": task.title,
            "objective": task.objective,
            "max_experiments": task.max_experiments,
            "primary_metric": task.primary_metric,
            "direction": task.direction,
            "parameters": sorted(task.parameters),
            "digest": task.digest(),
        },
        indent=2,
        sort_keys=True,
    )

