# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant Lobster."""
template = "melee"
npc_ids = [4800]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 40, "strength": 30, "defence": 40, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 15, "dmagic": 99, "dlight": 70, "dstandard": 50, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'An extremely vicious lobster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6265    # lobster_update_attack
block_anim = 6266     # lobster_update_defend
death_anim = 6267     # lobster_update_death
death_anim_ticks = 5

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_pickaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.iron_pickaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.seaweed", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.tin_ore", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.iron_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.oystershell", "weight": 12, "count": 2},   # wiki
            {"obj": "obj.oystershell", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.oysterempty", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.oysterempty", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.smalloysterpearls", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 36},   # wiki
            {"nothing": True, "weight": 19},   # wiki
            {"obj": "obj.fishing_bait", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.slug2_seaslug_young", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.spinach_roll", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
        ],
    },
}
