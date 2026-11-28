# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Grimy Lizard."""
template = "melee"
npc_ids = [13029, 14430]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 65, "strength": 25, "defence": 10, "hitpoints": 75, "magic": 25, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 35, "dslash": 15, "dcrush": 50, "dmagic": 50, "dlight": 35, "dstandard": 35, "dheavy": 35}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 75.0, "category": 'Lizard', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 3}   # wiki — poisons the player on hit
examine = 'An ecosystem of a creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11045   # grimy_lizard_melee
block_anim = 11044    # grimy_lizard_ready (idle fallback)
death_anim = 11046    # grimy_lizard_death
death_anim_ticks = 8
attack_sounds = ['synth_7916', 'synth_7929']
death_sounds = ['synth_7910', 'synth_7921', 'synth_7920', 'synth_7922']

# drops VERIFY (scraper): clue (medium): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earthrune", "weight": 27, "count": "10..25"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "5..10"},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": "40..60"},   # wiki
            {"obj": "obj.mahogany_seed", "weight": 1, "count": "1..3"},   # wiki
            {"obj": "obj.teak_seed", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.earth_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.water_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.hunting_fish_special", "weight": 19, "count": 1},   # wiki
            {"obj": "obj.oak_roots", "weight": 13, "count": "1..3"},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "usefulHerb", "weight": 1},   # wiki
            {"shared": "rareSeed", "weight": 5},   # wiki
            {"shared": "seed", "weight": 33},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_light", "num": 1, "den": 512},   # wiki
        ],
    },
}
