"""
XTEA key loader for OSRS offline server.

Reads XTEA keys from OpenRS2 JSON format and provides lookup
for server-side map cache decryption. Revision 243 rebuilds carry no keys.

Source: archive.openrs2.org build 236 (last build with published keys).
Build 236 keys work for ~93% of map regions in build 237 — only
regions added or re-encrypted between 236→237 will be missing.

Usage:
    from api.cache.xtea_loader import XteaKeyStore
    store = XteaKeyStore.from_file("xtea_keys_b236.json")
    key = store.get(50, 50)  # returns (k0, k1, k2, k3) or (0,0,0,0)

    # For viewport coverage checks:
    keys = store.get_viewport_keys(zone_x, zone_z)
"""
import json
from pathlib import Path


class XteaKeyStore:
    """Lookup XTEA keys by mapsquare coordinates."""

    def __init__(self, keys_by_mapsquare: dict):
        """
        Args:
            keys_by_mapsquare: {mapsquare_id: (k0, k1, k2, k3)}
                where mapsquare_id = (region_x << 8) | region_z
        """
        self._keys = keys_by_mapsquare

    @classmethod
    def from_file(cls, path) -> "XteaKeyStore":
        """Load XTEA keys from JSON. Supports two formats:
        1. RuneLite flat dict:  {"12081": [k0,k1,k2,k3], ...}
        2. OpenRS2 array:       [{"mapsquare": 12081, "key": [k0,k1,k2,k3]}, ...]
        """
        path = Path(path)
        with open(path, "r") as f:
            data = json.load(f)

        keys = {}

        if isinstance(data, dict):
            # RuneLite format: {"mapsquare_id": [k0, k1, k2, k3], ...}
            for ms_str, k in data.items():
                try:
                    ms = int(ms_str)
                    keys[ms] = (k[0], k[1], k[2], k[3])
                except (ValueError, IndexError):
                    continue
        else:
            # OpenRS2 format: [{"mapsquare": int, "key": [k0,k1,k2,k3]}, ...]
            for entry in data:
                ms = entry.get("mapsquare")
                if ms is None:
                    name = entry.get("name", "")
                    if name.startswith("l"):
                        parts = name[1:].split("_")
                        if len(parts) == 2:
                            try:
                                rx, rz = int(parts[0]), int(parts[1])
                                ms = (rx << 8) | rz
                            except ValueError:
                                continue
                if ms is not None:
                    k = entry["key"]
                    keys[ms] = (k[0], k[1], k[2], k[3])

        return cls(keys)

    def get(self, region_x: int, region_z: int) -> tuple:
        """
        Get XTEA key for a map region.

        Args:
            region_x: mapsquare X (zone_x >> 3)
            region_z: mapsquare Z (zone_z >> 3)

        Returns:
            (k0, k1, k2, k3) or (0, 0, 0, 0) if not found
        """
        ms = (region_x << 8) | region_z
        return self._keys.get(ms, (0, 0, 0, 0))

    def get_by_mapsquare(self, mapsquare: int) -> tuple:
        """Get XTEA key by raw mapsquare ID."""
        return self._keys.get(mapsquare, (0, 0, 0, 0))

    def get_viewport_keys(self, zone_x: int, zone_z: int) -> list:
        """
        Get XTEA keys for all mapsquares in a player's viewport.

        The viewport is ~13x13 zones centered on the player.
        Each mapsquare covers 8 zones (64 tiles).

        Args:
            zone_x: player zone X coordinate (tile_x >> 3)
            zone_z: player zone Z coordinate (tile_z >> 3)

        Returns:
            List of (k0, k1, k2, k3) tuples, one per mapsquare in viewport.
            Order: iterate X then Z.
        """
        min_mx = (zone_x - 6) >> 3
        max_mx = (zone_x + 6) >> 3
        min_mz = (zone_z - 6) >> 3
        max_mz = (zone_z + 6) >> 3

        keys = []
        for mx in range(min_mx, max_mx + 1):
            for mz in range(min_mz, max_mz + 1):
                keys.append(self.get(mx, mz))
        return keys

    @property
    def key_count(self) -> int:
        return len(self._keys)

    def coverage_for_viewport(self, zone_x: int, zone_z: int) -> str:
        """Report how many viewport regions have keys."""
        keys = self.get_viewport_keys(zone_x, zone_z)
        total = len(keys)
        has_key = sum(1 for k in keys if k != (0, 0, 0, 0))
        return f"{has_key}/{total} ({100*has_key/total:.0f}%)"


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "xtea_keys_b236.json"
    store = XteaKeyStore.from_file(path)
    print(f"Loaded {store.key_count} XTEA keys from {path}")

    # Test Lumbridge (3222, 3218) → zone (402, 402) → mapsquare (50, 50)
    lumb = store.get(50, 50)
    print(f"Lumbridge mapsquare (50,50): {lumb}")
    print(f"Lumbridge viewport coverage: {store.coverage_for_viewport(402, 402)}")

    # Test Varrock (3213, 3428) → zone (401, 428) → mapsquare (50, 53)
    varr = store.get(50, 53)
    print(f"Varrock mapsquare (50,53): {varr}")
