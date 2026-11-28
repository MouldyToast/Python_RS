# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jhallan — spell caster."""
template = "spell_caster"
npc_ids = [12353, 12354]
spell = "fire_wave"          # inferred: wiki max_hit=26        VERIFY
max_hit = 26                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 250, "defence": 83, "hitpoints": 1, "magic": 83, "ranged": 0}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 30, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 200, "dslash": 200, "dcrush": 200, "dmagic": 300, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 62.5   # wiki
examine = "He's not what you'd call attractive."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10143   # mahjarrat_attack_stab02
block_anim = 11412    # mahjarrat_defend_05
extra_anims = {'mahjarrat_attack_melee01': 9868, 'mahjarrat_attack_magic01': 9869, 'mahjarrat_attack_summon01': 9870, 'mahjarrat_attack_melee02': 9877, 'mahjarrat_attack_magic02': 9878, 'mahjarrat_attack_summon02': 9879, 'mahjarrat_attack_melee03': 9886, 'mahjarrat_attack_magic03': 9887, 'mahjarrat_attack_summon03': 9888, 'mahjarrat_attack_magic04': 9895, 'mahjarrat_attack_summon04': 9896, 'mahjarrat_attack_melee_slash01': 9897, 'mahjarrat_attack_melee_crush01': 9898, 'mahjarrat_attack_magic_05': 10123, 'mahjarrat_attack_melee_stab_01': 10124, 'mahjarrat_attack_summon05': 10125, 'mahjarrat_attack_magic06': 10144, 'mahjarrat_attack_summon_06': 10145, 'mahjarrat_attack_lightning05': 11408, 'mahjarrat_attack_lightning05_silent': 11409, 'mahjarrat_attack_summon_undead05': 11410}   # db — review for spec use
