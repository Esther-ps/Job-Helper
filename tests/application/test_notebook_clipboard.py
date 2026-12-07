import sys
from unittest.mock import MagicMock, patch

from job_helper.application.notebook_clipboard import copy_text_to_system_clipboard


def test_copy_returns_false_on_empty() -> None:
    assert not copy_text_to_system_clipboard("   ")


@patch.object(sys, "platform", "win32")
def test_copy_uses_clip_on_windows() -> None:
    with patch("subprocess.run") as run:
        run.return_value = MagicMock(returncode=0)
        assert copy_text_to_system_clipboard("hola")
        run.assert_called_once()


@patch.object(sys, "platform", "win32")
def test_copy_returns_false_when_clip_fails() -> None:
    with patch("subprocess.run", side_effect=OSError("fail")):
        assert not copy_text_to_system_clipboard("hola")
