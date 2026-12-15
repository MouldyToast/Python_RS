"""Inventory capacities from packed config archive 2, group 5."""

from api.cache.cache_store import ArchiveIndex, read_group_files


def decode_inv_capacity(data):
    # TSPS client/rs/config/invtype/InvType.ts: opcode 2, unsigned short.
    if len(data) == 4 and data[0] == 2 and data[3] == 0:
        return int.from_bytes(data[1:3], "big")
    if data == b"\x00":
        return 0
    raise ValueError("Unsupported or malformed packed InvType")


def load_inv_capacity(cache, inv_id):
    files = read_group_files(cache, 2, ArchiveIndex.parse(cache, 2), 5)
    if inv_id not in files:
        raise ValueError(f"Missing packed InvType {inv_id}")
    capacity = decode_inv_capacity(files[inv_id])
    if capacity <= 0:
        raise ValueError(f"InvType {inv_id} has no usable capacity")
    return capacity
