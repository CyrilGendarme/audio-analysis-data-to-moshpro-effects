"""Audio Analysis Data to MoshPro Effects - Python package.

Public names are resolved lazily, so ``import src.types`` (or running the
headless MIDI runtime) does not import tkinter and the GUI modules.
"""

import importlib

__version__ = "1.1.0"
__author__ = "Audio Analysis"
__license__ = "MIT"

_EXPORTS = {
    "AudioAnalysisFrame": "src.types",
    "EventFeatures": "src.types",
    "FastFeatures": "src.types",
    "MediumFeatures": "src.types",
    "SlowFeatures": "src.types",
    "BPMConsensus": "src.types",
    "MIDIEvent": "src.types",
    "MoshProEffect": "src.types",
    "EffectMapping": "src.types",
    "AudioDataMapping": "src.types",
    "EventTrigger": "src.types",
    "EventEnvelope": "src.types",
    "Tonality": "src.types",
    "WebSocketReceiver": "src.audio",
    "AudioAnalysisStateMachine": "src.audio",
    "TonalityMapper": "src.audio",
    "MIDIGenerator": "src.midi",
    "MIDIMapper": "src.effects",
    "ConfigLoader": "src.config",
    "MIDIHelperGUI": "src.gui",
    "launch_gui": "src.gui",
    "EffectsConfigGUI": "src.gui",
    "launch_effects_config_gui": "src.gui",
}

__all__ = list(_EXPORTS)


def __getattr__(name):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module 'src' has no attribute {name!r}")
    value = getattr(importlib.import_module(module), name)
    globals()[name] = value
    return value
