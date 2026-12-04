"""Harbor reward helper. The score is 1 or 0, not a physical tolerance."""

from __future__ import annotations

from pathlib import Path

import qoinfer
import qoinfer.verify
from qoinfer.verify.reward import reward_text, write_reward


def test_reward_text_is_a_single_digit_line() -> None:
    assert reward_text(True) == "1\n"
    assert reward_text(False) == "0\n"


def test_write_reward_creates_the_harbor_file(tmp_path: Path) -> None:
    path = tmp_path / "logs" / "verifier" / "reward.txt"
    write_reward(path, passed=True)
    assert path.read_text(encoding="utf-8") == "1\n"


def test_grader_package_imports() -> None:
    assert qoinfer.__version__ == "0.0.1"
    assert qoinfer.verify.reward_text(False) == "0\n"
