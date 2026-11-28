# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Armadylean guard."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [6587]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 82, "hitpoints": 132, "magic": 80, "ranged": 90}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 3, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A servant of Armadyl.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6956    # godwars_armadyl_spear_attack
block_anim = 6958     # godwars_armadyl_defend
death_anim = 6959     # godwars_armadyl_death
death_anim_ticks = 6
extra_anims = {'godwars_armadyl_cannon_attack': 6955, 'godwars_armadyl_sword_attack': 6957, 'godwars_armadyl_spear_travel_spotanim': 6960, 'godwars_armadyl_axe_travel_spotanim': 6961, 'godwars_armadyl_bolt_attack_spotanim': 6962, 'godwars_armadyl_bolt_attack_projanim': 6963, 'godwars_armadyl_bolt_hit_spotanim': 6964, 'godwars_armadyl_avatar_defend': 6978, 'godwars_armadyl_avatar_death': 6979, 'godwars_armadyl_avatar_wind_attack': 6980, 'godwars_armadyl_avatar_claw_attack': 6981}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.rune_spear", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_thrownaxe", "weight": 3, "count": 6},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 37, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 350},   # wiki
            {"obj": "obj.hammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.feather", "weight": 5, "count": 30},   # wiki
            {"obj": "obj.headless_arrow", "weight": 10, "count": 30},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 1, "count": 5, "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 3, "count": 1},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "gem", "weight": 9},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.armadyl_helmet", "num": 1, "den": 2000000},   # wiki
            {"obj": "obj.bandos_boots", "num": 1, "den": 2000000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
