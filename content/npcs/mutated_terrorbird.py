# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mutated Terrorbird."""
template = "ranged"
npc_ids = [12464]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 90, "strength": 150, "defence": 40, "hitpoints": 320, "magic": 110, "ranged": 75}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 400, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 0, "dmagic": 0, "dlight": 62, "dstandard": 62, "dheavy": 62}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3200.0, "category": 'Warped Creatures', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Looks even nastier than the normal ones.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10453   # pog_mutant_terror_bird_attack
block_anim = 10455    # pog_mutant_terror_bird_defend
death_anim = 10454    # pog_mutant_terror_bird_death
death_anim_ticks = 7
extra_anims = {'pog_mutant_terror_bird_projectile_attack': 10439}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 64,
        "entries": [
            {"obj": "obj.adamnt_warhammer", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.airrune", "weight": 6, "count": "80..120", "rolls": 3},   # wiki
            {"obj": "obj.earthrune", "weight": 6, "count": "80..100", "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "15..20", "rolls": 3},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": "15..20", "rolls": 3},   # wiki
            {"obj": "obj.soulrune", "weight": 3, "count": "10..15", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "600..800", "rolls": 3},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 2, "count": "3..5", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.weapon_poison", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.xbows_bolt_tips_diamond", "weight": 3, "count": "24..32", "rolls": 3},   # wiki
            {"obj": "obj.feather", "weight": 4, "count": "100..200", "rolls": 3},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 5, "count": "3..7", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.swamp_tar", "weight": 5, "count": "40..60", "rolls": 3},   # wiki
            {"obj": "obj.chocolate_bomb", "weight": 3, "count": "2..3", "rolls": 3},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_terrorbird_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.warped_sceptre_uncharged", "num": 1, "den": 320},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
