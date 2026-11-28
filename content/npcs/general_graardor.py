# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""General Graardor — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [2215]
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "60 (melee), 35 (ranged)" (multi-style)   VERIFY
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 280, "strength": 350, "defence": 250, "hitpoints": 255, "magic": 80, "ranged": 350}   # wiki
bonuses = {"attbns": 120, "strbns": 43, "amagic": 0, "mbns": 0, "arange": 100, "rngbns": 40, "dstab": 90, "dslash": 90, "dcrush": 90, "dmagic": 298, "dlight": 90, "dstandard": 90, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 338.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 32.5   # wiki
examine = 'A huge war chief.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7018    # godwars_bandos_attack
block_anim = 7019     # godwars_bandos_defend
death_anim = 7020     # godwars_bandos_death
death_anim_ticks = 4
attack_sounds = ['synth_3843']
death_sounds = ['synth_3834', 'synth_3859']
extra_anims = {'godwars_bandos_ranged': 7021, 'godwars_bandos_proj': 7022, 'godwars_bandos_spot': 7023, 'godwars_bandos_attack_loop': 8765}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Coins' 31.7/127 -> 32
# drops VERIFY (scraper): main weight rounded: 'Coins' 1.25/127 -> 1
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.nex_frozen_key_bandos"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.rune_longsword", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_platebody", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 32, "count": "19500..20000"},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 8, "count": 3, "noted": True},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.4dose2restore", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 8, "count": "15..20", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": "115..120", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 8, "count": "15..20", "noted": True},   # wiki
            {"obj": "obj.naturerune", "weight": 8, "count": "65..70"},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": "20100..20600"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.bandos_chestplate", "num": 1, "den": 381},   # wiki
            {"obj": "obj.bandos_skirt", "num": 1, "den": 381},   # wiki
            {"obj": "obj.bandos_boots", "num": 1, "den": 381},   # wiki
            {"obj": "obj.godwars_godsword_hilt_bandos", "num": 1, "den": 508},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 762},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 250, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.bandospet", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)
