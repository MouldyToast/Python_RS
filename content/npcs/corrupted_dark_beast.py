# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Dark Beast."""
template = "ranged"
npc_ids = [9048]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 48                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 147, "strength": 147, "defence": 98, "hitpoints": 100, "magic": 98, "ranged": 147}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 81, "rngbns": 132, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "It doesn't look so dark with all those crystals."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2731    # dark_beast_update_attack
block_anim = 2732     # dark_beast_update_defend
death_anim = 2733     # dark_beast_update_death
death_anim_ticks = 7

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted bowstring' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted orb' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted spike' rarity='Varies'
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
