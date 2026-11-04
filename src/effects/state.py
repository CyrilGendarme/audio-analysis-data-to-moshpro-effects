"""
MIDI effect state: event envelopes and smoothed audio-field effects.

Event envelopes (onset/beat pulses) are rendered on wall-clock time by a dedicated
asyncio task, independently of the frame rate: a 150 ms envelope lasts 150 ms
whether the analysis API pushes at 60 Hz or 480 Hz. The task sleeps while no
envelope is playing.

Audio-field tracking (update_audio_value / process_frame_update) moves each
effect's current value one MIDI unit per frame towards a goal value, paced by a
rapidness coefficient.
"""

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..midi import MIDIGenerator
from ..types import AudioDataMapping, ControlTarget, EventEnvelope, MoshProEffect

logger = logging.getLogger(__name__)

CCKey = Tuple[int, int]  # (channel, midi_code)


@dataclass
class EffectState:
    """Tracks the state of a single MoshPro effect."""
    effect: MoshProEffect
    current_value: int = 0
    goal_value: int = 0
    rapidness_coefficient: float = 1.0
    min_midi_value: int = 0
    max_midi_value: int = 127
    ticks_since_last_send: int = 0
    ticks_until_next_send: int = 0
    randomness_factor: float = 0.0


@dataclass
class EventEnvelopePlayback:
    """One playing envelope: a triangle midi_min -> midi_max -> midi_min over duration_ms."""
    envelope: EventEnvelope
    started_at: float = field(default_factory=time.monotonic)
    peak_sent: bool = False

    def elapsed_ms(self, now: Optional[float] = None) -> float:
        return ((time.monotonic() if now is None else now) - self.started_at) * 1000.0

    def value_at(self, elapsed_ms: float) -> int:
        """MIDI value of the envelope ``elapsed_ms`` after it started."""
        env = self.envelope
        duration = env.duration_ms
        if duration <= 0 or elapsed_ms >= duration:
            return env.midi_min
        half = duration / 2.0
        span = env.midi_max - env.midi_min
        if elapsed_ms < half:
            return int(round(env.midi_min + span * elapsed_ms / half))
        return int(round(env.midi_max - span * (elapsed_ms - half) / half))

    def get_current_value(self, now: Optional[float] = None) -> int:
        return self.value_at(self.elapsed_ms(now))

    def phase(self, now: Optional[float] = None) -> str:
        return "attack" if self.elapsed_ms(now) < self.envelope.duration_ms / 2.0 else "release"

    def is_complete(self, now: Optional[float] = None) -> bool:
        return self.elapsed_ms(now) >= self.envelope.duration_ms


@dataclass
class AudioDataState:
    """Tracks state for a single audio analysis field."""
    analysis_field: str
    effect_states: Dict[CCKey, EffectState] = field(default_factory=dict)
    current_audio_value: float = 0.0


