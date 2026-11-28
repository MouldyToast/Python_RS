# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Flower."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [8584, 11193]
attack_rate = 4                # default
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 0, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
examine = 'The open flower of a nasty creeping plant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8224    # hespori_attack_ranged
block_anim = 8227     # hespori_healer_ready (idle fallback)
death_anim = 8225     # hespori_death
death_anim_ticks = 5
attack_sounds = ['synth_9886', 'synth_9882']
death_sounds = ['synth_9887', 'synth_4064']
extra_anims = {'hespori_spawn': 8221, 'hespori_attack_special': 8223, 'hespori_seed_proj': 11918}   # db — review for spec use
