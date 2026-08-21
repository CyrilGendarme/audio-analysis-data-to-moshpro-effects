"""Audio Analysis Data to MoshPro Effects - Python package."""

__version__ = "1.0.0"
__author__ = "Audio Analysis"
__license__ = "MIT"

from .types import (
    AudioAnalysisFrame,
    FastFeatures,
    MediumFeatures,
    SlowFeatures,
    BPMConsensus,
    MIDIEvent,
    MoshProEffect,
    EffectMapping,
    AudioDataMapping,
    EventTrigger,
    Tonality,
)
from .websocket_receiver import WebSocketReceiver
from .state_machine import AudioAnalysisStateMachine
from .midi_generator import MIDIGenerator
from .midi_mapper import MIDIMapper
from .tonality_mapper import TonalityMapper
from .config_loader import ConfigLoader
from .gui_midi_helper import MIDIHelperGUI, launch_gui

__all__ = [
    "AudioAnalysisFrame",
    "FastFeatures",
    "MediumFeatures",
    "SlowFeatures",
    "BPMConsensus",
    "MIDIEvent",
    "MoshProEffect",
    "EffectMapping",
    "AudioDataMapping",
    "EventTrigger",
    "Tonality",
    "WebSocketReceiver",
    "AudioAnalysisStateMachine",
    "MIDIGenerator",
    "MIDIMapper",
    "TonalityMapper",
    "ConfigLoader",
    "MIDIHelperGUI",
    "launch_gui",
]
