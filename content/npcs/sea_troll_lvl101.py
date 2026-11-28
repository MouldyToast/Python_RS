# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sea troll."""
template = "melee"
npc_ids = [4311]
max_hit = 10                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 15)   # wiki
stats = {"attack": 90, "strength": 90, "defence": 90, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -90.0   # wiki
examine = 'An aquatic troll.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3985    # swan_seatroll_attack
block_anim = 3986     # swan_seatroll_block
death_anim = 3988     # swan_seatroll_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
