# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Locust rider."""
template = "melee"
npc_ids = [795, 800]
max_hit = 15                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 7                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 100, "strength": 90, "defence": 90, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 90, "dslash": 90, "dcrush": 40, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 92.5, "category": 'Scabarites', "masters": ['nieve']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A mounted lancer.'   # wiki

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
