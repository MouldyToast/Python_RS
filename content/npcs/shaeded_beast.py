# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shaeded Beast — spell caster."""
template = "spell_caster"
npc_ids = [8709]
spell = "fire_wave"          # inferred: wiki max_hit=30        VERIFY
max_hit = 30                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 50, "strength": 80, "defence": 50, "hitpoints": 210, "magic": 250, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 10, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 30, "dcrush": 100, "dmagic": 150, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 2.5   # wiki
examine = 'A terrible creature manipulating the powers of the dark altar.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5617    # lotr_tarn_razorlor_mutant_attack
block_anim = 5618     # lotr_tarn_razorlor_mutant_defend
death_anim = 5619     # lotr_tarn_razorlor_mutant_death
death_anim_ticks = 6

drops = {
    "always": [
        {"obj": "obj.hosdun_temple_coin"},   # cache param_46 (= wiki)
    ],
}
