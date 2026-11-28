# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Porazdir — spell caster."""
template = "spell_caster"
npc_ids = [7860]
spell = "fire_wave"          # inferred: cb=235        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'magic, slash'        # wiki
# max_hit above is first of wiki "43 (Magic), 16 (Melee)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 150, "defence": 100, "hitpoints": 320, "magic": 180, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 80, "mbns": 80, "arange": 0, "rngbns": 0, "dstab": 200, "dslash": 200, "dcrush": 200, "dmagic": -60, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 376.0, "category": 'Black Demons', "masters": ['krystilia', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 20.0   # wiki
examine = 'A rage-filled Zamorakian Demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7840    # zamorak_demon_boss_attack_melee
block_anim = 7838     # zamorak_demon_boss_defend
death_anim = 7843     # zamorak_demon_boss_death
death_anim_ticks = 3
extra_anims = {'zamorak_demon_boss_attack_magic': 7841, 'zamorak_demon_boss_spawn': 7842}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ma2_zamorak_heart"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
