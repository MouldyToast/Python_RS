# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Aviansie."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [3176]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 45)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 160, "hitpoints": 139, "magic": 1, "ranged": 151}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": -20, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 139.0, "category": 'Aviansie', "masters": ['krystilia', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'Graceful, bird-like creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6956    # godwars_armadyl_spear_attack
block_anim = 6958     # godwars_armadyl_defend
death_anim = 6959     # godwars_armadyl_death
death_anim_ticks = 6
extra_anims = {'godwars_armadyl_cannon_attack': 6955, 'godwars_armadyl_sword_attack': 6957, 'godwars_armadyl_spear_travel_spotanim': 6960, 'godwars_armadyl_axe_travel_spotanim': 6961, 'godwars_armadyl_bolt_attack_spotanim': 6962, 'godwars_armadyl_bolt_attack_projanim': 6963, 'godwars_armadyl_bolt_hit_spotanim': 6964, 'godwars_armadyl_avatar_defend': 6978, 'godwars_armadyl_avatar_death': 6979, 'godwars_armadyl_avatar_wind_attack': 6980, 'godwars_armadyl_avatar_claw_attack': 6981}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.feather", "count": "1..6"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.rune_dagger_p+", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 18, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 13, "count": 30},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 11},   # wiki
            {"obj": "obj.mindrune", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 16},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 30, "count": 4},   # wiki
            {"obj": "obj.silver_ore", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_limbs_runite", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.3doseantipoison", "weight": 5, "count": 5},   # wiki
            {"nothing": True, "weight": 3},   # wiki
            {"obj": "obj.swordfish", "weight": 2, "count": 5},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_aviansie", "num": 1, "den": 35},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
