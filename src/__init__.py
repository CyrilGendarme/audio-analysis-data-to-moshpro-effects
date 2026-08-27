"""Audio Analysis Data to MoshPro Effects - Python package."""

__version__ = "1.0.0"
__author__ = "Audio Analysis"
__license__ = "MIT"

from src.types import (
    AudioAnalysisFrame,
    EventFeatures,
    FastFeatures,
    MediumFeatures,
    SlowFeatures,
    BPMConsensus,
    MIDIEvent,
    MoshProEffect,
    EffectMapping,
    AudioDataMapping,
    EventTrigger,
    EventEnvelope,
    Tonality,
)
from src.audio import WebSocketReceiver
from src.audio import AudioAnalysisStateMachine
from src.midi import MIDIGenerator
from src.effects import MIDIMapper
from src.audio import TonalityMapper
from src.config import ConfigLoader
from src.gui import MIDIHelperGUI, launch_gui
from src.gui import EffectsConfigGUI, launch_effects_config_gui

__all__ = [
    "AudioAnalysisFrame",
    "EventFeatures",
    "FastFeatures",
    "MediumFeatures",
    "SlowFeatures",
    "BPMConsensus",
    "MIDIEvent",
    "MoshProEffect",
    "EffectMapping",
    "AudioDataMapping",
    "EventTrigger",
    "EventEnvelope",
    "Tonality",
    "WebSocketReceiver",
    "AudioAnalysisStateMachine",
    "MIDIGenerator",
    "MIDIMapper",
    "TonalityMapper",
    "ConfigLoader",
    "MIDIHelperGUI",
    "launch_gui",
    "EffectsConfigGUI",
    "launch_effects_config_gui",
]
