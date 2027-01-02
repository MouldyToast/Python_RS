"""
Cache file reader for OSRS flatfile format + compression/decompression helpers.

Extracted from game_server.py (CacheStore) and collision.py (decompress,
ArchiveIndex, _split_group_files).

Components:
  - CacheStore: reads main_file_cache.dat2 + .idx files
  - decompress: cache entry decompression
  - ArchiveIndex: JS5 reference table parser
  - split_group_files: OpenRS2 multi-file group unpacker
"""
import bz2
import logging
import os
import struct
import zlib
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from api.cache.text import encode_cp1252

logger = logging.getLogger("rsprox.cache")

# ---------------------------------------------------------------------------
# Cache file reader (flatfile format: main_file_cache.dat2 + .idx files)
# ---------------------------------------------------------------------------

U16 = struct.Struct(">H")
I32 = struct.Struct(">i")
U32 = struct.Struct(">I")

CACHE_BLOCK_SIZE = 520
# The final word packs the next sector (u3) and archive (u1).
_HEADER = struct.Struct(">HHI")
_EXTENDED_HEADER = struct.Struct(">IHI")


def container_size(data: bytes) -> int:
    """Read the JS5 container length, excluding any disk version trailer."""
    if len(data) < 5:
        return len(data)
    compressed_size = U32.unpack_from(data, 1)[0]
    header_size = 5 if data[0] == 0 else 9
    return header_size + compressed_size


