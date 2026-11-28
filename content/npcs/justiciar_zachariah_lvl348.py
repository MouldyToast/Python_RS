# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Justiciar Zachariah — spell caster."""
template = "spell_caster"
npc_ids = [7858]
spell = "fire_wave"          # inferred: cb=348        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'magic, slash'        # wiki
# max_hit above is first of wiki "43 (melee), 26 (magic)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 500, "strength": 250, "defence": 100, "hitpoints": 320, "magic": 180, "ranged": 1}   # wiki
bonuses = {"attbns": 200, "strbns": 0, "amagic": 80, "mbns": 80, "arange": 0, "rngbns": 0, "dstab": 200, "dslash": 200, "dcrush": 200, "dmagic": -60, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 55.0   # wiki
examine = 'A powerful Saradominist justiciar.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7853    # wild_zealot_slash
block_anim = 7965     # wild_zealot_defend
death_anim = 7854     # wild_zealot_death
death_anim_ticks = 3
extra_anims = {'wild_zealot_magic': 7962, 'wild_zealot_magic2': 7963, 'wild_zealot_spawn': 7964}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ma2_saradomin_heart"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
    ],
}
