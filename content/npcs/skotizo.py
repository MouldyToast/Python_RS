# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skotizo."""
template = "melee"
npc_ids = [7286]
max_hit = 38                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'stab, magic'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 240, "strength": 250, "defence": 200, "hitpoints": 450, "magic": 280, "ranged": 1}   # wiki
bonuses = {"attbns": 160, "strbns": 31, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 80, "dslash": 80, "dcrush": 80, "dmagic": 80, "dlight": 130, "dstandard": 130, "dheavy": 130}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 618.5, "category": 'Black Demons, Greater Demons', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 37.5   # wiki
examine = 'A darkly altared demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4678    # demon_update_attack
block_anim = 4676     # demon_update_defend
death_anim = 4677     # demon_update_death
death_anim_ticks = 6
extra_anims = {'demon_update_fireball_spotanim': 4631, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Always'
# drops VERIFY (scraper): main weights sum 199 > modal denominator 100; total widened
drops = {
    "always": [
        {"obj": "obj.infernal_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 199,
        "entries": [
            {"obj": "obj.cata_shard", "weight": 75, "count": 1},   # wiki
            {"obj": "obj.cata_shard", "weight": 15, "count": 2},   # wiki
            {"obj": "obj.cata_shard", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.cata_shard", "weight": 4, "count": 4},   # wiki
            {"obj": "obj.cata_shard", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.cert_rune_platebody", "weight": 7, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_rune_platelegs", "weight": 7, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_rune_plateskirt", "weight": 7, "count": 3, "noted": True},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 500},   # wiki
            {"obj": "obj.soulrune", "weight": 7, "count": 450},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 450},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 7, "count": 75, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 7, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 7, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_raw_anglerfish", "weight": 7, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 7, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_plank_mahogany", "weight": 7, "count": 150, "noted": True},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 7, "count": 25, "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 7, "count": 40},   # wiki
            {"obj": "obj.dragonshield_a", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_uncut_dragonstone", "num": 9, "den": 1000, "count": 10, "noted": True},   # wiki
            {"obj": "obj.uncut_onyx", "num": 1, "den": 1000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 5, "clue": "elite"},   # wiki
        {"obj": "obj.arceuus_corpse_demon", "num": 1, "den": 10},   # wiki
        {"obj": "obj.cata_boss_claw", "num": 1, "den": 25},   # wiki
        {"obj": "obj.skotizopet", "num": 1, "den": 65},   # wiki
        {"obj": "obj.cata_totem1", "num": 3, "den": 128},   # wiki
        {"obj": "obj.cata_totem2", "num": 3, "den": 128},   # wiki
        {"obj": "obj.cata_totem3", "num": 3, "den": 128},   # wiki
        {"obj": "obj.cata_totem", "num": 1, "den": 128},   # wiki
        {"obj": "obj.jar_of_darkness", "num": 1, "den": 200},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
