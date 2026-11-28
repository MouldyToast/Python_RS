# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dawn."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7852, 7884]
max_hit = 15                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'slash, ranged, magic (special)'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 70)   # wiki
stats = {"attack": 140, "strength": 140, "defence": 100, "hitpoints": 450, "magic": 100, "ranged": 140}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 80, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 0.0, "category": 'Bosses, Gargoyles', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "{{*}}The Guardian of Dawn, she's alive!<br/>{{*}}The crack of Dawn. (''upon death'')"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7771    # gg_dawn_attack_stun
block_anim = 7775     # gg_dawn_defend
death_anim = 7776     # gg_dawn_death
death_anim_ticks = 2
attack_sounds = ['synth_9944', 'synth_10025', 'synth_9992', 'synth_9984']
extra_anims = {'gg_dawn_lightning_death': 7763, 'gg_dawn_spawn': 7766, 'gg_dawn_spawn_fly': 7767, 'gg_dawn_attack_slash': 7769, 'gg_dawn_attack_ranged': 7770, 'gg_dawn_attack_special': 7772, 'gg_dawn_death_smash': 7777}   # db — review for spec use
