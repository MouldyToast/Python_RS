# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mummy."""
template = "melee"
npc_ids = [724]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 255, "strength": 2, "defence": 50, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 100, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Highly flammable!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5549    # mummy_update_civillian_attack
block_anim = 5550     # mummy_update_civillian_defend
death_anim = 5555     # mummy_update_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.ashes"},   # wiki
    ],
}
