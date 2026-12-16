"""Apply the three independent stat values from an existing JSON segment."""
from api.account.character.character_data import CharacterStatData
from api.player.player import Player
from api.stats.stats import NUM_STATS


class CharacterStatApplier:
    def apply(self, player: Player, data: CharacterStatData) -> None:
        stats = player.stat_map
        stats.clear()
        for row in data.rows:
            stats.set_current_level(row.stat, row.vis_level)
            stats.set_base_level(row.stat, row.base_level)
            if row.fine_xp > stats.MAX_FINE_XP:
                # Earlier Python saves allowed XP above the award cap. Keep
                # the exact stored amount across login and the next save.
                stats[row.stat][1] = row.fine_xp
            else:
                stats.set_fine_xp(row.stat, row.fine_xp)
        # Older saves may predate one or more of the current client slots.
        for stat in range(NUM_STATS):
            if stat not in stats:
                stats.set_current_level(stat, 1)
