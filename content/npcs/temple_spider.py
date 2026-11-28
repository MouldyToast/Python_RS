# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Temple Spider."""
template = "melee"
npc_ids = [8703]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 120, "strength": 50, "defence": 10, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 30, "dcrush": 10, "dmagic": 25, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
examine = 'Preys on unsuspecting adventurers.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.adamant_longsword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 5, "count": "30..50"},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": "30..50"},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": "30..50"},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": "30..50"},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": "10..15"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": "10..15"},   # wiki
            {"obj": "obj.deathrune", "weight": 2, "count": "10..15"},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "10..15"},   # wiki
            {"obj": "obj.lawrune", "weight": 1, "count": "4..5"},   # wiki
            {"obj": "obj.soulrune", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 17, "count": "400..600"},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "weight": 8, "count": "3..8", "noted": True},   # wiki
            {"obj": "obj.2dose2antipoison", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.weapon_poison+", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.hosdun_moon_page", "num": 1, "den": 30},   # wiki
        {"obj": "obj.hosdun_sun_page", "num": 1, "den": 30},   # wiki
        {"obj": "obj.hosdun_temple_page", "num": 1, "den": 30},   # wiki
        {"obj": "obj.hosdun_grubby_key", "num": 1, "den": 100},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 200, "clue": "hard"},   # wiki
    ],
}
