# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cerberus — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [5862]
attack_style = 'stab, ranged, magic'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 220, "strength": 220, "defence": 100, "hitpoints": 600, "magic": 220, "ranged": 220}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 50, "mbns": 0, "arange": 50, "rngbns": 0, "dstab": 50, "dslash": 100, "dcrush": 25, "dmagic": 65, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 690.0, "category": 'Hellhounds, Bosses', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 15.0   # wiki
examine = 'A three-headed gigantic hound. Guardian of the River of Souls.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4490    # cerberus_attack_range
block_anim = 4489     # cerberus_defend
death_anim = 4495     # cerberus_death
death_anim_ticks = 2
extra_anims = {'cerberus_bite': 4491, 'cerberus_fire_breath': 4492, 'cerberus_special_attack_spray': 4493, 'cerberus_special_attack_flame': 4501}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.infernal_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 130,
        "entries": [
            {"obj": "obj.rune_platebody", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.black_dragonhide_body", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 3, "count": 6, "noted": True},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_halberd", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 6, "count": 300},   # wiki
            {"obj": "obj.soulrune", "weight": 6, "count": 100},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 300, "noted": True},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 60},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 50},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_unfeathered", "weight": 4, "count": 40},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 100},   # wiki
            {"obj": "obj.cert_coal", "weight": 6, "count": 120, "noted": True},   # wiki
            {"obj": "obj.4dose2restore", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.summer_pie", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "10000..20000"},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 5, "count": 20, "noted": True},   # wiki
            {"obj": "obj.blessedsnake", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 5, "count": 15, "noted": True},   # wiki
            {"obj": "obj.cert_ashes", "weight": 4, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_fire_orb", "weight": 4, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 4, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 3, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 3, "count": 5, "noted": True},   # wiki
            {"obj": "obj.torstol_seed", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.teleportscroll_cerberus", "weight": 2, "count": 7},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.primordial_crystal", "num": 1, "den": 520},   # wiki
            {"obj": "obj.pegasian_crystal", "num": 1, "den": 520},   # wiki
            {"obj": "obj.eternal_crystal", "num": 1, "den": 520},   # wiki
            {"obj": "obj.smouldering_stone", "num": 1, "den": 520},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_hellhound", "num": 1, "den": 15},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_souls", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.hell_pet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)
