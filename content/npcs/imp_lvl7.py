# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Imp."""
template = "melee"
npc_ids = [3134]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 60                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 10)   # wiki
stats = {"attack": 5, "strength": 5, "defence": 6, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -42, "strbns": -37, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Have you checked your pockets lately?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 169     # imp_attack
block_anim = 170      # imp_block
death_anim = 172      # imp_death
death_anim_ticks = 3
extra_anims = {'imp_update_champion_attack': 5285}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.fiendish_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_bead", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.red_bead", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.white_bead", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.yellow_bead", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bolt", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.bluewizhat", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.egg", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.raw_chicken", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.burnt_bread", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.burnt_meat", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cabbage", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bread_dough", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bread", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cooked_meat", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.hammer", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.tinderbox", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.shears", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bucket_empty", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bucket_water", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.jug_empty", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.jug_water", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.pot_empty", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.pot_flour", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.ball_of_wool", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.mind_talisman", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.ashes", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.clay", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cadavaberries", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.grain", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.chefs_hat", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.flier", "weight": 2, "count": 1},   # wiki
            # {"weight": 1, "count": 1},  # VERIFY unresolved: wiki name 'Potion (Apothecary)'
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_imp", "num": 1, "den": 25},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 15, "condition": "wilderness"},   # wiki
        {"obj": "obj.champions_challenge_imp", "num": 1, "den": 5000},   # wiki
    ],
}
