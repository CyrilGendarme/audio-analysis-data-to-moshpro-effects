"""Receiver against a local aiohttp server shaped like the analysis API's /ws."""

import asyncio
import json

from aiohttp import web
from conftest import frame_dict

from src.audio import WebSocketReceiver


async def start_server(handler):
    app = web.Application()
    app.router.add_get("/ws", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    return runner, port


async def test_slow_consumer_gets_latest_frame_and_skips_stale_ones():
    n_frames = 200

    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        for i in range(n_frames):
            await ws.send_str(json.dumps(frame_dict(fast_ts=float(i))))
        await asyncio.sleep(0.3)  # Let the consumer catch up before closing
        await ws.close()
        return ws

    runner, port = await start_server(handler)
    seen = []

    async def on_frame(frame):
        seen.append(frame.fast.timestamp_s)
        await asyncio.sleep(0.01)  # Slower than the push rate

    receiver = WebSocketReceiver(port=port, on_frame_callback=on_frame)
    try:
        # Returns on its own when the server closes (used to spin forever on recv())
        await asyncio.wait_for(receiver.connect_and_listen(), timeout=5)
    finally:
        await runner.cleanup()

    assert receiver.messages_received == n_frames
    assert seen[-1] == n_frames - 1  # The newest frame is always processed
    assert receiver.frames_skipped > 0
    assert seen == sorted(seen)
    assert len(seen) + receiver.frames_skipped == n_frames


async def test_bad_message_does_not_kill_the_connection():
    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_str("not json")
        await asyncio.sleep(0.05)
        await ws.send_str(json.dumps(frame_dict(fast_ts=7.0)))
        await asyncio.sleep(0.1)
        await ws.close()
        return ws

    runner, port = await start_server(handler)
    seen = []
    receiver = WebSocketReceiver(port=port, on_frame_callback=lambda f: seen.append(f.fast.timestamp_s))
    try:
        await asyncio.wait_for(receiver.connect_and_listen(), timeout=5)
    finally:
        await runner.cleanup()
    assert receiver.parse_errors == 1
    assert seen == [7.0]


async def test_connection_refused_raises():
    receiver = WebSocketReceiver(port=1, open_timeout=1)
    try:
        await receiver.connect_and_listen()
    except Exception:
        pass
    else:
        raise AssertionError("expected a connection error")
    assert not receiver.is_connected
