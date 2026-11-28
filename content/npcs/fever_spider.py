# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fever spider."""
template = "melee"
npc_ids = [626]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
# max_hit above is first of wiki "4, 1–12 (without Slayer gloves)" (multi-style)   VERIFY
respawn = 5                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 60, "strength": 30, "defence": 40, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 15, "dcrush": 10, "dmagic": 15, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Fever Spiders', "masters": ['vannaka', 'chaeldar']}   # wiki
examine = 'A bunch of legs, eyes and teeth.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.deal_spider_body"},   # wiki
    ],
    "main": {
        "total": 36,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.red_dragonhide_chaps", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_kwuarm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.bass", "weight": 7, "count": "1..2"},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "200..600"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 2, "count": "100..200", "noted": True},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 4, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
}
