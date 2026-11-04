"""A killed app must not leave ffmpeg behind holding its network port."""

import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHILD = """
import sys, time
sys.path.insert(0, {root!r})
from src.outputs import ControlBus
from src.video import VideoOutput
v = VideoOutput(ControlBus(), source="plasma", backend="cpu", width=160, height=90, fps=10,
                output="srt://127.0.0.1:{port}?mode=listener")
v.start()
print("ready", flush=True)
time.sleep(60)
"""


def port_free(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def test_ffmpeg_dies_with_a_killed_app():
    port = 9377
    app = subprocess.Popen([sys.executable, "-c", CHILD.format(root=str(ROOT), port=port)],
                           stdout=subprocess.PIPE, text=True)
    assert app.stdout.readline().strip() == "ready"
    deadline = time.time() + 10
    while port_free(port) and time.time() < deadline:  # ffmpeg starts on the first frame
        time.sleep(0.1)
    assert not port_free(port), "ffmpeg never opened the SRT port"
    app.kill()  # Hard kill: no cleanup code runs in the app
    app.wait()
    deadline = time.time() + 5
    while not port_free(port) and time.time() < deadline:
        time.sleep(0.1)
    assert port_free(port), "ffmpeg survived its parent and still holds the port"
