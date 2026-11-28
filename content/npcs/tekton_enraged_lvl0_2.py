# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tekton (enraged)."""
template = "melee"
npc_ids = [7544]
max_hit = 87                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'stab, slash, crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 20)   # wiki
stats = {"attack": 585, "strength": 585, "defence": 246, "hitpoints": 450, "magic": 246, "ranged": 1}   # wiki
bonuses = {"attbns": 64, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 280, "dslash": 290, "dcrush": 180, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 77.5   # wiki
examine = "Xeric's former artisan in a rage."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7482    # tekton_attack_stab
block_anim = 7481     # tekton_ready_defend
death_anim = 7495     # tekton_death
death_anim_ticks = 3
attack_sounds = ['synth_3836']
extra_anims = {'tekton_spawn': 7473, 'tekton_slash': 7483, 'tekton_hammer_crush': 7484, 'tekton_ready_defend_enraged': 7491, 'tekton_hammer_crush_enraged': 7492, 'tekton_attack_stab_enraged': 7493, 'tekton_slash_enraged': 7494}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.raids_tekton_book"},   # wiki
        {"obj": "obj.raids_stinkhorn_mushroom", "count": 5},   # wiki
        {"obj": "obj.raids_vial_overload_strong_4", "count": 2},   # wiki
        {"obj": "obj.raids_vial_prayer_strong_4"},   # wiki
        {"obj": "obj.raids_vial_revitalisation_strong_4"},   # wiki
    ],
    "main": {
        "total": 450,
        "entries": [
            {"obj": "obj.onyx", "weight": 1, "count": 1},   # wiki
        ],
    },
}
