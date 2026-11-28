# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Frenzied ice troll female."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [5825]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 80, "strength": 80, "defence": 40, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 60, "dcrush": 30, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 84.0, "category": 'Trolls', "masters": ['turael', 'spria', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = -100.0   # wiki
examine = 'An ice troll with a bag of rocks. All brawn and no loot.'   # wiki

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
