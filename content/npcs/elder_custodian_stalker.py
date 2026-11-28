# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Elder custodian stalker — spell caster."""
template = "spell_caster"
npc_ids = [14704]
spell = "fire_wave"          # inferred: cb=142        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic, bleed'        # wiki
# max_hit above is first of wiki "10 (melee), 5 (special attack)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 120, "strength": 90, "defence": 45, "hitpoints": 250, "magic": 75, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 25, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": -10, "dcrush": 50, "dmagic": 35, "dlight": 30, "dstandard": 5, "dheavy": -10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 250.0, "category": 'Custodian Stalker', "masters": ['Chaeldar', 'Nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Overgrown.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12380   # npc_custodian_stalker04_attack01
block_anim = 12376    # npc_custodian_stalker04_ready01 (idle fallback)
death_anim = 12383    # npc_custodian_stalker04_death01
attack_sounds = ['synth_10451', 'synth_10423', 'synth_10422']
death_sounds = ['synth_10436', 'synth_10426', 'synth_10417']
extra_anims = {'npc_custodian_stalker04_stomp01': 12382}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 124,
        "entries": [
            {"obj": "obj.mcannonball", "weight": 15, "count": "20..30"},   # wiki
            {"obj": "obj.airrune", "weight": 12, "count": 200},   # wiki
            {"obj": "obj.firerune", "weight": 12, "count": 150},   # wiki
            {"obj": "obj.rune_arrow", "weight": 12, "count": "20..35"},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "40..50"},   # wiki
            {"obj": "obj.shark", "weight": 12, "count": "2..3"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 12, "count": 30, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 6, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.custodian_broken_antler", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.raw_beef", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.huasca_seed", "weight": 1, "count": "2..3"},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": "1180..1300"},   # wiki
            {"obj": "obj.alchemist_ring", "weight": 2, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.custodian_antler_guard", "num": 1, "den": 650},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
