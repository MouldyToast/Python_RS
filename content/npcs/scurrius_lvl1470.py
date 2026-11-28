# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scurrius."""
# classification: wiki attack_style override ('slash')
template = "melee"
npc_ids = [15695]
max_hit = 36                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10692   # npc_rat_boss_attack_melee_01
block_anim = 10687    # npc_rat_boss_idle_01 (idle fallback)
death_anim = 10705    # npc_rat_boss_death_01
attack_sounds = ['synth_7688', 'synth_7628', 'synth_7678', 'synth_7677', 'synth_7653']
death_sounds = ['synth_7694', 'synth_7718', 'synth_7612', 'synth_7714', 'synth_7732']
extra_anims = {'npc_rat_boss_spawn_01': 10686, 'npc_rat_boss_attack_melee_02': 10693, 'npc_rat_boss_attack_ranged_01': 10694, 'npc_rat_boss_feeding_attack_ranged_01': 10695, 'npc_rat_boss_attack_magic_01': 10696, 'npc_rat_boss_feeding_attack_magic_01': 10697, 'npc_rat_boss_attack_stomp_01': 10698, 'npc_rat_boss_feeding_attack_stomp_01': 10699, 'npc_rat_boss_attack_summon_01': 10700, 'npc_rat_boss_attack_summon_02': 10701, 'npc_rat_boss_feeding_attack_summon_01': 10702, 'npc_rat_boss_feeding_attack_summon_02': 10703, 'npc_rat_boss_enrage_01': 10704, 'npc_rat_boss_enrage_02': 10706}   # db — review for spec use
