# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated imp."""
template = "melee"
npc_ids = [7020]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -42, "strbns": -37, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 169     # imp_attack
block_anim = 170      # imp_block
death_anim = 172      # imp_death
death_anim_ticks = 3
extra_anims = {'imp_update_champion_attack': 5285}   # db — review for spec use

drops = {
    "tertiary": [
        {"obj": "obj.champions_challenge_imp", "num": 1, "den": 5000},   # wiki
    ],
}
