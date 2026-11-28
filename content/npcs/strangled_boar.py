# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Strangled Boar."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12289]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless'        # wiki
respawn = 60                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 190, "strength": 70, "defence": 40, "hitpoints": 40, "magic": 60, "ranged": 0}   # wiki
bonuses = {"strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 20, "dcrush": 30, "dmagic": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "That's one infected looking piggy."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9097    # npc_boar_combat_melee
block_anim = 12490    # npc_boar_combat_idle_silent (idle fallback)
death_anim = 9098     # npc_boar_combat_death
death_anim_ticks = 3
extra_anims = {'npc_boar_combat_spawn': 9099}   # db — review for spec use
