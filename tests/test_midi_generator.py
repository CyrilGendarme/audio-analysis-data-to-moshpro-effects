import asyncio
import time


async def wait_glides(gen, timeout=2.0):
    deadline = time.monotonic() + timeout
    while gen.active_glides and time.monotonic() < deadline:
        await asyncio.sleep(0.001)
    assert gen.active_glides == 0


async def test_glide_does_not_block_event_loop(make_generator, port):
    gen = make_generator(smoothing_delay=0.01, smoothing_value_per_step=3)
    gen.send_control_change(1, 0)
    started = time.perf_counter()
    gen.send_control_change(1, 127)  # 43 steps x 10 ms used to block ~420 ms
    assert time.perf_counter() - started < 0.005
    await wait_glides(gen)
    values = port.cc_values(1)
    assert values[0] == 0 and values[-1] == 127
    assert all(0 < b - a <= 3 for a, b in zip(values, values[1:]))


async def test_newer_value_overrides_running_glide(make_generator, port):
    gen = make_generator(smoothing_delay=0.005, smoothing_value_per_step=3)
    gen.send_control_change(1, 0)
    gen.send_control_change(1, 127)
    await asyncio.sleep(0.02)
    gen.send_control_change(1, 10)  # Latest wins: turn around, no trip to 127
    await wait_glides(gen)
    values = port.cc_values(1)
    assert values[-1] == 10
    assert max(values) < 127


async def test_identical_values_are_not_resent(make_generator, port):
    gen = make_generator()
    for _ in range(5):
        gen.send_control_change(7, 64)
    assert port.cc_values(7) == [64]
    gen.send_control_change(7, 64, force=True)
    assert port.cc_values(7) == [64, 64]


async def test_unsmoothed_send_cancels_glide(make_generator, port):
    gen = make_generator(smoothing_delay=0.01)
    gen.send_control_change(2, 0)
    gen.send_control_change(2, 120)
    gen.send_control_change(2, 50, smooth=False)
    assert port.cc_values(2)[-1] == 50
    await asyncio.sleep(0.05)
    assert port.cc_values(2)[-1] == 50
    assert gen.active_glides == 0


def test_blocking_glide_outside_event_loop(make_generator, port):
    gen = make_generator(smoothing_delay=0.0, smoothing_value_per_step=10)
    gen.send_control_change(3, 0)
    gen.send_control_change(3, 100)
    values = port.cc_values(3)
    assert values[-1] == 100 and len(values) == 11


def test_values_are_clamped(make_generator, port):
    gen = make_generator(smoothing_steps=0)
    gen.send_control_change(4, 300)
    gen.send_control_change(4, -5)
    assert port.cc_values(4) == [127, 0]


def test_panic_uses_all_notes_off(make_generator, port):
    gen = make_generator()
    gen.panic()
    assert len(port.messages) == 16
    assert {m.control for m in port.messages} == {123}
