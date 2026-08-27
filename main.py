"""Main application for audio analysis to MIDI effects."""

import asyncio
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from src.audio import AudioAnalysisStateMachine, WebSocketReceiver
from src.config import ConfigLoader
from src.effects import MIDIEffectStateManager, get_all_channel_code_pairs
from src.gui import ConnectionErrorDialog
from src.midi import MIDIGenerator
from src.types import AudioAnalysisFrame

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def ensure_loop_midi_setup():
    """
    Ensure loopMIDI is running and virtual MIDI port is configured.

    This runs the ensure_loop_midi_setup.bat batch file to:
    - Start loopMIDI if not already running
    - Create the "Audio Analysis To Moshpro" virtual MIDI port
    """
    if sys.platform != "win32":
        logger.warning(
            "loopMIDI setup is Windows-only, skipping on non-Windows platform"
        )
        return

    batch_file = Path(__file__).parent / "ensure_loop_midi_setup.bat"

    if not batch_file.exists():
        logger.warning(f"loopMIDI setup batch file not found: {batch_file}")
        return

    try:
        logger.info("Running loopMIDI setup...")
        # Run the batch file
        result = subprocess.run(
            [str(batch_file)], shell=True, capture_output=True, text=True, timeout=10
        )

        if result.returncode == 0:
            logger.info("loopMIDI setup completed successfully")
            if result.stdout:
                logger.debug(f"Setup output: {result.stdout}")
        else:
            logger.warning(f"loopMIDI setup returned code {result.returncode}")
            if result.stderr:
                logger.warning(f"Setup errors: {result.stderr}")
    except subprocess.TimeoutExpired:
        logger.warning("loopMIDI setup timed out")
    except Exception as e:
        logger.error(f"Failed to run loopMIDI setup: {e}")


