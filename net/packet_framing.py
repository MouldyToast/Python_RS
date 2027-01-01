"""Shared Jagex wire buffer and ISAAC packet framing."""

import logging
import struct

logger = logging.getLogger("rsprox.gameserver")

# ---------------------------------------------------------------------------
# Size constants (from net.rsprot.protocol.Prot)
# ---------------------------------------------------------------------------
VAR_BYTE = -1
VAR_SHORT = -2

# PlayerInfo constants (from PlayerInfo.kt companion object)
PROTOCOL_CAPACITY = 2048    # max player slots (indices 1..2047)
WAS_STATIONARY = 0x1        # bit 0 - set after tick if player was stationary
IS_STATIONARY = 0x2         # bit 1 - set during tick for stationary players


# ===================================================================
#  JAGEX BUFFER - obfuscated read/write + bit access
#  Source: buffer/extensions/JagexByteBufExtensions.kt
#  (encoding logic is revision-independent)
# ===================================================================

class JagBuf:
    def __init__(self, data=None, capacity=4096):
        if data is not None:
            self.data = bytearray(data)
        else:
            self.data = bytearray(capacity)
        self.pos = 0
        self.bit_pos = 0

    def _ensure(self, n):
        while self.pos + n >= len(self.data):
            self.data.extend(b'\x00' * max(1024, n))

    def p1(self, value):
        self._ensure(1)
        self.data[self.pos] = value & 0xFF
        self.pos += 1

    def p2(self, value):
        self._ensure(2)
        self.data[self.pos] = (value >> 8) & 0xFF
        self.data[self.pos + 1] = value & 0xFF
        self.pos += 2

    def p4(self, value):
        self._ensure(4)
        struct.pack_into(">i", self.data, self.pos, value)
        self.pos += 4

    def p3(self, value):
        """Big-endian 24-bit medium (rsprot p3 = writeMedium)."""
        self._ensure(3)
        self.data[self.pos]     = (value >> 16) & 0xFF
        self.data[self.pos + 1] = (value >> 8) & 0xFF
        self.data[self.pos + 2] = value & 0xFF
        self.pos += 3

    def p3_alt1(self, value):
        """Little-endian 24-bit medium."""
        self.p1(value)
        self.p1(value >> 8)
        self.p1(value >> 16)

    def p3_alt3(self, value):
        """RSProt p3Alt3 (JagexByteBufExtensions.kt:311): byte order
        [8, 16, 0] - middle, high, low."""
        self._ensure(3)
        self.data[self.pos]     = (value >> 8) & 0xFF
        self.data[self.pos + 1] = (value >> 16) & 0xFF
        self.data[self.pos + 2] = value & 0xFF
        self.pos += 3

    def p3_alt2(self, value):
        """RSProt p3Alt2 (JagexByteBufExtensions.kt): byte order
        [16, 0, 8] - high, low, mid."""
        self._ensure(3)
        self.data[self.pos]     = (value >> 16) & 0xFF
        self.data[self.pos + 1] = value & 0xFF
        self.data[self.pos + 2] = (value >> 8) & 0xFF
        self.pos += 3

    def p2_alt1(self, value):
        """Little-endian short."""
        self._ensure(2)
        self.data[self.pos] = value & 0xFF
        self.data[self.pos + 1] = (value >> 8) & 0xFF
        self.pos += 2

    def p2_alt2(self, value):
        """Big-endian short, low byte + 128."""
        self._ensure(2)
        self.data[self.pos] = (value >> 8) & 0xFF
        self.data[self.pos + 1] = (value + 128) & 0xFF
        self.pos += 2

    def p2_alt3(self, value):
        """Little-endian short, low byte + 128."""
        self._ensure(2)
        self.data[self.pos] = (value + 128) & 0xFF
        self.data[self.pos + 1] = (value >> 8) & 0xFF
        self.pos += 2

    def p1_alt3(self, value):
        """Write (128 - value) & 0xFF. RSProt: p1Alt3."""
        self._ensure(1)
        self.data[self.pos] = (128 - value) & 0xFF
        self.pos += 1

    def p1_alt1(self, value):
        """Write (value + 128) & 0xFF. RSProt: p1Alt1."""
        self._ensure(1)
        self.data[self.pos] = (value + 128) & 0xFF
        self.pos += 1

    def pdata(self, src: bytes):
        """Write raw bytes verbatim. RSProt: pdata."""
        self._ensure(len(src))
        self.data[self.pos:self.pos + len(src)] = src
        self.pos += len(src)

    def pdata_alt2(self, src: bytes):
        """Write each byte as (byte + 128) & 0xFF. RSProt: pdataAlt2."""
        self._ensure(len(src))
        for b in src:
            self.data[self.pos] = (b + 128) & 0xFF
            self.pos += 1

    def pjstr(self, s: str):
        """Write a null-terminated string (ISO-8859-1). RSProt: pjstr."""
        encoded = s.encode("latin-1")
        self._ensure(len(encoded) + 1)
        for b in encoded:
            self.data[self.pos] = b
            self.pos += 1
        self.data[self.pos] = 0
        self.pos += 1

    def p4_alt2(self, value):
        """RSProt p4Alt2: byte order [8, 0, 24, 16]."""
        self._ensure(4)
        self.data[self.pos]     = (value >> 8) & 0xFF
        self.data[self.pos + 1] = value & 0xFF
        self.data[self.pos + 2] = (value >> 24) & 0xFF
        self.data[self.pos + 3] = (value >> 16) & 0xFF
        self.pos += 4

    def p4_alt3(self, value):
        """RSProt p4Alt3: byte order [16, 24, 0, 8]."""
        self._ensure(4)
        self.data[self.pos]     = (value >> 16) & 0xFF
        self.data[self.pos + 1] = (value >> 24) & 0xFF
        self.data[self.pos + 2] = value & 0xFF
        self.data[self.pos + 3] = (value >> 8) & 0xFF
        self.pos += 4

    def p4_alt1(self, value):
        """RSProt p4Alt1: little-endian int32 (writeIntLE)."""
        self._ensure(4)
        struct.pack_into("<i", self.data, self.pos, value)
        self.pos += 4

    def p1_alt2(self, value):
        """RSProt p1Alt2: write (-value) & 0xFF (negated byte)."""
        self._ensure(1)
        self.data[self.pos] = (-value) & 0xFF
        self.pos += 1

    def pboolean(self, value: bool):
        """RSProt pboolean: 1 if True, 0 if False."""
        self.p1(1 if value else 0)

    def p_uleb128(self, value):
        """Write a script array count or the unsigned bits of a ZigZag argument."""
        if not 0 <= value <= 0xffffffff:
            raise OverflowError("Packed integer outside unsigned 32-bit range")
        while value >= 128:
            self.p1((value & 127) | 128)
            value >>= 7
        self.p1(value)

    def p_zigzag(self, value):
        if not -(1 << 31) <= value < (1 << 31):
            raise OverflowError("Script array element outside signed 32-bit range")
        self.p_uleb128((value << 1) ^ (value >> 31))

    def p_smart_1or2(self, value):
        """RSProt pSmart1or2: 1 byte if 0..0x7F, else 2 bytes with 0x8000 flag."""
        if 0 <= value <= 0x7F:
            self.p1(value)
        elif 0 <= value <= 0x7FFF:
            self.p2(0x8000 | value)
        else:
            raise ValueError(f"Smart1or2 value out of range: {value}")

    def p_smart_2or4_null(self, value):
        """RSProt pSmart2or4null (JagexByteBufExtensions.kt): -1 -> p2(0x7FFF);
        0..32766 -> p2(value); >= 32767 -> p4 with the top bit set (writeInt
        then +0x80 on the leading byte). Used by the FACE_PATHINGENTITY
        extended-info blocks for the target entity index."""
        if value == -1:
            self.p2(0x7FFF)
        elif 0 <= value < 0x7FFF:
            self.p2(value)
        elif value >= 0x7FFF:
            self.p2(0x8000 | (value >> 16))     # top short with the flag bit
            self.p2(value & 0xFFFF)             # == p4(value | 0x80000000)
        else:
            raise ValueError(f"Smart2or4null value out of range: {value}")

    def init_bit_access(self):
        self.bit_pos = self.pos * 8

    def p_bits(self, count, value):
        byte_pos = self.bit_pos >> 3
        needed = byte_pos + ((count + 7) >> 3) + 1
        while needed >= len(self.data):
            self.data.extend(b'\x00' * 1024)
        self.bit_pos += count
        remaining = count
        bp = (self.bit_pos - count) >> 3
        bo = 8 - ((self.bit_pos - count) & 7)
        while remaining > 0:
            if remaining >= bo:
                mask = (1 << bo) - 1
                self.data[bp] = (self.data[bp] & ~mask) | ((value >> (remaining - bo)) & mask)
                self.data[bp] &= 0xFF
                remaining -= bo
                bp += 1
                bo = 8
            else:
                shift = bo - remaining
                mask = ((1 << remaining) - 1) << shift
                self.data[bp] = (self.data[bp] & ~mask) | ((value & ((1 << remaining) - 1)) << shift)
                self.data[bp] &= 0xFF
                remaining = 0

    def finish_bit_access(self):
        self.pos = (self.bit_pos + 7) >> 3

    def to_bytes(self):
        return bytes(self.data[:self.pos])

    # --- Read (g) methods - for decoding client→server packets ---

    def g1(self):
        """Read unsigned byte."""
        val = self.data[self.pos]
        self.pos += 1
        return val

    def g1s(self):
        """Read signed byte."""
        val = self.data[self.pos]
        self.pos += 1
        return val - 256 if val >= 128 else val

    def g1_alt1(self):
        """RSProt g1Alt1: (byte - 128) & 0xFF."""
        val = (self.data[self.pos] - 128) & 0xFF
        self.pos += 1
        return val

    def g1_alt2(self):
        """RSProt g1Alt2: (-byte) & 0xFF (negated)."""
        val = (-self.data[self.pos]) & 0xFF
        self.pos += 1
        return val

    def g1_alt3(self):
        """RSProt g1Alt3: (128 - byte) & 0xFF."""
        val = (128 - struct.unpack_from("b", self.data, self.pos)[0]) & 0xFF
        self.pos += 1
        return val

    def g2(self):
        """Read unsigned big-endian short."""
        val = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return val

    def g2s(self):
        """Read signed big-endian short."""
        val = struct.unpack_from(">h", self.data, self.pos)[0]
        self.pos += 2
        return val

    def g2_alt1(self):
        """RSProt g2Alt1: little-endian unsigned short."""
        val = struct.unpack_from("<H", self.data, self.pos)[0]
        self.pos += 2
        return val

    def g2_alt2(self):
        """RSProt g2Alt2: big-endian, low byte - 128."""
        raw = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return (raw & 0xFF00) | ((raw & 0xFF) - 128) & 0xFF

    def g2_alt3(self):
        """RSProt g2Alt3: little-endian, high byte - 128."""
        raw = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return (((raw >> 8) - 128) & 0xFF) | ((raw & 0xFF) << 8)

    def g3(self):
        return (self.g1() << 16) | (self.g1() << 8) | self.g1()

    def g3_alt2(self):
        return (self.g1() << 16) | self.g1() | (self.g1() << 8)

    def g3_alt3(self):
        return (self.g1() << 8) | (self.g1() << 16) | self.g1()

    def g4(self):
        """Read signed big-endian int32."""
        val = struct.unpack_from(">i", self.data, self.pos)[0]
        self.pos += 4
        return val

    def g4_alt1(self):
        """RSProt g4Alt1: little-endian int32 (readIntLE)."""
        val = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return val

    def g4_alt2(self):
        """RSProt g4Alt2: byte order [8, 0, 24, 16]."""
        d = self.data
        p = self.pos
        val = ((d[p] & 0xFF) << 8) | (d[p+1] & 0xFF) | ((d[p+2] & 0xFF) << 24) | ((d[p+3] & 0xFF) << 16)
        self.pos += 4
        # Sign extend
        if val >= 0x80000000:
            val -= 0x100000000
        return val

    def g4_alt3(self):
        """RSProt g4Alt3: byte order [16, 24, 0, 8]."""
        d = self.data
        p = self.pos
        val = ((d[p] & 0xFF) << 16) | ((d[p+1] & 0xFF) << 24) | (d[p+2] & 0xFF) | ((d[p+3] & 0xFF) << 8)
        self.pos += 4
        if val >= 0x80000000:
            val -= 0x100000000
        return val

    def gjstr(self):
        """Read null-terminated string (ISO-8859-1)."""
        end = self.data.index(0, self.pos)
        val = self.data[self.pos:end].decode("latin-1")
        self.pos = end + 1
        return val


