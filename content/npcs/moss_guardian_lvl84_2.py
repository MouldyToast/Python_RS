# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Moss Guardian."""
template = "melee"
npc_ids = [891]
max_hit = 14                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush, magical melee'        # wiki
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 60, "defence": 60, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 66, "strbns": 62, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0}   # wiki
xp_bonus = -97.5   # wiki
examine = 'Bigger than your average moss giant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4658    # giant_update_moss_attack
block_anim = 4657     # giant_update_moss_defend
death_anim = 4659     # giant_update_moss_death
death_anim_ticks = 7

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
        {"obj": "obj.roving_old_consecration_seed"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
