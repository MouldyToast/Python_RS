# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant crypt rat."""
template = "melee"
npc_ids = [1680, 1681, 1682]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 50, "defence": 65, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Rats', "masters": ['turael', 'spria']}   # wiki
examine = 'A nasty overgrown rodent.'   # wiki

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
    ],
}
