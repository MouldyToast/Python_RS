# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Terrorbird."""
template = "melee"
npc_ids = [2064, 2065, 2066]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 23, "strength": 23, "defence": 19, "hitpoints": 34, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 34.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'A giant raptor.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1010    # pog_terror_bird_attack
block_anim = 1012     # pog_terror_bird_defend
death_anim = 1013     # pog_terror_bird_death
death_anim_ticks = 7

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_terrorbird_bone", "num": 1, "den": 4},   # wiki
    ],
}
