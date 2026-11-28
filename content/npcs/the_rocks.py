# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The rocks."""
template = "melee"
npc_ids = [15168]
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 190, "strength": 80, "defence": 135, "hitpoints": 130, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 35, "dslash": 60, "dcrush": 35, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 147.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'Keeping cool heads by hitting them with rocks.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.sailing_charting_drink_crate_fishier_stout_ice"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
    ],
}
