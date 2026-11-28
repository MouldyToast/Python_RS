# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Thrower troll."""
template = "ranged"
npc_ids = [4135, 4136, 4137, 4138, 4139]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 10                    # wiki
attack_rate = 7                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 30, "strength": 95, "defence": 15, "hitpoints": 95, "magic": 0, "ranged": 60}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 200, "dlight": 200, "dstandard": 120, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 95.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = "Small for a troll, but it's mean, ugly and throws rocks."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
