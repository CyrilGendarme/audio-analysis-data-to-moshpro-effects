import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.app import enable_high_resolution_timer  # noqa: E402
from src.midi import MIDIGenerator  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def high_resolution_timer():
    """Same 1 ms Windows timer as main.py, so timing tests see real-world tick rates."""
    enable_high_resolution_timer()


class FakePort:
    """Records the MIDI messages a MIDIGenerator writes."""

    def __init__(self):
        self.messages = []

    def send(self, msg):
        self.messages.append(msg)

    def close(self):
        pass

    def cc_values(self, control=None, channel=0):
        return [
            m.value for m in self.messages
            if m.type == "control_change" and m.channel == channel and (control is None or m.control == control)
        ]


@pytest.fixture
def port():
    return FakePort()


@pytest.fixture
def make_generator(port):
    def make(**kwargs):
        gen = MIDIGenerator(**kwargs)
        gen.port = port
        gen.is_connected = True
        return gen

    return make


def frame_dict(fast_ts=1.0, slow_ts=1.0, medium_ts=1.0, **overrides):
    """A minimal API payload, shaped like the analysis server's /ws push."""
    data = {
        "fast": {
            "timestamp_s": fast_ts, "onset_strength": 0.5, "is_percussive_peak": False,
            "percussive_peak_strength": 0.1, "raw_energy": 0.4,
            "onset_count": 0, "kick_count": 0, "beat_count": 0,
            "some_future_field": 123,  # unknown keys must be ignored
        },
        "medium": {
            "timestamp_s": medium_ts, "bass_energy": 0.6, "mid_energy": 0.3, "high_energy": 0.1,
            "bass_energy_delta": 0.0, "overall_energy_delta": 0.0,
        },
        "slow": {
            "timestamp_s": slow_ts, "overall_amplitude": 0.5, "rms": 0.3, "peak": 0.6,
            "bass_energy": 0.6, "mid_energy": 0.3, "high_energy": 0.1,
            "spectral_density_low": 0.5, "spectral_density_mid": 0.35, "spectral_density_high": 0.15,
            "detected_key": None, "key_confidence": 0.0, "beat_confidence": 0.8,
            "estimated_bpm": 128.0, "beat_stability": 0.9, "average_energy": 0.4,
            "energy_variance": 0.02, "energy_trend": 0.1,
        },
        "bpm_estimates": {},
        "bpm_consensus": {"bpm": 128.0, "confidence": 0.9},
    }
    for path, value in overrides.items():
        tier, field = path.split("__")
        data[tier][field] = value
    return data
