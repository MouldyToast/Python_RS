# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lizardman."""
template = "ranged"
npc_ids = [6916, 6917, 8563]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, ranged'        # wiki
respawn = 12                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 53, "strength": 53, "defence": 52, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 28, "strbns": 25, "amagic": 0, "mbns": 0, "arange": 28, "rngbns": 25, "dstab": -20, "dslash": 20, "dcrush": 5, "dmagic": 0, "dlight": -10, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Lizardmen', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 3}   # wiki — poisons the player on hit
examine = "'''Normal:''' From a race created during the darker days of Kourend.<br/>'''Battlefront:''' Scaly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7192    # shay_lizard_warrior_attack_melee
block_anim = 7194     # shay_lizard_warrior_defend
death_anim = 7196     # shay_lizard_warrior_death
death_anim_ticks = 3
extra_anims = {'shay_lizard_warrior_attack_ranged': 7193}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 78,
        "entries": [
            {"obj": "obj.lizardman_fang", "weight": 14, "count": 1},   # wiki
            {"obj": "obj.xeric_fabric", "weight": 8, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.xeric_talisman_empty", "num": 1, "den": 250},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
