# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Baby red dragon."""
template = "melee"
npc_ids = [244, 245, 246]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 40, "strength": 40, "defence": 40, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 50, "dcrush": 50, "dmagic": 40, "dlight": 30, "dstandard": 30, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Red Dragons', "masters": ['konar', 'nieve', 'duradel']}   # wiki
examine = 'Young but still dangerous.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 25      # bdrag_attack
block_anim = 26       # bdrag_block
death_anim = 28       # bdrag_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.babydragon_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.hosdun_moon_page", "num": 1, "den": 25},   # wiki
        {"obj": "obj.hosdun_sun_page", "num": 1, "den": 25},   # wiki
        {"obj": "obj.hosdun_temple_page", "num": 1, "den": 25},   # wiki
        {"obj": "obj.hosdun_grubby_key", "num": 1, "den": 80},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
