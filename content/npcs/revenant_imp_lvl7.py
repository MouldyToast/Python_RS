# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant imp — spell caster."""
template = "spell_caster"
npc_ids = [7881]
spell = "wind_strike"          # inferred: wiki max_hit=2        VERIFY
max_hit = 2                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab, ranged, magic'        # wiki
respawn = 33                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 5, "strength": 5, "defence": 4, "hitpoints": 10, "magic": 9, "ranged": 5}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 5, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 5, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'The ghost of an imp slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 169     # imp_attack
block_anim = 170      # imp_block
death_anim = 172      # imp_death
death_anim_ticks = 3
extra_anims = {'imp_update_champion_attack': 5285}   # db — review for spec use
