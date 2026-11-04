"""Control bus and the routing of mappings/envelopes to video and light controls."""

import time

from conftest import frame_dict

from src.audio import AudioAnalysisStateMachine
from src.effects import MIDIEffectStateManager
from src.outputs import DEFAULTS, LIGHTS, VIDEO, ControlBus
from src.types import AudioAnalysisFrame, AudioDataMapping, EffectMapping, EventEnvelope, MoshProEffect


def test_defaults_until_set():
    bus = ControlBus()
    assert bus.get("video.brightness") == 1.0
    assert bus.get("video.wobble") == 0.0
    assert bus.get("lights.intensity") == 1.0
    assert set(DEFAULTS) >= {"video.zoom", "lights.strobe", "key.hue"}


def test_set_glides_then_arrives():
    bus = ControlBus(glide_ms=80, glide_ms_per_unit=2, adaptive=False)
    bus.set("video.wobble", 0.0)
    bus.set("video.wobble", 1.0)
    now = time.perf_counter()
    mid = bus.get("video.wobble", now + 0.04)
    assert 0.3 < mid < 0.7  # Half way after half the 80 ms glide
    assert bus.get("video.wobble", now + 0.2) == 1.0


def test_unsmoothed_set_is_instant():
    bus = ControlBus()
    bus.set("video.zoom", 0.5, smooth=False)
    assert bus.get("video.zoom") == 0.5


def test_pulse_is_a_triangle_over_the_value():
    bus = ControlBus()
    bus.set("lights.strobe", 0.1, smooth=False)
    bus.pulse("lights.strobe", 0.0, 1.0, 0.1)
    start = time.perf_counter()
    assert abs(bus.get("lights.strobe", start + 0.05) - 1.0) < 0.05  # Peak at half duration
    assert bus.get("lights.strobe", start + 0.2) == 0.1  # Back to the value underneath


def test_snapshot_reads_many_controls():
    bus = ControlBus()
    bus.set("video.glow", 0.4, smooth=False)
    snap = bus.snapshot(["video.glow", "video.brightness"])
    assert snap == {"video.glow": 0.4, "video.brightness": 1.0}


async def test_mappings_drive_midi_and_controls_together(make_generator, port):
    bus = ControlBus(glide_ms=0)
    mapping = AudioDataMapping(
        analysis_field="medium.bass_energy",
        possible_effects=[EffectMapping(
            min_value=0.0, max_value=1.0,
            effect=[MoshProEffect("wobble", 0, 5), VIDEO.WOBBLE, LIGHTS.FILL],
        )],
    )
    sm = AudioAnalysisStateMachine(
        make_generator(glide_ms=0), {"medium": {"type": "mappings", "data": [mapping]}}, control_bus=bus
    )
    await sm.process_frame(AudioAnalysisFrame.from_dict(frame_dict(medium__bass_energy=0.5)))
    assert port.cc_values(5) == [63]  # MoshPro still gets its CC
    assert abs(bus.get("video.wobble") - 63 / 127) < 1e-6
    assert abs(bus.get("lights.fill") - 63 / 127) < 1e-6


async def test_key_hue_is_published(make_generator):
    bus = ControlBus()
    sm = AudioAnalysisStateMachine(make_generator(glide_ms=0), {}, control_bus=bus)
    await sm.process_frame(AudioAnalysisFrame.from_dict(frame_dict(slow__detected_key="A")))
    assert abs(bus.get("key.hue") - 1 / 3) < 0.01  # A is green in the built-in palette


def test_envelopes_on_controls_pulse_the_bus(make_generator, port):
    bus = ControlBus()
    manager = MIDIEffectStateManager(make_generator(), bus)
    manager.register_event_envelope(EventEnvelope("beat", VIDEO.ZOOM, midi_min=0, midi_max=127, duration_ms=100))
    manager.trigger_event("beat")
    assert port.messages == []  # Nothing sent as MIDI
    assert not manager.active_envelopes
    assert abs(bus.get("video.zoom", time.perf_counter() + 0.05) - 1.0) < 0.05
