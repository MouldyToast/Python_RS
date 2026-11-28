# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crystalline Dark Beast."""
template = "ranged"
npc_ids = [9034]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 28                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 98, "strength": 98, "defence": 98, "hitpoints": 100, "magic": 98, "ranged": 98}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 54, "rngbns": 106, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "It doesn't look so dark with all those crystals."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2731    # dark_beast_update_attack
block_anim = 2732     # dark_beast_update_defend
death_anim = 2733     # dark_beast_update_death
death_anim_ticks = 7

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
