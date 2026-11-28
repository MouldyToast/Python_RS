# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Baby black dragon."""
template = "melee"
npc_ids = [1871, 1872]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 70, "strength": 70, "defence": 70, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 50, "dcrush": 50, "dmagic": 40, "dlight": 30, "dstandard": 30, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'Black Dragons', "masters": ['konar', 'nieve', 'duradel']}   # wiki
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
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
