# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ancient Custodian."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [14520]
max_hit = 19                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 240, "strength": 180, "defence": 80, "hitpoints": 330, "magic": 80, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 45, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": -30, "dcrush": 80, "dmagic": 0, "dlight": -10, "dstandard": 5, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3382.0, "category": 'Custodian Stalker', "masters": ['Chaeldar', 'Nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Old as...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12388   # npc_custodian_stalker05_attack01
block_anim = 12386    # npc_custodian_stalker05_ready03 (idle fallback)
death_anim = 12391    # npc_custodian_stalker05_death01
attack_sounds = ['synth_10453', 'synth_10431', 'synth_10439']
death_sounds = ['synth_10430', 'synth_10457', 'synth_10438']
extra_anims = {'npc_custodian_stalker05_stomp01': 12390}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 124,
        "entries": [
            {"obj": "obj.mcannonball", "weight": 15, "count": "20..30", "rolls": 3},   # wiki
            {"obj": "obj.airrune", "weight": 12, "count": 200, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 12, "count": 150, "rolls": 3},   # wiki
            {"obj": "obj.rune_arrow", "weight": 12, "count": "20..35", "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "40..50", "rolls": 3},   # wiki
            {"obj": "obj.shark", "weight": 12, "count": "2..3", "rolls": 3},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 12, "count": 30, "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 6, "count": "10..15", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.custodian_broken_antler", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.raw_beef", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.huasca_seed", "weight": 1, "count": "2..3", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": "1180..1300", "rolls": 3},   # wiki
            {"obj": "obj.alchemist_ring", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.custodian_antler_guard", "num": 1, "den": 650},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
