# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zalcano."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [9049]
max_hit = 53                    # wiki
attack_rate = 5                # wiki attack_speed
attack_style = 'various'        # wiki
respawn = 37                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 300, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A former demon of Zamorak that has been turned to stone.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8766    # zalcano_attack_loop
block_anim = 8436     # zalcano_defend
death_anim = 8440     # zalcano_death
death_anim_ticks = 10
attack_sounds = ['synth_2524', 'synth_3907']
death_sounds = ['synth_4149']
extra_anims = {'zalcano_attack_melee': 8431, 'zalcano_attack_ranged': 8432, 'zalcano_attack_magic': 8433, 'zalcano_attack_golem': 8434, 'zalcano_attack_rock_fall': 8435, 'zalcano_enchanted_rock_proj': 8451}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.prif_crystal_shard", "count": "1..3"},   # wiki  VERIFY: cache param_46=infernal_ashes
        {"obj": "obj.infernal_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 36,
        "entries": [
            {"obj": "obj.bloodrune", "weight": 1, "count": "64..480"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": "295..926"},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": "201..832"},   # wiki
            {"obj": "obj.lawrune", "weight": 1, "count": "166..790"},   # wiki
            {"obj": "obj.soulrune", "weight": 1, "count": "47..392"},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": "1..937"},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 3, "count": "86..800", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 1, "count": "169..938", "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 2, "count": "56..469", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 2, "count": "51..343", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": "3..31", "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 3, "count": "86..756", "noted": True},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 3, "count": "16..699", "noted": True},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 3, "count": "53..501", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 2, "count": "13..111", "noted": True},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 2, "count": "3..27", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 2, "count": "2..21", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_dragonstone", "weight": 2, "count": "1..12", "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 2, "count": "1..45"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 1, "count": "784..5500", "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.prif_tool_seed", "num": 39, "den": 8000},   # wiki
        {"obj": "obj.zalcano_pickaxe_kit", "num": 1, "den": 750},   # wiki
        {"obj": "obj.zalcanopet", "num": 1, "den": 2250},   # wiki
        {"obj": "obj.uncut_onyx", "num": 1, "den": 8000},   # wiki
    ],
}
