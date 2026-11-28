# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sea troll."""
template = "melee"
npc_ids = [4309]
max_hit = 6                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 15)   # wiki
stats = {"attack": 50, "strength": 50, "defence": 50, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -90.0   # wiki
examine = 'An aquatic troll.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3985    # swan_seatroll_attack
block_anim = 3986     # swan_seatroll_block
death_anim = 3988     # swan_seatroll_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
