# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Monkey."""
template = "melee"
npc_ids = [1038, 2848]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 10                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 2, "strength": 3, "defence": 2, "hitpoints": 6, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 6.0, "category": 'Monkeys', "masters": ['turael', 'spria']}   # wiki
examine = 'Perhaps our oldest relatives?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 220     # monkey_attack
block_anim = 221      # monkey_block
death_anim = 223      # monkey_death
death_anim_ticks = 1

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Monkey paw' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.mm_normal_monkey_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.tbwt_monkey_corpse"},   # wiki  VERIFY: cache param_46=mm_normal_monkey_bones
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_monkey", "num": 1, "den": 35},   # wiki
    ],
}
