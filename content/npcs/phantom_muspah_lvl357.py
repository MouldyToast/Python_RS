# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Phantom Muspah."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [15549]
max_hit = 34                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 65)   # wiki
stats = {"attack": 280, "strength": 280, "defence": 200, "hitpoints": 500, "magic": 100, "ranged": 280}   # wiki
bonuses = {"attbns": 393, "strbns": 11, "amagic": 280, "mbns": 180, "arange": 64, "rngbns": 6, "dstab": 185, "dslash": 134, "dcrush": 120, "dmagic": 34, "dlight": 261, "dstandard": 261, "dheavy": 261}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 107.5   # wiki
examine = 'Imagination gone wild.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9918    # npc_muspah_attack_magic_01
block_anim = 9913     # npc_muspah_idle_01 (idle fallback)
death_anim = 9939     # npc_muspah_death_01
extra_anims = {'npc_muspah_attack_melee_01': 9920, 'npc_muspah_attack_ranged_01': 9922, 'npc_muspah_attack_summon_01': 9923, 'npc_muspah_attack_explosion_01': 9925, 'npc_muspah_teleport_attack_01': 9930, 'npc_muspah_spawn_01': 9938, 'npc_muspah_death_02': 9941, 'npc_muspah_smoke_death_01': 9948, 'npc_muspah_spike_spawn_01': 9949, 'npc_muspah_spike_spawn_02': 9952}   # db — review for spec use
