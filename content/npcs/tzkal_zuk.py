# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzKal-Zuk — spell caster."""
template = "spell_caster"
npc_ids = [7706]
spell = "fire_wave"          # inferred: cb=1400        VERIFY
attack_rate = 7                # wiki attack_speed
attack_style = 'typeless magic, typeless ranged'        # wiki
# max_hit above is first of wiki "148&thinsp;{{efn|The damage roll for Zuk's projectile attack consists of a single roll between 0 and the average of its maximum Magic hit and maximum Ranged hit.{{CiteTwitter|author=Mod Ash|url=https://twitter.com/JagexAsh/status/1706977187717320812|date=27 September 2023|archiveurl=https://archive.ph/eN8t5{{^|https://archive.ph/xGK06}}|archivedate=27 September 2023|quote=Your description of "Zuk doing 1 damage roll, with the maxhit being the avg of it's mage+range maxhit" is the correct interpretation. (...)|name=damage}} The max hit of the mage attack is 128, while the range attack's max hit is 169. The melee max hit is 251, but it is never used.}}" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 350, "strength": 600, "defence": 260, "hitpoints": 1200, "magic": 150, "ranged": 400}   # wiki
bonuses = {"attbns": 0, "strbns": 200, "amagic": 550, "mbns": 450, "arange": 550, "rngbns": 200, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 350, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 101890.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 57.5   # wiki
examine = 'An ancient adversary to the TzHaar.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7566    # zuk_attack
block_anim = 7565     # zuk_defend
death_anim = 7562     # zuk_death
death_anim_ticks = 5
extra_anims = {'zuk_spawn': 7563, 'zuk_proj': 7571, 'zuk_proj_short': 10106, 'zuk_spawn_no_rock': 13717}   # db — review for spec use

drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.infernopet", "weight": 1, "count": 1},   # wiki
        ],
    },
}
