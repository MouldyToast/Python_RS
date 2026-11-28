# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Enormous Tentacle — spell caster."""
template = "spell_caster"
npc_ids = [5535]
spell = "wind_strike"          # inferred: wiki max_hit=2        VERIFY
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless magical ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 120, "magic": 1, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 40, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -15, "dlight": 270, "dstandard": 270, "dheavy": 270}   # wiki (cache params win at runtime until file-first refactor)
examine = "We'll fight, until world's end."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3618    # tentacle_monster_attack
block_anim = 3619     # tentacle_monster_block
death_anim = 3620     # tentacle_monster_death
death_anim_ticks = 2
extra_anims = {'tentacle_monster_spawn': 3860}   # db — review for spec use