# ===================================================================
#  PACKET WRITER - ISAAC-encrypted server→client headers
#  Source: OutgoingMessageEncoder.kt :: pSmart1Or2Enc()
# ===================================================================

def validate_packet_size(opcode, size_type, payload, context=""):
    # Size-class guard: a VAR_BYTE length prefix is ONE byte - a
    # payload over 255 wraps the prefix (306 & 0xFF = 50), the
    # client reads the wrong frame length, and every packet after
    # it misparses (permanent ISAAC/stream desync: interactions
    # dead, eventual crash + GAMERECONNECT). Fail loudly instead.
    if size_type == VAR_BYTE and len(payload) > 0xFF:
        raise ValueError(
            f"VAR_BYTE packet opcode={opcode}"
            f"{f' ({context})' if context else ''} payload is "
            f"{len(payload)}B - max 255. Split or shorten it.")
    if size_type == VAR_SHORT and len(payload) > 0xFFFF:
        raise ValueError(
            f"VAR_SHORT packet opcode={opcode}"
            f"{f' ({context})' if context else ''} payload is "
            f"{len(payload)}B - max 65535.")
    if size_type >= 0 and len(payload) != size_type:
        raise ValueError(
            f"Fixed-size packet opcode={opcode}"
            f"{f' ({context})' if context else ''} expects "
            f"{size_type}B, got {len(payload)}B.")


