# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Small Lizard."""
template = "melee"
npc_ids = [462, 463, 12004]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 10, "defence": 10, "hitpoints": 15, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 5, "dcrush": 5, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 15.0, "category": 'Lizards', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A small cold-blooded creature, partial to warmth.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2776    # slayer_lizard_attack
block_anim = 2777     # slayer_lizard_defend
death_anim = 2778     # slayer_lizard_death
death_anim_ticks = 1

# drops VERIFY (scraper): main weights sum 147 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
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
}
