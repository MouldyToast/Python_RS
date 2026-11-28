# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dust devil."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [423, 11238]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged melee'        # wiki
# max_hit above is first of wiki "8, 16 (without Facemask)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 35)   # wiki
stats = {"attack": 105, "strength": 70, "defence": 40, "hitpoints": 105, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 105.0, "category": 'Dust Devils', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'The vacuumed face of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1557    # dustdevil_attack
block_anim = 1555     # dustdevil_defend
death_anim = 1558     # dustdevil_death
death_anim_ticks = 1

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dragon chainbody' rarity='1/{{#expr:128*256'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Nothing' rarity='255/{{#expr:128*256'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.red_dragon_vambraces", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_dragon_vambraces", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dustrune", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": 300},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 300},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 50},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 65},   # wiki
            {"obj": "obj.rune_arrow", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.soulrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.soulrune", "weight": 1, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": "2000..4000"},   # wiki
            {"obj": "obj.ugthanki_kebab", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 3, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 1, "count": 4, "noted": True},   # wiki
            {"shared": "herb", "weight": 19},   # wiki
            {"shared": "gem", "weight": 11},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dust_battlestaff", "num": 1, "den": 4000},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
