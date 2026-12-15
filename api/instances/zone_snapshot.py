"""Compile a full location snapshot for an instance's independent zone origin.

The caller supplies placed locations and their presentation flags. This module
owns packet grouping only; it does not infer layout, collision or interaction
rules from the objects.
"""

from collections import defaultdict
from collections.abc import Iterable
from typing import Protocol

from net.zone_codecs import build_loc_add_change, full_header


class PlacedLocation(Protocol):
    loc_id: int
    x: int
    z: int
    level: int
    shape: int
    rotation: int
    op_flags: int


def encode_zone_snapshot(region, locations: Iterable[PlacedLocation], *, include_level_in_context=True):
    """Emit each FULL header immediately before its locations.

    Zones are sorted by plane and coordinates, preserving the input order
    inside each zone. Empty planes receive one header at the rebuild origin.
    """
    base_x, base_z = region.base_x, region.base_z
    grouped = defaultdict(list)
    for loc in locations:
        if not 0 <= loc.level < 4:
            raise ValueError(f"Invalid location plane {loc.level} for location {loc.loc_id}")
        grouped[loc.level, (loc.x >> 3) << 3, (loc.z >> 3) << 3].append(loc)

    packets = []
    for level in range(4):
        zone_keys = sorted(key for key in grouped if key[0] == level)
        if not zone_keys:
            packets.append((*full_header(base_x, base_z, base_x, base_z, level),
                            f"WE_ZONE_FULL(L{level})"))
            continue
        for key in zone_keys:
            _, x, z = key
            packets.append((*full_header(base_x, base_z, x, z, level),
                            f"WE_ZONE_FULL(L{level}@{x},{z})"))
            for loc in grouped[key]:
                suffix = f",L{level}" if include_level_in_context else ""
                packets.append((*build_loc_add_change(loc.loc_id, loc.x, loc.z,
                                                      loc.shape, loc.rotation, op_flags=loc.op_flags),
                                f"WE_LOC_ADD({loc.loc_id}@{loc.x},{loc.z}{suffix})"))
    return packets
