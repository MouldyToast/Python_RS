# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant hellhound — spell caster."""
template = "spell_caster"
npc_ids = [7935]
spell = "water_blast"          # inferred: wiki max_hit=14        VERIFY
max_hit = 14                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab, ranged, magic'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 76, "strength": 80, "defence": 80, "hitpoints": 80, "magic": 104, "ranged": 80}   # wiki
bonuses = {"attbns": 38, "strbns": 40, "amagic": 30, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 98, "dslash": 140, "dcrush": 142, "dmagic": 62, "dlight": 110, "dstandard": 140, "dheavy": 140}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 86.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'The ghost of a hellhound slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use
