# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Mimic — spell caster."""
template = "spell_caster"
npc_ids = [8633]
spell = "fire_wave"          # inferred: wiki max_hit=23        VERIFY
max_hit = 23                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'crush, magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 185, "strength": 120, "defence": 120, "hitpoints": 230, "magic": 60, "ranged": 1}   # wiki
bonuses = {"attbns": 135, "strbns": 48, "amagic": 180, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 160, "dslash": 165, "dcrush": 150, "dmagic": 30, "dlight": 145, "dstandard": 145, "dheavy": 145}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 25.0   # wiki
examine = "Oh great, it's a casket that's come to life."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8308    # mimic_melee
block_anim = 8307     # mimic_ready (idle fallback)
death_anim = 8310     # mimic_death
death_anim_ticks = 4
extra_anims = {'mimic_charge_ranged': 8309}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.plank_mahogany"},   # cache param_46 (= wiki)
        {"obj": "obj.plank_mahogany"},   # cache param_46 (= wiki)
    ],
}
