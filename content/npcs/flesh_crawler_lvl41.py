# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Flesh Crawler."""
template = "melee"
npc_ids = [2500]
max_hit = 1                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'slash'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 100, "strength": 2, "defence": 10, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 15, "dcrush": 15, "dmagic": 15, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'Flesh Crawlers', "masters": ['mazchna']}   # wiki
examine = "I don't think insect repellent will work..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1185    # kalphite_attack_claws
block_anim = 1186     # kalphite_block
death_anim = 1190     # kalphite_death
death_anim_ticks = 1
extra_anims = {'kalphite_queen_attack_claws': 1178, 'kalphite_attack_mandibles': 1184, 'kalphite_queen_ranged_attack': 1250, 'kalphite_ranged_attack': 1251, 'kalphite_update_jaws_attack': 6223, 'kalphite_update_larvae_jaws_attack': 6224, 'kalphite_update_claw_attack': 6225, 'kalphite_update_claw_lord_attack': 6226, 'kalphite_update_defend': 6227, 'kalphite_update_death': 6228, 'kalphite_update_larvae_death': 6229, 'kalphite_update_lord_death': 6230, 'kalphite_update_ranged_attack': 6231, 'kalphite_update_queen_defend': 6232, 'kalphite_update_flying_queen_death': 6233, 'kalphite_update_flying_queen_ranged_attack': 6234, 'kalphite_update_flying_queen_stinger_attack': 6235, 'kalphite_update_flying_queen_defend': 6237, 'kalphite_update_queen_ranged_attack': 6240, 'kalphite_update_queen_jaws_attack': 6241, 'kalphite_update_queen_death': 6242, 'kalphite_update_flying_queen_emerge_spotanim': 6269, 'kalphite_queen_ranged_attack_dupe': 11813}   # db — review for spec use

drops = {
    "main": {
        # VERIFY: weights sum 200 > scraper total 100 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 200,
        "entries": [
            {"obj": "obj.bodyrune", "weight": 10, "count": "3..12"},   # wiki
            {"obj": "obj.firerune", "weight": 4, "count": 42},   # wiki
            {"obj": "obj.dustrune", "weight": 10, "count": "3..9"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.iron_ore", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 12, "count": "3..7", "noted": True},   # wiki
            {"obj": "obj.silver_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "5..84"},   # wiki
            {"obj": "obj.ashes", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.sos_half_sceptre2", "weight": 3, "count": 1},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"obj": "obj.bodyrune", "weight": 19, "count": "3..12"},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "5..84"},   # wiki
            {"obj": "obj.iron_ore", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.ashes", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.sos_half_sceptre2", "weight": 3, "count": 1},   # wiki
            {"nothing": True, "weight": 56},   # wiki
            {"shared": "herb", "weight": 35},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
}
