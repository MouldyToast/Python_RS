# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mogre."""
template = "melee"
npc_ids = [2592]
max_hit = 8                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 58, "strength": 55, "defence": 48, "hitpoints": 48, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 22, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 48.0, "category": 'Mogres, Ogres', "masters": ['mazchna', 'vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An angry Ogre in a funny hat.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 359     # ogre_attack
block_anim = 360      # ogre_block
death_anim = 361      # ogre_death
death_anim_ticks = 3
extra_anims = {'ogre_fake_death': 2090, 'ogre_breath': 2101}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.waterrune", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 7},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 14},   # wiki
            {"obj": "obj.raw_swordfish", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.raw_tuna", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.raw_pike", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.raw_salmon", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.raw_herring", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.raw_sardine", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.raw_shark", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 30, "count": 5},   # wiki
            {"obj": "obj.fishing_bait", "weight": 10, "count": 15},   # wiki
            {"obj": "obj.mudskipper_hat", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.oystershell", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mudskipper_flippers", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.staff_of_water", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fishbowl_water", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_mogre_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
