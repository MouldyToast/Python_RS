# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mosquito swarm."""
template = "melee"
npc_ids = [6402]
max_hit = 1                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 45)   # wiki
stats = {"attack": 15, "strength": 1, "defence": 45, "hitpoints": 15, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 2, "dslash": 2, "dcrush": 5, "dmagic": 2, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A swarm of five highly agile mosquitoes.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2397    # tbw_mosquito_attack
block_anim = 2399     # tbw_mosquito_defend
death_anim = 2398     # tbw_mosquito_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.mosquito_proboscis", "count": 5},   # cache param_46 (= wiki)
    ],
}
