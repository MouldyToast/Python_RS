# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Icelord."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [852]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 40, "strength": 40, "defence": 40, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Ice Warriors', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'Sturdy cold being.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5724    # peng_icelord_attack
block_anim = 5723     # peng_icelord_defend
death_anim = 5726     # peng_icelord_death
death_anim_ticks = 4
extra_anims = {'peng_icelord_ranged_attack': 5725, 'peng_icelord_icicle_proj': 5727}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
