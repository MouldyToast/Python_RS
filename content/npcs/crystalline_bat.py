# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crystalline Bat."""
template = "melee"
npc_ids = [9028]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 24, "strength": 68, "defence": 2, "hitpoints": 14, "magic": 2, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "They'll be gone when the morning comes."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4915    # bat_rework_attack
block_anim = 4916     # bat_rework_defend
death_anim = 4917     # bat_rework_death
death_anim_ticks = 4
extra_anims = {'bat_rework_death_small': 4918}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Raw paddlefish' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grym leaf' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Weapon frame' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Teleport crystal (The Gauntlet)' rarity='Uncommon'
drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Crystal shards (The Gauntlet)'
    ],
}
