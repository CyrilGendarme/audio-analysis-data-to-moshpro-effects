"""Main application: audio analysis API -> MoshPro (MIDI), video stream and LED lights."""

import asyncio
import logging
import os
from typing import Optional

from src.app import (
    configure_logging,
    enable_high_resolution_timer,
    ensure_loop_midi_setup,
    get_app_config,
    load_env,
)
from src.audio import AudioAnalysisStateMachine, WebSocketReceiver
from src.config import ConfigLoader
from src.effects import MIDIEffectStateManager, get_all_channel_code_pairs
from src.midi import MIDIGenerator
from src.outputs import ControlBus
from src.types import AudioAnalysisFrame

logger = logging.getLogger("main")


class AudioToMIDIApp:
    """Main application class."""

    # Consecutive failed attempts before asking the user (only until the first success;
    # after that the app reconnects on its own, e.g. when the analysis app restarts)
    INITIAL_CONNECT_ATTEMPTS = 3
    RECONNECT_DELAY_S = 1.0
    MAX_RECONNECT_DELAY_S = 10.0
    STATS_INTERVAL_S = 10.0

    def __init__(
        self,
        effects_config: str = "configA",
        tonality_config: str = "config_1",
        api_host: str = "127.0.0.1",
        api_port: int = 8768,
        midi_output: Optional[str] = None,
        midi_glide_ms: float = 80.0,
        midi_glide_ms_per_unit: float = 2.0,
        midi_glide_adaptive: bool = True,
        show_dialogs: bool = True,
        midi_enabled: bool = True,
        video_options: Optional[dict] = None,
        lights_options: Optional[dict] = None,
    ):
        """
        Initialize application.

        Args:
            effects_config: Visual effects configuration name
            tonality_config: Tonality configuration name
            api_host: MoshPro API host
            api_port: MoshPro API port
            midi_output: MIDI output port name (None for virtual)
            midi_glide_ms: Longest CC glide (0 disables smoothing)
            midi_glide_ms_per_unit: Glide time per MIDI unit of change
            midi_glide_adaptive: Never glide longer than the CC's update interval
            show_dialogs: Ask (Tk dialog) whether to keep retrying when the API is unreachable
            midi_enabled: Send MIDI to MoshPro
            video_options: VideoOutput keyword arguments to enable the video stream (None = off)
            lights_options: LightsOutput keyword arguments (host, pixel_count...) to enable the LEDs
        """
        self.effects_config = effects_config
        self.tonality_config = tonality_config
        self.api_host = api_host
        self.api_port = api_port
        self.show_dialogs = show_dialogs

        self.midi_generator = MIDIGenerator(
            output_port=midi_output,
            glide_ms=midi_glide_ms,
            glide_ms_per_unit=midi_glide_ms_per_unit,
            adaptive_glide=midi_glide_adaptive,
        )
        if midi_glide_ms > 0:
            logger.info(
                f"CC glides: {midi_glide_ms_per_unit:g} ms per unit, at most {midi_glide_ms:g} ms"
                + (", capped to each CC's update interval" if midi_glide_adaptive else "")
            )
        else:
            logger.info("CC glides disabled: values jump instantly")

        self.midi_enabled = midi_enabled
        # Shared by the video and light outputs; same glide rules as MIDI CCs
        self.control_bus = ControlBus(midi_glide_ms, midi_glide_ms_per_unit, midi_glide_adaptive)
        self.video = self.lights = None
        if video_options is not None:
            from src.video import VideoOutput

            self.video = VideoOutput(self.control_bus, **video_options)
        if lights_options is not None:
            from src.lights import LightsOutput

            self.lights = LightsOutput(self.control_bus, **lights_options)

        self.effect_state_manager = MIDIEffectStateManager(self.midi_generator, self.control_bus)

        logger.info(f"Loading effects config: {effects_config}")
        config_data = ConfigLoader.load_visual_effects_config(effects_config)
        for envelope in config_data.pop("__envelopes__", []):
            self.effect_state_manager.register_event_envelope(envelope)
        self.triggers_config = config_data
        for tier, tier_config in self.triggers_config.items():
            logger.info(f"  {tier}: type={tier_config.get('type')}, count={len(tier_config.get('data', []))}")

        logger.info(f"Loading tonality config: {tonality_config}")
        self.custom_tonalities = ConfigLoader.load_tonality_config(tonality_config)

        self.state_machine = AudioAnalysisStateMachine(
            self.midi_generator,
            self.triggers_config,
            on_event_callback=self._on_midi_events,
            tonalities=self.custom_tonalities,
            control_bus=self.control_bus,
        )

        self.receiver = WebSocketReceiver(
            host=api_host,
            port=api_port,
            on_frame_callback=self._on_frame_received,
            on_error_callback=self._on_error,
        )

        self.is_running = False
        self._stopped = False
        self.last_error: Optional[Exception] = None
        self._last_event_counts: dict = {}  # fast.onset_count / beat_count seen last frame

    # ------------------------------------------------------------------ frame handling

    async def _on_frame_received(self, frame: AudioAnalysisFrame):
        """Callback when a frame is received from the API."""
        if self.state_machine.frames_processed == 0:
            logger.info("Receiving analysis frames")
        # fast.onset_detected/beat_detected are true for a single ~6ms hop, so pushed frames
        # usually miss them; the API's running counters catch every event in between.
        # (slow.onset_detected/beat_detected mean "any in the last ~2s" and are not events.)
        if frame.fast:
            for event_type in ("onset", "beat"):
                if self._event_occurred(frame.fast, event_type):
                    if logger.isEnabledFor(logging.DEBUG):
                        logger.debug(f"{event_type.capitalize()} event")
                    self.effect_state_manager.trigger_event(event_type)

        await self.state_machine.process_frame(frame)
        self.effect_state_manager.process_frame_update()

    def _event_occurred(self, fast, event_type: str) -> bool:
        """Whether an onset/beat happened since the previous frame."""
        count = getattr(fast, f"{event_type}_count")
        if count is None:  # API without counters: fall back to the single-hop flag
            return bool(getattr(fast, f"{event_type}_detected"))
        last = self._last_event_counts.get(event_type)
        self._last_event_counts[event_type] = count
        # First frame or analysis restarted (counter reset): resync without firing
        return last is not None and count > last

    def _on_midi_events(self, events):
        """Callback when MIDI events are generated (hook for custom handling)."""

    def _on_error(self, error: Exception):
        self.last_error = error

    # ------------------------------------------------------------------ MIDI

    def connect_midi(self) -> bool:
        return self.midi_generator.connect()

    def disconnect_midi(self):
        self.midi_generator.disconnect()

    def _initialize_all_effects(self):
        """Set every known MoshPro effect CC to 0 at startup."""
        if not self.midi_generator.is_connected:
            logger.warning("MIDI not connected, skipping effects initialization")
            return
        try:
            pairs = get_all_channel_code_pairs()
            for channel, midi_code in pairs:
                self.midi_generator.send_control_change(control=midi_code, value=0, channel=channel, force=True)
            logger.info(f"Initialized {len(pairs)} effects to 0")
        except Exception as e:
            logger.error(f"Error initializing effects: {e}")

    # ------------------------------------------------------------------ lifecycle

    async def start(self):
        """Start the application and run until stopped or the user gives up connecting."""
        self.is_running = True
        self._stopped = False
        logger.info("Starting audio analysis -> effects")

        if self.midi_enabled:
            if self.connect_midi():
                self._initialize_all_effects()
            elif self.video is None and self.lights is None:
                logger.error("Failed to connect to MIDI output")
                return
            else:
                logger.warning("No MIDI output: continuing with video/lights only")
        if self.video is not None:
            # Renderer + ffmpeg start in their own thread; a failure is reported, not fatal
            try:
                await asyncio.to_thread(self.video.start)
            except Exception as e:
                logger.error(str(e))
                self.video = None
        if self.lights is not None:
            await self.lights.start()

        await self.effect_state_manager.start()
        stats_task = asyncio.create_task(self._stats_loop(), name="stats")
        try:
            await self._receive_with_reconnect()
        finally:
            stats_task.cancel()
            await self.stop()

    async def _receive_with_reconnect(self):
        failures = 0
        ever_connected = False
        delay = self.RECONNECT_DELAY_S
        while self.is_running:
            try:
                await self.receiver.connect_and_listen()
                # A connection was established and has now ended
                ever_connected = True
                failures = 0
                delay = self.RECONNECT_DELAY_S
                if not self.is_running:
                    break
                logger.warning(f"Lost connection to the analysis API, reconnecting in {delay:.0f}s")
            except Exception as e:
                self.last_error = e
                failures += 1
                if not ever_connected and failures >= self.INITIAL_CONNECT_ATTEMPTS:
                    logger.error(f"Failed to connect after {failures} attempts")
                    if not self._ask_retry(e):
                        logger.info("Not retrying, exiting")
                        break
                    failures = 0
                else:
                    logger.warning(f"Connection attempt failed ({e}), retrying in {delay:.0f}s")
            await asyncio.sleep(delay)
            delay = min(delay * 2, self.MAX_RECONNECT_DELAY_S)

    def _ask_retry(self, error: Exception) -> bool:
        """Show the connection error dialog; True if the user chose Retry."""
        if not self.show_dialogs:
            return True
        try:
            import tkinter as tk
            from tkinter import messagebox

            from src.gui.error_dialogs import ConnectionErrorDialog

            result = ConnectionErrorDialog.show_error(
                parent=tk.Tk(), error=error, api_host=self.api_host, api_port=self.api_port
            )
            return result == messagebox.RETRY
        except Exception as dialog_error:
            logger.warning(f"Failed to show error dialog ({dialog_error}), retrying automatically")
            return True

    async def _stats_loop(self):
        """Periodic one-line throughput summary."""
        while True:
            await asyncio.sleep(self.STATS_INTERVAL_S)
            rx = self.receiver
            parts = [
                f"{rx.frames_processed} frames processed, {rx.frames_skipped} skipped (superseded)",
                f"{self.state_machine.tier_evaluations} tier evaluations",
            ]
            if self.midi_enabled:
                parts.append(f"{self.midi_generator.messages_sent} MIDI messages")
            if self.video is not None:
                parts.append(self.video.stats())
            if self.lights is not None:
                parts.append(f"lights {self.lights.frames_sent} frames")
            logger.info("Stats: " + ", ".join(parts))

    async def stop(self):
        """Stop the application (idempotent)."""
        self.is_running = False
        if self._stopped:
            return
        self._stopped = True
        logger.info("Stopping application")
        self.receiver.stop()
        await self.effect_state_manager.stop()
        self.state_machine.reset()
        await self.midi_generator.aclose()
        if self.lights is not None:
            await self.lights.stop()
        if self.video is not None:
            await asyncio.to_thread(self.video.stop)

    def get_status(self) -> dict:
        return {
            "running": self.is_running,
            "state": self.state_machine.get_state(),
            "current_key": self.state_machine.last_key,
            "midi_connected": self.midi_generator.is_connected,
            "receiver": self.receiver.get_stats(),
        }

    def list_midi_outputs(self):
        return self.midi_generator.list_outputs()


