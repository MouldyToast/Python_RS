# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Minotaur."""
template = "melee"
npc_ids = [2481]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 12, "strength": 10, "defence": 10, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Minotaurs', "masters": ['turael', 'spria']}   # wiki
examine = "He doesn't look very pleased to see you."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4266    # mino_attack
block_anim = 4267     # mino_parry
death_anim = 4265     # mino_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 101,
        "entries": [
            {"obj": "obj.iron_arrow", "weight": 10, "count": "5..14"},   # wiki
            {"obj": "obj.bronze_spear", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.bronze_full_helm", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.bronze_dagger", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mindrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 7},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "5..84"},   # wiki
            {"obj": "obj.cert_copper_ore", "weight": 6, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_tin_ore", "weight": 6, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 15, "noted": True},   # wiki
            {"obj": "obj.cooked_meat", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.sos_half_skull1", "weight": 3, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_minotaur", "num": 1, "den": 50},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 60, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 101, "clue": "easy"},   # wiki
    ],
}
