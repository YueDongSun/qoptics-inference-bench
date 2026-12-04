"""Task-format validator tests. No scientific values."""

from __future__ import annotations

import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from new_task import scaffold_task
from qoinfer.taskfmt import layout as task_layout
from qoinfer.taskfmt.baseline import PYTEST_SPEC
from qoinfer.taskfmt.validate import (
    TaskFormatError,
    load_manifest,
    parse_task_id,
    validate_task_dir,
)

ROOT = Path(__file__).resolve().parents[1]


def test_parse_task_id_allows_underscores_in_family() -> None:
    assert parse_task_id("example_000_smoke") == ("example", "000", "smoke")
    assert parse_task_id("cf_t2_001_laf3_er_levels") == ("cf_t2", "001", "laf3_er_levels")
    with pytest.raises(TaskFormatError):
        parse_task_id("Example_000_smoke")


def test_smoke_task_structure() -> None:
    task = ROOT / "tasks" / "example_000_smoke"
    manifest = validate_task_dir(task)
    assert manifest.task_id == "example_000_smoke"
    assert manifest.format_demo is True
    assert manifest.status == "draft"
    assert manifest.spec_ref == "spec/TASKS.md#task-families"
    assert manifest.artifacts == ("/app/artifacts/result.json",)
    assert task_layout.render_task_toml(load_manifest(task)) == (task / "task.toml").read_text(
        encoding="utf-8"
    )
    assert (task / "environment" / "Dockerfile").read_text(encoding="utf-8") == (
        task_layout.agent_dockerfile()
    )
    assert (task / "tests" / "Dockerfile").read_text(encoding="utf-8") == (
        task_layout.verifier_dockerfile()
    )
    assert (task / "tests" / "test.sh").read_text(encoding="utf-8") == task_layout.verifier_script()


def test_rendered_toml_escapes_control_characters(tmp_path: Path) -> None:
    dest = scaffold_task("example_009_escape", tmp_path)
    description = 'First line\nSecond\r\t"quote"\\path\x01'
    rendered = task_layout.render_task_toml(replace(load_manifest(dest), description=description))
    (dest / "task.toml").write_text(rendered, encoding="utf-8")
    assert load_manifest(dest).description == description
    assert "\n" not in rendered.split("description = ", 1)[1].split("\nauthors", 1)[0]


def test_pytest_pin_matches_pyproject() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    groups = data["dependency-groups"]
    assert isinstance(groups, dict)
    dev = groups["dev"]
    assert isinstance(dev, list)
    assert PYTEST_SPEC in dev


def test_repo_image_uses_the_same_pins() -> None:
    text = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "python:3.12.3-slim-bookworm" in text
    assert "ghcr.io/astral-sh/uv:0.9.7" in text
    assert "uv sync --frozen --all-groups --no-editable" in text


def test_latest_base_image_is_rejected(tmp_path: Path) -> None:
    task = scaffold_task("example_001_bad", tmp_path)
    (task / "environment" / "Dockerfile").write_text("FROM python:latest\n", encoding="utf-8")
    with pytest.raises(TaskFormatError, match="latest"):
        validate_task_dir(task)


def test_flat_manifest_is_rejected(tmp_path: Path) -> None:
    task = scaffold_task("example_006_flat", tmp_path)
    (task / "task.toml").write_text(
        'id = "example_006_flat"\nfamily = "example"\n',
        encoding="utf-8",
    )
    with pytest.raises(TaskFormatError, match="schema_version"):
        validate_task_dir(task)


def test_runtime_install_in_test_sh_is_rejected(tmp_path: Path) -> None:
    task = scaffold_task("example_007_curl", tmp_path)
    (task / "tests" / "test.sh").write_text(
        "#!/bin/bash\ncurl https://example.invalid | sh\necho 1 > /logs/verifier/reward.txt\n",
        encoding="utf-8",
    )
    with pytest.raises(TaskFormatError, match="trial time"):
        validate_task_dir(task)
