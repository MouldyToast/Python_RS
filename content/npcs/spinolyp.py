# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spinolyp."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [5947, 5961, 5963]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged magic, ranged'        # wiki
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 10, "defence": 10, "hitpoints": 100, "magic": 1, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 100, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
poisonous = {"damage": 6}   # wiki — poisons the player on hit
examine = 'A sneaky, spiny, subterranean sea-dwelling scamp.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2868    # dagannoth_water_creature_attack
block_anim = 2869     # dagannoth_water_creature_defend
death_anim = 2866     # dagannoth_water_creature_death
death_anim_ticks = 2
extra_anims = {'dagannoth_water_creature_spine_travel': 2875}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
