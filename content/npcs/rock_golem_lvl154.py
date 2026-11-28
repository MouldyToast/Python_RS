# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rock Golem."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [6730]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 130, "strength": 130, "defence": 130, "hitpoints": 150, "magic": 1, "ranged": 80}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -97.5   # wiki
examine = 'Rock with attitude.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 153     # golem_attack
block_anim = 154      # golem_block
death_anim = 156      # golem_death
death_anim_ticks = 1
extra_anims = {'golem_ranged_attack': 5347, 'golem_rock_projectile_spotanim': 5348}   # db — review for spec use

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_pickaxe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamant_pickaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 30, "count": 5},   # wiki
            {"obj": "obj.earthrune", "weight": 4, "count": 42},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.bronze_bar", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.iron_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.copper_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 25, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_ore", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.runite_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.hammer", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.dwarven_stout", "weight": 13, "count": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
}
