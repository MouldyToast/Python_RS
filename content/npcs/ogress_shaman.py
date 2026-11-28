# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ogress Shaman — spell caster."""
template = "spell_caster"
npc_ids = [7991, 7992]
spell = "fire_strike"          # inferred: wiki max_hit=8        VERIFY
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
respawn = 40                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 68, "strength": 20, "defence": 82, "hitpoints": 82, "magic": 68, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 14, "dmagic": 16, "dlight": 8, "dstandard": 8, "dheavy": 8}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 82.0, "category": 'Ogres', "masters": ['vannaka']}   # wiki
examine = 'Big, ugly and no sense of humour.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 359     # ogre_attack
block_anim = 360      # ogre_block
death_anim = 361      # ogre_death
death_anim_ticks = 3
extra_anims = {'ogre_fake_death': 2090, 'ogre_breath': 2101}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 116,
        "entries": [
            {"obj": "obj.mithril_kiteshield", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 7, "count": "5..15"},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": "15..30"},   # wiki
            {"obj": "obj.lawrune", "weight": 7, "count": "8..15"},   # wiki
            {"obj": "obj.naturerune", "weight": 7, "count": "8..15"},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "8..15"},   # wiki
            {"obj": "obj.airrune", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": "10..15"},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.mindrune", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 5, "count": "10..30"},   # wiki
            {"obj": "obj.iron_arrow", "weight": 5, "count": "20..40"},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.uncut_emerald", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.uncut_ruby", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.uncut_sapphire", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": "500..1000"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_ogre_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.salmon", "num": 1, "den": 20, "count": "1..3"},   # wiki
        {"obj": "obj.arceuus_corpse_ogre", "num": 1, "den": 30},   # wiki
        {"obj": "obj.rune_med_helm", "num": 1, "den": 40},   # wiki
        {"obj": "obj.rune_full_helm", "num": 1, "den": 100},   # wiki
        {"obj": "obj.rune_battleaxe", "num": 1, "den": 100},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.ogre_helmet", "num": 1, "den": 1200},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
