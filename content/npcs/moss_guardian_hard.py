# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Moss Guardian (hard)."""
template = "melee"
npc_ids = [6325]
max_hit = 34                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush, magic melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 165, "strength": 165, "defence": 60, "hitpoints": 240, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 66, "strbns": 62, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 7.5   # wiki
examine = 'Bigger than your average moss giant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4658    # giant_update_moss_attack
block_anim = 4657     # giant_update_moss_defend
death_anim = 4659     # giant_update_moss_death
death_anim_ticks = 7

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
