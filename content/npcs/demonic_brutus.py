# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Demonic Brutus."""
template = "melee"
npc_ids = [15628]
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "43 (Melee), 56+ (Special)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 380, "strength": 418, "defence": 200, "hitpoints": 750, "magic": 272, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 182, "dslash": 65, "dcrush": 216, "dmagic": 520, "dlight": 460, "dstandard": 418, "dheavy": 110}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Doesn't look particularly happy."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13783   # cow_boss_attack
block_anim = 13787    # cow_boss_defend
death_anim = 13784    # cow_boss_death
death_anim_ticks = 4
attack_sounds = ['synth_11204', 'synth_11207', 'synth_11206', 'synth_11205', 'synth_11203', 'synth_11208']
death_sounds = ['synth_11246', 'synth_11245']
extra_anims = {'cow_boss_charge': 13778, 'cow_boss_ghost_charge': 13779, 'cow_boss_heavy_breath': 13780, 'cow_boss_stomp': 13785, 'cow_boss_ghost_stomp': 13786, 'cow_boss_spawn': 13790, 'cow_boss_spirit_stomp': 13791, 'cow_boss_ghost_spirit_stomp': 13792, 'cow_boss_charge_start_fade_out': 13795, 'cow_boss_ghost_charge_start_fade_out': 13796, 'cow_boss_charge_end_fade_in': 13797, 'cow_boss_ghost_charge_end_fade_in': 13798, 'cow_boss_stomp_fade_in': 13799, 'cow_boss_ghost_stomp_fade_in': 13800}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.cow_slippers_recol_4"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.cowbosspet", "num": 1, "den": 400},   # wiki
    ],
}
