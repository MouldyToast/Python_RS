"""Four byte-aligned PLAYER_INFO_V2 passes and per-observer delivery state."""
from net import player_masks as masks
from net.packet_framing import JagBuf, PROTOCOL_CAPACITY, WAS_STATIONARY


def movement(player):
    """Return the high-resolution movement bit count and packed value."""
    if player.pending_teleport is not None:
        large, dx, dz, level = player.pending_teleport
        width = 14 if large else 5
        mask = (1 << width) - 1
        header = (3 << 3) | (int(large) << 2) | (level & 3)
        return 5 + width * 2, (header << (width * 2)) | ((dx & mask) << width) | (dz & mask)
    if player.pending_run_dir >= 0:
        return 6, (2 << 4) | player.pending_run_dir
    if player.pending_walk_dir >= 0:
        return 5, (1 << 3) | player.pending_walk_dir
    return None


def write_skips(buf, count):
    """One stationary slot followed by count additional slots in the same pass."""
    if count == 0:
        buf.p_bits(3, 0)
    elif count <= 31:
        buf.p_bits(8, (1 << 5) | count)
    elif count <= 255:
        buf.p_bits(11, (2 << 8) | count)
    else:
        buf.p_bits(14, (3 << 11) | count)


def _optional_delta(buf, delta):
    buf.p_bits(1, int(delta is not None))
    if delta is not None:
        buf.p_bits(*delta)


class PlayerFrame:
    """Stage one observer's changes until all four passes and masks succeed."""

    def __init__(self, observer):
        self.observer = observer
        self.registry = observer.registry
        self.high = observer._high_res_set.copy()
        self.synced = observer._appearance_synced.copy()
        self.allocations = observer._observed_allocations.copy()
        self.stationary = bytearray(PROTOCOL_CAPACITY)
        self.blocks = []
        self.chat = []
        self.appearance = observer._cached_appearance

    def encode(self):
        buf = JagBuf(capacity=40000)
        # Freeze both lists before any transitions. A demoted slot cannot be
        # promoted again until the next packet, even after immediate reuse.
        previous = self.observer._high_res_set
        high = sorted(previous)
        low = [i for i in range(1, PROTOCOL_CAPACITY) if i not in previous]
        self._pass(buf, high, False, self._high)
        self._pass(buf, high, True, self._high)
        self._pass(buf, low, True, self._low)
        self._pass(buf, low, False, self._low)

        for player, flags, data in self.blocks:
            masks.write_flags(buf, flags)
            buf.pdata(data)
            if self.observer.browser_chat_updates is not None and flags & masks.EXT_CHAT:
                text, colour, effect, pattern = player.pending_chat
                self.chat.append({
                    "serverId": player.local_index,
                    "allocation": self.registry.allocation(player.local_index) if self.registry else 0,
                    "name": player.username, "text": text,
                    "colorId": colour & 255, "effectId": effect & 255,
                    "pattern": list(masks.chat_pattern(colour, pattern)),
                })
        return buf.to_bytes()

    def _pass(self, buf, indices, stationary, write):
        buf.init_bit_access()
        previous = self.observer.stationary
        skipped = -1
        for index in indices:
            if (previous[index] & WAS_STATIONARY) != stationary:
                continue
            if write(buf, index, skipped):
                skipped = -1
            else:
                skipped += 1
                self.stationary[index] = WAS_STATIONARY
        if skipped >= 0:
            write_skips(buf, skipped)
        buf.finish_bit_access()

    def _high(self, buf, index, skipped):
        if index == self.observer.local_index:
            player = self.observer
            if player.needs_appearance:
                self.appearance = player._build_appearance()
            flags, data = masks.local_update(player, self.appearance)
            move = movement(player)
        else:
            player = self.registry.get_info(index) if self.registry else None
            if (player is None or self.allocations.get(index) != self.registry.allocation(index)
                    or not self.observer._should_add_to_high_res(player)):
                if skipped >= 0:
                    write_skips(buf, skipped)
                buf.p_bits(4, 8)
                _optional_delta(buf, self.registry.get_low_res_buf(index) if self.registry else None)
                self.high.remove(index)
                self.synced.pop(index, None)
                self.allocations.pop(index, None)
                return True
            flags, data = self._remote_masks(player, index)
            move = player._high_res_movement

        if not flags and move is None:
            return False
        if skipped >= 0:
            write_skips(buf, skipped)
        buf.p_bits(2, 2 | int(bool(flags)))
        buf.p_bits(*(move or (2, 0)))
        if flags:
            self.blocks.append((player, flags, data))
        return True

    def _low(self, buf, index, skipped):
        if self.registry is None:
            return False
        player = self.registry.get_info(index)
        delta = self.registry.get_low_res_buf(index)
        if player is None or not self.observer._should_add_to_high_res(player):
            if delta is None:
                return False
            if skipped >= 0:
                write_skips(buf, skipped)
            buf.p_bits(1, 1)
            buf.p_bits(*delta)
            return True

        if skipped >= 0:
            write_skips(buf, skipped)
        buf.p_bits(3, 4)
        _optional_delta(buf, delta)
        buf.p_bits(13, player._cur_x & 0x1fff)
        buf.p_bits(13, player._cur_z & 0x1fff)
        buf.p_bits(1, 1)
        self.high.add(index)
        self.allocations[index] = self.registry.allocation(index)
        self.stationary[index] = WAS_STATIONARY
        self.blocks.append((player, *self._remote_masks(player, index)))
        return True

    def _remote_masks(self, player, index):
        if self.synced.get(index):
            return player._ext_tick_flags, player._ext_tick_data
        flags, data = player._ext_first_add_flags, player._ext_first_add_data
        if not flags:
            flags, data = player._ext_persistent_flags, player._ext_persistent_data
        if flags & masks.EXT_APPEARANCE:
            self.synced[index] = True
        return flags, data

    def commit(self):
        player = self.observer
        player.tick_count += 1
        player._high_res_set = self.high
        player._appearance_synced = self.synced
        player._observed_allocations = self.allocations
        player.stationary = self.stationary
        player._cached_appearance = self.appearance
        if self.chat:
            player.browser_chat_updates[player.tick_count] = self.chat
