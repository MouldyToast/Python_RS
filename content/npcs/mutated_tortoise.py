# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mutated Tortoise."""
template = "melee"
npc_ids = [12465]
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 130, "strength": 170, "defence": 120, "hitpoints": 440, "magic": 90, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 0, "dmagic": 0, "dlight": 60, "dstandard": 60, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4510.0, "category": 'Warped Creatures', "masters": ['Chaeldar', 'Konar quo Maten', 'Nieve', 'Duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Looks even nastier than the normal ones.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10438   # pog_mutated_battle_tortoise_attack
block_anim = 10437    # pog_mutated_battle_tortoise_defend
death_anim = 10436    # pog_mutated_battle_tortoise_death
death_anim_ticks = 5

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 64,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.earthrune", "weight": 6, "count": "80..100", "rolls": 3},   # wiki
            {"obj": "obj.mudrune", "weight": 5, "count": "30..50", "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "15..20", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "600..800", "rolls": 3},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 2, "count": "3..5", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.swamp_tar", "weight": 6, "count": "40..60", "rolls": 3},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": "6..12", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.weapon_poison", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.cert_cabbage", "weight": 6, "count": "20..40", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.pineapple", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.tangled_toads_legs", "weight": 3, "count": "2..3", "rolls": 3},   # wiki
            {"obj": "obj.battle_tortoise_shell", "weight": 2, "count": "1..3", "rolls": 3},   # wiki
            {"obj": "obj.dorgesh_tortoise_shell", "weight": 2, "count": "1..3", "rolls": 3},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        {"obj": "obj.warped_sceptre_uncharged", "num": 1, "den": 320},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
