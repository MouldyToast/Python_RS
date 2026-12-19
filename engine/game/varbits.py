import logging
import struct
from pathlib import Path
from time import time

logger = logging.getLogger("rsprox.varbits")


def epoch_minute():
    return int(time()) // 60


class VarbitStore:
    """Loads varbit→(varp_id, start_bit, end_bit) from archive 2, group 14.

    Source format (from OpenRS2 VarbitType.kt):
        loop: code=g1
            0 = end
            1 = baseVar=g2, startBit=g1, endBit=g1
    """

    def __init__(self, cache=None):
        # {varbit_id: (varp_id, start_bit, end_bit)}
        self.defs = {}
        self.long_varps = set()

        if cache is not None:
            self._load(cache)

    def _load(self, cache):
        from api.cache.cache_store import decompress, ArchiveIndex, split_group_files

        idx2 = ArchiveIndex.parse(cache, 2)
        group_data = cache.read_group(2, 14)
        if group_data is None:
            logger.warning("Cannot read archive 2 group 14 (VARBIT)")
            return

        decompressed = decompress(group_data)
        if not decompressed:
            logger.warning("Cannot decompress archive 2 group 14")
            return

        file_ids = idx2.group_file_ids.get(14, [])
        files = split_group_files(decompressed, file_ids)

        for fid in files:
            data = files[fid]
            if not data:
                continue
            pos = 0
            varp_id = 0
            start_bit = 0
            end_bit = 0
            while pos < len(data):
                code = data[pos]; pos += 1
                if code == 0:
                    break
                elif code == 1:
                    varp_id = struct.unpack_from(">H", data, pos)[0]; pos += 2
                    start_bit = data[pos]; pos += 1
                    end_bit = data[pos]; pos += 1
                else:
                    break
            self.defs[fid] = (varp_id, start_bit, end_bit)

        logger.info(f"VarbitStore: loaded {len(self.defs)} varbit definitions")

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
        self.long_varps.clear()
        self.varp_names = {}    # {varp_id: name}
        self.varbit_names = {}  # {varbit_id: name}
        dumps_path = Path(dumps_path)
        for filename, target in [("varp.sym", self.varp_names),
                                 ("varbit.sym", self.varbit_names)]:
            p = dumps_path / "symbols" / filename
            if not p.exists():
                logger.debug(f"Sym file not found: {p}")
                continue
            with open(p, encoding="utf-8") as f:
                for line in f:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) >= 2:
                        target[int(parts[0])] = parts[1]
                        if filename == "varp.sym" and len(parts) > 2 and parts[2] == "long":
                            self.long_varps.add(int(parts[0]))
            logger.info(f"VarbitStore: loaded {len(target)} names from {filename}")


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
        return (varp_val >> start_bit) & _BIT_MASKS[bits]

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
