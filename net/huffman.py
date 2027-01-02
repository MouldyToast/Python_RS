"""
huffman.py — Huffman codec for OSRS chat messages.

Public chat text is Huffman-compressed on the wire in both directions:
  - client → server: MESSAGE_PUBLIC payload (after type/colour/effect bytes)
  - server → client: PLAYER_INFO CHAT extended-info block

The 256-byte code-length table ships in the cache (archive 10, group 1
"huffman", file 0).
This module loads that table and builds the codeword + lookup-tree
structures the same way the client does.

Ported line-for-line from rsprot compression/HuffmanCodec.kt (which is
Graham's canonical Rune-Server implementation converted to Kotlin).

Wire format of a Huffman-encoded string:
    smart1or2(byte_length)      # length of the DECODED text in bytes
    <bit-packed codewords>      # MSB-first, padded to byte boundary

Usage:
    from net.huffman import HuffmanCodec, load_huffman
    codec = load_huffman(cache)
    data  = codec.encode("hello")        # bytes (len prefix + bits)
    text  = codec.decode(data)           # "hello"
"""

import logging
import struct
from hashlib import sha256

from api.cache.cache_store import ArchiveIndex, name_hash, read_group_files, read_short_smart
from api.cache.text import decode_cp1252, encode_cp1252

logger = logging.getLogger("rsprox.huffman")

_CODEWORDS_LENGTH = 256
_MAX_LENGTH = 32768


class _BitWriter:
    """MSB-first bit packer (mirrors rsprot BitBuf.pBits)."""

    def __init__(self):
        self.out = bytearray()
        self._cur = 0       # current partial byte
        self._nbits = 0     # bits used in _cur

    def p_bits(self, count, value):
        for i in range(count - 1, -1, -1):
            bit = (value >> i) & 1
            self._cur = (self._cur << 1) | bit
            self._nbits += 1
            if self._nbits == 8:
                self.out.append(self._cur)
                self._cur = 0
                self._nbits = 0

    def to_bytes(self):
        """Flush, padding the final partial byte with zero bits."""
        if self._nbits:
            return bytes(self.out) + bytes([(self._cur << (8 - self._nbits)) & 0xFF])
        return bytes(self.out)


class _BitReader:
    """MSB-first bit reader."""

    def __init__(self, data, pos=0):
        self.data = data
        self.byte_pos = pos
        self.bit_pos = 0

    def g_bit(self):
        b = self.data[self.byte_pos]
        bit = (b >> (7 - self.bit_pos)) & 1
        self.bit_pos += 1
        if self.bit_pos == 8:
            self.bit_pos = 0
            self.byte_pos += 1
        return bit


