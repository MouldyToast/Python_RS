# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lava Strykewyrm."""
template = "ranged"
npc_ids = [15500]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "10 (Melee), 12 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 90, "strength": 90, "defence": 50, "hitpoints": 150, "magic": 50, "ranged": 110}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 40, "rngbns": 0, "dstab": 30, "dslash": 60, "dcrush": 70, "dmagic": 40, "dlight": 120, "dstandard": 120, "dheavy": 120}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 154.0, "category": 'Wyrms', "masters": ['Chaeldar', 'Konar', 'Nieve', 'Duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Lava runs down its body.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13656   # npc_strykewyrm_lava01_burrow_attack01
block_anim = 13646    # npc_strykewyrm_lava01_idle01 (idle fallback)
death_anim = 13652    # npc_strykewyrm_lava01_death01
extra_anims = {'npc_strykewyrm_lava01_melee01': 13654, 'npc_strykewyrm_lava01_range01': 13655, 'npc_strykewyrm_lava01_burrow_attack02': 13657, 'npc_strykewyrm_lava01_burrow_attack03': 13658}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Diamond bolt tips' rarity='1/{{#expr:1/(5/128 * 25/92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Emerald bolt tips' rarity='1/{{#expr:1/(5/128 * 20/92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ruby bolt tips' rarity='1/{{#expr:1/(5/128 * 20/92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dragonstone bolt tips' rarity='1/{{#expr:1/(5/128 * 15/92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Onyx bolt tips' rarity='1/{{#expr:1/(5/128 * 7/92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Sapphire bolt tips' rarity='1/{{#expr:1/(5/128 * 5/92) round 1'
drops = {
    "always": [
        {"obj": "obj.strykewyrm_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.dragon_sheet", "num": 1, "den": 115},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.lava_battlestaff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.lavarune", "weight": 6, "count": "50..100"},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "5..10"},   # wiki
            {"obj": "obj.chaosrune", "weight": 6, "count": "10..20"},   # wiki
            {"obj": "obj.firerune", "weight": 6, "count": "50..100"},   # wiki
            {"obj": "obj.lavarune", "weight": 5, "count": 200},   # wiki
            {"obj": "obj.rune_dart", "weight": 5, "count": "20..30"},   # wiki
            {"obj": "obj.rune_knife", "weight": 5, "count": "20..30"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 5, "count": "20..30"},   # wiki
            {"obj": "obj.adamant_cannonball", "weight": 3, "count": "12..22"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 1, "count": "9..14"},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "100..200"},   # wiki
            {"obj": "obj.potato_chilli+carne", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.fire_orb", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_ashes", "weight": 4, "count": "2..3", "noted": True},   # wiki
            {"obj": "obj.3dose2attack", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.3dose2defense", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 4, "count": "2..6"},   # wiki
            {"obj": "obj.cert_coal", "weight": 4, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 4, "count": "2..4", "noted": True},   # wiki
            {"obj": "obj.chaos_talisman", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.fire_talisman", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 3, "count": "1..2", "noted": True},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
