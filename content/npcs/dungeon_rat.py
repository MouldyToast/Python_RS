# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dungeon rat."""
template = "melee"
npc_ids = [2865, 2866, 2867, 3607, 3608, 3609]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 10, "defence": 10, "hitpoints": 12, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 12.0, "category": 'Rats', "masters": ['turael', 'spria']}   # wiki
examine = 'Overgrown vermin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4933    # giant_rat_update_attack
block_anim = 4934     # giant_rat_update_defend
death_anim = 4935     # giant_rat_update_death
death_anim_ticks = 5
extra_anims = {'giant_rat_update_death_fast': 8334}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_rat_meat"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 128, "clue": "beginner"},   # wiki
    ],
}
