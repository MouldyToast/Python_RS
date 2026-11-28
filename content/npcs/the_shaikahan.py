# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Shaikahan."""
template = "melee"
npc_ids = [4708]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 80, "defence": 25, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 10000, "dlight": 10000, "dstandard": 10000, "dheavy": 10000}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A huge beast, resembling in some ways a lion, but mostly a twisted nightmare.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1199    # lion_attack
block_anim = 1200     # lion_block
death_anim = 1201     # lion_death
death_anim_ticks = 3
extra_anims = {'lion_death_hold_last_frame': 1202}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tbwt_beast_bones"},   # cache param_46 (= wiki)
    ],
}
