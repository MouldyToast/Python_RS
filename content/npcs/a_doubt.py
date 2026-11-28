# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""A Doubt."""
template = "melee"
npc_ids = [3477]
max_hit = 8                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 72, "strength": 58, "defence": 85, "hitpoints": 59, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 18, "strbns": 16, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "You can't escape your inadequacy!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6310    # dream_razorbeast_attack
block_anim = 6313     # dream_razorbeast_defend
death_anim = 6315     # dream_razorbeast_death
death_anim_ticks = 4
extra_anims = {'dream_razorbeast_spawn': 6314}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
