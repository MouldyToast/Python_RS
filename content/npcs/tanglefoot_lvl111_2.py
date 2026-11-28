# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tanglefoot."""
template = "melee"
npc_ids = [5848]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 97, "strength": 97, "defence": 91, "hitpoints": 102, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A walking thorn bush!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3262    # tanglefoot_attack
block_anim = 3260     # tanglefoot_block
death_anim = 3263     # tanglefoot_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.fairy_queen_secateurs"},   # wiki  VERIFY: cache param_46=leaves
        # cache param_46=leaves not in wiki 100% rows — wiki emitted, VERIFY
    ],
}
