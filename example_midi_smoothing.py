"""
Demo of MIDI CC glides: sends a few jumps with different glide settings and prints
the values that went out, with timings.

    python example_midi_smoothing.py

Uses the "Audio Analysis To Moshpro" port (or a virtual one if it doesn't exist).
"""

import asyncio
import time

from src.app import configure_logging, enable_high_resolution_timer
from src.midi import MIDIGenerator


async def jump(gen: MIDIGenerator, control: int, start: int, end: int):
    gen.send_control_change(control, start, force=True)
    sent = []
    original = gen._write_cc

    def spy(key, value, force=False):
        sent.append((time.perf_counter(), value))
        original(key, value, force)

    gen._write_cc = spy
    t0 = time.perf_counter()
    gen.send_control_change(control, end)
    while gen.active_glides:
        await asyncio.sleep(0.001)
    gen._write_cc = original
    print(f"  {start:3} -> {end:3}: {len(sent):2} messages in {(sent[-1][0] - t0) * 1000:5.1f} ms  {[v for _, v in sent]}")


async def main():
    configure_logging("WARNING")
    enable_high_resolution_timer()
    gen = MIDIGenerator(adaptive_glide=False)
    if not gen.connect():
        return
    try:
        for glide_ms, per_unit in ((0, 0), (80, 2), (200, 4)):
            gen.set_glide(glide_ms, ms_per_unit=per_unit)
            print(f"\nglide_ms={glide_ms}, ms_per_unit={per_unit}")
            for start, end in ((20, 30), (10, 70), (0, 127)):
                await jump(gen, 119, start, end)  # CC 119: not bound to any MoshPro effect
    finally:
        await gen.aclose()


if __name__ == "__main__":
    asyncio.run(main())
