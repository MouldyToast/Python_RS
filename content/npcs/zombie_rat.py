# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie rat."""
template = "melee"
npc_ids = [3969, 3970, 3971]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 2, "strength": 3, "defence": 2, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2.0, "category": 'Rats, Zombies', "masters": ['turael', 'spria']}   # wiki
examine = 'Overgrown undead vermin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4933    # giant_rat_update_attack
block_anim = 4934     # giant_rat_update_defend
death_anim = 4935     # giant_rat_update_death
death_anim_ticks = 5
extra_anims = {'giant_rat_update_death_fast': 8334}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Giant rat bone' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Key (red)'
    ],
}