class AudioToMIDIApp:
    """Main application class."""

    def __init__(
        self,
        effects_config: str = "configA",
        tonality_config: str = "config_1",
        api_host: str = "127.0.0.1",
        api_port: int = 8768,
        midi_output: Optional[str] = None,
    ):
        """
        Initialize application.

        Args:
            effects_config: Visual effects configuration name
            tonality_config: Tonality configuration name
            api_host: MoshPro API host
            api_port: MoshPro API port
            midi_output: MIDI output port name (None for virtual)
        """
        self.effects_config = effects_config
        self.tonality_config = tonality_config
        self.api_host = api_host
        self.api_port = api_port

        # Initialize MIDI generator
        self.midi_generator = MIDIGenerator(output_port=midi_output)

        # Initialize MIDI effect state manager for smooth transitions
        self.effect_state_manager = MIDIEffectStateManager(self.midi_generator)

        # Load configurations
        logger.info(f"Loading effects config: {effects_config}")
        config_data = ConfigLoader.load_visual_effects_config(effects_config)
        
        # Extract envelopes and register them
        envelopes = config_data.pop("__envelopes__", [])
        for envelope in envelopes:
            self.effect_state_manager.register_event_envelope(envelope)
        
        # Use remaining config (tier-based) for state machine
        self.triggers_config = config_data

        logger.info(f"Loading tonality config: {tonality_config}")
        self.custom_tonalities = ConfigLoader.load_tonality_config(tonality_config)

        # Initialize state machine
        self.state_machine = AudioAnalysisStateMachine(
            self.midi_generator,
            self.triggers_config,
            on_event_callback=self._on_midi_events,
        )

        # Initialize WebSocket receiver
        self.receiver = WebSocketReceiver(
            host=api_host,
            port=api_port,
            on_frame_callback=self._on_frame_received,
            on_error_callback=self._on_error,
        )

        self.is_running = False
        self.last_error: Optional[Exception] = None  # Track last error for display

    async def _on_frame_received(self, frame: AudioAnalysisFrame):
        """Callback when frame is received from API."""
        # Process event triggers (onset, beat) for envelope effects
        if frame.events:
            if frame.events.onset_detected:
                self.effect_state_manager.trigger_event("onset")
            if frame.events.beat_detected:
                self.effect_state_manager.trigger_event("beat")
        
        await self.state_machine.process_frame(frame)
        
        # Process smooth MIDI transitions and active envelopes (event-driven)
        self.effect_state_manager.process_frame_update()

    def _on_midi_events(self, events):
        """Callback when MIDI events are generated."""
        # Can add custom handling here
        pass

    def _on_error(self, error: Exception):
        """Callback when error occurs."""
        self.last_error = error
        logger.error(f"Error in receiver: {error}")

    def connect_midi(self) -> bool:
        """Connect to MIDI output."""
        return self.midi_generator.connect()

    def _initialize_all_effects(self):
        """
        Initialize all MoshPro effects to 0 at startup.

        Sends a MIDI Control Change message with value 0 for each
        unique (channel, midi_code) pair from available effects.
        """
        if not self.midi_generator.is_connected:
            logger.warning("MIDI not connected, skipping effects initialization")
            return

        try:
            channel_code_pairs = get_all_channel_code_pairs()
            logger.info(f"Initializing {len(channel_code_pairs)} effects to value 0")

            for channel, midi_code in channel_code_pairs:
                self.midi_generator.send_control_change(
                    control=midi_code, value=0, channel=channel
                )

            logger.info("All effects initialized to 0")
        except Exception as e:
            logger.error(f"Error initializing effects: {e}")

    def disconnect_midi(self):
        """Disconnect from MIDI output."""
        self.midi_generator.disconnect()

    async def start(self):
        """Start the application."""
        self.is_running = True
        logger.info("Starting audio analysis to MIDI converter")

        if not self.connect_midi():
            logger.error("Failed to connect to MIDI output")
            return

        # Initialize all effects to 0 at startup
        self._initialize_all_effects()

        # Start the MIDI effect state manager for smooth transitions
        await self.effect_state_manager.start()

        # Connection retry loop
        max_retries = 3
        retry_count = 0
        retry_delay = 2  # Seconds between retries

        while retry_count < max_retries:
            try:
                await self.receiver.connect_and_listen()
                break  # Success
            except KeyboardInterrupt:
                logger.info("Interrupted by user")
                break
            except Exception as e:
                self.last_error = e
                retry_count += 1

                if retry_count >= max_retries:
                    # All retries exhausted
                    logger.error(f"Failed to connect after {max_retries} attempts")
                    
                    # Show error dialog
                    try:
                        import tkinter as tk
                        from tkinter import messagebox

                        result = ConnectionErrorDialog.show_error(
                            parent=tk.Tk(),
                            error=e,
                            api_host=self.api_host,
                            api_port=self.api_port,
                        )
                        logger.info("Error dialog shown to user")
                    except Exception as dialog_error:
                        logger.warning(f"Failed to show error dialog: {dialog_error}")
                else:
                    # More retries available
                    logger.warning(
                        f"Connection attempt {retry_count} failed: {e}"
                    )
                    logger.info(
                        f"Retrying in {retry_delay} seconds (attempt {retry_count + 1}/{max_retries})"
                    )

                    # Show error dialog with retry option
                    try:
                        import tkinter as tk
                        from tkinter import messagebox

                        result = ConnectionErrorDialog.show_error(
                            parent=tk.Tk(),
                            error=e,
                            api_host=self.api_host,
                            api_port=self.api_port,
                        )

                        # Check if user wants to retry (RETRY == 2, CANCEL == 1)
                        if result != 2:  # messagebox.RETRY
                            logger.info("User chose not to retry connection")
                            break

                    except Exception as dialog_error:
                        logger.warning(f"Failed to show error dialog: {dialog_error}")
                        logger.info("Continuing with automatic retry")

                    # Wait before retrying
                    await asyncio.sleep(retry_delay)

        await self.stop()

    async def stop(self):
        """Stop the application."""
        self.is_running = False
        logger.info("Stopping application")

        # Stop the MIDI effect state manager
        await self.effect_state_manager.stop()

        self.receiver.stop()
        self.state_machine.reset()
        self.disconnect_midi()

    def get_status(self) -> dict:
        """Get application status."""
        return {
            "running": self.is_running,
            "state": self.state_machine.get_state(),
            "current_key": self.state_machine.last_key,
            "midi_connected": self.midi_generator.is_connected,
        }

    def list_midi_outputs(self):
        """List available MIDI outputs."""
        return self.midi_generator.list_outputs()


async def main():
    """Main entry point."""
    # Ensure loopMIDI is running and configured
    ensure_loop_midi_setup()

    # Read config from environment
    effects_config = os.getenv("EFFECTS_CONFIG", "configA")
    tonality_config = os.getenv("TONALITY_CONFIG", "config_1")
    api_host = os.getenv("MOSHPRO_API_HOST", "127.0.0.1")
    api_port = int(os.getenv("MOSHPRO_API_PORT", "8768"))
    midi_output = os.getenv("MIDI_OUTPUT", "Audio Analysis To Moshpro")

    # Create and start app
    app = AudioToMIDIApp(
        effects_config=effects_config,
        tonality_config=tonality_config,
        api_host=api_host,
        api_port=api_port,
        midi_output=midi_output,
    )

    # Print available configs
    logger.info(
        f"Available effects configs: {ConfigLoader.list_visual_effects_configs()}"
    )
    logger.info(f"Available tonality configs: {ConfigLoader.list_tonality_configs()}")
    logger.info(f"Available MIDI outputs: {app.list_midi_outputs()}")

    # Run application
    try:
        await app.start()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    finally:
        await app.stop()


if __name__ == "__main__":
    asyncio.run(main())
