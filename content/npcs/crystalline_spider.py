# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crystalline Spider."""
template = "melee"
npc_ids = [9027]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 32, "strength": 26, "defence": 4, "hitpoints": 12, "magic": 4, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'It must spin some pretty webs.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8339    # sote_gauntlet_spider_attack_melee
block_anim = 8340     # sote_gauntlet_spider_idle (idle fallback)
death_anim = 8338     # sote_gauntlet_spider_death
death_anim_ticks = 3

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Raw paddlefish' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grym leaf' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Weapon frame' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Teleport crystal (The Gauntlet)' rarity='Uncommon'
drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Crystal shards (The Gauntlet)'
    ],
}
