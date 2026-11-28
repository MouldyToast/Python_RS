# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wild dog."""
template = "melee"
npc_ids = [112, 113]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 53, "strength": 54, "defence": 54, "hitpoints": 62, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 62.0, "category": 'Dogs', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Looks like it's got Rabies!{{sic}}"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6562    # dog_update_small_dog_attack
block_anim = 6561     # dog_update_small_dog_ready (idle fallback)

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_dog", "num": 1, "den": 25},   # wiki
    ],
}
