from conftest import frame_dict

from src.audio import AudioAnalysisStateMachine
from src.config import ConfigLoader
from src.effects import MIDIMapper
from src.types import AudioAnalysisFrame, AudioDataMapping, EffectMapping, MoshProEffect, Tonality

GRAIN = MoshProEffect(effect_name="Grain", channel=1, midi_code=30)


def slow_config(randomness=0.0):
    mapping = AudioDataMapping(
        analysis_field="slow.spectral_density_high",
        possible_effects=[EffectMapping(min_value=0.0, max_value=1.0, effect=[GRAIN], randomness=randomness)],
    )
    return {"slow": {"type": "mappings", "data": [mapping]}}


def test_frame_parsing_ignores_unknown_fields():
    frame = AudioAnalysisFrame.from_dict(frame_dict())
    assert frame.fast.raw_energy == 0.4
    assert frame.bpm_consensus.bpm == 128.0


def test_mapping_clamps_to_midi_range():
    assert MIDIMapper._map_value_to_midi(0.75, 0.5, 1.0, midi_min=64, midi_max=127) == 95
    assert MIDIMapper._map_value_to_midi(-3, 0.5, 1.0, midi_min=64, midi_max=127) == 64
    assert MIDIMapper._map_value_to_midi(9, 0.5, 1.0, midi_min=64, midi_max=127) == 127


def test_string_values_map_stably():
    # crc32, not hash(): the same key gives the same value in every process
    import zlib

    assert MIDIMapper._map_value_to_midi("F#m", 0, 1) == zlib.crc32(b"F#m") % 128


async def test_tier_is_evaluated_once_per_analysis_update(make_generator, port):
    sm = AudioAnalysisStateMachine(make_generator(glide_ms=0), slow_config(randomness=0.5))
    # The API re-pushes the same slow block on every fast update
    for fast_ts in range(10):
        await sm.process_frame(AudioAnalysisFrame.from_dict(frame_dict(fast_ts=fast_ts, slow_ts=1.0)))
    assert sm.tier_evaluations == 1
    await sm.process_frame(AudioAnalysisFrame.from_dict(frame_dict(fast_ts=11, slow_ts=1.25)))
    assert sm.tier_evaluations == 2
    assert 1 <= len(port.cc_values(30, channel=1)) <= 2


async def test_custom_tonality_overrides_builtin(make_generator, port):
    blue = Tonality(name="C", color=(0, 0, 255), shape="circle", wheel_position=0)
    sm = AudioAnalysisStateMachine(make_generator(glide_ms=0), {}, tonalities={"C": blue})
    await sm.process_frame(AudioAnalysisFrame.from_dict(frame_dict(slow__detected_key="C")))
    assert sm.current_hue == AudioAnalysisStateMachine.rgb_to_hue((0, 0, 255))
    assert port.cc_values(AudioAnalysisStateMachine.HUE_CONTROL_CC) == [round(sm.current_hue * 127)]


def test_shipped_configs_load():
    config = ConfigLoader.load_visual_effects_config("configA")
    assert len(config["slow"]["data"]) == 5
    assert len(ConfigLoader.load_tonality_config("config_1")) >= 12


def test_event_counters_fire_once_per_increment():
    from main import AudioToMIDIApp

    app = AudioToMIDIApp.__new__(AudioToMIDIApp)
    app._last_event_counts = {}
    fast = lambda n: AudioAnalysisFrame.from_dict(frame_dict(fast__onset_count=n)).fast  # noqa: E731
    assert not app._event_occurred(fast(5), "onset")  # First frame only syncs
    assert app._event_occurred(fast(6), "onset")
    assert not app._event_occurred(fast(6), "onset")
    assert not app._event_occurred(fast(0), "onset")  # Analysis restarted: resync
    assert app._event_occurred(fast(1), "onset")


def test_config_listing_skips_pycache():
    assert ConfigLoader.list_visual_effects_configs() == ["configA"]
