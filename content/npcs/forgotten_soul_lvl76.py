# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Forgotten Soul."""
template = "melee"
npc_ids = [10525, 10526, 10536, 10537]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 80, "strength": 70, "defence": 30, "hitpoints": 80, "magic": 30, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 10, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'All that they once were has been lost to time.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5532    # ghost_update_normal_attack
block_anim = 5533     # ghost_update_normal_defend
death_anim = 5534     # ghost_update_normal_death
death_anim_ticks = 6

drops = {
    "always": [
        {"obj": "obj.soul_fragment", "count": 2},   # wiki
    ],
}
