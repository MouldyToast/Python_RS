# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""<col=00ffff>Crystal Whirlwind</col>."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [8921]
attack_rate = 4                # default
attributes = []                # no wiki data
elemental_weakness = None      # no wiki data
stats = {}                     # no wiki data

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8420    # hunllef_attack_melee
block_anim = 8423     # hunllef_tornado_proj (idle fallback)
death_anim = 8421     # hunllef_death_part_a
death_anim_ticks = 4
extra_anims = {'hunllef_attack_special': 8418, 'hunllef_attack_ranged': 8419, 'hunllef_death_part_b': 8422, 'hunllef_tornado_proj': 8423, 'hunllef_tornado_proj_short': 8424, 'hunllef_spawn': 8753, 'hunllef_attack_transition_magic': 8754, 'hunllef_attack_transition_ranged': 8755, 'hunllef_projectile_ranged': 8756, 'hunllef_projectile_magic': 8757, 'hunllef_attack_transition_magic_lowprio': 11869, 'hunllef_attack_transition_ranged_lowprio': 11870}   # db — review for spec use
