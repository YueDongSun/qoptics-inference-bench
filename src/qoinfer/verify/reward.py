"""Harbor reward file.

``/logs/verifier/reward.txt`` holds one dimensionless score: ``1`` when the
hidden pytest module passes and ``0`` when it fails. This is not a physical
tolerance. ``tests/test.sh`` writes the file in a Harbor trial. See
``docs/adr/0004-harbor-task-package.md``.
"""

from __future__ import annotations

from pathlib import Path


def reward_text(passed: bool) -> str:
    """Return the reward-file body, including the trailing newline."""

    if passed:
        return "1\n"
    return "0\n"


def write_reward(path: Path, *, passed: bool) -> None:
    """Write a Harbor reward file. ``passed`` selects ``1`` or ``0``."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(reward_text(passed), encoding="utf-8")
