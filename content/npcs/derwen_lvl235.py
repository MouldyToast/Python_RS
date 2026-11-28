# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Derwen — spell caster."""
template = "spell_caster"
npc_ids = [7859]
spell = "fire_wave"          # inferred: cb=235        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'magic, crush'        # wiki
# max_hit above is first of wiki "43 (Magic), 16 (Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 150, "defence": 100, "hitpoints": 320, "magic": 80, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 180, "mbns": 80, "arange": 0, "rngbns": 0, "dstab": 200, "dslash": 200, "dcrush": 200, "dmagic": -60, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 20.0   # wiki
examine = 'An ancient Guthixian Ent.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7848    # ent_boss_attack_melee
block_anim = 7846     # ent_boss_defend
death_anim = 7850     # ent_boss_attack_death
death_anim_ticks = 3
extra_anims = {'ent_boss_spawn': 7844, 'ent_boss_attack_magic': 7849}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ma2_guthix_heart"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
