# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Penance Fighter."""
template = "melee"
npc_ids = [5746]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 61, "defence": 62, "hitpoints": 55, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
xp_bonus = -100.0   # wiki
examine = 'What on Gielinor is that?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5097    # barbassault_penance_fighter_attack
block_anim = 5096     # barbassault_penance_fighter_defend
death_anim = 5098     # barbassault_penance_fighter_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.barbassault_egg_03", "count": 2},   # wiki
        {"obj": "obj.barbassault_egg_01", "count": 2},   # wiki
        {"obj": "obj.barbassault_egg_02", "count": 2},   # wiki
    ],
}
