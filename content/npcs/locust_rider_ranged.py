# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Locust rider."""
template = "ranged"
npc_ids = [796, 801]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 22                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 105, "strength": 90, "defence": 50, "hitpoints": 90, "magic": 1, "ranged": 90}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 80, "rngbns": 80, "dstab": 50, "dslash": 90, "dcrush": 50, "dmagic": 34, "dlight": 66, "dstandard": 66, "dheavy": 66}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 92.5, "category": 'Scabarites', "masters": ['nieve']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A mounted archer.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5451    # contact_locust_bow_attack
block_anim = 5448     # contact_locust_defend
death_anim = 5449     # contact_locust_death
death_anim_ticks = 2
extra_anims = {'contact_locust_spawn_fade': 5445, 'contact_locust_lance_attack': 5450}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.rune_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 4, "count": 36},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 18},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 250},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 35},   # wiki
            {"obj": "obj.lavarune", "weight": 2, "count": 150},   # wiki
            {"obj": "obj.rune_arrow", "weight": 2, "count": 18},   # wiki
            {"obj": "obj.cert_raw_lobster", "weight": 7, "count": 15, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 2, "count": 14, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 6, "count": 32, "noted": True},   # wiki
            {"obj": "obj.cert_desert_goat_horn", "weight": 2, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 2, "count": 22, "noted": True},   # wiki
            {"obj": "obj.cert_raw_bass", "weight": 4, "count": 24, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_sapphire", "weight": 3, "count": 4, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 32, "count": "2000..3000"},   # wiki
            {"obj": "obj.water_skin4", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bass", "weight": 4, "count": 6},   # wiki
            {"obj": "obj.lobster", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.salamander_tar_orange", "weight": 1, "count": 80},   # wiki
            {"shared": "herb", "weight": 20},   # wiki
            {"shared": "rareSeed", "weight": 2},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
}
