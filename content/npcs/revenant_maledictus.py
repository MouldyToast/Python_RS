# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant maledictus — spell caster."""
template = "spell_caster"
npc_ids = [11246]
spell = "fire_wave"          # inferred: wiki max_hit=30        VERIFY
max_hit = 30                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'ranged, magic'        # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 106, "strength": 126, "defence": 90, "hitpoints": 1250, "magic": 130, "ranged": 130}   # wiki
bonuses = {"attbns": 72, "strbns": 78, "amagic": 60, "mbns": 60, "arange": 265, "rngbns": 60, "dstab": 201, "dslash": 206, "dcrush": 188, "dmagic": 101, "dlight": 231, "dstandard": 231, "dheavy": 231}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 920.0, "category": 'Revenants, Ghosts', "masters": ['Turael', 'Spria', 'Krystilia', 'Mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 65.0   # wiki
examine = 'One ghost to rule them all.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9282    # npc_revenant_superior_attack_dot
block_anim = 9276     # npc_revenant_superior_idle (idle fallback)
death_anim = 9280     # npc_revenant_superior_death
death_anim_ticks = 3
extra_anims = {'npc_revenant_superior_attack_melee': 9277, 'npc_revenant_superior_attack_stun': 9278, 'npc_revenant_superior_attack_heal': 9279, 'npc_revenant_superior_spawn': 9281}   # db — review for spec use
