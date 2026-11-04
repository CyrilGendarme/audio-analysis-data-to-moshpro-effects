"""loopMIDI setup must never block start-up."""

import sys
import time

import pytest

import src.app.init_utils as init_utils


@pytest.mark.skipif(sys.platform != "win32", reason="batch file setup is Windows-only")
def test_setup_returns_while_a_started_program_keeps_running(tmp_path, monkeypatch):
    # The script launches a long-lived process, like `start loopMIDI.exe` does.
    # It inherits the script's stdout; reading that through a pipe used to hang.
    (tmp_path / "ensure_loop_midi_setup.bat").write_text(
        '@echo off\r\nstart "" %SystemRoot%\System32\ping.exe -n 20 127.0.0.1\r\nexit /b 0\r\n'
    )
    monkeypatch.setattr(init_utils, "PROJECT_ROOT", tmp_path)
    started = time.monotonic()
    init_utils.ensure_loop_midi_setup()
    assert time.monotonic() - started < 5


@pytest.mark.skipif(sys.platform != "win32", reason="batch file setup is Windows-only")
def test_real_setup_script_detects_running_state_quickly():
    started = time.monotonic()
    init_utils.ensure_loop_midi_setup()
    assert time.monotonic() - started < 10
