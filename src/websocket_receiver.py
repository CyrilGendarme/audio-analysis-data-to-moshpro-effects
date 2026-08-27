"""WebSocket receiver for MoshPro audio analysis API."""

import asyncio
import json
import logging
from typing import Callable, Optional

from src.types import AudioAnalysisFrame

logger = logging.getLogger(__name__)


class WebSocketReceiver:
    """Connects to MoshPro API WebSocket and receives audio analysis frames."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8768,
        on_frame_callback: Optional[Callable[[AudioAnalysisFrame], None]] = None,
        on_error_callback: Optional[Callable[[Exception], None]] = None,
    ):
        """
        Initialize WebSocket receiver.

        Args:
            host: API host (default from MOSHPRO_API_HOST env var)
            port: API port (default from MOSHPRO_API_PORT env var)
            on_frame_callback: Async callback when frame received
            on_error_callback: Callback when error occurs
        """
        self.host = host
        self.port = port
        self.url = f"ws://{host}:{port}/ws"
        self.on_frame_callback = on_frame_callback
        self.on_error_callback = on_error_callback
        self.is_running = False
        self.websocket = None

    async def connect_and_listen(self):
        """Connect to WebSocket and listen for frames indefinitely."""
        connection_error = None
        try:
            # Import here to avoid circular imports
            import websockets

            self.is_running = True
            logger.info(f"Connecting to {self.url}")

            async with websockets.connect(self.url) as websocket:
                self.websocket = websocket
                logger.info("Connected to MoshPro API")

                while self.is_running:
                    try:
                        message = await websocket.recv()
                        frame_data = json.loads(message)
                        frame = AudioAnalysisFrame.from_dict(frame_data)

                        if self.on_frame_callback:
                            await self.on_frame_callback(frame)

                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to parse frame: {e}")
                        if self.on_error_callback:
                            self.on_error_callback(e)
                    except asyncio.CancelledError:
                        break
                    except Exception as e:
                        logger.error(f"Error receiving frame: {e}")
                        if self.on_error_callback:
                            self.on_error_callback(e)
                        # Brief pause before retry
                        await asyncio.sleep(0.1)

        except Exception as e:
            logger.error(f"WebSocket connection error: {e}")
            connection_error = e
            if self.on_error_callback:
                self.on_error_callback(e)
            # Re-raise the exception so caller can handle it
            raise
        finally:
            self.is_running = False
            self.websocket = None

    def stop(self):
        """Stop listening and close connection."""
        self.is_running = False

    async def get_current_frame(self) -> Optional[AudioAnalysisFrame]:
        """One-shot pull of current frame (no WebSocket)."""
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                url = f"http://{self.host}:{self.port}/features"
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return AudioAnalysisFrame.from_dict(data)
                    else:
                        logger.error(f"API returned status {resp.status}")
                        return None
        except Exception as e:
            logger.error(f"Error fetching frame: {e}")
            if self.on_error_callback:
                self.on_error_callback(e)
            return None
