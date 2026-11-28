# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dusk."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7888]
attack_rate = 6                # cache param_14
attack_style = 'slash, ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 300, "strength": 250, "defence": 150, "hitpoints": 450, "magic": 250, "ranged": 250}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses, Gargoyles', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "The Guardian of Dusk, he's alive!<br/>The crack of Dusk. (''upon death'')"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7800    # gg_dusk_enrage_attack_slash
block_anim = 7794     # gg_dusk_defend
death_anim = 7803     # gg_dusk_death
death_anim_ticks = 3
attack_sounds = ['synth_10023', 'synth_9971']
extra_anims = {'gg_dusk_enrage_spawn': 7796, 'gg_dusk_enrage_attack_special': 7799, 'gg_dusk_enrage_attack_ranged': 7801}   # db — review for spec use
