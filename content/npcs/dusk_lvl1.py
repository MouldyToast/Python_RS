# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dusk."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [15621]
attack_rate = 6                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses, Gargoyles'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7786    # gg_dusk_attack_slash
block_anim = 7794     # gg_dusk_defend
death_anim = 7803     # gg_dusk_death
death_anim_ticks = 3
attack_sounds = ['synth_10023', 'synth_9971']
extra_anims = {'gg_dusk_lightning_dawn_death': 7764, 'gg_dusk_spawn': 7778, 'gg_dusk_attack_slash_defensive': 7785, 'gg_dusk_attack_sweep_defensive': 7787, 'gg_dusk_attack_sweep': 7788, 'gg_dusk_spawn_jump': 7789, 'gg_dusk_attack_special': 7792, 'gg_dusk_enrage': 7795, 'gg_dusk_enrage_spawn': 7796, 'gg_dusk_enrage_idle': 7797, 'gg_dusk_enrage_walk': 7798, 'gg_dusk_enrage_attack_special': 7799, 'gg_dusk_enrage_attack_slash': 7800, 'gg_dusk_enrage_attack_ranged': 7801, 'gg_dusk_attack_forcefield': 7802, 'gg_dusk_pet_attack': 7808, 'gg_dusk_death_smash': 7809, 'gg_dusk_fall_down_and_defend': 8758}   # db — review for spec use
