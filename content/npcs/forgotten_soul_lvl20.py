# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Forgotten Soul."""
template = "melee"
npc_ids = [10544, 10545]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 8, "strength": 8, "defence": 12, "hitpoints": 50, "magic": 10, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Ghosts', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'All that they once were has been lost to time.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5532    # ghost_update_normal_attack
block_anim = 5533     # ghost_update_normal_defend
death_anim = 5534     # ghost_update_normal_death
death_anim_ticks = 6

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fire_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_robe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_skirt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.blackwizhat", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 7, "count": "2..4"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_mithril", "weight": 2, "count": "12..24"},   # wiki
            {"obj": "obj.mindrune", "weight": 5, "count": "12..32"},   # wiki
            {"obj": "obj.airrune", "weight": 4, "count": "30..50"},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": "10..30"},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": "10..30"},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": "3..5"},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": "40..140"},   # wiki
            {"obj": "obj.cert_vial_water", "weight": 10, "count": "2..4", "noted": True},   # wiki
            {"obj": "obj.net", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.ball_of_wool", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.snape_grass", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 44, "count": "1..2"},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
}
