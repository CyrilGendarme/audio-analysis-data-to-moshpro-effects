"""Video layer: both renderers, backend selection and the ffmpeg stream."""

import shutil
import subprocess
import time

import cv2
import numpy as np
import pytest

from src.outputs import ControlBus
from src.outputs.targets import DEFAULTS
from src.video import VideoOutput, create_renderer
from src.video.cpu import CPURenderer
from src.video.stream import ffmpeg_path, pick_encoder

W, H = 320, 180
RESTING = {k: v for k, v in DEFAULTS.items() if k.startswith(("video.", "key."))}
EFFECTS = dict(RESTING, **{
    "video.wobble": 0.6, "video.rgb_shift": 0.5, "video.hue_amount": 1.0, "key.hue": 0.3,
    "video.glow": 0.6, "video.posterize": 0.5, "video.grain": 0.3, "video.slices": 0.5,
    "video.zoom": 0.3, "video.glitch": 0.5, "video.bulge": 0.4, "video.melt": 0.4,
    "video.solarize": 0.4, "video.bleach": 0.3, "video.flash": 0.2,
})


def gpu_available():
    try:
        from src.video.gpu import create_context, is_software

        ctx = create_context()
        ok = not is_software(ctx)
        ctx.release()
        return ok
    except Exception:
        return False


RENDERERS = [CPURenderer] + ([__import__("src.video.gpu", fromlist=["GPURenderer"]).GPURenderer] if gpu_available() else [])


@pytest.fixture
def image_path(tmp_path):
    img = np.zeros((H, W, 3), np.uint8)
    img[..., 0] = np.linspace(0, 255, W)[None]
    img[..., 1] = np.linspace(0, 255, H)[:, None]
    cv2.circle(img, (W // 2, H // 2), 50, (255, 255, 255), -1)
    path = tmp_path / "src.png"
    cv2.imwrite(str(path), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    return str(path), img


def frame_of(data):
    return np.frombuffer(data, np.uint8).reshape(H, W, 3).astype(int)


@pytest.mark.parametrize("renderer_cls", RENDERERS, ids=lambda c: c.name)
def test_resting_controls_reproduce_the_image(renderer_cls, image_path):
    path, img = image_path
    r = renderer_cls(W, H, path)
    try:
        assert np.abs(frame_of(r.render(RESTING, 1.0)) - img).mean() < 1.0
    finally:
        r.close()


@pytest.mark.parametrize("renderer_cls", RENDERERS, ids=lambda c: c.name)
@pytest.mark.parametrize("source", ["image", "plasma", "gradient"])
def test_effects_change_the_frame(renderer_cls, source, image_path):
    r = renderer_cls(W, H, image_path[0] if source == "image" else source)
    try:
        resting = frame_of(r.render(RESTING, 1.0))
        assert len(r.render(RESTING, 1.0)) == W * H * 3
        assert np.abs(frame_of(r.render(EFFECTS, 1.0)) - resting).mean() > 10
        assert frame_of(r.render(dict(RESTING, **{"video.brightness": 0.0}), 1.0)).max() == 0
    finally:
        r.close()


def test_generated_source_animates():
    r = CPURenderer(W, H, "plasma")
    assert np.abs(frame_of(r.render(RESTING, 0.0)) - frame_of(r.render(RESTING, 2.0))).mean() > 5


def test_backend_selection_honours_cpu():
    r = create_renderer("cpu", W, H, "plasma")
    assert r.name == "cpu"
    r.close()


@pytest.mark.skipif(not gpu_available(), reason="no hardware OpenGL 3.3")
def test_auto_backend_prefers_gpu():
    r = create_renderer("auto", W, H, "plasma")
    assert r.name == "gpu"
    r.close()


def test_stream_to_file_is_readable_by_ffmpeg(tmp_path):
    """VideoOutput -> ffmpeg -> MPEG-TS file -> ffprobe sees H.264 with the right size."""
    out = tmp_path / "out.ts"
    bus = ControlBus()
    bus.set("video.wobble", 0.5, smooth=False)
    video = VideoOutput(bus, source="plasma", output=str(out), backend="cpu", width=W, height=H, fps=30)
    video.start()
    time.sleep(1.5)
    video.stop()
    assert video.error is None
    probe = subprocess.run(
        [shutil.which("ffprobe") or "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
         "-show_entries", "stream=codec_name,width,height,nb_read_frames", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True,
    )
    codec, width, height, frames = probe.stdout.strip().splitlines()[0].split(",")[:4]
    assert (codec, int(width), int(height)) == ("h264", W, H)
    assert int(frames) >= 30


def test_an_encoder_is_found():
    assert pick_encoder(ffmpeg_path()) in ("h264_nvenc", "h264_amf", "h264_qsv", "h264_videotoolbox", "libx264")
