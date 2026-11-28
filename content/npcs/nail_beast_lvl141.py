# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nail beast."""
template = "melee"
npc_ids = [2948, 9613]
attack_rate = 8                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 320, "strength": 26, "defence": 40, "hitpoints": 75, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A huge nail beast. Its nails appear very sharp.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5989    # trek_nailbeast_attack
block_anim = 5988     # trek_nailbeast_defend
death_anim = 5990     # trek_nailbeast_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.nail_beast_nail", "count": "2..3"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
