# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal walker."""
template = "melee"
npc_ids = [2586]
max_hit = 13                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
respawn = 5                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 5, "strength": 100, "defence": 95, "hitpoints": 95, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 5, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 75, "dslash": 75, "dcrush": 10, "dmagic": 75, "dlight": 75, "dstandard": 75, "dheavy": 75}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -75.0   # wiki
examine = 'Apparently walks the Abyss.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2192    # abyssal_walker_attack
block_anim = 2193     # abyssal_walker_defend
death_anim = 2194     # abyssal_walker_death
death_anim_ticks = 1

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
        {"obj": "obj.arceuus_corpse_abyssal", "num": 1, "den": 40},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 256, "clue": "medium"},   # wiki
    ],
}
