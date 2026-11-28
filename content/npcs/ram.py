# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ram."""
template = "melee"
npc_ids = [1261, 1262, 1263, 1264, 1265]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 8, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -15, "strbns": -15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Freshly sheared.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5341    # goat_update_attack
block_anim = 5342     # goat_update_defend
death_anim = 5343     # goat_update_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Ram skull' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
}
