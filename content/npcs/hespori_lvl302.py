# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hespori — spell caster."""
template = "spell_caster"
npc_ids = [11192]
spell = "fire_wave"          # inferred: cb=302        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'ranged, magic'        # wiki
# max_hit above is first of wiki "8 (x2) (Ranged), 14 (Magic), 40+ (special)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 120, "hitpoints": 360, "magic": 126, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 150, "mbns": 0, "arange": 150, "rngbns": 0, "dstab": 60, "dslash": 20, "dcrush": 60, "dmagic": 80, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 4}   # wiki — poisons the player on hit
examine = 'A big angry plant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8224    # hespori_attack_ranged
block_anim = 8222     # hespori_ready (idle fallback)
death_anim = 8225     # hespori_death
death_anim_ticks = 5
attack_sounds = ['synth_9886', 'synth_9882']
death_sounds = ['synth_9887', 'synth_4064']
extra_anims = {'hespori_spawn': 8221, 'hespori_attack_special': 8223, 'hespori_seed_proj': 11918}   # db — review for spec use
