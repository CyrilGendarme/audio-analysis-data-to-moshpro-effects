import asyncio
import time


async def wait_glides(gen, timeout=2.0):
    deadline = time.monotonic() + timeout
    while gen.active_glides and time.monotonic() < deadline:
        await asyncio.sleep(0.001)
    assert gen.active_glides == 0


async def time_to_reach(gen, port, cc, value, timeout=2.0):
    """Seconds from sending ``value`` until the port holds it."""
    started = time.perf_counter()
    gen.send_control_change(cc, value)
    while time.perf_counter() - started < timeout:
        if port.cc_values(cc) and port.cc_values(cc)[-1] == value:
            return time.perf_counter() - started
        await asyncio.sleep(0.0005)
    raise AssertionError("value never reached")


async def test_glide_starts_immediately_and_never_blocks(make_generator, port):
    gen = make_generator(glide_ms=80, adaptive_glide=False)
    gen.send_control_change(1, 0)
    started = time.perf_counter()
    gen.send_control_change(1, 127)
    assert time.perf_counter() - started < 0.005
    assert port.cc_values(1)[-1] > 0  # First step written before returning
    await wait_glides(gen)
    values = port.cc_values(1)
    assert values[-1] == 127
    assert values == sorted(values)
    assert len(values) > 10  # Progressive, not a jump


async def test_full_range_jump_arrives_within_cap(make_generator, port):
    gen = make_generator(glide_ms=80, glide_ms_per_unit=2, adaptive_glide=False)
    gen.send_control_change(1, 0)
    elapsed = await time_to_reach(gen, port, 1, 127)
    # The old 3 units / 10 ms glide took ~420 ms for this jump
    assert elapsed < 0.120


async def test_small_change_arrives_quickly(make_generator, port):
    gen = make_generator(glide_ms=80, glide_ms_per_unit=2, adaptive_glide=False)
    gen.send_control_change(1, 50)
    elapsed = await time_to_reach(gen, port, 1, 60)  # 10 units -> ~20 ms
    assert elapsed < 0.045


async def test_adaptive_glide_keeps_up_with_fast_updates(make_generator, port):
    gen = make_generator(glide_ms=80, glide_ms_per_unit=2, adaptive_glide=True)
    gen.send_control_change(2, 0)
    for value in range(10, 130, 10):
        gen.send_control_change(2, min(value, 127))
        await asyncio.sleep(0.005)  # Updates every 5 ms: glides shrink to ~5 ms
    await asyncio.sleep(0.01)
    assert port.cc_values(2)[-1] == 120  # Tracking, not trailing behind


async def test_newer_value_takes_over_from_current_position(make_generator, port):
    gen = make_generator(glide_ms=80, glide_ms_per_unit=2, adaptive_glide=False)
    gen.send_control_change(1, 0)
    gen.send_control_change(1, 127)
    await asyncio.sleep(0.03)
    gen.send_control_change(1, 10)  # Latest wins: turn around mid-glide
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
    gen = make_generator(glide_ms=80, adaptive_glide=False)
    gen.send_control_change(2, 0)
    gen.send_control_change(2, 120)
    gen.send_control_change(2, 50, smooth=False)
    assert port.cc_values(2)[-1] == 50
    await asyncio.sleep(0.1)
    assert port.cc_values(2)[-1] == 50
    assert gen.active_glides == 0


async def test_zero_glide_jumps(make_generator, port):
    gen = make_generator(glide_ms=0)
    gen.send_control_change(3, 0)
    gen.send_control_change(3, 100)
    assert port.cc_values(3) == [0, 100]


def test_blocking_glide_outside_event_loop(make_generator, port):
    gen = make_generator(glide_ms=120, adaptive_glide=False)
    gen.send_control_change(3, 0)
    gen.send_control_change(3, 100)
    values = port.cc_values(3)
    assert values[-1] == 100 and len(values) >= 3  # Intermediate values, not a jump
    assert values == sorted(values)


def test_values_are_clamped(make_generator, port):
    gen = make_generator(glide_ms=0)
    gen.send_control_change(4, 300)
    gen.send_control_change(4, -5)
    assert port.cc_values(4) == [127, 0]


def test_panic_uses_all_notes_off(make_generator, port):
    gen = make_generator()
    gen.panic()
    assert len(port.messages) == 16
    assert {m.control for m in port.messages} == {123}
