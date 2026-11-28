# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Judge of Yama — spell caster."""
template = "spell_caster"
npc_ids = [14180]
spell = "fire_wave"          # inferred: cb=168        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'magic'        # wiki
# max_hit above is first of wiki "18 (aoe), 29 (fire surge)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 15)   # wiki
stats = {"attack": 200, "strength": 200, "defence": 150, "hitpoints": 400, "magic": 250, "ranged": 200}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 50, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'In the name of Yama, you will be judged.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4678    # demon_update_attack
block_anim = 4676     # demon_update_defend
death_anim = 4677     # demon_update_death
death_anim_ticks = 6
extra_anims = {'demon_update_fireball_spotanim': 4631, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use
