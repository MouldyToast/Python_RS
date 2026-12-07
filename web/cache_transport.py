"""Revision and wire format shared by the browser cache bridge and offline exporter."""

import gzip
import hashlib
import json

from config import CURRENT_REVISION as REVISION

CACHE_ID = 2777
SCHEMA = 5
REFERENCE_HASHES = {
    2: "0b0bd6f8e941cfaf1f3edaec1e699d1ade4f0159851acff3fa599d2e2e34c836",
    5: "efa688004f7899f4c567200c889383347bc50b245b3f10ba5276cf8aa10171e1",
    7: "c58f5b6ebe42183d9ab605584536fe4694901d89485b51850258794d020e75eb",
    8: "9632dc99be0cde049687bcf6ee571b59ccf1695925adf5b23a88833aa0cb06f2",
    9: "2f67cfd882e5d3e45e2b18c3214bd5aae310cf41c93a5501251e7a1e56238086",
}


def validate_cache(cache):
    for archive, expected in REFERENCE_HASHES.items():
        reference = cache.read_group(255, archive)
        if reference is None or hashlib.sha256(reference).hexdigest() != expected:
            raise ValueError(f"Archive {archive} does not match OpenRS2 cache {CACHE_ID}")


def encode(data):
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)
