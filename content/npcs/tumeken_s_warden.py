# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tumeken's Warden."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [15551]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 22                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 300, "strength": 150, "defence": 100, "hitpoints": 750, "magic": 190, "ranged": 350}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 225, "mbns": 12, "arange": 225, "rngbns": 12, "dstab": 70, "dslash": 70, "dcrush": 70, "dmagic": -30, "dlight": 70, "dstandard": 70, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An ancient automaton imbued with the power of Tumeken.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9674    # npc_wardens_attackleft01
block_anim = 9653     # npc_wardens_idle01 (idle fallback)
death_anim = 9662     # npc_wardens_death01
attack_sounds = ['synth_6046', 'synth_6093', 'synth_6151']
death_sounds = ['synth_6214', 'synth_6080', 'synth_6209', 'synth_6245', 'synth_6035', 'synth_6064', 'synth_6265', 'synth_6049']
extra_anims = {'npc_wardens_stomp01': 9658, 'npc_wardens_melee01': 9659, 'npc_wardens_ranged01': 9660, 'npc_wardens_magic01': 9661, 'npc_wardens_special01': 9666, 'npc_wardens_attackleft02': 9675, 'npc_wardens_attackright01': 9676, 'npc_wardens_attackright02': 9677, 'npc_wardens_attackcenter01': 9678, 'npc_wardens_attackcenter02': 9679, 'npc_wardens_charge01': 9682}   # db — review for spec use
