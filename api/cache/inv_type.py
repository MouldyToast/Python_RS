"""Inventory capacities from packed config archive 2, group 5."""

from api.cache.cache_store import ArchiveIndex, U16, read_group_files
from api.cache.definition_reader import DefinitionBuffer, read_params


def decode_inv_capacity(data):
    # Every cache 2796 file takes this path. InvDefinition (ok) can also
    # replace a size and interleave it with parameter blocks.
    if len(data) == 4 and data[0] == 2 and data[3] == 0:
        return U16.unpack_from(data, 1)[0]
    reader = DefinitionBuffer(data, "InvType")
    size = 0
    while True:
        code = reader.integer()
        if code == 0:
            if reader.offset != len(data):
                raise reader.error("trailing bytes")
            return size
        if code == 2:
            size = reader.integer(U16)
        elif code == 249:
            try:
                reader.offset = read_params(data, reader.offset, None)
            except (IndexError, ValueError) as error:
                raise reader.error("truncated parameters") from error
        else:
            raise reader.error(f"unknown opcode {code}", reader.offset - 1)


def _usable_capacity(inv_id, data):
    try:
        size = decode_inv_capacity(data)
    except ValueError as error:
        raise ValueError(f"2/5/{inv_id}: {error}") from error
    if size <= 0:
        raise ValueError(f"InvType {inv_id} has no usable capacity")
    return size


def _inventory_files(cache):
    return read_group_files(cache, 2, ArchiveIndex.parse(cache, 2), 5)


def load_inv_capacities(cache):
    return {i: _usable_capacity(i, data) for i, data in _inventory_files(cache).items()}


def load_inv_capacity(cache, inv_id, *, capacities=None):
    if capacities is None:
        files = _inventory_files(cache)
        if inv_id in files:
            return _usable_capacity(inv_id, files[inv_id])
    elif inv_id in capacities:
        return capacities[inv_id]
    raise ValueError(f"Missing packed InvType {inv_id}")
