# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""King Sand Crab."""
template = "melee"
npc_ids = [7266]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 15)   # wiki
stats = {"attack": 50, "strength": 50, "defence": 100, "hitpoints": 200, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 200.0, "category": 'Crabs', "masters": ['mazchna', 'vannaka', 'chaeldar']}   # wiki
examine = 'No one likes crabs...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1312    # horror_crab_attack
block_anim = 1313     # horror_crab_defend
extra_anims = {'horror_crab_pincer_attack': 2368}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_platebody", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_claws", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_platebody", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_gloves", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_feet", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_warhammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_longsword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "1..40"},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "1..40"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "1..140"},   # wiki
            {"obj": "obj.raw_lobster", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.raw_bass", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.tinderbox", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_leg_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_head_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_melee_body_part", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 8},   # wiki
            {"shared": "rareSeed", "weight": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}
