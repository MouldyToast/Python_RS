import random
from collections import defaultdict, deque

from api.combat.combat_commons.combat_effects import stat_drain
from api.combat.hit.player_hit_processor import apply_typeless_hit
from api.stats.stats import STAT_AGILITY, STAT_DEFENCE
from content.bosses.toa import crondis_container, toa_scaling


HAZARD_WINDOW = 50


class CrondisHazards:
    def __init__(self, raid_level):
        self.multiplier = toa_scaling.get_party_damage_multiplier(raid_level)
        self.ready_at = {}
        self.history = defaultdict(deque)

    def forget(self, player):
        self.ready_at.pop(player.combat.identity, None)
        self.history.pop(player.combat.identity, None)

    def clear(self):
        self.ready_at.clear()
        self.history.clear()

    def _recent(self, identity, tick):
        history = self.history[identity]
        while history and history[0] <= tick - HAZARD_WINDOW:
            history.popleft()
        return history

    def recent_hits(self, player, tick):
        return len(self._recent(player.combat.identity, tick))

    def hit(self, player, tick, *, base, cooldown):
        identity = player.combat.identity
        if tick < self.ready_at.get(identity, 0):
            return
        self.ready_at[identity] = tick + cooldown
        self._recent(identity, tick).append(tick)
        crondis_container.spill(player)
        minimum = toa_scaling.get_max_hit(base, self.multiplier)
        apply_typeless_hit(player, random.randint(minimum, minimum + 8))
        stat_drain(player, (STAT_DEFENCE,), 6)
        stat_drain(player, (STAT_AGILITY,), 3)
