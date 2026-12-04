"""Text of the shared Harbor task files.

Harbor builds ``environment/`` and ``tests/`` as separate image contexts, so
each task carries its own copy of these files. The repository image in
``docker/Dockerfile`` installs this package as well. See
``docs/adr/0004-harbor-task-package.md``.
"""

from __future__ import annotations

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
from qoinfer.taskfmt.validate import TaskManifest

__all__ = [
    "agent_dockerfile",
    "render_task_toml",
    "verifier_dockerfile",
    "verifier_script",
]


def render_task_toml(manifest: TaskManifest) -> str:
    """Return ``task.toml`` for one single-step Harbor task.

    Engineering fields live under ``[metadata]``. Timeouts are seconds.
    """

    author = _toml_string(manifest.author)
    if manifest.author_email is None:
        authors = f"[{{ name = {author} }}]"
    else:
        email = _toml_string(manifest.author_email)
        authors = f"[{{ name = {author}, email = {email} }}]"
    timeout = _toml_seconds(manifest.timeout_sec)
    lines = [
        f"schema_version = {_toml_string(SCHEMA_VERSION)}",
        "",
        f"artifacts = {_toml_string_array(manifest.artifacts)}",
        "",
        "[task]",
        f"name = {_toml_string(f'{PACKAGE_ORG}/{manifest.task_id}')}",
        f"version = {_toml_string(manifest.task_version)}",
        f"description = {_toml_string(manifest.description)}",
        f"authors = {authors}",
        f"keywords = {_toml_string_array(manifest.keywords)}",
        "",
        "[metadata]",
        f"id = {_toml_string(manifest.task_id)}",
        f"family = {_toml_string(manifest.family)}",
        f"difficulty = {_toml_string(manifest.difficulty)}",
        f"spec_ref = {_toml_string(manifest.spec_ref)}",
        f"timeout_sec = {manifest.timeout_sec}",
        f"author = {author}",
        f"status = {_toml_string(manifest.status)}",
        f"format_demo = {_toml_bool(manifest.format_demo)}",
        "",
        "[verifier]",
        f"timeout_sec = {timeout}",
        f"environment_mode = {_toml_string(VERIFIER_ENVIRONMENT_MODE)}",
        f"network_mode = {_toml_string(NETWORK_MODE)}",
        "",
        "[verifier.environment]",
        f"network_mode = {_toml_string(NETWORK_MODE)}",
        f"workdir = {_toml_string(WORKDIR)}",
        "",
        "[agent]",
        f"timeout_sec = {timeout}",
        "",
        "[environment]",
        f"build_timeout_sec = {_toml_seconds(BUILD_TIMEOUT_SEC)}",
        f"network_mode = {_toml_string(NETWORK_MODE)}",
        f"workdir = {_toml_string(WORKDIR)}",
        "",
    ]
    return "\n".join(lines)


def agent_dockerfile() -> str:
    """Dockerfile for the agent image. Pytest is not installed here."""

    return f"""\
FROM {PYTHON_IMAGE}

# Harbor agent image. Python 3.12 and uv match this repository.
# numpy and scipy are not installed: no spec section requires them.
# See docs/adr/0004-harbor-task-package.md.
COPY --from={UV_IMAGE} /uv /usr/local/bin/uv

WORKDIR {WORKDIR}
"""


def verifier_dockerfile() -> str:
    """Dockerfile for the separate verifier image.

    Harbor does not upload ``tests/`` into this image at runtime, so the
    build copies them to ``/tests``. Pytest is installed here.
    """

    return f"""\
FROM {PYTHON_IMAGE}

# Harbor verifier image. Packages are installed at build time so
# tests/test.sh does not use the network.
# numpy and scipy are not installed: no spec section requires them.
# See docs/adr/0004-harbor-task-package.md.
COPY --from={UV_IMAGE} /uv /usr/local/bin/uv

RUN uv pip install --system {PYTEST_SPEC}

WORKDIR {WORKDIR}

COPY . /tests/
"""


def verifier_script() -> str:
    """Harbor verifier entrypoint.

    Harbor runs this file as ``/tests/test.sh`` from the task working
    directory and reads ``/logs/verifier/reward.txt``. ``QOINFER_VERIFIER_LOG_DIR``
    and ``QOINFER_TESTS_DIR`` are set by the local harness only.
    """

    return """\
#!/bin/bash
# Harbor verifier entrypoint. Pytest is installed in tests/Dockerfile.
# This script does not install packages and does not download files.
# Defaults are the Harbor paths. The local harness may set
# QOINFER_VERIFIER_LOG_DIR and QOINFER_TESTS_DIR.
# See docs/adr/0004-harbor-task-package.md.

set -u

log_dir="${QOINFER_VERIFIER_LOG_DIR:-/logs/verifier}"
tests_dir="${QOINFER_TESTS_DIR:-/tests}"
mkdir -p "${log_dir}"

if pytest "${tests_dir}/test_outputs.py" -rA; then
  echo 1 > "${log_dir}/reward.txt"
else
  echo 0 > "${log_dir}/reward.txt"
fi
"""


_TOML_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
}
_TOML_DELETE = 0x7F


def _toml_string(value: str) -> str:
    """Return a TOML basic string.

    Quotes, backslashes, and control characters are escaped so a value that
    ``tomllib`` accepted can be written back as one line.
    """

    parts: list[str] = []
    for char in value:
        mapped = _TOML_ESCAPES.get(char)
        if mapped is not None:
            parts.append(mapped)
            continue
        code = ord(char)
        if code < ord(" ") or code == _TOML_DELETE:
            parts.append(f"\\u{code:04X}")
            continue
        parts.append(char)
    return '"' + "".join(parts) + '"'


def _toml_string_array(items: tuple[str, ...]) -> str:
    inner = ", ".join(_toml_string(item) for item in items)
    return f"[{inner}]"


def _toml_bool(value: bool) -> str:
    if value:
        return "true"
    return "false"


def _toml_seconds(value: int) -> str:
    """Harbor timeouts are fractional numbers. ``value`` is whole seconds."""

    return f"{value}.0"
