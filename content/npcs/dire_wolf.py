# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dire Wolf."""
template = "ranged"
npc_ids = [13813]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 75, "strength": 75, "defence": 70, "hitpoints": 10, "magic": 1, "ranged": 20}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 500, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Wolves', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'What big teeth you have.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.wolf_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 4,
        "entries": [
            {"obj": "obj.rag_wolf_bone", "weight": 1, "count": 1},   # wiki
        ],
    },
}
