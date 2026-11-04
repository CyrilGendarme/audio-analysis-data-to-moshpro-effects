"""Non-MIDI outputs (video, lights) and the control bus that feeds them."""

from .bus import ControlBus
from .targets import DEFAULTS, LIGHTS, VIDEO

__all__ = ["ControlBus", "DEFAULTS", "LIGHTS", "VIDEO"]
