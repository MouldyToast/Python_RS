# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bandosian guard."""
template = "melee"
npc_ids = [6588]
max_hit = 13                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 110, "strength": 115, "defence": 80, "hitpoints": 130, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 19, "strbns": 4, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 13, "dmagic": 5, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A follower of Bandos.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.rune_spear", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_thrownaxe", "weight": 3, "count": 6},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 37, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 350},   # wiki
            {"obj": "obj.hammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.feather", "weight": 5, "count": 30},   # wiki
            {"obj": "obj.headless_arrow", "weight": 10, "count": 30},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 1, "count": 5, "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 3, "count": 1},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "gem", "weight": 9},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.armadyl_helmet", "num": 1, "den": 2000000},   # wiki
            {"obj": "obj.bandos_boots", "num": 1, "den": 2000000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
