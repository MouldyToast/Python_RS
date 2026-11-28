# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice troll female."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [5830]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 80, "strength": 80, "defence": 40, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 60, "dcrush": 30, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 84.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'An ice troll with a bag of rocks.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_full_helm", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.steel_platebody", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.mithril_warhammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.granite_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "8..14"},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "12..36"},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": "4..12"},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": "4..8"},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 200},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 10, "count": "2..8", "noted": True},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 10, "count": "3..9", "noted": True},   # wiki
            {"obj": "obj.cert_ball_of_wool", "weight": 10, "count": "18..42", "noted": True},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.cert_arctic_pine_log", "num": 1, "den": 14, "count": "2..4", "noted": True},   # wiki
        {"obj": "obj.arceuus_corpse_troll", "num": 1, "den": 20},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
