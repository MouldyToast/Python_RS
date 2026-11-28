# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mature custodian stalker — spell caster."""
template = "spell_caster"
npc_ids = [14703]
spell = "fire_strike"          # inferred: wiki max_hit=8        VERIFY
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic (bleed)'        # wiki
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 105, "strength": 75, "defence": 45, "hitpoints": 190, "magic": 40, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 15, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": -10, "dcrush": 50, "dmagic": 35, "dlight": -10, "dstandard": 5, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 190.0, "category": 'Custodian Stalker', "masters": ['Chaeldar', 'Nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Grown just enough.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12375   # npc_custodian_stalker03_attack01
block_anim = 12372    # npc_custodian_stalker03_ready02 (idle fallback)
death_anim = 12371    # npc_custodian_stalker03_death01
attack_sounds = ['synth_10434', 'synth_10448']
death_sounds = ['synth_10441', 'synth_10445', 'synth_10455']
extra_anims = {'npc_custodian_stalker03_stomp01': 12374}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Broken antler' 6.6875/107 -> 7
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 107,
        "entries": [
            {"obj": "obj.mcannonball", "weight": 15, "count": "15..30"},   # wiki
            {"obj": "obj.airrune", "weight": 12, "count": 150},   # wiki
            {"obj": "obj.firerune", "weight": 12, "count": 100},   # wiki
            {"obj": "obj.rune_arrow", "weight": 10, "count": "10..25"},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "25..40"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 10, "count": 20, "noted": True},   # wiki
            {"obj": "obj.monkfish", "weight": 8, "count": "2..3"},   # wiki
            {"obj": "obj.custodian_broken_antler", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 5, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.raw_beef", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.huasca_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "800..1050"},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.custodian_antler_guard", "num": 1, "den": 800},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
