# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lizard."""
template = "melee"
npc_ids = [458]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 38, "strength": 36, "defence": 35, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 15, "dcrush": 15, "dmagic": 0, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Lizards', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Run away, it's massive!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2776    # slayer_lizard_attack
block_anim = 2777     # slayer_lizard_defend
death_anim = 2778     # slayer_lizard_death
death_anim_ticks = 1

# drops VERIFY (scraper): main weights sum 147 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 147,
        "entries": [
            {"obj": "obj.firerune", "weight": 30, "count": 5},   # wiki
            {"obj": "obj.firerune", "weight": 14, "count": 42},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.coal", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.copper_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 22, "count": 1},   # wiki
            {"obj": "obj.silver_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.silver_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.kebab", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.water_skin0", "weight": 13, "count": 2},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "seed", "weight": 9},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_light", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_desert_lizard_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