class MIDIEffectStateManager:
    """Plays event envelopes and smooths audio-field driven effects."""

    ENVELOPE_TICK_S = 0.004  # Envelope render rate (~250 Hz), only while envelopes play

    def __init__(self, midi_generator: MIDIGenerator, control_bus=None):
        self.midi_generator = midi_generator
        self.control_bus = control_bus  # Receives envelopes whose effect is a ControlTarget
        self.audio_data_states: Dict[str, AudioDataState] = {}
        self.rapidness_multiplier = 1.0
        self.global_randomness = 0.0

        self.event_envelopes: Dict[str, List[EventEnvelope]] = {}
        # Keyed by id(envelope): retriggering an envelope restarts it instead of stacking copies
        self._playing: Dict[int, EventEnvelopePlayback] = {}
        self._wake: Optional[asyncio.Event] = None
        self._render_task: Optional[asyncio.Task] = None

    # ------------------------------------------------------------------ envelopes

    @property
    def active_envelopes(self) -> List[EventEnvelopePlayback]:
        return list(self._playing.values())

    def register_event_envelope(self, envelope: EventEnvelope):
        """Register an envelope to play whenever its event type fires."""
        self.event_envelopes.setdefault(envelope.event_type, []).append(envelope)
        effect = envelope.effect
        where = (
            f"control {effect.name}" if isinstance(effect, ControlTarget)
            else f"CC {effect.midi_code} ch {effect.channel}"
        )
        logger.info(
            f"Registered envelope: {envelope.event_type} -> {effect.effect_name} ({where}) "
            f"{envelope.midi_min}->{envelope.midi_max} over {envelope.duration_ms}ms"
        )

    def trigger_event(self, event_type: str, timestamp_ms: float = 0.0):
        """Start (or restart) every envelope registered for ``event_type``."""
        envelopes = self.event_envelopes.get(event_type)
        if not envelopes:
            return
        now = time.monotonic()
        midi_started = False
        for envelope in envelopes:
            if isinstance(envelope.effect, ControlTarget):
                # Video/light envelope: the bus renders it at each output's frame time
                if self.control_bus is not None:
                    self.control_bus.pulse(
                        envelope.effect.name, envelope.midi_min / 127.0, envelope.midi_max / 127.0,
                        envelope.duration_ms / 1000.0, source=id(envelope),
                    )
                continue
            self._playing[id(envelope)] = EventEnvelopePlayback(envelope=envelope, started_at=now)
            midi_started = True
        if not midi_started:
            return
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f"Event '{event_type}' started {len(envelopes)} envelope(s)")
        # Render the attack right away rather than on the next tick
        self._render_envelopes(now)
        if self._wake is not None:
            self._wake.set()

    def _render_envelopes(self, now: Optional[float] = None):
        """Send the current value of every playing envelope; retire finished ones."""
        if not self._playing:
            return
        now = time.monotonic() if now is None else now
        # Several envelopes on the same CC: the strongest one wins this tick
        values: Dict[CCKey, int] = {}
        for key, playback in list(self._playing.items()):
            effect = playback.envelope.effect
            cc = (effect.channel, effect.midi_code)
            elapsed = playback.elapsed_ms(now)
            if not playback.peak_sent and elapsed >= playback.envelope.duration_ms / 2.0:
                # Coarse timers (e.g. Windows' 15.6 ms default) can step over the
                # peak of a short envelope: always hit it once, then release
                playback.peak_sent = True
                value = playback.envelope.midi_max
            else:
                value = playback.value_at(elapsed)
            values[cc] = max(values.get(cc, 0), value)
            if playback.peak_sent and playback.is_complete(now):
                del self._playing[key]
        for (channel, control), value in values.items():
            # Envelopes are already shaped: bypass CC glides
            self.midi_generator.send_control_change(control=control, value=value, channel=channel, smooth=False)

    async def _render_loop(self):
        while True:
            if not self._playing:
                self._wake.clear()
                await self._wake.wait()
            self._render_envelopes()
            await asyncio.sleep(self.ENVELOPE_TICK_S)

    # ------------------------------------------------------------------ audio fields

    def register_audio_field(self, analysis_field: str, mapping: AudioDataMapping):
        """Register an audio analysis field to be tracked."""
        if analysis_field not in self.audio_data_states:
            self.audio_data_states[analysis_field] = AudioDataState(analysis_field=analysis_field)
            logger.info(f"Registered audio field: {analysis_field}")

    def update_audio_value(
        self,
        analysis_field: str,
        audio_value: float,
        mapping: AudioDataMapping,
        randomness_factor: float = 0.0,
    ):
        """Update an audio field's value and recompute the goal of each effect it drives."""
        self.register_audio_field(analysis_field, mapping)
        data_state = self.audio_data_states[analysis_field]
        data_state.current_audio_value = audio_value

        for effect_mapping in mapping.possible_effects:
            if not (effect_mapping.min_value <= audio_value <= effect_mapping.max_value):
                continue
            if effect_mapping.threshold is not None and audio_value < effect_mapping.threshold:
                continue

            span = effect_mapping.max_value - effect_mapping.min_value
            normalized = 0.5 if span == 0 else (audio_value - effect_mapping.min_value) / span
            normalized = max(0.0, min(1.0, normalized))

            for effect in effect_mapping.effect:
                key = (effect.channel, effect.midi_code)
                state = data_state.effect_states.get(key)
                if state is None:
                    state = EffectState(
                        effect=effect,
                        min_midi_value=effect_mapping.midi_min,
                        max_midi_value=effect_mapping.midi_max,
                    )
                    data_state.effect_states[key] = state
                state.randomness_factor = effect_mapping.randomness + randomness_factor
                goal = int(state.min_midi_value + normalized * (state.max_midi_value - state.min_midi_value))
                state.goal_value = max(0, min(127, goal))

    def _ticks_until_next_send(self, state: EffectState) -> int:
        if state.current_value == state.goal_value:
            return 0
        speed = state.rapidness_coefficient * self.rapidness_multiplier
        if speed <= 0:
            speed = 0.1
        return max(1, int(abs(state.goal_value - state.current_value) / speed))

    def _apply_randomness(self, value: int, randomness_factor: float) -> int:
        if randomness_factor <= 0:
            return value
        max_deviation = int(127 * randomness_factor)
        return max(0, min(127, value + random.randint(-max_deviation, max_deviation)))

    def process_frame_update(self):
        """Advance audio-field effects by one frame (one tick).

        Envelopes are rendered here too when the background render task isn't
        running (start() not called), so they still play on wall-clock time.
        """
        if not self.midi_generator.is_connected:
            return

        for data_state in self.audio_data_states.values():
            for state in data_state.effect_states.values():
                state.ticks_since_last_send += 1
                if state.ticks_since_last_send < state.ticks_until_next_send:
                    continue
                state.ticks_since_last_send = 0
                if state.current_value == state.goal_value:
                    state.ticks_until_next_send = 0
                    continue
                state.current_value += 1 if state.current_value < state.goal_value else -1
                value = self._apply_randomness(state.current_value, state.randomness_factor + self.global_randomness)
                self.midi_generator.send_control_change(
                    control=state.effect.midi_code, value=value, channel=state.effect.channel, smooth=False
                )
                state.ticks_until_next_send = self._ticks_until_next_send(state)

        if self._render_task is None:
            self._render_envelopes()

    update = process_frame_update  # Backwards-compatible alias

    # ------------------------------------------------------------------ lifecycle

    async def start(self):
        """Start the envelope render task (call from within the event loop)."""
        if self._render_task is not None:
            return
        self._wake = asyncio.Event()
        self._render_task = asyncio.create_task(self._render_loop(), name="envelope-render")
        logger.info("MIDI effect state manager started (envelope render task running)")

    async def stop(self):
        """Stop the render task and settle playing envelopes on their resting value."""
        task, self._render_task = self._render_task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._playing and self.midi_generator.is_connected:
            for playback in self._playing.values():
                effect = playback.envelope.effect
                self.midi_generator.send_control_change(
                    control=effect.midi_code, value=playback.envelope.midi_min, channel=effect.channel, smooth=False
                )
        self._playing.clear()
        logger.info("MIDI effect state manager stopped")

    def set_rapidness_multiplier(self, multiplier: float):
        """Set the global rapidness multiplier."""
        self.rapidness_multiplier = max(0.1, multiplier)

    def set_global_randomness(self, randomness: float):
        """Set the global randomness factor (0-1)."""
        self.global_randomness = max(0.0, min(1.0, randomness))

    def reset(self):
        """Reset all effect states and stop playing envelopes."""
        for data_state in self.audio_data_states.values():
            for state in data_state.effect_states.values():
                state.current_value = state.goal_value = 0
                state.ticks_since_last_send = state.ticks_until_next_send = 0
        self._playing.clear()

    def get_effect_state(self, analysis_field: str, channel: int, midi_code: int) -> Optional[EffectState]:
        """Get the state of a specific effect."""
        data_state = self.audio_data_states.get(analysis_field)
        return data_state.effect_states.get((channel, midi_code)) if data_state else None

    def get_all_states(self) -> Dict[str, Dict]:
        """Get all effect states as a dictionary for debugging."""
        return {
            analysis_field: {
                "current_audio_value": data_state.current_audio_value,
                "effects": {
                    f"{es.effect.effect_name}_{es.effect.channel}_{es.effect.midi_code}": {
                        "current_value": es.current_value,
                        "goal_value": es.goal_value,
                        "rapidness_coefficient": es.rapidness_coefficient,
                        "randomness_factor": es.randomness_factor,
                    }
                    for es in data_state.effect_states.values()
                },
            }
            for analysis_field, data_state in self.audio_data_states.items()
        }
