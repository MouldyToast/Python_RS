# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant rat."""
template = "melee"
npc_ids = [3313, 3314, 3315, 9483]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 3, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -100, "dslash": -100, "dcrush": -100, "dmagic": 0, "dlight": -100, "dstandard": -100, "dheavy": -100}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Overgrown vermin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4933    # giant_rat_update_attack
block_anim = 4934     # giant_rat_update_defend
death_anim = 4935     # giant_rat_update_death
death_anim_ticks = 5
extra_anims = {'giant_rat_update_death_fast': 8334}   # db — review for spec use

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Bones (Tutorial Island)'
        # cache param_46=newbiebones not in wiki 100% rows — wiki emitted, VERIFY
    ],
}
