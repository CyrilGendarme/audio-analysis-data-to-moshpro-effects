"""DDP (Distributed Display Protocol) packets for LED pixel data over UDP.

DDP is a small open protocol (http://www.3waylabs.com/ddp/) also spoken by WLED,
xLights and FPP, so the same output drives the Raspberry Pi agent (pi_agent/)
or any WLED controller.

Header (10 bytes, big-endian):
    flags     0x40 = version 1, 0x01 = PUSH (display now; set on the last packet of a frame)
    sequence  1-15, wraps (0 = unused)
    type      0x0B = RGB, 8 bits per channel
    dest id   1 = default output
    offset    uint32, byte offset of this packet's data in the frame
    length    uint16, data bytes in this packet
"""

import struct
from typing import Iterator, Tuple

PORT = 4048
FLAG_VERSION_1 = 0x40
FLAG_PUSH = 0x01
TYPE_RGB24 = 0x0B
DEST_DEFAULT = 1
MAX_DATA = 1440  # 480 RGB pixels, fits a standard 1500-byte MTU
HEADER = struct.Struct(">BBBBIH")


def encode_frame(rgb: bytes, sequence: int) -> Iterator[bytes]:
    """Split one frame of RGB bytes into DDP packets (PUSH on the last one)."""
    sequence = (sequence % 15) + 1
    total = len(rgb)
    offset = 0
    while True:
        chunk = rgb[offset:offset + MAX_DATA]
        last = offset + len(chunk) >= total
        flags = FLAG_VERSION_1 | (FLAG_PUSH if last else 0)
        yield HEADER.pack(flags, sequence, TYPE_RGB24, DEST_DEFAULT, offset, len(chunk)) + chunk
        offset += len(chunk)
        if last:
            return


def decode_packet(packet: bytes) -> Tuple[int, bytes, bool]:
    """(offset, data, push) of a DDP packet. Raises ValueError if malformed."""
    if len(packet) < HEADER.size:
        raise ValueError("packet too short")
    flags, _seq, _type, _dest, offset, length = HEADER.unpack_from(packet)
    if flags & 0xC0 != FLAG_VERSION_1:
        raise ValueError("not a DDP v1 packet")
    data = packet[HEADER.size:HEADER.size + length]
    return offset, data, bool(flags & FLAG_PUSH)
