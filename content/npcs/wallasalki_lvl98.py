# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wallasalki — spell caster."""
template = "spell_caster"
npc_ids = [5938]
spell = "fire_wave"          # inferred: wiki max_hit=30        VERIFY
max_hit = 30                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'magic'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 80, "hitpoints": 120, "magic": 100, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 150, "dcrush": 175, "dmagic": 250, "dlight": -10, "dstandard": -10, "dheavy": -10}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 2.5   # wiki
examine = 'A fearsome magical water creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2365    # wallasalki_attack
block_anim = 2366     # wallasalki_defend
death_anim = 2367     # wallasalki_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.dagganoth_mage_gloves", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_mage_feet", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.mindrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.chaosrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": "1..5"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 10, "count": 9, "noted": True},   # wiki
            {"obj": "obj.dagganoth_mage_leg_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_mage_body_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_mage_head_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.raw_herring", "weight": 2, "count": "1..2"},   # wiki
            {"obj": "obj.raw_mackerel", "weight": 3, "count": "1..2"},   # wiki
            {"obj": "obj.raw_tuna", "weight": 2, "count": "1..2"},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "rareSeed", "weight": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}
