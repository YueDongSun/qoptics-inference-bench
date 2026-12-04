"""Scaffolder tests. The new directory is not science and is not registered."""

from __future__ import annotations

from pathlib import Path

import pytest

from new_task import scaffold_task
from qoinfer.taskfmt.layout import render_task_toml
from qoinfer.taskfmt.validate import TaskFormatError, validate_task_dir


def test_scaffold_writes_a_valid_draft(tmp_path: Path) -> None:
    dest = scaffold_task("readout_003_counts", tmp_path)
    manifest = validate_task_dir(dest)
    assert manifest.task_id == "readout_003_counts"
    assert manifest.family == "readout"
    assert manifest.format_demo is False
    assert manifest.task_version == "0.0.1"
    assert render_task_toml(manifest) == (dest / "task.toml").read_text(encoding="utf-8")
    assert (dest / "solution" / "solve.sh").stat().st_mode & 0o111
    assert (dest / "tests" / "test.sh").stat().st_mode & 0o111
    assert "pytest==9.2.0" in (dest / "tests" / "Dockerfile").read_text(encoding="utf-8")


def test_scaffold_rejects_a_bad_id_and_a_repeat(tmp_path: Path) -> None:
    with pytest.raises(TaskFormatError):
        scaffold_task("Not_A_Task", tmp_path)
    scaffold_task("readout_003_counts", tmp_path)
    with pytest.raises(FileExistsError):
        scaffold_task("readout_003_counts", tmp_path)