async def _stop_when_file_appears(path: str, task: asyncio.Task):
    """Graceful stop for a parent process (launcher.py): when ``path`` exists, cancel the
    app, which then runs its normal shutdown (MIDI reset, LED blackout, ffmpeg closed).

    A file rather than stdin: on Windows a thread blocked reading a pipe stalls other
    I/O on it (starting subprocesses that inherit it), which froze the start-up.
    """
    while not os.path.exists(path):
        await asyncio.sleep(0.25)
    task.cancel()


async def main():
    """Main entry point."""
    stop_file = os.getenv("STOP_FILE")
    if stop_file:
        asyncio.create_task(_stop_when_file_appears(stop_file, asyncio.current_task()), name="stop-file")
    config = get_app_config()
    if config["midi_enabled"]:
        ensure_loop_midi_setup()
    if enable_high_resolution_timer():
        logger.debug("1 ms system timer enabled")

    app = AudioToMIDIApp(
        effects_config=config["effects_config"],
        tonality_config=config["tonality_config"],
        api_host=config["api_host"],
        api_port=config["api_port"],
        midi_output=config["midi_output"],
        midi_glide_ms=config["midi_glide_ms"],
        midi_glide_ms_per_unit=config["midi_glide_ms_per_unit"],
        midi_glide_adaptive=config["midi_glide_adaptive"],
        midi_enabled=config["midi_enabled"],
        video_options=config["video"],
        lights_options=config["lights"],
    )

    logger.info(f"Available effects configs: {ConfigLoader.list_visual_effects_configs()}")
    logger.info(f"Available tonality configs: {ConfigLoader.list_tonality_configs()}")
    logger.info(f"Available MIDI outputs: {app.list_midi_outputs()}")

    try:
        await app.start()
    finally:
        await app.stop()


if __name__ == "__main__":
    load_env()
    configure_logging()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.info("Stopped")
