"""Video on a screen. Uses SDL's dummy video driver: no window appears during tests."""

import time

import pytest

pygame = pytest.importorskip("pygame")

from src.outputs import ControlBus  # noqa: E402
from src.video import VideoOutput  # noqa: E402
from src.video.display import DisplayOutput, list_displays  # noqa: E402


@pytest.fixture
def dummy_video(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    yield
    pygame.display.quit()
    from src.app import enable_high_resolution_timer

    enable_high_resolution_timer()  # As DisplayOutput does: SDL may reset the Windows timer


def test_video_needs_somewhere_to_go():
    with pytest.raises(ValueError):
        VideoOutput(ControlBus(), output="none", display=None)


def test_list_displays_reports_the_screens(dummy_video):
    displays = list_displays()
    assert displays and {"index", "name", "width", "height"} <= set(displays[0])


def test_window_shows_the_newest_frames(dummy_video):
    screen = DisplayOutput(display=None)
    screen.start(64, 36)
    try:
        for i in range(20):
            screen.put(bytes([i * 10 % 256]) * (64 * 36 * 3))
            time.sleep(0.01)
        time.sleep(0.2)
        assert screen.error is None
        assert screen.frames_shown >= 1
        assert screen.frames_shown + screen.frames_skipped == 20  # Every frame shown or superseded
    finally:
        screen.stop()


def test_missing_monitor_is_a_clear_error(dummy_video):
    screen = DisplayOutput(display=7)
    with pytest.raises(RuntimeError, match="display 8 not found"):
        screen.start(64, 36)


def test_screen_only_video_output(dummy_video):
    video = VideoOutput(ControlBus(), source="plasma", output="none", display="window",
                        backend="cpu", width=160, height=90, fps=30)
    video.start()
    time.sleep(0.6)
    video.stop()
    assert video.error is None and video.stream is None
    assert video.screen.frames_shown >= 5
