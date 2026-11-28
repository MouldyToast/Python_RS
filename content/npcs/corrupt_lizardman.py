# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupt Lizardman."""
template = "ranged"
npc_ids = [7997, 8000]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 38, "strength": 38, "defence": 38, "hitpoints": 50, "magic": 1, "ranged": 38}   # wiki
bonuses = {"attbns": 22, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 22, "rngbns": 20, "dstab": -10, "dslash": 25, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Lizardmen', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "Looks like there's something wrong with it."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7192    # shay_lizard_warrior_attack_melee
block_anim = 7194     # shay_lizard_warrior_defend
death_anim = 7196     # shay_lizard_warrior_death
death_anim_ticks = 3
extra_anims = {'shay_lizard_warrior_attack_ranged': 7193}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.xeric_fabric", "count": 3},   # wiki
    ],
}
