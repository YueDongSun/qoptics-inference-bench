"""Task directory structure checks.

The directory layout and the Harbor schema 1.4 manifest are the engineering
contract in ``docs/adr/0004-harbor-task-package.md``. Scientific contents of
a task are defined by the owner in ``spec/TASKS.md``.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from qoinfer.taskfmt.baseline import (
    BUILD_TIMEOUT_SEC,
    NETWORK_MODE,
    PACKAGE_ORG,
    PYTEST_SPEC,
    PYTHON_IMAGE,
    SCHEMA_VERSION,
    UV_IMAGE,
    VERIFIER_ENVIRONMENT_MODE,
    WORKDIR,
)

TASK_ID_RE = re.compile(r"^([a-z][a-z0-9_]*?)_([0-9]{3})_([a-z0-9_]+)$")

REQUIRED_FILES: tuple[str, ...] = (
    "task.toml",
    "instruction.md",
    "environment/Dockerfile",
    "solution/solve.sh",
    "tests/test.sh",
    "tests/test_outputs.py",
    "tests/Dockerfile",
)

_METADATA_KEYS: tuple[str, ...] = (
    "id",
    "family",
    "difficulty",
    "spec_ref",
    "timeout_sec",
    "author",
    "status",
    "format_demo",
)

_ROOT_KEYS = frozenset(
    {
        "schema_version",
        "artifacts",
        "task",
        "metadata",
        "verifier",
        "agent",
        "environment",
        "solution",
        "source",
    }
)

_STATUSES = frozenset({"draft", "ready"})

_FROM_RE = re.compile(r"(?im)^FROM\s+(\S+)")
_COPY_FROM_RE = re.compile(r"(?i)COPY\s+--from=(\S+)")
_BANNED_TEST_SH = ("apt-get", "curl", "wget", "pip install", "uvx", "uv pip")
_AGENT_LEAKS = ("test.sh", "test_outputs.py", "solve.sh")


class TaskFormatError(Exception):
    """The task directory does not match the task format."""


@dataclass(frozen=True)
class TaskManifest:
    """Engineering fields of one Harbor task package.

    ``timeout_sec`` is a wall-clock limit in seconds, not a physical
    timescale. Harbor sections repeat it. See
    ``docs/adr/0004-harbor-task-package.md``.
    """

    task_id: str
    family: str
    difficulty: str
    spec_ref: str
    timeout_sec: int
    author: str
    status: str
    format_demo: bool
    description: str
    keywords: tuple[str, ...]
    artifacts: tuple[str, ...]
    task_version: str
    author_email: str | None = None


@dataclass(frozen=True)
class _Metadata:
    task_id: str
    family: str
    difficulty: str
    spec_ref: str
    timeout_sec: int
    author: str
    status: str
    format_demo: bool


@dataclass(frozen=True)
class _Package:
    description: str
    keywords: tuple[str, ...]
    artifacts: tuple[str, ...]
    task_version: str
    author_email: str | None


def parse_task_id(task_id: str) -> tuple[str, str, str]:
    """Return ``(family, number, slug)`` for ``<family>_<nnn>_<slug>``."""

    match = TASK_ID_RE.fullmatch(task_id)
    if match is None:
        raise TaskFormatError(f"task id {task_id!r} must match <family>_<nnn>_<slug> in snake_case")
    return match.group(1), match.group(2), match.group(3)


def load_manifest(task_dir: Path) -> TaskManifest:
    """Load ``task.toml``. Missing or mistyped fields raise ``TaskFormatError``."""

    path = task_dir / "task.toml"
    if not path.is_file():
        raise TaskFormatError(f"missing {path}")
    data = _load_toml(path)
    _reject_root(data, path)
    metadata = _metadata_fields(_section(data, "metadata", path), path, task_dir)
    package = _package_fields(data, path, metadata)
    _check_runtime(data, metadata.timeout_sec, path)
    return TaskManifest(
        task_id=metadata.task_id,
        family=metadata.family,
        difficulty=metadata.difficulty,
        spec_ref=metadata.spec_ref,
        timeout_sec=metadata.timeout_sec,
        author=metadata.author,
        status=metadata.status,
        format_demo=metadata.format_demo,
        description=package.description,
        keywords=package.keywords,
        artifacts=package.artifacts,
        task_version=package.task_version,
        author_email=package.author_email,
    )


def validate_task_dir(task_dir: Path) -> TaskManifest:
    """Check required files, the Harbor manifest, and the pinned images."""

    if not task_dir.is_dir():
        raise TaskFormatError(f"not a task directory: {task_dir}")
    for relative in REQUIRED_FILES:
        if not (task_dir / relative).is_file():
            raise TaskFormatError(f"missing {task_dir / relative}")
    manifest = load_manifest(task_dir)
    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8").strip()
    if not instruction:
        raise TaskFormatError(f"{task_dir / 'instruction.md'} is empty")
    if manifest.format_demo and "format demo" not in instruction.lower():
        raise TaskFormatError(f"{task_dir / 'instruction.md'} must say it is a format demo")
    solution = (task_dir / "solution" / "solve.sh").read_text(encoding="utf-8").strip()
    if not solution:
        raise TaskFormatError(f"{task_dir / 'solution' / 'solve.sh'} is empty")
    _check_agent_dockerfile(task_dir / "environment" / "Dockerfile")
    _check_verifier_dockerfile(task_dir / "tests" / "Dockerfile")
    _check_test_sh(task_dir / "tests" / "test.sh")
    return manifest


def _metadata_fields(metadata: dict[str, object], path: Path, task_dir: Path) -> _Metadata:
    missing = [key for key in _METADATA_KEYS if key not in metadata]
    if missing:
        joined = ", ".join(missing)
        raise TaskFormatError(f"{path} [metadata] missing keys: {joined}")
    task_id = _require_str(metadata, "id", path)
    family = _require_str(metadata, "family", path)
    parsed_family, _number, _slug = parse_task_id(task_id)
    if family != parsed_family:
        raise TaskFormatError(
            f"{path} family {family!r} does not match id family {parsed_family!r}"
        )
    if task_dir.name != task_id:
        raise TaskFormatError(f"{path} id {task_id!r} does not match directory {task_dir.name!r}")
    spec_ref = _require_str(metadata, "spec_ref", path)
    if not spec_ref.startswith("spec/") or "#" not in spec_ref:
        raise TaskFormatError(
            f"{path} spec_ref must be a spec/ path with a #fragment, got {spec_ref!r}"
        )
    status = _require_str(metadata, "status", path)
    if status not in _STATUSES:
        raise TaskFormatError(f"{path} status must be draft or ready, got {status!r}")
    flag = metadata["format_demo"]
    if not isinstance(flag, bool):
        raise TaskFormatError(f"{path} format_demo must be a boolean")
    return _Metadata(
        task_id=task_id,
        family=family,
        difficulty=_require_str(metadata, "difficulty", path),
        spec_ref=spec_ref,
        timeout_sec=_whole_seconds(metadata["timeout_sec"], path, "[metadata].timeout_sec"),
        author=_require_str(metadata, "author", path),
        status=status,
        format_demo=flag,
    )


def _package_fields(data: dict[str, object], path: Path, metadata: _Metadata) -> _Package:
    task = _section(data, "task", path)
    name = _require_str(task, "name", path)
    expected = f"{PACKAGE_ORG}/{metadata.task_id}"
    if name != expected:
        raise TaskFormatError(f"{path} [task].name must be {expected!r}, got {name!r}")
    author_name, author_email = _one_author(task, path)
    if author_name != metadata.author:
        raise TaskFormatError(
            f"{path} [task].authors name {author_name!r} does not match "
            f"metadata.author {metadata.author!r}"
        )
    return _Package(
        description=_require_str(task, "description", path),
        keywords=_string_list(task.get("keywords"), path, "[task].keywords"),
        artifacts=_artifacts(data, path),
        task_version=_require_str(task, "version", path),
        author_email=author_email,
    )


def _check_runtime(data: dict[str, object], timeout_sec: int, path: Path) -> None:
    verifier = _section(data, "verifier", path)
    _require_seconds(verifier.get("timeout_sec"), timeout_sec, path, "[verifier].timeout_sec")
    _require_const(
        verifier.get("environment_mode"),
        VERIFIER_ENVIRONMENT_MODE,
        path,
        "[verifier].environment_mode",
    )
    _require_const(verifier.get("network_mode"), NETWORK_MODE, path, "[verifier].network_mode")
    verifier_env = _as_table(verifier.get("environment"), path, "[verifier.environment]")
    _reject_prebuilt_image(verifier_env, path, "[verifier.environment]")
    _require_const(
        verifier_env.get("network_mode"),
        NETWORK_MODE,
        path,
        "[verifier.environment].network_mode",
    )
    _require_const(verifier_env.get("workdir"), WORKDIR, path, "[verifier.environment].workdir")
    agent = _section(data, "agent", path)
    _require_seconds(agent.get("timeout_sec"), timeout_sec, path, "[agent].timeout_sec")
    environment = _section(data, "environment", path)
    _reject_prebuilt_image(environment, path, "[environment]")
    _require_seconds(
        environment.get("build_timeout_sec"),
        BUILD_TIMEOUT_SEC,
        path,
        "[environment].build_timeout_sec",
    )
    _require_const(
        environment.get("network_mode"),
        NETWORK_MODE,
        path,
        "[environment].network_mode",
    )
    _require_const(environment.get("workdir"), WORKDIR, path, "[environment].workdir")
    _optional_table(data, "solution", path)
    _optional_source(data, path)


def _reject_root(data: dict[str, object], path: Path) -> None:
    if "steps" in data or "multi_step_reward_strategy" in data:
        raise TaskFormatError(f"{path} multi-step tasks are outside this foundation")
    schema = data.get("schema_version")
    if schema != SCHEMA_VERSION:
        raise TaskFormatError(f"{path} schema_version must be {SCHEMA_VERSION!r}, got {schema!r}")
    unknown = sorted(key for key in data if key not in _ROOT_KEYS)
    if unknown:
        joined = ", ".join(unknown)
        raise TaskFormatError(f"{path} has unknown keys: {joined}")


def _reject_prebuilt_image(table: dict[str, object], path: Path, label: str) -> None:
    if "docker_image" in table or "allow_internet" in table:
        raise TaskFormatError(
            f"{path} {label} builds from the task Dockerfile with network_mode {NETWORK_MODE!r}"
        )


def _one_author(task: dict[str, object], path: Path) -> tuple[str, str | None]:
    authors = task.get("authors")
    if not isinstance(authors, list) or len(authors) != 1 or not isinstance(authors[0], dict):
        raise TaskFormatError(f"{path} [task].authors must contain exactly one author table")
    entry = _as_table(authors[0], path, "[task].authors[0]")
    extra = sorted(key for key in entry if key not in {"name", "email"})
    if extra:
        joined = ", ".join(extra)
        raise TaskFormatError(f"{path} [task].authors has unknown keys: {joined}")
    name = entry.get("name")
    if not isinstance(name, str) or not name.strip():
        raise TaskFormatError(f"{path} [task].authors name must be a non-empty string")
    email = entry.get("email")
    if email is None:
        return name, None
    if not isinstance(email, str) or not email.strip():
        raise TaskFormatError(f"{path} [task].authors email must be a non-empty string")
    return name, email


def _artifacts(data: dict[str, object], path: Path) -> tuple[str, ...]:
    value = data.get("artifacts")
    if not isinstance(value, list):
        raise TaskFormatError(f"{path} artifacts must be a list of absolute container paths")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.startswith("/"):
            raise TaskFormatError(
                f"{path} artifacts must be absolute container paths, got {item!r}"
            )
        items.append(item)
    return tuple(items)


def _check_agent_dockerfile(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    refs = _pinned_images(path, text)
    _require_image(path, refs, PYTHON_IMAGE, "base image")
    _require_image(path, refs, UV_IMAGE, "uv image")
    if f"WORKDIR {WORKDIR}" not in text:
        raise TaskFormatError(f"{path} must set WORKDIR {WORKDIR}")
    for banned in _AGENT_LEAKS:
        if banned in text:
            raise TaskFormatError(f"{path} must not reference {banned}")


def _check_verifier_dockerfile(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    refs = _pinned_images(path, text)
    _require_image(path, refs, PYTHON_IMAGE, "base image")
    _require_image(path, refs, UV_IMAGE, "uv image")
    if PYTEST_SPEC not in text:
        raise TaskFormatError(f"{path} must install {PYTEST_SPEC}")
    if "COPY . /tests/" not in text:
        raise TaskFormatError(f"{path} must copy the tests directory to /tests/")
    if f"WORKDIR {WORKDIR}" not in text:
        raise TaskFormatError(f"{path} must set WORKDIR {WORKDIR}")


def _check_test_sh(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("#!/bin/bash\n"):
        raise TaskFormatError(f"{path} must start with #!/bin/bash")
    for banned in _BANNED_TEST_SH:
        if banned in text:
            raise TaskFormatError(f"{path} must not install packages at trial time ({banned})")
    if "/logs/verifier" not in text or "reward.txt" not in text:
        raise TaskFormatError(f"{path} must write /logs/verifier/reward.txt")
    if "pytest" not in text or "echo 1" not in text or "echo 0" not in text:
        raise TaskFormatError(f"{path} must run pytest and write reward 1 or 0")


def _pinned_images(path: Path, text: str) -> list[str]:
    images = [*_FROM_RE.findall(text), *_COPY_FROM_RE.findall(text)]
    if not images:
        raise TaskFormatError(f"{path} has no FROM instruction")
    for image in images:
        if image.upper() == "SCRATCH":
            continue
        if ":" not in image and "@" not in image:
            raise TaskFormatError(f"{path} base image {image} is not pinned")
        tag = image.rsplit("@", 1)[0]
        if tag.endswith(":latest"):
            raise TaskFormatError(f"{path} uses the floating tag latest in {image}")
    return images


def _require_image(path: Path, images: list[str], expected: str, role: str) -> None:
    if expected not in images:
        raise TaskFormatError(f"{path} must use {role} {expected}")


def _optional_table(data: dict[str, object], key: str, path: Path) -> None:
    if key in data:
        _as_table(data[key], path, f"[{key}]")


def _optional_source(data: dict[str, object], path: Path) -> None:
    if "source" not in data:
        return
    if not isinstance(data["source"], str):
        raise TaskFormatError(f"{path} source must be a string")


def _section(data: dict[str, object], key: str, path: Path) -> dict[str, object]:
    if key not in data:
        raise TaskFormatError(f"{path} [{key}] is missing")
    return _as_table(data[key], path, f"[{key}]")


def _as_table(value: object, path: Path, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TaskFormatError(f"{path} {label} must be a table")
    table: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise TaskFormatError(f"{path} {label} key {key!r} is not a string")
        table[key] = item
    return table


def _load_toml(path: Path) -> dict[str, object]:
    loaded = tomllib.loads(path.read_text(encoding="utf-8"))
    return _as_table(loaded, path, "task.toml")


def _require_str(data: dict[str, object], key: str, path: Path) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TaskFormatError(f"{path} key {key} must be a non-empty string")
    return value


def _require_const(value: object, expected: str, path: Path, label: str) -> None:
    if value != expected:
        raise TaskFormatError(f"{path} {label} must be {expected!r}, got {value!r}")


def _require_seconds(value: object, expected: int, path: Path, label: str) -> None:
    got = _whole_seconds(value, path, label)
    if got != expected:
        raise TaskFormatError(f"{path} {label} must be {expected}")


def _whole_seconds(value: object, path: Path, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TaskFormatError(f"{path} {label} must be a positive whole number of seconds")
    if isinstance(value, float) and not value.is_integer():
        raise TaskFormatError(f"{path} {label} must be a whole number of seconds")
    seconds = int(value)
    if seconds <= 0:
        raise TaskFormatError(f"{path} {label} must be a positive whole number of seconds")
    return seconds


def _string_list(value: object, path: Path, label: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise TaskFormatError(f"{path} {label} must be a list of non-empty strings")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise TaskFormatError(f"{path} {label} must be a list of non-empty strings")
        items.append(item)
    return tuple(items)
