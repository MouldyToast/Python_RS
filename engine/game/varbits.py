"""
OSRS Rev 239 Varbit System — reads varbit defs from cache, sends varps.

Reads varbit definitions from archive 2, group 14 to know which varp
and bits each varbit maps to. Tracks per-player varp state and builds
VARP_SMALL / VARP_LARGE packets.

Architecture:
    VarbitStore      — loads varbit→(varp, startBit, endBit) from cache
    PlayerVarps      — per-player varp state, set/get varbit values
    build_varp_small — wire format for VARP_SMALL (opcode 97, size 3)
    build_varp_large — wire format for VARP_LARGE (opcode 12, size 6)

Source:
    rsprot: VarpSmallEncoder.kt, VarpLargeEncoder.kt
    openrs2: VarbitType.kt
    osrs-dumps: config/dump.varbit

Usage:
    from engine.game.varbits import VarbitStore, PlayerVarps

    store = VarbitStore(cache)
    pv = PlayerVarps(store)
    pv.set_varbit(4609, 1)        # side_transparency = 1
    pv.set_varbit(4608, 1)        # chatbox_transparency = 1
    packets = pv.flush_changed()   # returns list of (ServerProt, payload, desc)

Known varbits:
    4607  resizable_stone_arrangement  varp=1055 bit 8
    4608  chatbox_transparency         varp=1055 bit 9
    4609  side_transparency            varp=1055 bit 10
"""

import struct
import logging
from pathlib import Path

logger = logging.getLogger("rsprox.varbits")


# ---------------------------------------------------------------------------
# VarbitStore — load varbit definitions from the OSRS cache
# ---------------------------------------------------------------------------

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
        """Load human-readable names from osrs-dumps sym files."""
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


class _OrderedDirty(dict):
    """Insertion-ordered dirty set (dict keyed by varp_id).  Keeps the
    author's set order as the wire order — sorting by varp ID broke
    capture-faithful varp sequences (e.g. sidepanel boat_type 5117
    flushing before 5118/5119 on disembark, firing CS2 vartransmit
    hooks against a null dbrow).  .add() kept for the force-send call
    sites (gameframe, commands, movement, prayer, login)."""

    def add(self, varp_id):
        self[varp_id] = None


class PlayerVarps:
    """Per-player varp state with varbit read/write and dirty tracking.

    Usage:
        pv = PlayerVarps(varbit_store)
        pv.set_varbit(4609, 1)
        for prot, payload, desc in pv.flush_changed():
            send(prot, payload, desc)
    """

    def __init__(self, varbit_store: VarbitStore):
        self.store = varbit_store
        self.varps = {}         # {varp_id: int} — current values
        self.dirty = _OrderedDirty()  # {varp_id} — changed since last flush, in set order

    def get_varp(self, varp_id: int) -> int:
        return self.varps.get(varp_id, 0)

    def set_varp(self, varp_id: int, value: int):
        value = _to_i32(value)
        old = self.varps.get(varp_id, 0)
        if old != value:
            self.varps[varp_id] = value
            self.dirty.add(varp_id)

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
        new_varp = _to_i32((old_varp & ~mask) | ((value & _BIT_MASKS[bits]) << start_bit))
        if old_varp != new_varp:
            self.varps[varp_id] = new_varp
            self.dirty.add(varp_id)

    def reset(self):
        """Clear all varps (matches VARP_RESET)."""
        self.varps.clear()
        self.dirty.clear()

    def flush_changed(self):
        """Build packets for all dirty varps and clear dirty set.

        Returns list of (ServerProt_tuple, payload_bytes, description_str).
        Uses VARP_SMALL for values that fit in a signed byte (-128..127),
        VARP_LARGE otherwise.
        """
        from net.packet_framing import JagBuf
        from net.protocol_defs_r239 import ServerProt

        packets = []
        # Insertion order, NOT sorted — wire order must match the
        # order the content code set the varps in (capture order).
        for varp_id in list(self.dirty):
            value = self.varps.get(varp_id, 0)
            name = self._varp_name(varp_id)

            if -128 <= value <= 127:
                # VARP_SMALL: p1Alt1(value) + p2Alt3(id)
                buf = JagBuf(capacity=3)
                buf.p1_alt1(value)
                buf.p2_alt3(varp_id)
                packets.append((
                    ServerProt.VARP_SMALL,
                    buf.to_bytes(),
                    f"VARP_SMALL({varp_id}={value} {name})",
                ))
            else:
                # VARP_LARGE: p2Alt2(id) + p4Alt1(value)
                buf = JagBuf(capacity=6)
                buf.p2_alt2(varp_id)
                buf.p4_alt1(value)
                packets.append((
                    ServerProt.VARP_LARGE,
                    buf.to_bytes(),
                    f"VARP_LARGE({varp_id}=0x{value & 0xFFFFFFFF:x} {name})",
                ))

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