@dataclass
class CacheStore:
    """
    Reads the OSRS flatfile cache format.

    Files:
      main_file_cache.dat2   — all data, accessed by block pointers
      main_file_cache.idx0   — index for archive 0
      main_file_cache.idx255 — index for archive 255 (master index)
      ...etc

    Each .idx entry is 6 bytes: [size:u3][block:u3]
    Sectors start 520 bytes apart. Headers use 8 bytes, or 10 above
    group 65535. The last payload need not be padded. Each store owns
    seek cursors for one immutable snapshot and has a single reader.
    """
    cache_dir: Path

    def __post_init__(self):
        self.dat_path = self.cache_dir / "main_file_cache.dat2"
        self._dat_file = self.dat_path.open("rb")
        try:
            self._last_sector = os.fstat(self._dat_file.fileno()).st_size // CACHE_BLOCK_SIZE
        except BaseException:
            self._dat_file.close()
            raise
        self._idx_files: dict[int, object] = {}

        # Read-through cache. JS5 is request-driven and the client
        # re-requests the same groups constantly — panning the world map
        # back over ground you already crossed re-reads identical groups
        # from disk otherwise. Disk reads here are blocking, so on a
        # single asyncio loop every uncached read stalls the game tick.
        #
        # No eviction: entries are immutable container bytes and the
        # budget simply stops admitting new ones once reached. An LRU
        # would add moving parts for a workload that converges on a
        # working set within a minute of play.
        self._group_cache: dict[tuple, bytes] = {}
        self._group_cache_bytes = 0
        self.group_cache_budget = 256 * 1024 * 1024   # 0 disables
        self.group_cache_hits = 0
        self.group_cache_misses = 0
        self._startup_config = None

    @contextmanager
    def startup_config(self):
        """Share only the config reference while constructing this world."""
        self._startup_config = {}
        try:
            yield
        finally:
            self._startup_config = None

    def _get_idx_file(self, archive: int):
        if self._dat_file.closed:
            raise ValueError("Cache store is closed")
        if archive not in self._idx_files:
            idx_path = self.cache_dir / f"main_file_cache.idx{archive}"
            try:
                self._idx_files[archive] = idx_path.open("rb")
            except FileNotFoundError:
                return None
        return self._idx_files[archive]

    def get_group_count(self, archive: int) -> int:
        """Get the number of groups in an archive."""
        idx = self._get_idx_file(archive)
        if idx is None:
            return 0
        idx.seek(0, 2)  # seek to end
        return idx.tell() // 6

    def read_group(self, archive: int, group: int) -> Optional[bytes]:
        """Return complete disk bytes, including any version trailer.

        Holes, truncation and invalid chains are misses. OS errors propagate
        so installation and startup can distinguish a failed disk from a hole.
        """
        key = archive, group
        cached = self._group_cache.get(key)
        if cached is not None:
            self.group_cache_hits += 1
            return cached
        self.group_cache_misses += 1

        data = self._read_disk(archive, group)
        if data and self._group_cache_bytes + len(data) <= self.group_cache_budget:
            self._group_cache[key] = data
            self._group_cache_bytes += len(data)
        return data

    def _read_disk(self, archive: int, group: int) -> Optional[bytes]:
        if not 0 <= archive <= 255 or not 0 <= group <= 0xFFFFFFFF:
            return None
        idx = self._get_idx_file(archive)
        if idx is None:
            return None
        idx.seek(group * 6)
        entry = idx.read(6)
        if len(entry) != 6:
            return None
        size = int.from_bytes(entry[:3])
        sector = int.from_bytes(entry[3:])
        limit = 750_000 if archive == 255 else 1_000_000
        if size > limit or not 0 < sector <= self._last_sector:
            return None
        if not size:
            return b""  # Allocated empty entry, distinct from an all-zero hole.

        header = _EXTENDED_HEADER if group > 65535 else _HEADER
        capacity = CACHE_BLOCK_SIZE - header.size
        source = self._dat_file
        source.seek(sector * CACHE_BLOCK_SIZE)
        result = bytearray() if size > capacity else None
        ordinal = 0
        remaining = size
        while True:
            length = min(remaining, capacity)
            required = header.size + length
            block = source.read(required)
            if len(block) != required:
                return None
            actual, chunk, link = header.unpack_from(block)
            following = link >> 8
            if (actual != group or chunk != ordinal or (link & 255) != archive
                    or following > self._last_sector):
                return None

            if result is None:
                return block[header.size:]
            result.extend(block[header.size:])
            remaining -= length
            if not remaining:
                return bytes(result)

            # A repeated sector cannot match the increasing ordinal.
            if not following:
                return None
            if following != sector + 1:
                source.seek(following * CACHE_BLOCK_SIZE)
            sector = following
            ordinal += 1

    @staticmethod
    def _extract_index_version(data: bytes) -> int:
        table = decompress(data)
        if table and len(table) >= 5 and table[0] in (6, 7):
            return I32.unpack_from(table, 1)[0]
        return 0

    def build_master_index(self) -> bytes:
        """
        Build the master index response for JS5 (archive=255, group=255).

        The master index is NOT stored as a regular cache entry.
        It's built from the CRC32 and version of each archive's reference table.

        Format (VERSIONED): [compression:0][size:i4][ [crc:i4][version:i4] * N ]
        CRC32 covers only the container data (excluding any version trailer).
        Version is read from the decompressed Js5Index header (protocol >= 6).

        Source: OpenRS2 Js5MasterIndex.create() + MasterIndexFormat.VERSIONED
        """
        archive_count = self.get_group_count(255)
        # Build the payload: CRC32 + version for each archive's reference table
        payload = bytearray()
        for archive_id in range(archive_count):
            ref_data = self.read_group(255, archive_id)
            if not ref_data:
                payload.extend(struct.pack(">II", 0, 0))
                logger.info(f"  archive {archive_id:2d}: NOT FOUND → crc=0 ver=0")
                continue

            # Diagnostic: compare full CRC vs container-only CRC
            container_end = container_size(ref_data)
            crc_full = zlib.crc32(ref_data) & 0xFFFFFFFF
            crc_container = zlib.crc32(ref_data[:container_end]) & 0xFFFFFFFF
            has_trailer = len(ref_data) != container_end
            trailer_bytes = len(ref_data) - container_end

            # Use container-only CRC (matching OpenRS2 behavior)
            crc = crc_container

            # Version from decompressed Js5Index header
            version = self._extract_index_version(ref_data)

            comp_type = ref_data[0]
            logger.info(
                f"  archive {archive_id:2d}: comp={comp_type} "
                f"raw={len(ref_data)}B container={container_end}B "
                f"trailer={trailer_bytes}B "
                f"crc_full={crc_full:08x} crc_container={crc_container:08x} "
                f"{'DIFFER' if has_trailer else 'SAME'} "
                f"ver={version}"
            )

            payload.extend(struct.pack(">II", crc, version & 0xFFFFFFFF))

        logger.info(f"Built master index: {archive_count} archives, {len(payload)}B payload")

        # Wrap as a JS5 cache entry: [compression:0][size:u4][payload]
        result = bytearray()
        result.append(0)  # no compression
        result.extend(struct.pack(">I", len(payload)))
        result.extend(payload)

        return bytes(result)

    def close(self):
        self._startup_config = None
        with ExitStack() as handles:
            for index in self._idx_files.values():
                handles.callback(index.close)
            self._dat_file.close()


