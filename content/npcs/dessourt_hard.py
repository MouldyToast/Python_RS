# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dessourt (hard)."""
template = "melee"
npc_ids = [6311]
attack_rate = 3                # cache param_14
attack_style = 'crush, magic, ranged'        # wiki
# max_hit above is first of wiki "37 (Melee), 5 (Magic), 5 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 198, "strength": 198, "defence": 99, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 50, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 150, "dcrush": 150, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 20.0   # wiki
examine = 'Bad for your teeth...and the rest of your body too.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3507    # dessourt_tot_attack
block_anim = 3505     # dessourt_block
death_anim = 3509     # dessourt_death
death_anim_ticks = 11
extra_anims = {'dessourt_melee_attack': 3508}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.chocolate_dust"},   # cache param_46 (= wiki)
    ],
}
