"""Revision and wire format shared by the browser cache bridge and offline exporter."""

import gzip
import hashlib
import json

from config import CURRENT_REVISION as REVISION, GAME_CACHE

CACHE_ID = GAME_CACHE["cache"]
SCHEMA = 5
REFERENCE_HASHES = {int(group): digest for group, digest in GAME_CACHE["referenceHashes"].items()}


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
