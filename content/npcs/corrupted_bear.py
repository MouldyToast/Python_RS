# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Bear."""
template = "melee"
npc_ids = [9046]
max_hit = 48                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 147, "strength": 147, "defence": 98, "hitpoints": 100, "magic": 98, "ranged": 147}   # wiki
bonuses = {"attbns": 81, "strbns": 132, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 12.5   # wiki
examine = 'That is one big bear.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted spike' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted bowstring' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted orb' rarity='Varies'
drops = {
    "always": [
        {"obj": "obj.gauntlet_crystal_shard_hm", "count": "30..60"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Weapon frame (corrupted)'
    ],
    "main": {
        "total": 18,
        "entries": [
            {"nothing": True, "weight": 3},   # wiki
            {"obj": "obj.gauntlet_crystal_shard_hm", "weight": 9, "count": "10..21"},   # wiki
            {"obj": "obj.gauntlet_raw_food", "weight": 3, "count": "3..5"},   # wiki
            # {"weight": 2, "count": 1},  # VERIFY unresolved: wiki name 'Grym leaf (corrupted)'
            {"obj": "obj.gauntlet_teleport_crystal_hm", "weight": 1, "count": 1},   # wiki
        ],
    },
}
