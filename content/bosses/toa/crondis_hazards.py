import random

from api.combat.combat_commons.combat_effects import stat_drain
from api.combat.hit.player_hit_processor import apply_typeless_hit
from api.stats.stats import STAT_AGILITY, STAT_DEFENCE
from content.bosses.toa import crondis_container, toa_scaling


class CrondisHazards:
    def __init__(self, raid_level):
        self.multiplier = toa_scaling.get_party_damage_multiplier(raid_level)
        self.ready_at = {}

    def forget(self, player):
        self.ready_at.pop(player.username.lower(), None)

    def clear(self):
        self.ready_at.clear()

    def hit(self, player, tick, *, base, cooldown):
        name = player.username.lower()
        if tick < self.ready_at.get(name, 0):
            return
        self.ready_at[name] = tick + cooldown
        crondis_container.spill(player)
        minimum = toa_scaling.get_max_hit(base, self.multiplier)
        apply_typeless_hit(player, random.randint(minimum, minimum + 8))
        stat_drain(player, (STAT_DEFENCE,), 6)
        stat_drain(player, (STAT_AGILITY,), 3)
