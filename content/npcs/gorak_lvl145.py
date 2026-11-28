# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gorak."""
template = "melee"
npc_ids = [1834]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 130, "defence": 131, "hitpoints": 112, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Gorak by name, Gorak by nature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4300    # gorak_attack
block_anim = 4301     # gorak_defend
death_anim = 4302     # gorak_death
death_anim_ticks = 3

# drops VERIFY (scraper): shared gem: unparseable access rate '1'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        # VERIFY: weights sum 129 > scraper total 128 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 129,
        "entries": [
            {"obj": "obj.fairytale2_gorak_claws", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_halberd", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bronze_dagger_p+", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_thrownaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_thrownaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_plateskirt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 27},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 97},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 104},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 132},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 286},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 475},   # wiki
            {"obj": "obj.mithril_arrow_p++", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.ring_of_life", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 16},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.fairytale2_gorak_claws", "num": 1, "den": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
