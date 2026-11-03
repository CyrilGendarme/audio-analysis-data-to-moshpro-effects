"""WebSocket receiver for the MoshPro audio analysis API.

The API pushes its full feature snapshot on every update, up to API_MAX_PUSH_HZ
(60-480 Hz depending on its latency profile). Each push supersedes the previous
one, so the receiver is "latest wins": a reader task drains the socket as fast as
messages arrive and keeps only the newest, while a consumer task parses and
processes it. If processing ever falls behind, stale snapshots are skipped instead
of queueing up, so latency stays bounded and the API's broadcast loop (which
awaits every client) is never held back by this client.
"""

import asyncio
import json
import logging
from typing import Awaitable, Callable, Optional, Union

from ..types import AudioAnalysisFrame

logger = logging.getLogger(__name__)

FrameCallback = Callable[[AudioAnalysisFrame], Union[Awaitable[None], None]]


class WebSocketReceiver:
    """Connects to the MoshPro API WebSocket and delivers the latest analysis frame."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8768,
        on_frame_callback: Optional[FrameCallback] = None,
        on_error_callback: Optional[Callable[[Exception], None]] = None,
        open_timeout: float = 5.0,
    ):
        """
        Initialize WebSocket receiver.

        Args:
            host: API host
            port: API port
            on_frame_callback: Called (sync or async) with each processed frame
            on_error_callback: Called when an error occurs
            open_timeout: Seconds to wait for the connection handshake
        """
        self.host = host
        self.port = port
        self.url = f"ws://{host}:{port}/ws"
        self.on_frame_callback = on_frame_callback
        self.on_error_callback = on_error_callback
        self.open_timeout = open_timeout
        self.is_running = False
        self.is_connected = False
        self.websocket = None
        # Statistics
        self.messages_received = 0
        self.frames_processed = 0
        self.frames_skipped = 0  # Superseded by a newer push before being processed
        self.parse_errors = 0

        self._latest: Optional[str] = None
        self._new_message: Optional[asyncio.Event] = None

    def _report_error(self, error: Exception):
        if self.on_error_callback:
            try:
                self.on_error_callback(error)
            except Exception:
                logger.exception("on_error_callback failed")

    async def connect_and_listen(self):
        """Connect and process frames until the connection closes or stop() is called.

        Raises:
            OSError / websockets exceptions if the connection cannot be opened.
            Returns normally once a successful connection ends.
        """
        import websockets

        self.is_running = True
        logger.info(f"Connecting to {self.url}")
        try:
            # Loopback traffic: compression only costs CPU on both ends
            async with websockets.connect(
                self.url, compression=None, open_timeout=self.open_timeout, max_size=None
            ) as websocket:
                self.websocket = websocket
                self.is_connected = True
                logger.info("Connected to MoshPro API")
                self._latest = None
                self._new_message = asyncio.Event()

                reader = asyncio.create_task(self._read_loop(websocket), name="ws-reader")
                consumer = asyncio.create_task(self._consume_loop(), name="ws-consumer")
                try:
                    done, _ = await asyncio.wait({reader, consumer}, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in (reader, consumer):
                        task.cancel()
                    await asyncio.gather(reader, consumer, return_exceptions=True)
                for task in done:
                    if not task.cancelled() and task.exception() is not None:
                        raise task.exception()
        except Exception as e:
            if self.is_running:
                logger.error(f"WebSocket connection error: {e}")
                self._report_error(e)
            raise
        finally:
            was_connected = self.is_connected
            self.is_connected = False
            self.websocket = None
            if was_connected:
                logger.info("Disconnected from MoshPro API")

    async def _read_loop(self, websocket):
        """Drain the socket, keeping only the newest message."""
        import websockets

        try:
            async for message in websocket:
                self.messages_received += 1
                if self._latest is not None:
                    self.frames_skipped += 1
                self._latest = message
                self._new_message.set()
                if not self.is_running:
                    break
        except websockets.ConnectionClosed as e:
            logger.info(f"WebSocket closed: {e}")

    async def _consume_loop(self):
        """Parse and process the newest message whenever one arrives."""
        while self.is_running:
            await self._new_message.wait()
            self._new_message.clear()
            message, self._latest = self._latest, None
            if message is None:
                continue
            try:
                frame = AudioAnalysisFrame.from_dict(json.loads(message))
            except (json.JSONDecodeError, TypeError, ValueError) as e:
                self.parse_errors += 1
                logger.error(f"Failed to parse frame: {e}")
                self._report_error(e)
                continue

            if self.on_frame_callback:
                try:
                    result = self.on_frame_callback(frame)
                    if asyncio.iscoroutine(result):
                        await result
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.exception(f"Error processing frame: {e}")
                    self._report_error(e)
            self.frames_processed += 1

    def stop(self):
        """Stop listening and close the connection."""
        self.is_running = False
        if self._new_message is not None:
            self._new_message.set()  # Wake the consumer so it can exit
        websocket = self.websocket
        if websocket is not None:
            try:
                asyncio.get_running_loop().create_task(websocket.close())
            except RuntimeError:
                pass  # No running loop: the connection is torn down with it

    def get_stats(self) -> dict:
        return {
            "connected": self.is_connected,
            "messages_received": self.messages_received,
            "frames_processed": self.frames_processed,
            "frames_skipped": self.frames_skipped,
            "parse_errors": self.parse_errors,
        }

    async def get_current_frame(self) -> Optional[AudioAnalysisFrame]:
        """One-shot pull of the current frame over HTTP (no WebSocket)."""
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                url = f"http://{self.host}:{self.port}/features"
                async with session.get(url) as resp:
                    if resp.status == 200:
                        return AudioAnalysisFrame.from_dict(await resp.json())
                    logger.error(f"API returned status {resp.status}")
                    return None
        except Exception as e:
            logger.error(f"Error fetching frame: {e}")
            self._report_error(e)
            return None
