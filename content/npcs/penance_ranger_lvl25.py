# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Penance Ranger."""
template = "ranged"
npc_ids = [5758]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 27, "strength": 1, "defence": 29, "hitpoints": 28, "magic": 1, "ranged": 24}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
xp_bonus = -100.0   # wiki
examine = 'Shooty-shooty.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5396    # barbassault_penance_ranger_attack
block_anim = 5395     # barbassault_penance_ranger_defend
death_anim = 5397     # barbassault_penance_ranger_death
death_anim_ticks = 3
extra_anims = {'barbassault_penance_ranger_attack_spotanim_travel': 5398, 'barbassault_penance_ranger_attack_spotanim_impact': 5399}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.barbassault_egg_03", "count": 2},   # wiki
        {"obj": "obj.barbassault_egg_01", "count": 2},   # wiki
        {"obj": "obj.barbassault_egg_02", "count": 2},   # wiki
    ],
}
