# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crystalline Bear."""
template = "melee"
npc_ids = [9032]
max_hit = 28                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 98, "strength": 98, "defence": 98, "hitpoints": 100, "magic": 98, "ranged": 98}   # wiki
bonuses = {"attbns": 54, "strbns": 106, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'That is one big bear.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Crystal orb' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Crystal spike' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Crystalline bowstring' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Raw paddlefish' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Teleport crystal (The Gauntlet)' rarity='Uncommon'
drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Crystal shards (The Gauntlet)'
        {"obj": "obj.gauntlet_generic_component_hm"},   # wiki
    ],
}
