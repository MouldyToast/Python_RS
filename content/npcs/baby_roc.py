# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Baby Roc."""
template = "melee"
npc_ids = [762]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 70, "strength": 70, "defence": 70, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 150, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'A mountain-dwelling bird. Cute, but vicious.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5031    # myarm_roc_baby_attack
block_anim = 5026     # myarm_roc_defend
death_anim = 5033     # myarm_roc_baby_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
