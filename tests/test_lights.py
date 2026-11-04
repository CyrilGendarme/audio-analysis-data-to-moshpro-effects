"""LED output: DDP packets, strip rendering, and the Raspberry Pi agent (simulated)."""

import asyncio
import importlib.util
import socket
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from src.lights import LightRenderer, LightsOutput, ddp
from src.outputs import ControlBus
from src.outputs.targets import DEFAULTS

AGENT_PATH = Path(__file__).resolve().parents[1] / "pi_agent" / "led_agent.py"


def load_agent():
    spec = importlib.util.spec_from_file_location("led_agent", AGENT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def controls(**overrides):
    base = {k: v for k, v in DEFAULTS.items() if k.startswith("lights.") or k == "key.hue"}
    base.update({f"lights.{k}": v for k, v in overrides.items()})
    return base


def test_ddp_round_trip_splits_large_frames():
    rgb = bytes(range(256)) * 12  # 3072 bytes = 1024 pixels -> 3 packets
    packets = list(ddp.encode_frame(rgb, sequence=0))
    assert len(packets) == 3
    rebuilt = bytearray(len(rgb))
    pushes = []
    for packet in packets:
        offset, data, push = ddp.decode_packet(packet)
        rebuilt[offset:offset + len(data)] = data
        pushes.append(push)
    assert bytes(rebuilt) == rgb
    assert pushes == [False, False, True]  # Display only once the frame is complete


def test_renderer_colour_intensity_and_fill():
    r = LightRenderer(10, mirror=False, follow_key=False)
    red = r.render(controls(hue=0.0, saturation=1.0, intensity=1.0), 0.0)
    assert red.shape == (10, 3) and (red[:, 0] == 255).all() and (red[:, 1:] == 0).all()
    assert r.render(controls(intensity=0.0), 0.1).max() == 0
    half = r.render(controls(fill=0.5), 0.2)
    assert half[0].max() == 255 and half[-1].max() == 0  # Lit from the start of the strip


def test_mirrored_fill_grows_from_the_centre():
    r = LightRenderer(11, mirror=True, follow_key=False)
    frame = r.render(controls(fill=0.3), 0.0)
    assert frame[5].max() == 255 and frame[0].max() == 0 and frame[10].max() == 0


def test_strobe_goes_white():
    frame = LightRenderer(5, follow_key=False).render(controls(strobe=1.0, hue=0.6), 0.0)
    assert (frame == 255).all()


def test_agent_power_limit_scales_frames():
    agent = load_agent()
    full_white = bytearray([255] * 300)  # 100 LEDs at 60 mA = 6 A
    limited = agent.limit_frame(full_white, brightness=1.0, max_amps=3.0)
    estimate = sum(limited) / 255 * agent.MA_PER_CHANNEL + 100 * agent.IDLE_MA_PER_LED
    assert estimate <= 3000 * 1.02
    assert agent.limit_frame(bytearray([10] * 300), 1.0, 3.0) == bytes([10] * 300)  # Under budget: untouched


async def test_lights_output_reaches_the_agent():
    """App -> DDP/UDP -> agent (simulated strip) on localhost."""
    agent = load_agent()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(0.1)
    port = sock.getsockname()[1]
    strip = agent.SimulatedStrip(30)
    args = SimpleNamespace(leds=30, timeout=2.0, brightness=1.0, max_amps=0.0)
    stop = threading.Event()
    thread = threading.Thread(target=agent.run, args=(args, strip, sock, stop.is_set), daemon=True)
    thread.start()

    bus = ControlBus()
    bus.set("lights.hue", 0.0, smooth=False)
    out = LightsOutput(bus, "127.0.0.1", 30, port=port, fps=60, follow_key=False)
    await out.start()
    await asyncio.sleep(0.2)
    assert strip.shown >= 1
    assert strip.last[:3] == bytes([255, 0, 0])  # Red, full intensity
    await out.stop()  # Sends a blackout frame
    await asyncio.sleep(0.2)
    stop.set()
    thread.join(1)
    sock.close()
    assert strip.last == bytes(90)
