# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chaos Golem."""
template = "melee"
npc_ids = [10689]
max_hit = 10                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 45, "strength": 55, "defence": 59, "hitpoints": 94, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 35, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 0, "dmagic": 2, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = "This golem looks like it's been touched by chaos."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8942    # ancient_guardian_attack_melee
block_anim = 8941     # ancient_guardian_idle (idle fallback)
death_anim = 8943     # ancient_guardian_death
death_anim_ticks = 7
extra_anims = {'ancient_guardian_attack_melee_variation': 8946}   # db — review for spec use

drops = {
    "main": {
        "total": 52,
        "entries": [
            {"obj": "obj.clay", "weight": 6, "count": "3..4"},   # wiki
            {"obj": "obj.iron_ore", "weight": 6, "count": "3..4"},   # wiki
            {"obj": "obj.silver_ore", "weight": 6, "count": "3..4"},   # wiki
            {"obj": "obj.gold_ore", "weight": 6, "count": "2..3"},   # wiki
            {"obj": "obj.cert_blankrune", "weight": 6, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.uncut_sapphire", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.uncut_emerald", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.uncut_ruby", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.chaos_talisman", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.camdozaal_barronite_shard", "num": 3, "den": 10, "count": "12..24"},   # wiki
        {"obj": "obj.camdozaal_golem_core_chaos", "num": 2, "den": 15},   # wiki
        {"obj": "obj.barronite_mace_3", "num": 1, "den": 150},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100},   # wiki
    ],
}
