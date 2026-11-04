"""Effects-config GUI file editing (ported from the old test_persistence.py, no Tk needed)."""

import shutil
from pathlib import Path

import pytest

from src.config import ConfigLoader
from src.effects.available import GRAIN, RGB_SHIFT, WOBBLE
from src.gui.file_operations import (ConfigCodeGenerator, ConfigFileOperations,
                                     item_matches_envelope, item_matches_field)
from src.types import AudioDataMapping, EffectMapping, EventEnvelope

CONFIG_A = Path(__file__).resolve().parents[1] / "visual_effects_configs" / "configA"


@pytest.fixture
def configs(tmp_path):
    shutil.copytree(CONFIG_A, tmp_path / "copyA")
    return tmp_path


def load_slow(configs):
    return ConfigLoader.load_visual_effects_config("copyA", base_path=configs)["slow"]["data"]


def test_parse_real_config_keeps_multiline_items_whole():
    content = (CONFIG_A / "slow.py").read_text(encoding="utf-8")
    _, items, after = ConfigFileOperations.parse_list_content(content, "MAPPINGS")
    real = [item for item in items if "AudioDataMapping(" in item]
    assert len(real) == 5
    assert all(item.rstrip().endswith(")") for item in real)
    assert "MAPPINGS" not in after


def test_round_trip_is_lossless(configs):
    content = ConfigFileOperations.read_tier_file(configs, "copyA", "slow")
    _, items, _ = ConfigFileOperations.parse_list_content(content, "MAPPINGS")
    rewritten = ConfigFileOperations.replace_list(content, "MAPPINGS", items)
    before = load_slow(configs)
    ConfigFileOperations.write_tier_file(configs, "copyA", "slow", rewritten)
    assert load_slow(configs) == before


def test_add_then_remove_mapping(configs):
    mapping = AudioDataMapping(
        analysis_field="slow.peak",
        possible_effects=[EffectMapping(min_value=0.0, max_value=1.0, effect=[WOBBLE[0]],
                                        randomness=0.05, midi_min=10, midi_max=90)],
    )
    content = ConfigFileOperations.read_tier_file(configs, "copyA", "slow")
    content = ConfigFileOperations.add_imports_to_file(content, [WOBBLE[0].effect_name])
    _, items, _ = ConfigFileOperations.parse_list_content(content, "MAPPINGS")
    code = ConfigCodeGenerator.mapping_to_code(mapping)
    ConfigFileOperations.write_tier_file(
        configs, "copyA", "slow", ConfigFileOperations.replace_list(content, "MAPPINGS", items + [code]))

    loaded = load_slow(configs)
    assert len(loaded) == 6
    assert loaded[-1] == mapping  # midi_min/midi_max survive (they used to be dropped)

    content = ConfigFileOperations.read_tier_file(configs, "copyA", "slow")
    _, items, _ = ConfigFileOperations.parse_list_content(content, "MAPPINGS")
    kept = [item for item in items if not item_matches_field(item, "slow.peak")]
    ConfigFileOperations.write_tier_file(
        configs, "copyA", "slow", ConfigFileOperations.replace_list(content, "MAPPINGS", kept))
    assert len(load_slow(configs)) == 5


def test_add_imports_merges_existing_parenthesized_import():
    content = (CONFIG_A / "slow.py").read_text(encoding="utf-8")
    updated = ConfigFileOperations.add_imports_to_file(content, ["SHAKE", "GRAIN"])
    assert updated.count("from src.effects.available import") == 1
    assert "SHAKE" in updated
    assert updated.count("GRAIN,") + updated.count("GRAIN\n") + updated.count("GRAIN)") >= 1
    compile(updated, "slow.py", "exec")


def test_add_imports_to_file_without_imports():
    content = '"""Test file."""\n\nMAPPINGS = []\n'
    updated = ConfigFileOperations.add_imports_to_file(content, ["RGB_SHIFT", "WOBBLE"])
    assert "from src.types import AudioDataMapping, EffectMapping, EventEnvelope" in updated
    assert "from src.effects.available import RGB_SHIFT, WOBBLE" in updated
    assert updated.startswith('"""Test file."""')
    compile(updated, "t.py", "exec")


def test_envelope_code_and_matching():
    envelope = EventEnvelope(event_type="onset", effect=RGB_SHIFT[0], midi_min=0, midi_max=127, duration_ms=150)
    code = ConfigCodeGenerator.envelope_to_code(envelope)
    assert "RGB_SHIFT[0]" in code and "150" in code
    assert item_matches_envelope(code, "onset", RGB_SHIFT[0].effect_name)
    assert not item_matches_envelope(code, "beat", RGB_SHIFT[0].effect_name)


def test_write_refuses_invalid_python(configs):
    with pytest.raises(SyntaxError):
        ConfigFileOperations.write_tier_file(configs, "copyA", "slow", "MAPPINGS = [\n")
    assert len(load_slow(configs)) == 5


@pytest.mark.parametrize("feature,tier", [
    ("fast.raw_energy", "fast"), ("medium.bass_energy", "medium"),
    ("slow.estimated_bpm", "slow"), ("bpm_consensus.bpm", "bpm_beat"), ("unknown", "fast"),
])
def test_tier_detection(feature, tier):
    assert ConfigCodeGenerator.get_tier_from_feature(feature) == tier


def test_effect_constant_reference():
    assert ConfigCodeGenerator.effect_to_code(GRAIN[0]) == "GRAIN[0]"
