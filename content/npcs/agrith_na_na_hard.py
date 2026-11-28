# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Agrith-Na-Na (hard) — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [6308]
spell = "fire_wave"          # inferred: cb=235        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
# max_hit above is first of wiki "31 (melee), 16 (magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 166, "strength": 300, "defence": 82, "hitpoints": 255, "magic": 200, "ranged": 200}   # wiki
bonuses = {"attbns": 100, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 60, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 17.5   # wiki
examine = 'Big, scary, angry and a good source of energy.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3501    # agrith_nana_attack
block_anim = 3500     # agrith_nana_block
death_anim = 3503     # agrith_nana_death
death_anim_ticks = 7
extra_anims = {'agrith_nana_ranged_attack': 3502}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.banana"},   # cache param_46 (= wiki)
    ],
}
