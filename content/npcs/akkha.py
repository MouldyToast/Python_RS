# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Akkha."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12126]
max_hit = 55                    # wiki
attack_rate = 6                # wiki attack_speed
attack_style = 'slash, magic, ranged'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9770    # npc_akkha_attack_melee_spear
block_anim = 9760     # npc_akkha_idle_spear (idle fallback)
death_anim = 9792     # npc_akkha_death_spear
attack_sounds = ['synth_5788', 'synth_5749', 'synth_5671', 'synth_5714', 'synth_5658', 'synth_5816', 'synth_5792', 'synth_5797', 'synth_5748']
death_sounds = ['synth_5639', 'synth_5674', 'synth_5790']
extra_anims = {'npc_akkha_walk_03_spear': 9421, 'npc_akkha_idle_spear': 9760, 'npc_akkha_idle_sword': 9761, 'npc_akkha_walk_01_spear': 9762, 'npc_akkha_walk_01_sword': 9763, 'npc_akkha_walk_02_spear': 9764, 'npc_akkha_walk_02_sword': 9765, 'npc_akkha_walk_backwards_01_spear': 9766, 'npc_akkha_walk_backwards_01_sword': 9767, 'npc_akkha_walk_backwards_02_spear': 9768, 'npc_akkha_walk_backwards_02_sword': 9769, 'npc_akkha_attack_melee_sword': 9771, 'npc_akkha_attack_ranged_spear': 9772, 'npc_akkha_attack_ranged_sword': 9773, 'npc_akkha_attack_magic_spear': 9774, 'npc_akkha_attack_magic_sword': 9775, 'npc_akkha_attack_magic_01_spear': 9776, 'npc_akkha_attack_magic_02_spear': 9777, 'npc_akkha_attack_magic_03_spear': 9778, 'npc_akkha_attack_magic_04_spear': 9779, 'npc_akkha_attack_magic_01_sword': 9780, 'npc_akkha_attack_magic_02_sword': 9781, 'npc_akkha_attack_magic_03_sword': 9782, 'npc_akkha_attack_magic_04_sword': 9783, 'npc_akkha_teleport_disappear_spear': 9784, 'npc_akkha_teleport_appear_spear': 9785, 'npc_akkha_teleport_disappear_sword': 9786, 'npc_akkha_teleport_appear_sword': 9787, 'npc_akkha_attack_stomp_spear': 9788, 'npc_akkha_attack_stomp_sword': 9789, 'npc_akkha_spawn_spear': 9790, 'npc_akkha_spawn_sword': 9791, 'npc_akkha_death_sword': 9793, 'npc_akkha_walk_03_sword': 9809, 'npc_akkha_walk_backwards_03_spear': 9810, 'npc_akkha_walk_backwards_03_sword': 9811}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.toa_book_akkha"},   # wiki
        {"obj": "obj.toa_akkha_ashes"},   # wiki
    ],
}
