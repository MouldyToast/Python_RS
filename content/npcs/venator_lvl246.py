# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Venator."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [15765, 15766, 15767, 15768, 15769]
max_hit = 21                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 200, "defence": 120, "hitpoints": 345, "magic": 100, "ranged": 75}   # wiki
bonuses = {"attbns": 150, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 150, "rngbns": 0, "dstab": -5, "dslash": 20, "dcrush": 90, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 405.0, "category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 17.5   # wiki
examine = 'Large, toothy, bloodthirsty dog.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14049   # npc_venator_spit_attack01
block_anim = 14041    # npc_venator_idle01 (idle fallback)
death_anim = 14045    # npc_venator_death01
extra_anims = {'npc_venator_melee_attack01': 14046, 'npc_venator_special01': 14050}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished spear' rarity='{{#expr:30*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished ring' rarity='{{#expr:22*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished amulet' rarity='{{#expr:11*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished bracelet' rarity='{{#expr:11*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished necklace' rarity='{{#expr:11*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished 2h sword' rarity='{{#expr:5*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished battleaxe' rarity='{{#expr:5*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished halberd' rarity='{{#expr:5*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished longsword' rarity='{{#expr:5*23}}/{{#expr:113*131}}'
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Venator heart' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): clue (elite): unparseable rarity ''
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.blood_shard", "num": 1, "den": 860},   # wiki
    ],
    "main": {
        "total": 131,
        "entries": [
            {"obj": "obj.coins", "weight": 19, "count": "3000..7000"},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 17, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.brut_fish_cuts", "weight": 5, "count": "3..5"},   # wiki
            {"obj": "obj.stymphike_feather", "weight": 12, "count": "15..22"},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 12, "count": "6..7", "noted": True},   # wiki
            {"obj": "obj.hard_leather", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.sailing_fine_fish_offcuts", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.cert_mortmyremushroom", "weight": 10, "count": 5, "noted": True},   # wiki
            {"obj": "obj.jug_wine", "weight": 1, "count": 1},   # wiki
            # {"weight": 5, "count": 1},  # VERIFY unresolved: wiki name 'Grapevine (item)'
            {"obj": "obj.blood_sac", "weight": 3, "count": "6..8"},   # wiki
            {"obj": "obj.venator_fang", "weight": 7, "count": "10..20"},   # wiki
            {"obj": "obj.venator_tooth", "weight": 7, "count": "15..30"},   # wiki
            {"obj": "obj.letvek", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.orikalkum_gravel", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 1, "count": 1, "noted": True},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
