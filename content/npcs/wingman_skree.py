# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wingman Skree — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [3163]
spell = "fire_blast"          # inferred: wiki max_hit=16        VERIFY
max_hit = 16                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 80, "strength": 50, "defence": 160, "hitpoints": 121, "magic": 150, "ranged": 100}   # wiki
bonuses = {"attbns": 45, "strbns": 25, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 124.0, "category": 'Aviansie', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Graceful, bird-like creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6956    # godwars_armadyl_spear_attack
block_anim = 6958     # godwars_armadyl_defend
death_anim = 6959     # godwars_armadyl_death
death_anim_ticks = 6
extra_anims = {'godwars_armadyl_cannon_attack': 6955, 'godwars_armadyl_sword_attack': 6957, 'godwars_armadyl_spear_travel_spotanim': 6960, 'godwars_armadyl_axe_travel_spotanim': 6961, 'godwars_armadyl_bolt_attack_spotanim': 6962, 'godwars_armadyl_bolt_attack_projanim': 6963, 'godwars_armadyl_bolt_hit_spotanim': 6964, 'godwars_armadyl_avatar_defend': 6978, 'godwars_armadyl_avatar_death': 6979, 'godwars_armadyl_avatar_wind_attack': 6980, 'godwars_armadyl_avatar_claw_attack': 6981}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.feather", "count": "1..11"},   # wiki
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.steel_arrow", "weight": 7, "count": "91..101"},   # wiki
            {"obj": "obj.steel_dart", "weight": 8, "count": "91..101"},   # wiki
            {"obj": "obj.smokerune", "weight": 8, "count": "10..15"},   # wiki
            {"obj": "obj.mantaray", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.potato_mushroom+onion", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 70, "count": "1000..1100"},   # wiki
            {"obj": "obj.cert_crushed_bird_nest", "weight": 8, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_kwuarm", "weight": 8, "count": 1, "noted": True},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.armadyl_helmet", "num": 1, "den": 16129},   # wiki
            {"obj": "obj.armadyl_chestplate", "num": 1, "den": 16129},   # wiki
            {"obj": "obj.armadyl_skirt", "num": 1, "den": 16129},   # wiki
            {"obj": "obj.coins", "num": 124, "den": 16129, "count": "1000..1100"},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.coins", "num": 9, "den": 1524, "count": "1000..1100"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.nex_frozen_key_armadyl", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