# ---------------------------------------------------------------------------
# Decompression helpers
# ---------------------------------------------------------------------------

def checked_container_size(data):
    """Validate disk framing without changing raw JS5 transport sizing."""
    if not data or len(data) < 5 or data[0] not in (0, 1, 2):
        return None
    end = container_size(data)
    return end if len(data) - end in (0, 2) else None


def decompress(data):
    """Decode one complete container, optionally followed by a disk version."""
    end = checked_container_size(data)
    if end is None:
        return None
    kind = data[0]
    if kind == 0:
        return data[5:end]

    expected = I32.unpack_from(data, 5)[0]
    if expected < 0:
        return None
    # One extra byte detects oversized output without inflating an unbounded suffix.
    try:
        if kind == 1:
            decoder = bz2.BZ2Decompressor()
            result = decoder.decompress(b'BZh1' + data[9:end], expected + 1)
        else:
            decoder = zlib.decompressobj(31)
            result = decoder.decompress(memoryview(data)[9:end], expected + 1)
    except (OSError, zlib.error) as error:
        logger.debug("Decompress failed: %s", error)
        return None
    if decoder.eof and not decoder.unused_data and len(result) == expected:
        return result
    return None


# ---------------------------------------------------------------------------
# Smart value readers (Jagex variable-length encoding)
# ---------------------------------------------------------------------------

def name_hash(name):
    """StringUtils.hashString (jb.ak). Archive lookup lowercases separately."""
    h = 0
    for byte in encode_cp1252(name):
        h = (h * 31 + (byte if byte < 128 else byte - 256)) & 0xFFFFFFFF
    if h >= 0x80000000:
        h -= 0x100000000
    return h


_unpack_u16 = U16.unpack_from
_unpack_u32 = U32.unpack_from


def read_smart2or4(data, pos, nullable=False):
    """Read an index smart (ze.dp) or nullable sprite (ze.df).

    Only the two-byte encoding of 32767 can mean null.
    """
    if pos < 0:
        raise IndexError("negative smart offset")
    if data[pos] < 128:
        value = _unpack_u16(data, pos)[0]
        return (-1 if nullable and value == 32767 else value), pos + 2
    return _unpack_u32(data, pos)[0] & 0x7FFFFFFF, pos + 4


def read_short_smart(data, pos):
    """Unsigned short smart (ze.dy). Both widths can encode 0 through 127."""
    if pos < 0:
        raise IndexError("negative smart offset")
    first = data[pos] & 0xff
    if first < 128:
        return first, pos + 1
    return _unpack_u16(data, pos)[0] - 32768, pos + 2


def read_incr_short_smart(data, pos):
    """Read a scenery delta (ze.dq), rejecting overflow before it can alias zero."""
    first = read_short_smart(data, pos)
    if first[0] != 32767:
        return first

    total, end = first
    while True:
        value, end = read_short_smart(data, end)
        total += value
        if value != 32767:
            break
    if total > 0x7fffffff:
        raise ValueError(f"incremental smart overflow at offset {pos}")
    return total, end


def read_uleb128(data, pos):
    """Read up to 32 unsigned bits (ze.mc). Callers own signed conversion."""
    if pos < 0:
        raise IndexError("negative packed integer offset")
    byte = data[pos]
    value = byte & 127
    shift = 0
    while byte >= 128:
        pos += 1
        shift += 7
        byte = data[pos]
        if shift == 28 and byte > 15:
            raise ValueError(f"packed integer overflow at offset {pos}")
        value |= (byte & 127) << shift
    return value, pos + 1


# ---------------------------------------------------------------------------
# JS5 reference table parser
# ---------------------------------------------------------------------------

