# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Animated spade."""
template = "melee"
npc_ids = [6470]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 40, "strength": 55, "defence": 40, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 10, "dcrush": 5, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = 'How does it move of its own accord?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5597    # lotr_spade_attack
block_anim = 5594     # lotr_spade_ready (idle fallback)
death_anim = 5596     # lotr_spade_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.spade"},   # wiki  VERIFY: cache param_46=iron_pickaxe
        # cache param_46=iron_pickaxe not in wiki 100% rows — wiki emitted, VERIFY
    ],
}
