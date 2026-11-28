# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Guard."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2317]
max_hit = 3                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 22, "strength": 16, "defence": 22, "hitpoints": 26, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": -4, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 15, "dcrush": 19, "dmagic": -3, "dlight": 12, "dstandard": 12, "dheavy": 12}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 26.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'He keeps order in the city.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6001    # dorgesh_goblin_unarmed_attack
block_anim = 6002     # dorgesh_goblin_unarmed_defend
death_anim = 6003     # dorgesh_goblin_death
death_anim_ticks = 4
extra_anims = {'dorgesh_goblin_walk_spear': 6005, 'dorgesh_goblin_ready_spear': 6006, 'dorgesh_goblin_club_attack': 6007, 'dorgesh_goblin_spear_block': 6008}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 148 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 148,
        "entries": [
            {"obj": "obj.cave_goblin_bone_club", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.cave_goblin_bone_spear", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.iron_chainbody", "weight": 20, "count": 1},   # wiki
            {"nothing": True, "weight": 28},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 12},   # wiki
            {"obj": "obj.oil_lantern_unlit", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.tinderbox", "weight": 20, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_cave_goblin_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_goblin", "num": 1, "den": 5000},   # wiki
    ],
}
