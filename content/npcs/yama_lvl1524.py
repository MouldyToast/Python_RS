# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yama — spell caster."""
template = "spell_caster"
npc_ids = [15700]
spell = "fire_wave"          # inferred: cb=1524        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'melee (slash), ranged, magic'        # wiki
# max_hit above is first of wiki "46 (auto-attacks), 162 (Meteor Strike), 80 (Shadow Stomp)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 449, "dstandard": 297, "dheavy": 449}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False}   # wiki
xp_bonus = 82.5   # wiki

drops = {
    "always": [
        {"obj": "obj.cosmic_soul_catalyst", "count": 2000},   # wiki
        {"obj": "obj.diabolic_worms", "count": 250},   # wiki
        {"obj": "obj.oathplate_shards", "count": 45},   # wiki
        {"obj": "obj.oathplate_helm"},   # wiki
        {"obj": "obj.oathplate_chest"},   # wiki
        {"obj": "obj.oathplate_legs"},   # wiki
        {"obj": "obj.soulflame_horn"},   # wiki
        {"obj": "obj.yama_binding_contract"},   # wiki
        {"obj": "obj.purifying_sigil_top"},   # wiki
        {"obj": "obj.yama_special_contract"},   # wiki
        {"obj": "obj.purifying_sigil_bottom"},   # wiki
        {"obj": "obj.yama_spell_contract"},   # wiki
        {"obj": "obj.purifying_sigil_left"},   # wiki
        {"obj": "obj.yama_heavyranged_contract"},   # wiki
        {"obj": "obj.purifying_sigil_right"},   # wiki
        {"obj": "obj.yama_2h_contract"},   # wiki
        {"obj": "obj.purifying_sigil_middle"},   # wiki
        {"obj": "obj.yama_pet_contract"},   # wiki
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.yamapet", "weight": 1, "count": 1},   # wiki
        ],
    },
}
