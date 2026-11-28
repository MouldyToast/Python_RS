# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Illusive."""
template = "melee"
npc_ids = [3476]
max_hit = 8                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 72, "strength": 71, "defence": 105, "hitpoints": 144, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "What if you don't know how to win?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6342    # dream_illusive_attack
block_anim = 6340     # dream_illusive_defend_p1
death_anim = 6349     # dream_illusive_death
death_anim_ticks = 5
extra_anims = {'dream_illusive_spawn_spotanim': 6337, 'dream_illusive_defend_p2': 6341, 'dream_illusive_spawn': 6348, 'dream_illusive_death_ready': 6350, 'dream_illusive_death_stomped': 6351, 'dream_illusive_stomp_spotanim': 6352, 'dream_illusive_digging_out_spotanim': 6357, 'dream_illusive_digging_back_spotanim': 6358}   # db — review for spec use
