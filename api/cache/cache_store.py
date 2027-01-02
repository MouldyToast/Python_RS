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
import gzip
import logging
import os
import struct
from contextlib import ExitStack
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

    def _extract_index_version(self, data: bytes) -> int:
        """
        Decompress a reference table and read the Js5Index version.
        The decompressed data starts with:
          [protocol:u1][version:i4 (if protocol >= 6)]...
        """
        if len(data) < 5:
            return 0
        compression = data[0]
        compressed_size = U32.unpack_from(data, 1)[0]
        try:
            if compression == 0:
                decompressed = data[5:5 + compressed_size]
            elif compression == 1:
                # BZIP2 — OSRS prepends header "BZh1" but data starts at offset 9
                bz2_data = data[9:9 + compressed_size]
                decompressed = bz2.decompress(b'BZh1' + bz2_data)
            elif compression == 2:
                # GZIP — data starts at offset 9
                decompressed = gzip.decompress(data[9:9 + compressed_size])
            else:
                return 0
            if len(decompressed) < 1:
                return 0
            protocol = decompressed[0]
            if protocol >= 6 and len(decompressed) >= 5:
                return I32.unpack_from(decompressed, 1)[0]
            return 0
        except Exception as e:
            logger.debug(f"Could not decompress reference table for version: {e}")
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
        import zlib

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
        with ExitStack() as handles:
            for index in self._idx_files.values():
                handles.callback(index.close)
            self._dat_file.close()


# ---------------------------------------------------------------------------
# Decompression helpers
# ---------------------------------------------------------------------------

def decompress(data):
    """Decompress a cache entry: [compression:u1][size:u4][data...]"""
    if not data or len(data) < 5:
        return None
    compression = data[0]
    compressed_size = U32.unpack_from(data, 1)[0]
    try:
        if compression == 0:
            return data[5:5 + compressed_size]
        elif compression == 1:
            return bz2.decompress(b'BZh1' + data[9:9 + compressed_size])
        elif compression == 2:
            return gzip.decompress(data[9:9 + compressed_size])
    except Exception as e:
        logger.debug(f"Decompress failed: {e}")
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
        ref_data = cache.read_group(255, archive_id)
        if ref_data is None:
            return ArchiveIndex({}, {})
        data = decompress(ref_data)
        if not data:
            return ArchiveIndex({}, {})

        pos = 0
        protocol = data[pos]; pos += 1
        if protocol >= 6:
            pos += 4  # version

        flags = data[pos]; pos += 1
        has_names = (flags & 1) != 0

        if protocol >= 7:
            group_count, pos = read_smart2or4(data, pos)
        else:
            group_count = U16.unpack_from(data, pos)[0]; pos += 2

        # Group IDs (delta-encoded)
        group_ids = []
        prev = 0
        for _ in range(group_count):
            if protocol >= 7:
                delta, pos = read_smart2or4(data, pos)
            else:
                delta = U16.unpack_from(data, pos)[0]; pos += 2
            prev += delta
            group_ids.append(prev)

        # Name hashes (if present)
        name_to_group = {}
        if has_names:
            for i in range(group_count):
                nh = I32.unpack_from(data, pos)[0]; pos += 4
                name_to_group[nh] = group_ids[i]

        # Only retain the CRC column for consumers verifying individual groups.
        group_crcs = None
        if include_crcs:
            group_crcs = dict(zip(group_ids, struct.unpack_from(f">{group_count}I", data, pos)))
        pos += group_count * 4

        # Uncompressed checksums (if flags & 0x20)
        if flags & 0x20:
            pos += group_count * 4

        # Digests (if flags & 2) — 64 bytes each (Whirlpool)
        if flags & 2:
            pos += group_count * 64

        # Lengths (if flags & 4) — compressed + uncompressed per group
        if flags & 4:
            pos += group_count * 8

        # Versions
        pos += group_count * 4

        # File counts per group
        file_counts = []
        for _ in range(group_count):
            if protocol >= 7:
                fc, pos = read_smart2or4(data, pos)
            else:
                fc = U16.unpack_from(data, pos)[0]; pos += 2
            file_counts.append(fc)

        # File IDs per group (delta-encoded within each group)
        group_file_ids = {}
        for i in range(group_count):
            file_ids = []
            prev_fid = 0
            for _ in range(file_counts[i]):
                if protocol >= 7:
                    delta, pos = read_smart2or4(data, pos)
                else:
                    delta = U16.unpack_from(data, pos)[0]; pos += 2
                prev_fid += delta
                file_ids.append(prev_fid)
            group_file_ids[group_ids[i]] = file_ids

        return ArchiveIndex(name_to_group, group_file_ids, group_crcs)


def split_group_files(data, file_ids):
    """
    Split a decompressed multi-file group into individual file bytes.
    Returns {file_id: bytes}.

    Ported from OpenRS2 Group.unpack() — the delta encoding stores
    len[i] - len[i-1], and accumulating gives each file's individual length.
    """
    if not data or not file_ids:
        return {}

    n_files = len(file_ids)

    if n_files == 1:
        return {file_ids[0]: bytes(data)}

    # Read strip count from last byte
    strip_count = data[-1] & 0xFF
    if strip_count == 0:
        return {}

    # Length table is at the end, before the strip count byte
    length_table_size = n_files * strip_count * 4
    trailer_index = len(data) - 1 - length_table_size
    if trailer_index < 0:
        return {}

    # Pass 1: compute file lengths (sum across all strips)
    # OpenRS2: for each stripe, prevLen accumulates deltas → gives file length
    #          lens[j] += prevLen across stripes
    lens = [0] * n_files
    pos = trailer_index
    for _s in range(strip_count):
        prev_len = 0
        for j in range(n_files):
            prev_len += I32.unpack_from(data, pos)[0]
            pos += 4
            lens[j] += prev_len

    # Pass 2: extract file data
    # Re-read the length table, copy prevLen bytes for each file per stripe
    file_data = {fid: bytearray() for fid in file_ids}
    data_pos = 0
    pos = trailer_index
    for _s in range(strip_count):
        prev_len = 0
        for j in range(n_files):
            prev_len += I32.unpack_from(data, pos)[0]
            pos += 4
            if prev_len > 0:
                file_data[file_ids[j]].extend(data[data_pos:data_pos + prev_len])
            data_pos += prev_len

    return {fid: bytes(d) for fid, d in file_data.items()}


def read_group_files(cache, archive, index, group):
    raw = cache.read_group(archive, group)
    data = decompress(raw) if raw else None
    file_ids = index.group_file_ids.get(group)
    if data is None or not file_ids:
        raise ValueError(f"Cache archive {archive} group {group} is missing or unreadable")
    return split_group_files(data, file_ids)
