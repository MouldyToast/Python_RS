"""Revision and wire format shared by the browser cache bridge and offline exporter."""

import gzip
import hashlib
import json

from config import CURRENT_REVISION as REVISION

CACHE_ID = 2796
SCHEMA = 5
REFERENCE_HASHES = {
    2: "e60bc58e0824bcba3fa217eeb7c25dafbb5e6470ab7a3708a0b151a1c6cc90b4",
    5: "b6a5770c051d88409dc9f9f5b4b60cbd7fa046425216fe12005beff6ebd546fb",
    7: "81ffa37339d12c750cde099cf10d399dc49ad91e27b75ce4f8afa93d65c2aa42",
    8: "17124dec13c7ec60d675c132423637f3b53ac0470e5bcdc5c89bc2382fdc0abb",
    9: "2f67cfd882e5d3e45e2b18c3214bd5aae310cf41c93a5501251e7a1e56238086",
}


def validate_cache(cache):
    for archive, expected in REFERENCE_HASHES.items():
        reference = cache.read_group(255, archive)
        if reference is None or hashlib.sha256(reference).hexdigest() != expected:
            raise ValueError(f"Archive {archive} does not match OpenRS2 cache {CACHE_ID}")


def encode(data):
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)
