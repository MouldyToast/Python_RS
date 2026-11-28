# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scorpia's guardian."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6617]
max_hit = 4                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 60, "hitpoints": 70, "magic": 30, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
xp_bonus = -97.5   # wiki
examine = 'It lives to protect its queen.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6261    # small_scorpion_update_attack
block_anim = 6259     # small_scorpion_update_defend
death_anim = 6260     # small_scorpion_update_death
death_anim_ticks = 5

# drops VERIFY (scraper): clue (beginner): unparseable rarity 'Unknown'
drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 25},   # wiki
    ],
}