class HuffmanCodec:
    """Huffman codec built from the cache's 256-byte code-length table.

    bits[chr]      = codeword length in bits for byte value chr (0 = no code)
    codewords[chr] = right-aligned codeword
    lookup_tree    = decode tree: node++ on 0-bit, node = tree[node] on
                     1-bit; leaf when tree[node] has the sign bit set,
                     leaf value = ~tree[node] (complement of the char).
    """

    def __init__(self, table: bytes):
        if len(table) != _CODEWORDS_LENGTH:
            raise ValueError(
                f"Huffman table must be exactly {_CODEWORDS_LENGTH} bytes, "
                f"got {len(table)}")
        bits = list(table)
        next_codewords = [0] * 32
        next_free_node = 0
        codewords = [0] * _CODEWORDS_LENGTH
        lookup_tree = [0] * 8

        for chr_ in range(_CODEWORDS_LENGTH):
            num_bits = bits[chr_]
            if num_bits == 0:
                continue

            # Select the next codeword for this bit length.
            codewords[chr_] = next_codewords[num_bits - 1]
            codeword = codewords[chr_]

            # Increment the "next codeword" entries for lengths <= num_bits
            # that collide with the one we just consumed (cascading carry).
            for i in range(num_bits, 0, -1):
                next_codeword = next_codewords[i - 1]
                if codeword != next_codeword:
                    break
                bit = 1 << (32 - i)
                if next_codeword & bit == 0:
                    next_codewords[i - 1] = next_codeword | bit
                elif i != 1:
                    next_codewords[i - 1] = next_codewords[i - 2]
                else:
                    next_codewords[0] = 0

            # Entries for lengths > num_bits that equal our codeword must
            # also be bumped so the prefix is never reused.
            for i in range(num_bits + 1, 33):
                if next_codewords[i - 1] == codeword:
                    next_codewords[i - 1] = next_codewords[num_bits - 1]

            # Insert into the lookup tree (0-bit = node+1, 1-bit = jump).
            node = 0
            for i in range(1, num_bits + 1):
                bit = 1 << (32 - i)
                if codeword & bit == 0:
                    node += 1
                else:
                    if lookup_tree[node] == 0:
                        lookup_tree[node] = next_free_node
                    node = lookup_tree[node]
                if node >= len(lookup_tree):
                    lookup_tree.extend([0] * len(lookup_tree))
            # Leaf stores the complement of the character. In the client
            # this doubles as the "is leaf" marker (sign bit set); Python
            # ints keep ~chr_ negative, so `leaf < 0` works the same way.
            lookup_tree[node] = ~chr_
            if node >= next_free_node:
                next_free_node = node + 1

        # Shift codewords down so they end at the LSB (encode-ready).
        for i in range(_CODEWORDS_LENGTH):
            codewords[i] >>= (32 - bits[i]) if bits[i] else 0

        self.bits = bits
        self.codewords = codewords
        self.lookup_tree = lookup_tree
        logger.info(
            f"Huffman: {sum(1 for b in bits if b)} codewords, "
            f"{len(lookup_tree)}-node lookup tree")

    # ------------------------------------------------------------------
    # smart1or2 length prefix (rsprot pSmart1or2 / gSmart1or2)
    # ------------------------------------------------------------------

    @staticmethod
    def _p_smart1or2(value):
        if value < 0x80:
            return bytes([value])
        return bytes([((value >> 8) | 0x80) & 0xFF, value & 0xFF])

    def encode(self, text: str) -> bytes:
        """Encode text → smart1or2(len) + bit-packed codewords."""
        raw = encode_cp1252(text)
        if len(raw) >= _MAX_LENGTH:
            raise ValueError("text too long for huffman encode")
        out = bytearray(self._p_smart1or2(len(raw)))
        bw = _BitWriter()
        for b in raw:
            num_bits = self.bits[b]
            if num_bits == 0:
                raise ValueError(f"no huffman codeword for byte {b}")
            bw.p_bits(num_bits, self.codewords[b])
        out.extend(bw.to_bytes())
        return bytes(out)

    def decode(self, data: bytes, pos: int = 0) -> str:
        """Decode smart1or2(len) + bit-packed codewords → text."""
        try:
            length, pos = read_short_smart(data, pos)
        except struct.error as error:
            raise IndexError("truncated Huffman length") from error
        out = bytearray(length)
        br = _BitReader(data, pos)
        node = 0
        i = 0
        while i < length:
            if br.g_bit() == 1:
                node = self.lookup_tree[node]
            else:
                node += 1
            leaf = self.lookup_tree[node]
            if leaf < 0:                    # sign bit set → leaf
                out[i] = (~leaf) & 0xFF
                i += 1
                node = 0
        return decode_cp1252(out)


# Revision 243, cache 2796. A different codebook silently changes wire text.
_TABLE_SHA256 = "779460467727aac19739d70d6b21afa911f01e1a66f7d826a2f0b79836111620"


def load_huffman(cache) -> "HuffmanCodec | None":
    """Build one world codec. Missing chat data disables chat for that world."""
    index = ArchiveIndex.parse(cache, 10)
    if not index.group_file_ids:
        logger.warning("Missing Huffman index 255/10 — chat disabled")
        return None
    group = index.name_to_group.get(name_hash("huffman"))
    if group != 1 or index.group_file_ids.get(group) != [0]:
        raise ValueError("Unexpected Huffman reference, expected 10/1 file 0")
    try:
        table = read_group_files(cache, 10, index, group)[0]
    except ValueError as error:
        logger.warning("Huffman table unavailable — chat disabled: %s", error)
        return None
    if sha256(table).hexdigest() != _TABLE_SHA256:
        raise ValueError("Invalid revision 243 Huffman table at 10/1 file 0")
    return HuffmanCodec(table)