class PacketWriter:
    def __init__(self, isaac_cipher):
        self.cipher = isaac_cipher
        self.packet_count = 0   # every packet through this writer, in order
        self.byte_offset = 0    # cumulative bytes this writer has produced

    def write_packet(self, opcode, size_type, payload, context: str = ""):
        validate_packet_size(opcode, size_type, payload, context)
        buf = bytearray()
        call_start = getattr(self.cipher, "call_count", None)
        if opcode < 0x80:
            buf.append((opcode + self.cipher.next_int()) & 0xFF)
        else:
            buf.append((((opcode >> 8) | 0x80) + self.cipher.next_int()) & 0xFF)
            buf.append(((opcode & 0xFF) + self.cipher.next_int()) & 0xFF)
        if size_type == VAR_BYTE:
            buf.append(len(payload) & 0xFF)
        elif size_type == VAR_SHORT:
            buf.extend(struct.pack(">H", len(payload)))
        buf.extend(payload)

        self.packet_count += 1
        start_offset = self.byte_offset
        self.byte_offset += len(buf)
        call_end = getattr(self.cipher, "call_count", None)
        isaac_range = (
            f"#{call_start+1}..#{call_end}" if call_start is not None and call_end != call_start
            else f"#{call_end}" if call_end is not None else "?"
        )
        logger.info(
            f"[PKT #{self.packet_count}] opcode={opcode}"
            f"{f' ({context})' if context else ''} "
            f"isaac_call={isaac_range} "
            f"bytes={start_offset}..{self.byte_offset} "
            f"len={len(buf)} hex={bytes(buf).hex()}"
        )
        return bytes(buf)

    def send_raw(self, prot_tuple, payload, context: str = ""):
        opcode, size_type = prot_tuple
        return self.write_packet(opcode, size_type, payload, context=context)


