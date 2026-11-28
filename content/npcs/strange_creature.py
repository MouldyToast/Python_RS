# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Strange Creature."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [12074]
max_hit = 24                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 280, "strength": 280, "defence": 200, "hitpoints": 550, "magic": 150, "ranged": 280}   # wiki
bonuses = {"attbns": 60, "strbns": -10, "amagic": 90, "mbns": 66, "arange": 0, "rngbns": -10, "dstab": 110, "dslash": 90, "dcrush": 80, "dmagic": -10, "dlight": 160, "dstandard": 160, "dheavy": 160}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A creature of nightmares.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9918    # npc_muspah_attack_magic_01
block_anim = 9913     # npc_muspah_idle_01 (idle fallback)
death_anim = 9939     # npc_muspah_death_01
extra_anims = {'npc_muspah_attack_melee_01': 9920, 'npc_muspah_attack_ranged_01': 9922, 'npc_muspah_attack_summon_01': 9923, 'npc_muspah_attack_explosion_01': 9925, 'npc_muspah_teleport_attack_01': 9930, 'npc_muspah_spawn_01': 9938, 'npc_muspah_death_02': 9941, 'npc_muspah_smoke_death_01': 9948, 'npc_muspah_spike_spawn_01': 9949, 'npc_muspah_spike_spawn_02': 9952}   # db — review for spec use
