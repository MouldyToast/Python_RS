"""Revision and wire format shared by the browser cache bridge and offline exporter."""

import gzip
import hashlib
import json
import os
import re

from api.server_config.server_config import CURRENT_REVISION as REVISION, GAME_CACHE

CACHE_ID = GAME_CACHE["cache"]
SCHEMA = 5
REFERENCE_HASHES = {int(group): digest for group, digest in GAME_CACHE["referenceHashes"].items()}

# The browser listener buffers HTTP response bodies. Cache 2796's largest
# TSPS eager range is 13.74 MiB, and its background reads are about 512 KiB.
MAX_DAT2_RANGE_BYTES = 16 * 1024 * 1024


class InvalidDat2Range(ValueError):
    def __init__(self, size):
        super().__init__("Unsupported DAT2 byte range")
        self.size = size


def cache_file_etag(metadata):
    return f'"{metadata.st_ino:x}-{metadata.st_size:x}-{metadata.st_mtime_ns:x}-{metadata.st_ctime_ns:x}"'


def read_cache_file(cache_dir, filename, ranges):
    with (cache_dir / filename).open("rb") as source:
        metadata = os.fstat(source.fileno())
        size = metadata.st_size
        etag = cache_file_etag(metadata)
        content_range = None
        length = size
        if filename == "main_file_cache.dat2":
            match = None
            if len(ranges) == 1:
                match = re.fullmatch(r"bytes=([0-9]{1,16})-([0-9]{1,16})", ranges[0])
            if not match:
                raise InvalidDat2Range(size)
            start, end = map(int, match.groups())
            end = min(end, size - 1)
            length = end - start + 1
            if not 0 < length <= MAX_DAT2_RANGE_BYTES:
                raise InvalidDat2Range(size)
            content_range = f"bytes {start}-{end}/{size}"
            source.seek(start)
        body = source.read(length)
        if len(body) != length or cache_file_etag(os.fstat(source.fileno())) != etag:
            raise OSError("Cache file changed during read")
    return body, etag, content_range


def validate_cache(cache):
    for archive, expected in REFERENCE_HASHES.items():
        reference = cache.read_group(255, archive)
        if reference is None or hashlib.sha256(reference).hexdigest() != expected:
            raise ValueError(f"Archive {archive} does not match OpenRS2 cache {CACHE_ID}")


def encode(data):
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)


def main():
    """Print a cache configuration from an extracted OpenRS2 disk cache."""
    import argparse
    from pathlib import Path

    from api.cache.cache_store import CacheStore

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--cache-id", required=True, type=int)
    parser.add_argument("--revision", default=REVISION, type=int)
    args = parser.parse_args()

    cache = CacheStore(args.cache)
    try:
        hashes = {}
        for group in REFERENCE_HASHES:
            reference = cache.read_group(255, group)
            if reference is None:
                parser.exit(1, f"Missing cache reference group 255/{group}\n")
            hashes[group] = hashlib.sha256(reference).hexdigest()
    finally:
        cache.close()

    print(json.dumps(dict(revision=args.revision, cache=args.cache_id, referenceHashes=hashes), indent=2))


if __name__ == "__main__":
    main()
