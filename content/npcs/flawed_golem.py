# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Flawed Golem."""
template = "melee"
npc_ids = [10695]
max_hit = 3                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 7, "strength": 12, "defence": 6, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 0, "dmagic": 2, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = 'How long has it dwelled down here?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8942    # ancient_guardian_attack_melee
block_anim = 8941     # ancient_guardian_idle (idle fallback)
death_anim = 8943     # ancient_guardian_death
death_anim_ticks = 7
extra_anims = {'ancient_guardian_attack_melee_variation': 8946}   # db — review for spec use

# drops VERIFY (scraper): clue (beginner): unparseable rarity 'Rare'
drops = {
    "main": {
        "total": 52,
        "entries": [
            {"obj": "obj.clay", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.clay", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.clay", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.cert_blankrune", "weight": 12, "count": "1..3", "noted": True},   # wiki
            {"obj": "obj.cert_blankrune", "weight": 9, "count": "2..4", "noted": True},   # wiki
            {"obj": "obj.tin_ore", "weight": 6, "count": "1..2"},   # wiki
            {"obj": "obj.copper_ore", "weight": 6, "count": "1..2"},   # wiki
            {"obj": "obj.uncut_sapphire", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.uncut_emerald", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.camdozaal_barronite_shard", "num": 1, "den": 16, "count": "6..12"},   # wiki
        {"obj": "obj.barronite_mace_3", "num": 1, "den": 800},   # wiki
    ],
}
