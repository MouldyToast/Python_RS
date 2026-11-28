# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lizardman shaman."""
template = "ranged"
npc_ids = [7573, 7574]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 195, "strength": 195, "defence": 315, "hitpoints": 285, "magic": 195, "ranged": 195}   # wiki
bonuses = {"attbns": 58, "strbns": 52, "amagic": 0, "mbns": 0, "arange": 56, "rngbns": 49, "dstab": 102, "dslash": 160, "dcrush": 150, "dmagic": 160, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Lizardmen', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 12}   # wiki — poisons the player on hit
xp_bonus = 27.5   # wiki
examine = 'A mystic from a race created during the darker days of Kourend.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7192    # shay_lizard_warrior_attack_melee
block_anim = 7194     # shay_lizard_warrior_defend
death_anim = 7196     # shay_lizard_warrior_death
death_anim_ticks = 3
extra_anims = {'shay_lizard_warrior_attack_ranged': 7193}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.raids_seed_buchuleaf", "count": "5..10"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_seed_golpar", "count": "5..10"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_seed_noxifer", "count": "5..10"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 400,
        "entries": [
            {"obj": "obj.dorgesh_construction_bone", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        ],
    },
}
