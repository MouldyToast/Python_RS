# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Locust."""
template = "melee"
npc_ids = [11584, 11585]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 17, "strength": 18, "defence": 1, "hitpoints": 27, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An obnoxious, overgrown insect.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2015    # locust_attack
block_anim = 2014     # locust_parry
death_anim = 2013     # locust_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.locust_meat"},   # wiki
    ],
}
