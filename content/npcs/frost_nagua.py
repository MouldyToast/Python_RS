# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Frost Nagua — spell caster."""
template = "spell_caster"
npc_ids = [13787, 13788]
spell = "fire_wave"          # inferred: cb=104        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
# max_hit above is first of wiki "12 total, [6+6]" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 40, "hitpoints": 120, "magic": 90, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 70, "mbns": 15, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 50, "dcrush": 10, "dmagic": 60, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0, "category": 'Lesser Nagua', "masters": ['chaeldar', 'konar']}   # wiki
examine = 'Brittle, cold and shimmering with frost magic.'   # wiki

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): clue (hard): unparseable rarity 'Rare'
drops = {
    "main": {
        "total": 34,
        "entries": [
            {"obj": "obj.waterrune", "weight": 3, "count": "10..30"},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": "30..100"},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": "10..40"},   # wiki
            {"obj": "obj.deathrune", "weight": 2, "count": "10..30"},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 3, "count": "10..20", "noted": True},   # wiki
            {"obj": "obj.cert_softclay", "weight": 3, "count": "10..20", "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 2, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_water_orb", "weight": 3, "count": "2..6", "noted": True},   # wiki
            {"obj": "obj.1doseprayerrestore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.water_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.blessed_bone_shard", "weight": 1, "count": "30..50"},   # wiki
            {"obj": "obj.cert_jug_water", "weight": 1, "count": "10..30", "noted": True},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.frozen_tear", "num": 1, "den": 10, "count": "5..10"},   # wiki
        {"obj": "obj.pendant_of_ates_empty", "num": 1, "den": 100},   # wiki
        {"obj": "obj.glacial_temotli", "num": 1, "den": 500},   # wiki
        # {"num": 1, "den": 540},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
