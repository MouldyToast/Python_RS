# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Blessed giant rat."""
template = "melee"
npc_ids = [4534, 4535]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 300                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 5, "strength": 1, "defence": 1, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": -24, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -24, "dslash": -24, "dcrush": -24, "dmagic": -24, "dlight": -24, "dstandard": -24, "dheavy": -24}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 30.0, "category": 'Rats', "masters": ['turael', 'spria']}   # wiki
examine = 'Some oversized vermin, blessed by Zamorak.'   # wiki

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
