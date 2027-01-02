"""
RuneScape-style binary buffer for reading/writing packets.
Equivalent to rsprot's JagByteBuf.
"""
import struct
from io import BytesIO

from api.cache.text import encode_string, read_string


class PacketBuffer:
    """A byte buffer that supports RuneScape's custom read/write methods."""

    def __init__(self, data: bytes = b""):
        self._buf = BytesIO(data)
        if data:
            self._buf.seek(0)

    # -- Position --
    @property
    def reader_index(self) -> int:
        return self._buf.tell()

    @reader_index.setter
    def reader_index(self, pos: int):
        self._buf.seek(pos)

    @property
    def writer_index(self) -> int:
        cur = self._buf.tell()
        self._buf.seek(0, 2)
        end = self._buf.tell()
        self._buf.seek(cur)
        return end

    @property
    def readable_bytes(self) -> int:
        cur = self._buf.tell()
        self._buf.seek(0, 2)
        end = self._buf.tell()
        self._buf.seek(cur)
        return end - cur

    def is_readable(self, count: int = 1) -> bool:
        return self.readable_bytes >= count

    def get_bytes(self) -> bytes:
        cur = self._buf.tell()
        self._buf.seek(0)
        data = self._buf.read()
        self._buf.seek(cur)
        return data

    def remaining_bytes(self) -> bytes:
        return self._buf.read()

    def slice(self, length: int) -> bytes:
        return self._buf.read(length)

    # -- Unsigned reads --
    def g1(self) -> int:
        """Read unsigned byte."""
        data = self._buf.read(1)
        if len(data) < 1:
            raise BufferError("Buffer underflow")
        return data[0]

    def g2(self) -> int:
        """Read unsigned big-endian short."""
        data = self._buf.read(2)
        if len(data) < 2:
            raise BufferError("Buffer underflow")
        return struct.unpack(">H", data)[0]

    def g2s(self) -> int:
        """Read signed big-endian short."""
        data = self._buf.read(2)
        if len(data) < 2:
            raise BufferError("Buffer underflow")
        return struct.unpack(">h", data)[0]

    def g3(self) -> int:
        """Read unsigned 3-byte big-endian int."""
        data = self._buf.read(3)
        if len(data) < 3:
            raise BufferError("Buffer underflow")
        return (data[0] << 16) | (data[1] << 8) | data[2]

    def g4(self) -> int:
        """Read signed big-endian int."""
        data = self._buf.read(4)
        if len(data) < 4:
            raise BufferError("Buffer underflow")
        return struct.unpack(">i", data)[0]

    def g4u(self) -> int:
        """Read unsigned big-endian int."""
        data = self._buf.read(4)
        if len(data) < 4:
            raise BufferError("Buffer underflow")
        return struct.unpack(">I", data)[0]

    def g8(self) -> int:
        """Read signed big-endian long."""
        data = self._buf.read(8)
        if len(data) < 8:
            raise BufferError("Buffer underflow")
        return struct.unpack(">q", data)[0]

    def gjstr(self) -> str:
        """Read null-terminated string."""
        start = self._buf.tell()
        data = self._buf.getvalue()
        try:
            value, end = read_string(data, start)
        except ValueError as error:
            # Match repeated g1 reads, including a seek past EOF.
            self._buf.seek(max(start, len(data)))
            raise BufferError("Buffer underflow") from error
        self._buf.seek(end)
        return value

    def gjstr2(self) -> str:
        """Read version-prefixed null-terminated string (version byte = 0)."""
        version = self.g1()
        assert version == 0, f"Unexpected string version: {version}"
        return self.gjstr()

    def gdata(self, length: int) -> bytes:
        """Read raw bytes."""
        data = self._buf.read(length)
        if len(data) < length:
            raise BufferError("Buffer underflow")
        return data

    # -- Writes --
    def p1(self, value: int):
        """Write unsigned byte."""
        self._buf.write(struct.pack("B", value & 0xFF))

    def p2(self, value: int):
        """Write big-endian unsigned short."""
        self._buf.write(struct.pack(">H", value & 0xFFFF))

    def p3(self, value: int):
        """Write 3-byte big-endian int."""
        self._buf.write(bytes([
            (value >> 16) & 0xFF,
            (value >> 8) & 0xFF,
            value & 0xFF,
        ]))

    def p4(self, value: int):
        """Write big-endian signed int."""
        self._buf.write(struct.pack(">i", value))

    def p4u(self, value: int):
        """Write big-endian unsigned int."""
        self._buf.write(struct.pack(">I", value & 0xFFFFFFFF))

    def p8(self, value: int):
        """Write big-endian signed long."""
        self._buf.write(struct.pack(">q", value))

    def pjstr(self, s: str):
        """Write null-terminated string."""
        self._buf.write(encode_string(s))

    def pjstr2(self, s: str):
        """Write version-prefixed null-terminated string."""
        encoded = encode_string(s)
        self.p1(0)
        self._buf.write(encoded)

    def pdata(self, data: bytes):
        """Write raw bytes."""
        self._buf.write(data)

    def to_bytes(self) -> bytes:
        """Return all written bytes from position 0."""
        return self.get_bytes()
