#!/usr/bin/env python3
"""Scaffold a Harbor task directory.

Usage: python tools/new_task.py <task_id>
See docs/adr/0004-harbor-task-package.md and spec/TASKS.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

from qoinfer.taskfmt.baseline import DEFAULT_TASK_VERSION
from qoinfer.taskfmt.layout import (
    agent_dockerfile,
    render_task_toml,
    verifier_dockerfile,
    verifier_script,
)
from qoinfer.taskfmt.validate import TaskFormatError, TaskManifest, parse_task_id

_SOLVE = """\
#!/bin/bash
echo "reference solution not written" >&2
exit 1
"""

_TEST = '''\
"""Replace this verifier.

Read numeric thresholds from spec/TOLERANCES.md by name.
Do not hard-code a tolerance. If the name is missing, stop and open a
needs-science-decision issue.
"""

from __future__ import annotations


def test_verifier_not_written() -> None:
    raise AssertionError("write tests/test_outputs.py for this task")
'''

_INSTRUCTION = """\
# TODO

Replace this file with the agent-facing instructions.

Do not include hidden-test details or answers.
Do not invent tolerances. Name them from spec/TOLERANCES.md.
If the spec does not state a value, open a needs-science-decision
issue and stop.
"""


def scaffold_task(task_id: str, tasks_root: Path, *, timeout_sec: int = 60) -> Path:
    """Create ``tasks_root/task_id`` and return that path.

    ``timeout_sec`` is the engineering limit in seconds for the agent, the
    verifier, and the local harness.
    """

    family, _number, _slug = parse_task_id(task_id)
    dest = tasks_root / task_id
    if dest.exists():
        raise FileExistsError(dest)
    (dest / "environment").mkdir(parents=True)
    (dest / "solution").mkdir()
    (dest / "tests").mkdir()
    manifest = TaskManifest(
        task_id=task_id,
        family=family,
        difficulty="unspecified",
        spec_ref="spec/TASKS.md#task-families",
        timeout_sec=timeout_sec,
        author="scaffold",
        status="draft",
        format_demo=False,
        description="Draft task scaffold. Not a scientific task.",
        keywords=("draft",),
        artifacts=(),
        task_version=DEFAULT_TASK_VERSION,
    )
    (dest / "task.toml").write_text(render_task_toml(manifest), encoding="utf-8")
    (dest / "instruction.md").write_text(_INSTRUCTION, encoding="utf-8")
    (dest / "environment" / "Dockerfile").write_text(agent_dockerfile(), encoding="utf-8")
    solve = dest / "solution" / "solve.sh"
    solve.write_text(_SOLVE, encoding="utf-8")
    solve.chmod(0o755)
    (dest / "tests" / "test_outputs.py").write_text(_TEST, encoding="utf-8")
    script = dest / "tests" / "test.sh"
    script.write_text(verifier_script(), encoding="utf-8")
    script.chmod(0o755)
    (dest / "tests" / "Dockerfile").write_text(verifier_dockerfile(), encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> None:
    """Scaffold one task id under ``tasks/``."""

    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        raise SystemExit("usage: python tools/new_task.py <task_id>")
    root = Path(__file__).resolve().parents[1]
    try:
        dest = scaffold_task(args[0], root / "tasks")
    except TaskFormatError as exc:
        raise SystemExit(str(exc)) from exc
    except FileExistsError as exc:
        raise SystemExit(f"already exists: {exc}") from exc
    print(dest)


if __name__ == "__main__":
    main()