# ===================================================================
#  PACKET READER - ISAAC-decrypted client→server with TCP reassembly
# ===================================================================

class PacketReader:
    def __init__(self, isaac_cipher, client_prot):
        self.cipher = isaac_cipher
        self._size_table = client_prot.get_size_by_opcode()
        self._buffer = bytearray()
        self._pending_opcode = None

    def feed(self, data):
        """Add raw bytes from a TCP read. Call decode_next() to get packets."""
        self._buffer.extend(data)

    def decode_next(self):
        if len(self._buffer) == 0:
            return None
        if self._pending_opcode is None:
            raw_byte = self._buffer[0]
            isaac_val = self.cipher.next_int()
            self._pending_opcode = (raw_byte - isaac_val) & 0xFF
        opcode = self._pending_opcode
        if opcode not in self._size_table:
            logger.warning(
                f"Unknown client opcode {opcode} "
                f"(raw=0x{raw_byte:02x} isaac=0x{isaac_val:08x}) "
                f"buffer={len(self._buffer)}B remaining={self._buffer[:16].hex()}"
            )
            self._buffer.clear()
            self._pending_opcode = None
            return None
        size = self._size_table[opcode]
        header_len = 1
        if size == VAR_BYTE:
            if len(self._buffer) < 2:
                return None
            size = self._buffer[1]
            header_len = 2
        elif size == VAR_SHORT:
            if len(self._buffer) < 3:
                return None
            size = struct.unpack_from(">H", self._buffer, 1)[0]
            header_len = 3
        total = header_len + size
        if len(self._buffer) < total:
            return None
        payload = bytes(self._buffer[header_len:total])
        del self._buffer[:total]
        self._pending_opcode = None
        return (opcode, payload)

    def decode_all(self, data):
        self.feed(data)
        packets = []
        while True:
            pkt = self.decode_next()
            if pkt is None:
                break
            packets.append(pkt)
        return packets
