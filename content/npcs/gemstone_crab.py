# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gemstone Crab."""
template = "melee"
npc_ids = [14779]
max_hit = 1                    # wiki
attack_rate = 7                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = -12.5   # wiki
examine = 'The shiniest crustacean this side of the shoreline.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12483   # crab_boss_attack
block_anim = 3429     # crab_block
death_anim = 12482    # crab_boss_death
attack_sounds = ['synth_10529', 'synth_10544', 'synth_10545', 'synth_10523', 'synth_10546']
death_sounds = ['synth_10525', 'synth_10551', 'synth_10524', 'synth_10530', 'synth_10550']
extra_anims = {'crab_boss_spawn': 12481, 'crab_boss_remains_idle_spot': 12486}   # db — review for spec use

drops = {
    "main": {
        "total": 32,
        "entries": [
            {"obj": "obj.uncut_opal", "weight": 9, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.uncut_jade", "weight": 9, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.uncut_red_topaz", "weight": 6, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.uncut_sapphire", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.uncut_emerald", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.uncut_ruby", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 1, "count": 1, "rolls": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.uncut_dragonstone", "num": 1, "den": 500, "rolls": 3},   # wiki
        ],
    },
}
