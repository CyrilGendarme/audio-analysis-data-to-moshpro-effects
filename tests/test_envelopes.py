import asyncio

from src.effects import MIDIEffectStateManager
from src.effects.state import EventEnvelopePlayback
from src.types import EventEnvelope, MoshProEffect

EFFECT = MoshProEffect(effect_name="Impact", channel=0, midi_code=50)


def make_envelope(**kwargs):
    return EventEnvelope(event_type="onset", effect=EFFECT, **{"midi_min": 0, "midi_max": 100, "duration_ms": 40, **kwargs})


def test_triangle_shape():
    playback = EventEnvelopePlayback(envelope=make_envelope())
    assert playback.value_at(0) == 0
    assert playback.value_at(10) == 50
    assert playback.value_at(20) == 100
    assert playback.value_at(30) == 50
    assert playback.value_at(40) == 0
    assert playback.value_at(1000) == 0


async def test_envelope_follows_wall_clock(make_generator, port):
    manager = MIDIEffectStateManager(make_generator())
    manager.register_event_envelope(make_envelope())
    await manager.start()
    try:
        manager.trigger_event("onset")
        await asyncio.sleep(0.02)
        assert manager.active_envelopes  # Still playing mid-way
        await asyncio.sleep(0.06)
        assert not manager.active_envelopes  # Done after ~40 ms, independent of frames
        values = port.cc_values(50)
        assert max(values) == 100  # The peak is always hit, even with a coarse timer
        assert values[-1] == 0
    finally:
        await manager.stop()


async def test_retrigger_restarts_instead_of_stacking(make_generator):
    manager = MIDIEffectStateManager(make_generator())
    manager.register_event_envelope(make_envelope(duration_ms=200))
    manager.trigger_event("onset")
    manager.trigger_event("onset")
    manager.trigger_event("onset")
    assert len(manager.active_envelopes) == 1


def test_unregistered_event_is_a_no_op(make_generator, port):
    manager = MIDIEffectStateManager(make_generator())
    manager.trigger_event("beat")
    assert port.messages == []
