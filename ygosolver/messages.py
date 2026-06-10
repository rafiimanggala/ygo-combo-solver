"""Little-endian binary reader/writer for the OCG message + response protocol.

The engine serialises everything little-endian with no padding via its `write<T>()`
helper, and reads host responses the same way through `returns.at<T>()`. These two
cursors mirror that exactly.
"""
from __future__ import annotations

import struct


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def _take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise EOFError(f"read {n} at {self.pos}, only {self.remaining()} left")
        b = self.data[self.pos : self.pos + n]
        self.pos += n
        return b

    def u8(self) -> int:
        return self._take(1)[0]

    def i8(self) -> int:
        return struct.unpack("<b", self._take(1))[0]

    def u16(self) -> int:
        return struct.unpack("<H", self._take(2))[0]

    def u32(self) -> int:
        return struct.unpack("<I", self._take(4))[0]

    def i32(self) -> int:
        return struct.unpack("<i", self._take(4))[0]

    def u64(self) -> int:
        return struct.unpack("<Q", self._take(8))[0]

    def bytes(self, n: int) -> bytes:
        return self._take(n)


class Writer:
    """Builds a response buffer for OCG_DuelSetResponse."""

    def __init__(self) -> None:
        self.buf = bytearray()

    def u8(self, v: int) -> "Writer":
        self.buf += struct.pack("<B", v & 0xFF)
        return self

    def i32(self, v: int) -> "Writer":
        self.buf += struct.pack("<i", v)
        return self

    def u32(self, v: int) -> "Writer":
        self.buf += struct.pack("<I", v & 0xFFFFFFFF)
        return self

    def u16(self, v: int) -> "Writer":
        self.buf += struct.pack("<H", v & 0xFFFF)
        return self

    def i16(self, v: int) -> "Writer":
        self.buf += struct.pack("<h", v)
        return self

    def u64(self, v: int) -> "Writer":
        self.buf += struct.pack("<Q", v & 0xFFFFFFFFFFFFFFFF)
        return self

    def bytes(self, b: bytes) -> "Writer":
        self.buf += b
        return self

    def value(self) -> bytes:
        return bytes(self.buf)
