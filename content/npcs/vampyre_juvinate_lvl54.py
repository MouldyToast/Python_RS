# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vampyre Juvinate."""
template = "melee"
npc_ids = [3694, 3695, 3698, 3699, 4427, 4428, 4429, 4430, 4432, 4487, 9727, 9728, 9729, 9730]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 26                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 40, "strength": 40, "defence": 30, "hitpoints": 85, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 85.0, "category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "A juvinate vampyre.<br/>'''When bound by Retainer:''' A juvinate vampyre, held in a powerful spell."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4701    # myq3_vampire_grounded_attack
block_anim = 4704     # myq3_vampire_grounded_defend_female
death_anim = 4708     # myq3_vampire_grounded_death
death_anim_ticks = 3
extra_anims = {'myq3_vampire_grounded_defend_male': 4705}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vampire_dust"},   # cache param_46 (= wiki)
    ],
}
