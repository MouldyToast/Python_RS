# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Inadequacy (hard)."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6119]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "35 (Melee), 33+ (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1128, "strength": 340, "defence": 240, "hitpoints": 255, "magic": 1, "ranged": 340}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Are you good enough to fight?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6319    # dream_inadequacy_attack_back
block_anim = 6324     # dream_inadequacy_defend
death_anim = 6322     # dream_inadequacy_death
death_anim_ticks = 7
extra_anims = {'dream_inadequacy_attack_front': 6318, 'dream_inadequacy_attack_left': 6320, 'dream_inadequacy_attack_right': 6321, 'dream_inadequacy_transform_spotanim': 6323, 'dream_inadequacy_ranged_attack': 6325, 'dream_inadequacy_mouth_spotanim': 6326, 'dream_inadequacy_spawn': 6354, 'dream_inadequacy_spawn_spotanim': 6355}   # db — review for spec use
