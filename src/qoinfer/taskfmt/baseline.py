"""Pinned Harbor task image and schema constants.

These are engineering pins, not physical constants. numpy and scipy stay
out until a ``spec/`` section requires them. See
``docs/adr/0004-harbor-task-package.md`` and ``docs/adr/0003-tooling.md``.

The pytest pin matches the ``dev`` group in ``pyproject.toml``.
"""

from __future__ import annotations

SCHEMA_VERSION = "1.4"
PACKAGE_ORG = "qoinfer"
DEFAULT_TASK_VERSION = "0.0.1"
PYTHON_IMAGE = "python:3.12.3-slim-bookworm"
UV_IMAGE = "ghcr.io/astral-sh/uv:0.9.7"
PYTEST_SPEC = "pytest==9.2.0"
WORKDIR = "/app"
REWARD_FILE = "/logs/verifier/reward.txt"
VERIFIER_ENVIRONMENT_MODE = "separate"
NETWORK_MODE = "no-network"
BUILD_TIMEOUT_SEC = 600
