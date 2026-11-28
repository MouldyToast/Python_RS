# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sulphur Lizard."""
template = "melee"
npc_ids = [8614]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 50, "strength": 45, "defence": 30, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 25, "dcrush": 25, "dmagic": 0, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Lizards', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A cold-blooded creature, partial to warmth.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8283    # sulphur_lizard_melee
block_anim = 8282     # sulphur_lizard_ready (idle fallback)
death_anim = 8284     # sulphur_lizard_death
death_anim_ticks = 8

# drops VERIFY (scraper): main weight rounded: 'Iron ore' 21.5/128 -> 22
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.firerune", "weight": 26, "count": "10..25"},   # wiki
            {"obj": "obj.firerune", "weight": 4, "count": "40..60"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "5..10"},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 22, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 13, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_iron_bar", "weight": 4, "count": "6..10", "noted": True},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 4, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.cert_tin_ore", "weight": 4, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_copper_ore", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 3, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_silver_bar", "weight": 2, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 1, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.hunting_fish_special", "weight": 13, "count": 1},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "seed", "weight": 9},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_light", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}