class ArchiveIndex:
    """Parsed JS5 reference table for one archive."""

    def __init__(self, name_to_group, group_file_ids, group_crcs=None):
        self.group_crcs = group_crcs or {}
        self.name_to_group = name_to_group  # {name_hash: group_id}
        self.group_file_ids = group_file_ids  # {group_id: [file_id, ...]}

    @staticmethod
    def parse(cache, archive_id, *, include_crcs=False):
        """Parse the JS5 index for an archive."""
        raw = cache.read_group(255, archive_id)
        if not raw:
            return ArchiveIndex({}, {})

        # Keep the public lists and dictionaries private to each caller.
        # Only reuse the identical admitted bytes. Misses and errors are retryable.
        shared = cache._startup_config if archive_id == 2 and isinstance(cache, CacheStore) else None
        if shared is not None and cache._group_cache.get((255, 2)) is not raw:
            shared = None
        index = shared.get(raw) if shared is not None else None
        if index is None:
            data = decompress(raw)
            if not data:
                return ArchiveIndex({}, {})
            try:
                index = ArchiveIndex._decode(data, include_crcs or shared is not None)
            except (IndexError, struct.error, ValueError) as error:
                raise ValueError(f"Invalid reference 255/{archive_id}: {error}") from error
            if shared is None:
                return index
            shared[raw] = index
        return ArchiveIndex(index.name_to_group.copy(),
                            {g: ids.copy() for g, ids in index.group_file_ids.items()},
                            index.group_crcs.copy() if include_crcs else None)

    @staticmethod
    def _decode(data, include_crcs):
        protocol = data[0]
        if protocol not in (5, 6, 7):
            raise ValueError(f"unsupported protocol {protocol}")
        pos = 1 if protocol == 5 else 5
        flags = data[pos]
        pos += 1
        if flags & (2 | 8):
            raise ValueError(f"unsupported flags {flags:#x}")

        def short(buffer, offset):
            return _unpack_u16(buffer, offset)[0], offset + 2

        read = read_smart2or4 if protocol == 7 else short

        def identifiers(size):
            # Deltas restart at zero for every file list. Never alias two IDs.
            nonlocal pos
            result = []
            current = 0
            for _ in range(size):
                delta, pos = read(data, pos)
                current += delta
                if (not delta and result) or current >= 0x7fffffff:
                    raise ValueError(f"invalid ID {current} at byte {pos}")
                result.append(current)
            return result

        size, pos = read(data, pos)
        # Even a nameless group needs a delta, CRC, version and file count.
        if size * 12 > len(data) - pos:
            raise ValueError("incomplete group columns")
        groups = identifiers(size)
        names = {}
        if flags & 1:
            for group in groups:
                names.setdefault(I32.unpack_from(data, pos)[0], group)
                pos += 4

        crcs = None
        if include_crcs:
            crcs = dict(zip(groups, struct.unpack_from(f">{size}I", data, pos)))
        pos += 4 * size
        if flags & 4:
            pos += 8 * size  # packed and unpacked lengths
        pos += 4 * size  # versions
        counts = []
        for _ in groups:
            count, pos = read(data, pos)
            counts.append(count)
        files = {group: identifiers(n) for group, n in zip(groups, counts)}
        if flags & 1:
            pos += 4 * sum(counts)  # file hashes have no server lookup consumer
        if pos != len(data):
            raise ValueError(f"expected {pos} bytes, got {len(data)}")
        return ArchiveIndex(names, files, crcs)


def split_group_files(data, file_ids):
    """Return files in reference order, or an empty mapping on a malformed split."""
    if data is None or not file_ids:
        return {}
    if len(file_ids) == 1:
        return {file_ids[0]: bytes(data)}
    if not data:
        return {}

    stripes = data[-1]
    end = len(data) - 1 - 4 * len(file_ids) * stripes
    if not stripes or end < 0:
        return {}
    deltas = I32.iter_unpack(memoryview(data)[end:-1])
    # Java sizes fixed arrays first. A single stripe already has final byte ranges.
    if stripes == 1:
        files = {}
        pos = length = 0
        for fid, (delta,) in zip(file_ids, deltas):
            length += delta
            if length < 0 or pos + length > end:
                return {}
            files[fid] = bytes(data[pos:pos + length])
            pos += length
        return files if pos == end and len(files) == len(file_ids) else {}

    files = {fid: bytearray() for fid in file_ids}
    if len(files) != len(file_ids):
        return {}
    pos = 0
    for _ in range(stripes):
        length = 0
        for part in files.values():
            length += next(deltas)[0]
            if length < 0 or pos + length > end:
                return {}
            part.extend(data[pos:pos + length])
            pos += length
    if pos != end:
        return {}
    return {fid: bytes(part) for fid, part in files.items()}


def read_group_files(cache, archive, index, group):
    file_ids = index.group_file_ids.get(group)
    if file_ids:
        data = decompress(cache.read_group(archive, group))
        files = split_group_files(data, file_ids)
        if files:
            return files
    raise ValueError(f"Cache archive {archive} group {group} is missing or unreadable")
