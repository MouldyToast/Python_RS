# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant frog."""
template = "melee"
npc_ids = [8700]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 10, "strength": 8, "defence": 6, "hitpoints": 23, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "It didn't get that big eating flies."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1793    # giant_frog_attack
block_anim = 1794     # giant_frog_block
death_anim = 1795     # giant_frog_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 64, "clue": "beginner"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
