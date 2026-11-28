# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Terror dog."""
template = "melee"
npc_ids = [6473]
max_hit = 15                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 110, "strength": 104, "defence": 78, "hitpoints": 87, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 87.0, "category": 'Terror Dogs', "masters": ['vannaka']}   # wiki
examine = 'A terrifying dog beast.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5624    # lotr_terror_dog_attack
block_anim = 5626     # lotr_terror_dog_defend
death_anim = 5627     # lotr_terror_dog_death
death_anim_ticks = 4
extra_anims = {'lotr_terror_dog_attack_large': 5625, 'lotr_terror_dog_death_large': 5628, 'lotr_terror_dog_burst_spot': 5630}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.granite_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 8, "count": 75},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 37},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 132},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 11},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 440},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bass", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
