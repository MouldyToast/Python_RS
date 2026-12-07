"""
Cache file reader for OSRS flatfile format + compression/decompression helpers.

Extracted from game_server.py (CacheStore) and collision.py (decompress,
ArchiveIndex, _split_group_files).

Components:
  - CacheStore: reads main_file_cache.dat2 + .idx files
  - decompress / decompress_xtea: cache entry decompression
  - ArchiveIndex: JS5 reference table parser
  - split_group_files: OpenRS2 multi-file group unpacker
"""
import struct
import gzip
import bz2
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger("rsprox.cache")

# ---------------------------------------------------------------------------
# Cache file reader (flatfile format: main_file_cache.dat2 + .idx files)
# ---------------------------------------------------------------------------

CACHE_BLOCK_SIZE = 520   # 8-byte header + 512 bytes data
CACHE_HEADER_SIZE = 8
CACHE_DATA_PER_BLOCK = 512


def container_size(data: bytes) -> int:
    """Read the JS5 container length, excluding any disk version trailer."""
    if len(data) < 5:
        return len(data)
    compressed_size = struct.unpack_from(">I", data, 1)[0]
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
    Each block in .dat2 is 520 bytes: [header:8][data:512]
    """
    cache_dir: Path

    def __post_init__(self):
        self.dat_path = self.cache_dir / "main_file_cache.dat2"
        if not self.dat_path.exists():
            raise FileNotFoundError(f"Cache data file not found: {self.dat_path}")
        self._dat_file = open(self.dat_path, "rb")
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
        if archive not in self._idx_files:
            idx_path = self.cache_dir / f"main_file_cache.idx{archive}"
            if not idx_path.exists():
                return None
            self._idx_files[archive] = open(idx_path, "rb")
        return self._idx_files[archive]

    def get_group_count(self, archive: int) -> int:
        """Get the number of groups in an archive."""
        idx = self._get_idx_file(archive)
        if idx is None:
            return 0
        idx.seek(0, 2)  # seek to end
        return idx.tell() // 6

    def read_group(self, archive: int, group: int) -> Optional[bytes]:
        """
        Read a group from the cache.
        Returns the raw data (compression byte + compressed data), or None.

        Groups are served from disk only. build_master_index() reads
        reference tables through here too, so both the master index and
        the client see the same bytes the cache directory holds.
        """
        cached = self._group_cache.get((archive, group))
        if cached is not None:
            self.group_cache_hits += 1
            return cached
        self.group_cache_misses += 1

        idx = self._get_idx_file(archive)
        if idx is None:
            return None

        # Read index entry
        idx.seek(group * 6)
        idx_data = idx.read(6)
        if len(idx_data) < 6:
            return None

        size = (idx_data[0] << 16) | (idx_data[1] << 8) | idx_data[2]
        block = (idx_data[3] << 16) | (idx_data[4] << 8) | idx_data[5]

        if size == 0 or block == 0:
            return None

        # Read data blocks from .dat2
        result = bytearray()
        remaining = size
        current_block = block
        chunk_idx = 0
        extended = group > 0xFFFF

        while remaining > 0:
            self._dat_file.seek(current_block * CACHE_BLOCK_SIZE)
            block_data = self._dat_file.read(CACHE_BLOCK_SIZE)
            if len(block_data) < CACHE_BLOCK_SIZE:
                logger.warning(f"Short read at block {current_block}")
                return None

            # Parse block header
            if extended:
                # Extended header: [group:u4][chunk:u2][next:u3][archive:u1] = 10 bytes
                header_size = 10
                h_group = struct.unpack_from(">I", block_data, 0)[0]
                h_chunk = struct.unpack_from(">H", block_data, 4)[0]
                next_block = (block_data[6] << 16) | (block_data[7] << 8) | block_data[8]
                h_archive = block_data[9]
                data_size = CACHE_BLOCK_SIZE - header_size
            else:
                # Standard header: [group:u2][chunk:u2][next:u3][archive:u1] = 8 bytes
                header_size = 8
                h_group = struct.unpack_from(">H", block_data, 0)[0]
                h_chunk = struct.unpack_from(">H", block_data, 2)[0]
                next_block = (block_data[4] << 16) | (block_data[5] << 8) | block_data[6]
                h_archive = block_data[7]
                data_size = CACHE_BLOCK_SIZE - header_size

            # Extract data from this block
            to_read = min(remaining, data_size)
            result.extend(block_data[header_size:header_size + to_read])
            remaining -= to_read

            current_block = next_block
            chunk_idx += 1

        data = bytes(result)
        if (self.group_cache_budget
                and self._group_cache_bytes + len(data)
                <= self.group_cache_budget):
            self._group_cache[(archive, group)] = data
            self._group_cache_bytes += len(data)
        return data

    def read_master_index(self) -> Optional[bytes]:
        """Read the master index (archive 255, group 255)."""
        return self.read_group(255, 255)

    def _extract_index_version(self, data: bytes) -> int:
        """
        Decompress a reference table and read the Js5Index version.
        The decompressed data starts with:
          [protocol:u1][version:i4 (if protocol >= 6)]...
        """
        if len(data) < 5:
            return 0
        compression = data[0]
        compressed_size = struct.unpack_from(">I", data, 1)[0]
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
                return struct.unpack_from(">i", decompressed, 1)[0]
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

        # Determine archive count from idx255
        idx = self._get_idx_file(255)
        if idx is None:
            logger.error("idx255 not found — cannot build master index")
            return b'\x00' + struct.pack(">I", 0)
        idx.seek(0, 2)
        archive_count = idx.tell() // 6

        # Build the payload: CRC32 + version for each archive's reference table
        payload = bytearray()
        for archive_id in range(archive_count):
            ref_data = self.read_group(255, archive_id)
            if ref_data is None:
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
        self._dat_file.close()
        for f in self._idx_files.values():
            f.close()


# ---------------------------------------------------------------------------
# Decompression helpers
# ---------------------------------------------------------------------------

def decompress(data):
    """Decompress a cache entry: [compression:u1][size:u4][data...]"""
    if not data or len(data) < 5:
        return None
    compression = data[0]
    compressed_size = struct.unpack_from(">I", data, 1)[0]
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


def decompress_xtea(data, key):
    """
    Decrypt (XTEA) then decompress a cache entry.
    The XTEA encryption covers everything after the 5-byte header.
    """
    from net.crypto import xtea_decrypt

    if not data or len(data) < 5:
        return None
    compression = data[0]
    compressed_size = struct.unpack_from(">I", data, 1)[0]

    # Determine how many bytes are encrypted
    if compression == 0:
        encrypt_len = compressed_size
    else:
        encrypt_len = compressed_size + 4  # includes uncompressed_size field

    # XTEA works on 8-byte blocks — pad length for decryption
    padded = (encrypt_len + 7) & ~7
    available = len(data) - 5
    if available < padded:
        padded = available  # use what we have

    encrypted = data[5:5 + padded]
    if len(encrypted) < 8:
        return None  # too short for XTEA

    decrypted = xtea_decrypt(bytes(encrypted), list(key))

    # Reconstruct the full entry with decrypted payload
    rebuilt = bytearray(data[:5]) + bytearray(decrypted)
    return decompress(bytes(rebuilt))


# ---------------------------------------------------------------------------
# Smart value readers (Jagex variable-length encoding)
# ---------------------------------------------------------------------------

def name_hash(name):
    """Jagex djb2 string hash (matches Java signed int wrapping)."""
    h = 0
    for c in name:
        h = (h * 31 + ord(c)) & 0xFFFFFFFF
    if h >= 0x80000000:
        h -= 0x100000000
    return h


def read_smart2or4(data, pos):
    """Read a Jagex 2-or-4 byte smart value."""
    if data[pos] < 0x80:
        val = struct.unpack_from(">H", data, pos)[0]
        return val, pos + 2
    else:
        val = struct.unpack_from(">I", data, pos)[0] & 0x7FFFFFFF
        return val, pos + 4


def read_short_smart(data, pos):
    """Read a 1-or-2 byte smart value (unsigned, 0-32767)."""
    peek = data[pos] & 0xFF
    if peek < 128:
        return peek, pos + 1
    else:
        val = struct.unpack_from(">H", data, pos)[0] - 32768
        return val, pos + 2


def read_incr_short_smart(data, pos):
    """Read an incrementing smart value (accumulates until < 32767)."""
    total = 0
    while True:
        val, pos = read_short_smart(data, pos)
        total += val
        if val < 32767:
            break
    return total, pos


# ---------------------------------------------------------------------------
# JS5 reference table parser
# ---------------------------------------------------------------------------

class ArchiveIndex:
    """Parsed JS5 reference table for one archive."""

    def __init__(self, name_to_group, group_file_ids):
        self.name_to_group = name_to_group  # {name_hash: group_id}
        self.group_file_ids = group_file_ids  # {group_id: [file_id, ...]}

    @staticmethod
    def parse(cache, archive_id):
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
            group_count = struct.unpack_from(">H", data, pos)[0]; pos += 2

        # Group IDs (delta-encoded)
        group_ids = []
        prev = 0
        for _ in range(group_count):
            if protocol >= 7:
                delta, pos = read_smart2or4(data, pos)
            else:
                delta = struct.unpack_from(">H", data, pos)[0]; pos += 2
            prev += delta
            group_ids.append(prev)

        # Name hashes (if present)
        name_to_group = {}
        if has_names:
            for i in range(group_count):
                nh = struct.unpack_from(">i", data, pos)[0]; pos += 4
                name_to_group[nh] = group_ids[i]

        # CRCs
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
                fc = struct.unpack_from(">H", data, pos)[0]; pos += 2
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
                    delta = struct.unpack_from(">H", data, pos)[0]; pos += 2
                prev_fid += delta
                file_ids.append(prev_fid)
            group_file_ids[group_ids[i]] = file_ids

        return ArchiveIndex(name_to_group, group_file_ids)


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
            prev_len += struct.unpack_from(">i", data, pos)[0]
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
            prev_len += struct.unpack_from(">i", data, pos)[0]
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
