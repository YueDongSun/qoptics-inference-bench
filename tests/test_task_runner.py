"""Vacuity check: a verifier that passes with no solution is rejected."""

from __future__ import annotations

from pathlib import Path

import pytest

from new_task import scaffold_task
from qoinfer.taskfmt.runner import TaskRunError, validate_one


def test_vacuous_verifier_fails_validation(tmp_path: Path) -> None:
    task = _write_task(
        tmp_path,
        name="example_002_vacuous",
        solve="#!/bin/bash\nexit 0\n",
        test="def test_always() -> None:\n    assert True\n",
        timeout_sec=30,
    )
    with pytest.raises(TaskRunError, match="empty solution did not fail"):
        validate_one(task)


def test_collection_error_is_not_an_empty_solution_failure(tmp_path: Path) -> None:
    task = _write_task(
        tmp_path,
        name="example_003_collect",
        solve="#!/bin/bash\nmkdir -p artifacts\nprintf '%s\\n' '{}' > artifacts/result.json\n",
        test=(
            "from pathlib import Path\n"
            "Path('artifacts/result.json').read_text(encoding='utf-8')\n"
            "\n"
            "def test_always() -> None:\n"
            "    assert True\n"
        ),
        timeout_sec=30,
    )
    with pytest.raises(TaskRunError, match="not a test failure"):
        validate_one(task)


def test_solution_timeout_fails_validation(tmp_path: Path) -> None:
    task = _write_task(
        tmp_path,
        name="example_004_slow",
        solve="#!/bin/bash\nexec python -c 'import time; time.sleep(30)'\n",
        test="def test_always() -> None:\n    assert True\n",
        timeout_sec=1,
    )
    with pytest.raises(TaskRunError, match="timed out after 1s"):
        validate_one(task)


def test_reward_must_be_zero_when_the_solution_is_absent(tmp_path: Path) -> None:
    """A script that ignores pytest and always writes 1 fails validation.

    The trailing ``echo 0`` keeps the static reward-file shape so the
    failure is the score, not a missing token.
    """
    task = _write_task(
        tmp_path,
        name="example_008_reward",
        solve="#!/bin/bash\nmkdir -p artifacts\nprintf '%s\\n' '{}' > artifacts/result.json\n",
        test=(
            "from pathlib import Path\n"
            "\n"
            "def test_file() -> None:\n"
            "    assert Path('artifacts/result.json').is_file()\n"
        ),
        timeout_sec=30,
    )
    (task / "tests" / "test.sh").write_text(
        "\n".join(
            [
                "#!/bin/bash",
                'log_dir="${QOINFER_VERIFIER_LOG_DIR:-/logs/verifier}"',
                'tests_dir="${QOINFER_TESTS_DIR:-/tests}"',
                'mkdir -p "${log_dir}"',
                'pytest "${tests_dir}/test_outputs.py" -rA || true',
                'echo 1 > "${log_dir}/reward.txt"',
                "echo 0 >/dev/null",
                "",
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(TaskRunError, match="empty solution reward"):
        validate_one(task)


def _write_task(
    parent: Path,
    *,
    name: str,
    solve: str,
    test: str,
    timeout_sec: int,
) -> Path:
    dest = scaffold_task(name, parent, timeout_sec=timeout_sec)
    (dest / "solution" / "solve.sh").write_text(solve, encoding="utf-8")
    (dest / "tests" / "test_outputs.py").write_text(test, encoding="utf-8")
    return dest
