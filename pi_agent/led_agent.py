#!/usr/bin/env python3
"""
Raspberry Pi LED agent: receives DDP pixel data over UDP and drives a WS2812/SK6812
strip on GPIO. Standalone: needs only Python 3 and rpi_ws281x (no repo checkout).

    sudo pip3 install rpi_ws281x --break-system-packages   # or in a venv
    sudo python3 led_agent.py --leds 120 --gpio 18 --max-amps 4

Run it with --simulate on any machine (no LEDs, no root) to check that frames arrive.

Safety:
- --brightness caps every channel (0-1).
- --max-amps scales whole frames down so the estimated strip current stays below
  your power supply's rating (WS2812: ~20 mA per channel at full, i.e. 60 mA for white).
- The strip goes dark when no packet arrives for --timeout seconds, and on exit.

The data format is DDP (also used by WLED/xLights), so any DDP sender can drive it.
"""

import argparse
import logging
import signal
import socket
import struct
import sys
import time

HEADER = struct.Struct(">BBBBIH")
FLAG_PUSH = 0x01
MA_PER_CHANNEL = 20.0  # Full-brightness current of one colour channel of one LED
IDLE_MA_PER_LED = 1.0

log = logging.getLogger("led_agent")


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--port", type=int, default=4048, help="UDP port (DDP default 4048)")
    p.add_argument("--bind", default="0.0.0.0", help="Address to listen on")
    p.add_argument("--leds", type=int, default=60, help="Number of LEDs on the strip")
    p.add_argument("--gpio", type=int, default=18, help="Data pin (BCM numbering; 18 = PWM0, 10 = SPI, 21 = PCM)")
    p.add_argument("--order", default="GRB", help="Colour order of the strip: GRB (WS2812), RGB, GRBW (SK6812)...")
    p.add_argument("--brightness", type=float, default=1.0, help="Maximum brightness 0-1")
    p.add_argument("--max-amps", type=float, default=0.0, help="Power supply limit in amps (0 = no limit)")
    p.add_argument("--timeout", type=float, default=2.0, help="Blackout after this many seconds without data")
    p.add_argument("--freq", type=int, default=800000, help="LED signal frequency (Hz)")
    p.add_argument("--dma", type=int, default=10, help="DMA channel")
    p.add_argument("--channel", type=int, default=None, help="PWM channel (default: 1 for GPIO 13/19/41/45/53, else 0)")
    p.add_argument("--simulate", action="store_true", help="No hardware: log what would be displayed")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


class SimulatedStrip:
    def __init__(self, count):
        self.count = count
        self.shown = 0
        self.last = bytes(count * 3)
        self._last_log = 0.0

    def show_rgb(self, rgb: bytes):
        self.shown += 1
        self.last = rgb
        now = time.monotonic()
        if now - self._last_log >= 1.0:
            self._last_log = now
            avg = sum(rgb) / max(len(rgb), 1) / 255.0
            log.info(f"[simulate] {self.shown} frames shown, average level {avg:.2f}, first pixel {tuple(rgb[:3])}")

    def close(self):
        pass


class WS281xStrip:
    def __init__(self, args):
        import rpi_ws281x as ws  # Imported here so --simulate works without it

        order = args.order.upper()
        strip_types = {
            "RGB": ws.WS2811_STRIP_RGB, "RBG": ws.WS2811_STRIP_RBG, "GRB": ws.WS2811_STRIP_GRB,
            "GBR": ws.WS2811_STRIP_GBR, "BRG": ws.WS2811_STRIP_BRG, "BGR": ws.WS2811_STRIP_BGR,
            "RGBW": ws.SK6812_STRIP_RGBW, "GRBW": ws.SK6812_STRIP_GRBW,
        }
        if order not in strip_types:
            raise SystemExit(f"Unknown --order {order}; one of {', '.join(strip_types)}")
        channel = args.channel if args.channel is not None else (1 if args.gpio in (13, 19, 41, 45, 53) else 0)
        self.count = args.leds
        self.strip = ws.PixelStrip(
            args.leds, args.gpio, args.freq, args.dma, False, 255, channel, strip_types[order]
        )
        self.strip.begin()

    def show_rgb(self, rgb: bytes):
        set_pixel = self.strip.setPixelColorRGB
        for i in range(self.count):
            j = i * 3
            set_pixel(i, rgb[j], rgb[j + 1], rgb[j + 2])
        self.strip.show()

    def close(self):
        self.show_rgb(bytes(self.count * 3))


def limit_frame(frame: bytearray, brightness: float, max_amps: float) -> bytes:
    """Apply the brightness cap and the power limit to an RGB frame."""
    scale = max(0.0, min(1.0, brightness))
    if max_amps > 0:
        leds = len(frame) // 3
        estimate_ma = sum(frame) / 255.0 * MA_PER_CHANNEL * scale + leds * IDLE_MA_PER_LED
        budget_ma = max_amps * 1000.0
        if estimate_ma > budget_ma:
            scale *= max(0.0, budget_ma - leds * IDLE_MA_PER_LED) / max(estimate_ma - leds * IDLE_MA_PER_LED, 1e-6)
    if scale >= 0.999:
        return bytes(frame)
    lut = bytes(min(255, int(v * scale + 0.5)) for v in range(256))
    return bytes(frame).translate(lut)


def run(args, strip, sock, should_stop=lambda: False):
    frame = bytearray(args.leds * 3)
    last_packet = time.monotonic()
    dark = True
    frames = 0
    while not should_stop():
        try:
            packet, _ = sock.recvfrom(65535)
        except socket.timeout:
            packet = None
        now = time.monotonic()
        if packet is None or len(packet) < HEADER.size:
            if not dark and now - last_packet > args.timeout:
                log.info("No data: blackout")
                strip.show_rgb(bytes(len(frame)))
                dark = True
            continue
        flags, _seq, _type, _dest, offset, length = HEADER.unpack_from(packet)
        if flags & 0xC0 != 0x40:
            continue  # Not DDP v1
        data = packet[HEADER.size:HEADER.size + length]
        end = min(offset + len(data), len(frame))  # Ignore pixels beyond the strip
        if offset < end:
            frame[offset:end] = data[:end - offset]
        last_packet = now
        if flags & FLAG_PUSH:
            strip.show_rgb(limit_frame(frame, args.brightness, args.max_amps))
            dark = False
            frames += 1
            if frames == 1:
                log.info("Receiving frames")
    return frames


def main(argv=None):
    args = parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(message)s")
    strip = SimulatedStrip(args.leds) if args.simulate else WS281xStrip(args)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((args.bind, args.port))
    sock.settimeout(0.25)
    log.info(
        f"Listening for DDP on {args.bind}:{args.port} -> {args.leds} LEDs"
        + (" (simulated)" if args.simulate else f" on GPIO {args.gpio}")
    )

    stopping = []
    signal.signal(signal.SIGTERM, lambda *_: stopping.append(True))
    try:
        run(args, strip, sock, lambda: bool(stopping))
    except KeyboardInterrupt:
        pass
    finally:
        strip.close()
        sock.close()
        log.info("Stopped (strip off)")


if __name__ == "__main__":
    sys.exit(main())
