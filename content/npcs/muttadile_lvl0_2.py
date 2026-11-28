# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Muttadile."""
template = "ranged"
npc_ids = [7563]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, ranged, magic'        # wiki
# max_hit above is first of wiki "106 (Stomp), 71 (Melee), 67 (Ranged), 34 (Magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 375, "strength": 375, "defence": 330, "hitpoints": 375, "magic": 375, "ranged": 375}   # wiki
bonuses = {"attbns": 88, "strbns": 55, "amagic": 0, "mbns": -8, "arange": 82, "rngbns": 47, "dstab": -5, "dslash": 82, "dcrush": 60, "dmagic": 75, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 32.5   # wiki
examine = 'A mutated guardian of Xeric.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7420    # dohgadyle_bite
block_anim = 7418     # dohgadyle_defend
death_anim = 7426     # dohgadyle_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.raids_houndmaster_book"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_vial_overload_strong_4"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_vial_prayer_strong_4"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_vial_xericaid_strong_4"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_vial_revitalisation_strong_4"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.raids_stinkhorn_mushroom", "count": 2},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
