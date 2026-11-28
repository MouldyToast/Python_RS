# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sotetseg — spell caster."""
template = "spell_caster"
npc_ids = [10868]
spell = "fire_wave"          # inferred: cb=1195        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "45 (Melee), 50 (Ranged), 50 (Magic)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 350, "strength": 250, "defence": 200, "hitpoints": 4000, "magic": 250, "ranged": 250}   # wiki
bonuses = {"attbns": 0, "strbns": 48, "amagic": -10, "mbns": 60, "arange": -10, "rngbns": 60, "dstab": 70, "dslash": 70, "dcrush": 70, "dmagic": 30, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 40.0   # wiki
examine = 'An intruder from the Shadow Realm, corrupted through haemalchemy.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8138    # tob_sotetseg_attack_melee
block_anim = 8137     # tob_sotetseg_idle (idle fallback)
death_anim = 8140     # tob_sotetseg_death
death_anim_ticks = 2
attack_sounds = ['synth_3540']
extra_anims = {'tob_sotetseg_attack_ranged': 8139}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_sotetseg"},   # wiki  VERIFY: cache param_46=big_bones
        # cache param_46=big_bones not in wiki 100% rows — wiki emitted, VERIFY
    ],
    "main": {
        "total": 400,
        "entries": [
            {"obj": "obj.dorgesh_construction_bone", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        ],
    },
}
