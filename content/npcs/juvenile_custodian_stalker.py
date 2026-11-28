# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Juvenile custodian stalker."""
# classification: wiki attack_style override ('crush, bleed')
template = "melee"
npc_ids = [14702]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, bleed'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 95, "strength": 55, "defence": 45, "hitpoints": 135, "magic": 25, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 5, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": -10, "dcrush": 50, "dmagic": 35, "dlight": -10, "dstandard": 5, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 135.0, "category": 'Custodian Stalker', "masters": ['Chaeldar', 'Nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Not fully grown.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12369   # npc_custodian_stalker02_attack01
block_anim = 12363    # npc_custodian_stalker02_ready01 (idle fallback)
death_anim = 12368    # npc_custodian_stalker02_death01
attack_sounds = ['synth_10435', 'synth_10425']
death_sounds = ['synth_10429', 'synth_10433', 'synth_10454', 'synth_10443']
extra_anims = {'npc_custodian_stalker02_stomp01': 12366}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 160,
        "entries": [
            {"obj": "obj.mcannonball", "weight": 20, "count": "10..15"},   # wiki
            {"obj": "obj.airrune", "weight": 20, "count": 100},   # wiki
            {"obj": "obj.firerune", "weight": 20, "count": 50},   # wiki
            {"obj": "obj.rune_arrow", "weight": 12, "count": "5..20"},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "10..26"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 12, "count": 15, "noted": True},   # wiki
            {"obj": "obj.swordfish", "weight": 8, "count": "2..3"},   # wiki
            {"obj": "obj.raw_beef", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": "400..750"},   # wiki
            {"obj": "obj.adamant_scimitar", "weight": 16, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.custodian_broken_antler", "num": 1, "den": 15},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
