# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vespula."""
# classification: wiki attack_style override ('ranged <br/> typeless')
template = "ranged"
npc_ids = [7530, 7531, 7532]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 3                # cache param_14
attack_style = 'ranged <br/> typeless'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 225, "strength": 225, "defence": 132, "hitpoints": 288, "magic": 132, "ranged": 225}   # wiki
bonuses = {"attbns": 0, "strbns": -8, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": -8, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 70, "dlight": 20, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 20}   # wiki — poisons the player on hit
examine = 'Queen of the Abyssal Vespine. Her lifeforce is sustained by her connection to the Abyss.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7450    # vespula_attack_ranged
block_anim = 7451     # vespula_defend
death_anim = 7458     # vespula_death_walking
death_anim_ticks = 2
attack_sounds = ['synth_385']
extra_anims = {'vespula_attack_melee_flying': 7454, 'vespula_attack_ranged_flying': 7455, 'vespula_defend_flying': 7456, 'vespula_death_flying': 7459}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.raids_vespula_book"},   # wiki
        {"obj": "obj.raids_vial_xericaid_strong_4", "count": 2},   # wiki
        {"obj": "obj.raids_vial_revitalisation_strong_4"},   # wiki
        {"obj": "obj.raids_vial_prayer_strong_4"},   # wiki
        {"obj": "obj.raids_vial_overload_strong_4"},   # wiki
    ],
}
