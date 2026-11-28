# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant lobster."""
template = "melee"
npc_ids = [2994]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 26, "defence": 40, "hitpoints": 32, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 15, "dcrush": 5, "dmagic": 0, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 32.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'An extremely vicious lobster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6265    # lobster_update_attack
block_anim = 6266     # lobster_update_defend
death_anim = 6267     # lobster_update_death
death_anim_ticks = 5

# drops VERIFY (scraper): clue (beginner): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.seaweed"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 25},   # wiki
    ],
}
