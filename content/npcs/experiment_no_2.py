# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Experiment No.2."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [5126]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, ranged'        # wiki
respawn = 10                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 104, "strength": 92, "defence": 90, "hitpoints": 95, "magic": 1, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 45, "dslash": 70, "dcrush": 60, "dmagic": 60, "dlight": 55, "dstandard": 25, "dheavy": 55}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A very odd looking creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6513    # grim_experiment_no2_attack
block_anim = 6515     # grim_experiment_no2_defend
death_anim = 6512     # grim_experiment_no2_death
death_anim_ticks = 8
extra_anims = {'grim_experiment_no2_proj_attack': 6514, 'grim_experiment_no2_head_proj': 6516}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.grim_turnip"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earthrune", "weight": 10, "count": "1..20"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "1..14"},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": "1..15"},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": "1..5"},   # wiki
            {"obj": "obj.unidentified_tarromin", "weight": 27, "count": "1..3"},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": "1..75"},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": "76..100"},   # wiki
            {"obj": "obj.mole_claw", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 42},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_experiment_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}
