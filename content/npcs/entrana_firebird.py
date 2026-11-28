# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Entrana firebird."""
template = "melee"
npc_ids = [4927]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 35                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -31, "strbns": -26, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -26, "dslash": -26, "dcrush": -26, "dmagic": -26, "dlight": -26, "dstandard": -26, "dheavy": -26}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'Probably not a chicken.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6811    # firebird_update_attack
block_anim = 6810     # firebird_update_defend
death_anim = 6812     # firebird_update_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.hot_feather"},   # wiki
    ],
}
