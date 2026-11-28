# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vanguard — spell caster."""
template = "spell_caster"
npc_ids = [7529]
spell = "fire_wave"          # inferred: wiki max_hit=33        VERIFY
max_hit = 33                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 225, "strength": 225, "defence": 240, "hitpoints": 280, "magic": 225, "ranged": 225}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 40, "mbns": 25, "arange": 0, "rngbns": 0, "dstab": 315, "dslash": 340, "dcrush": 400, "dmagic": 110, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 40.0   # wiki
examine = "Formerly a member of Xeric's elite tactical unit."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7436    # vanguard_attack_magic
block_anim = 7435     # vanguard_defend_magic
death_anim = 7432     # vanguard_death
death_anim_ticks = 3
extra_anims = {'vanguard_spawn': 7428, 'vanguard_idle_basic_idle_magic_transition': 7433, 'vanguard_idle_magic': 7434, 'vanguard_idle_magic_idle_basic_transition': 7437, 'vanguard_idle_basic_idle_melee_transition': 7438, 'vanguard_idle_melee': 7439, 'vanguard_defend_melee': 7440, 'vanguard_attack_melee': 7441, 'vanguard_idle_melee_idle_basic_transition': 7442, 'vanguard_idle_basic_idle_ranged_transition': 7443, 'vanguard_idle_ranged': 7444, 'vanguard_defend_ranged': 7445, 'vanguard_attack_ranged': 7446, 'vanguard_idle_ranged_idle_basic_transition': 7447}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.raids_vanguard_book"},   # wiki
        {"obj": "obj.raids_vial_elder_strong_4"},   # wiki
        {"obj": "obj.raids_vial_twisted_strong_4"},   # wiki
        {"obj": "obj.raids_vial_kodai_strong_4"},   # wiki
        {"obj": "obj.raids_vial_xericaid_strong_4", "count": "1..2"},   # wiki
        {"obj": "obj.raids_vial_revitalisation_strong_4", "count": 2},   # wiki
        {"obj": "obj.raids_vial_prayer_strong_4"},   # wiki
    ],
    "main": {
        "total": 3,
        "entries": [
            {"obj": "obj.raids_vial_overload_strong_4", "weight": 1, "count": 1},   # wiki
        ],
    },
}
