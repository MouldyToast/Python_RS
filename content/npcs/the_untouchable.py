# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Untouchable."""
template = "melee"
npc_ids = [3475, 6352]
max_hit = 26                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 187, "strength": 255, "defence": 434, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Can you bring yourself to hurt another?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6329    # dream_untouchable_attack
block_anim = 6330     # dream_untouchable_defend
death_anim = 6331     # dream_untouchable_death
death_anim_ticks = 8
extra_anims = {'dream_untouchable_spawn': 6332, 'dream_untouchable_spawn_spotanim': 6333, 'dream_untouchable_transform_spotanim': 6334}   # db — review for spec use
