"""
Player Registry — shared global state for multi-player PLAYER_INFO encoding.

Port of rsprot's GlobalLowResolutionPositionRepository + the per-observer
high/low-res tracking from PlayerInfo.kt.

Architecture
============
One PlayerRegistry lives on GameServer, shared across all observers. Each
tick the server calls:

  1. registry.update_position(idx, level, x, z)  for every logged-in player
  2. registry.prepare()                           once, computes low-res deltas
  3. ... each observer's PlayerInfoState.encode_tick() reads the registry ...
  4. registry.post_update()                       once, rolls current→previous

The 18-bit packed low-res position format (rsprot LowResolutionPosition):
  bits  0-7 : z >> 13
  bits  8-15: x >> 13
  bits 16-17: level
"""

import logging

logger = logging.getLogger("rsprox.playerregistry")

PROTOCOL_CAPACITY = 2048

# Low-res movement opcodes: same delta→direction table as the high-res
# walk direction, used by the low-res coordinate update protocol.
# Source: rsprot CellOpcodes.kt singleCellMovementOpcode
_WALK_DIR = {
    (-1, -1): 0, (0, -1): 1, (1, -1): 2,
    (-1,  0): 3,              (1,  0): 4,
    (-1,  1): 5, (0,  1): 6, (1,  1): 7,
}


class PlayerRegistry:
    """Global low-resolution position repository + active player lookup.

    rsprot equivalent: GlobalLowResolutionPositionRepository (positions) +
    PlayerInfoRepository (info lookup by index).
    """

    def __init__(self, *, huffman=None):
        self.huffman = huffman
        # index → PlayerInfoState (set by GameServer.add_player / disconnect)
        self.infos = {}
        self._allocations = [0] * PROTOCOL_CAPACITY

        # Low-res position tracking (18-bit packed ints).
        # Two arrays: previous cycle and current cycle.
        self._cur = [0] * PROTOCOL_CAPACITY
        self._prev = [0] * PROTOCOL_CAPACITY

        # Pre-computed low-res delta buffers: index → (bit_count, bits) or None.
        # These encode the packed-int delta a low-res observer needs to write
        # for a slot whose low-res coordinate changed this tick.
        self._low_res_bufs = [None] * PROTOCOL_CAPACITY

    # ------------------------------------------------------------------
    # Per-tick lifecycle (called by GameServer._tick_loop)
    # ------------------------------------------------------------------

    def update_position(self, index, level, x, z):
        """Update current-cycle low-res position for player `index`."""
        packed = (z >> 13) & 0xFF | (((x >> 13) & 0xFF) << 8) | ((level & 0x3) << 16)
        self._cur[index] = packed

    def prepare(self):
        """Called once per tick, BEFORE any encode_tick().

        Zeros unused slots and pre-computes low-res delta buffers for
        every slot. rsprot does this in PlayerInfoProtocol.prepare().
        """
        for i in range(1, PROTOCOL_CAPACITY):
            if i not in self.infos:
                self._cur[i] = 0
            self._low_res_bufs[i] = self._calc_low_res_buf(i)

    def post_update(self):
        """Called once per tick, AFTER all encode_tick()s.

        Rolls current positions into previous for the next cycle's
        delta computation. rsprot: postUpdate().
        """
        self._prev[:] = self._cur[:]

    # ------------------------------------------------------------------
    # Queries (used by PlayerInfoState during encode_tick)
    # ------------------------------------------------------------------

    def get_low_res_packed(self, index):
        """Current 18-bit packed low-res position for the GPI init block."""
        return self._cur[index]

    def get_low_res_buf(self, index):
        """Pre-computed low-res delta buffer: (bit_count, bits) or None."""
        return self._low_res_bufs[index]

    def get_info(self, index):
        """Look up another player's PlayerInfoState, or None."""
        return self.infos.get(index)

    # ------------------------------------------------------------------
    # Registration (called by GameServer.add_player / disconnect)
    # ------------------------------------------------------------------

    def allocation(self, index):
        """Per-slot generation, independent of username and observer timing."""
        return self._allocations[index]

    def register(self, index, info_state):
        if self.infos.get(index) is not info_state:
            self._allocations[index] += 1
        self.infos[index] = info_state

    def unregister(self, index):
        self.infos.pop(index, None)
        self._cur[index] = 0

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _calc_low_res_buf(self, index):
        """Compute the low-res coordinate delta for this tick.

        Returns (bit_count, bits_value) or None if no change.
        Source: rsprot GlobalLowResolutionPositionRepository.calculateLowResolutionBuffer.
        """
        old_packed = self._prev[index]
        cur_packed = self._cur[index]
        if old_packed == cur_packed:
            return None

        old_x = (old_packed >> 8) & 0xFF
        old_z = old_packed & 0xFF
        old_lvl = (old_packed >> 16) & 0x3
        cur_x = (cur_packed >> 8) & 0xFF
        cur_z = cur_packed & 0xFF
        cur_lvl = (cur_packed >> 16) & 0x3

        dx = cur_x - old_x
        dz = cur_z - old_z
        dl = cur_lvl - old_lvl

        if dx == 0 and dz == 0:
            # Level change only: 2-bit opcode(1) + 2-bit level = 4 bits
            bits = (1 << 2) | (dl & 0x3)
            return (4, bits)
        elif -1 <= dx <= 1 and -1 <= dz <= 1:
            # Adjacent cell: 2-bit opcode(2) + 2-bit level + 3-bit direction = 7 bits
            d = _WALK_DIR.get((dx, dz), 0)
            bits = (2 << 5) | ((dl & 0x3) << 3) | d
            return (7, bits)
        else:
            # Far: 2-bit opcode(3) + 2-bit level + 8-bit dx + 8-bit dz = 20 bits
            bits = (3 << 18) | ((dl & 0x3) << 16) | ((dx & 0xFF) << 8) | (dz & 0xFF)
            return (20, bits)
