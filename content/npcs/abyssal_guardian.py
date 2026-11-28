# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal guardian."""
template = "melee"
npc_ids = [2585]
max_hit = 11                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab, magic'        # wiki
respawn = 5                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 30, "strength": 90, "defence": 30, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 15, "strbns": 5, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 70, "dcrush": 70, "dmagic": 150, "dlight": 70, "dstandard": 70, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -75.0   # wiki
examine = 'It seems to have eyes in the back of its head...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2187    # abyssal_pyramid_attack
block_anim = 2188     # abyssal_pyramid_defend
death_anim = 2189     # abyssal_pyramid_death
death_anim_ticks = 1
extra_anims = {'abyssal_pyramid_ranged_attack': 2186}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 256,
        "entries": [
            {"obj": "obj.air_talisman", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.water_talisman", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.earth_talisman", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.fire_talisman", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mind_talisman", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.body_talisman", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cosmic_talisman", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.chaos_talisman", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.nature_talisman", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.elemental_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 36, "count": 1, "noted": True},   # wiki
            {"obj": "obj.blankrune_high", "weight": 34, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 4, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 4, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 4, "count": 15, "noted": True},   # wiki
            {"obj": "obj.magic_emerald_necklace", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.rcu_pouch_small", "num": 1, "den": 42},   # wiki
            {"obj": "obj.rcu_pouch_medium", "num": 1, "den": 42},   # wiki
            {"obj": "obj.rcu_pouch_large", "num": 1, "den": 42},   # wiki
            {"obj": "obj.rcu_pouch_giant", "num": 1, "den": 42},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 256, "clue": "medium"},   # wiki
    ],
}
