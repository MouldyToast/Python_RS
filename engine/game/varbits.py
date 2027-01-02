import logging
from pathlib import Path
from time import time

from api.cache.cache_store import ArchiveIndex, U16, read_group_files
from api.parsers.sym_resolve import read_symbol_maps

logger = logging.getLogger("rsprox.varbits")


def epoch_minute():
    return int(time()) // 60


def _decode_varbit(fid, data):
    # A later opcode 1 replaces the entire tuple. Never invent parent zero.
    pos = 0
    while pos < len(data) and data[pos] == 1:
        if pos + 5 > len(data):
            raise ValueError(f"Truncated varbit 2/14/{fid} at byte {pos}")
        parent = U16.unpack_from(data, pos + 1)[0]
        low, high = data[pos + 3], data[pos + 4]
        if not low <= high < 32:
            raise ValueError(f"Invalid varbit 2/14/{fid} bits {low}..{high}")
        pos += 5
    if not pos or pos + 1 != len(data) or data[pos] != 0:
        raise ValueError(f"Invalid varbit 2/14/{fid} at byte {pos}")
    return parent, low, high


class VarbitStore:
    """One world's packed 2/14 tuples and matching revision symbols."""

    def __init__(self, cache=None):
        self.defs = {}
        self._varp_ids = None
        self.long_varps = set()
        self.varp_names = {}
        self.varbit_names = {}
        if cache is not None:
            self._load(cache)

    def _load(self, cache):
        index = ArchiveIndex.parse(cache, 2)
        files = read_group_files(cache, 2, index, 14)
        parents = set(index.group_file_ids.get(16, ()))
        definitions = {}
        for fid, data in files.items():
            definition = _decode_varbit(fid, data)
            if definition[0] not in parents:
                raise ValueError(f"Varbit 2/14/{fid} references missing varp {definition[0]}")
            definitions[fid] = definition
        self.defs = definitions
        self._varp_ids = index.group_file_ids[16]

    def get(self, varbit_id):
        """Get (varp_id, start_bit, end_bit) for a varbit, or None."""
        return self.defs.get(varbit_id)

    def get_mask(self, varbit_id):
        """Get the bitmask for a varbit within its varp.

        Returns (varp_id, mask, start_bit) or None.
        """
        defn = self.defs.get(varbit_id)
        if defn is None:
            return None
        varp_id, start_bit, end_bit = defn
        bits = end_bit - start_bit + 1
        mask = ((1 << bits) - 1) << start_bit
        return (varp_id, mask, start_bit)

    def load_names(self, dumps_path):
        root = Path(dumps_path)
        longs = set()
        varps, parents = read_symbol_maps(root, "varp.sym", required=True, long_varps=longs)
        bits, names = read_symbol_maps(root, "varbit.sym", required=True)
        if self._varp_ids is not None and parents.keys() != set(self._varp_ids):
            raise ValueError("varp.sym IDs differ from cache 2/16")
        if self.defs and self.defs.keys() != names.keys():
            raise ValueError("varbit.sym IDs differ from cache 2/14")
        for fid, (parent, _, _) in self.defs.items():
            if parent not in parents or parent in longs:
                raise ValueError(f"Varbit 2/14/{fid} requires an integer varp {parent}")
        self.varp_names, self.varbit_names = parents, names
        self.long_varps.clear()
        self.long_varps.update(longs)
        return varps, bits


# ---------------------------------------------------------------------------
# PlayerVarps — per-player varp state with varbit helpers
# ---------------------------------------------------------------------------

# BIT_MASKS[n] = (1 << n) - 1 for quick masking
_BIT_MASKS = [0] + [(1 << i) - 1 for i in range(1, 33)]


def _to_i32(v):
    """Wrap to signed 32-bit integer (Java int semantics)."""
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


class PlayerVarps:
    def __init__(self, varbit_store: VarbitStore):
        self.store = varbit_store
        self.long_varps = getattr(varbit_store, "long_varps", ())
        self.varps: dict[int, int] = {}
        self.dirty: dict[int, None] = {}

    def get_varp(self, varp_id: int) -> int:
        return self.varps.get(varp_id, 0)

    def set_varp(self, varp_id: int, value: int, *, force=False):
        if varp_id not in self.long_varps:
            value = _to_i32(value)
        old = self.varps.get(varp_id, 0)
        if force or old != value:
            self.varps[varp_id] = value
            self.resync_varp(varp_id)

    def get_varbit(self, varbit_id: int) -> int:
        """Read a varbit value from the current varp state."""
        defn = self.store.get(varbit_id)
        if defn is None:
            logger.warning(f"Unknown varbit {varbit_id}")
            return 0
        varp_id, start_bit, end_bit = defn
        bits = end_bit - start_bit + 1
        varp_val = self.varps.get(varp_id, 0)
        # The final Java int mask is -1, so a full field stays signed.
        return varp_val if bits == 32 else (varp_val >> start_bit) & _BIT_MASKS[bits]

    def set_varbit(self, varbit_id: int, value: int):
        """Set a varbit value within its parent varp."""
        defn = self.store.get(varbit_id)
        if defn is None:
            logger.warning(f"Unknown varbit {varbit_id}")
            return
        varp_id, start_bit, end_bit = defn
        bits = end_bit - start_bit + 1
        mask = _BIT_MASKS[bits] << start_bit

        old_varp = self.varps.get(varp_id, 0)
        self.set_varp(varp_id, (old_varp & ~mask) | ((value << start_bit) & mask))

    def resync_varp(self, varp_id: int):
        self.dirty[varp_id] = None

    def resync_varbit(self, varbit_id: int):
        definition = self.store.get(varbit_id)
        if definition is not None:
            self.resync_varp(definition[0])

    def reset(self):
        """Clear all varps (matches VARP_RESET)."""
        self.varps.clear()
        self.dirty.clear()

    def flush_changed(self):
        """Emit the latest value for each dirty varp in first-write order."""
        from net.protocol import encode_varp

        packets = [
            encode_varp(key, self.varps.get(key, 0), self._varp_name(key),
                        is_long=key in self.long_varps)
            for key in list(self.dirty)
        ]
        self.dirty.clear()
        return packets

    def _varp_name(self, varp_id):
        """Best-effort name for a varp from sym files."""
        # Direct varp name if available
        varp_names = getattr(self.store, 'varp_names', {})
        name = varp_names.get(varp_id)
        if name:
            return name
        # Fallback: find named varbits that live on this varp
        varbit_names = getattr(self.store, 'varbit_names', {})
        names = []
        for vid, (vpid, _, _) in self.store.defs.items():
            if vpid == varp_id and vid in varbit_names:
                names.append(varbit_names[vid])
                if len(names) >= 3:
                    break
        return ", ".join(names) if names else ""
