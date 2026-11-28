# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corporeal Beast — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [319]
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "33 (Melee), 65 (Magic), 51 (Stomp)" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 10)   # wiki
stats = {"attack": 320, "strength": 320, "defence": 310, "hitpoints": 2000, "magic": 350, "ranged": 150}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 200, "dcrush": 100, "dmagic": 150, "dlight": 230, "dstandard": 230, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 55.0   # wiki
examine = 'A vision of supernatural horror.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1682    # corpbeast_stomp_attack
block_anim = 1677     # corpbeast_defend
death_anim = 1676     # corpbeast_death
death_anim_ticks = 5
attack_sounds = ['synth_3894']
death_sounds = ['synth_3906', 'synth_3914']
extra_anims = {'corpbeast_sprite_shoot_1': 1679, 'corpbeast_sprite_shoot_2': 1680, 'corpbeast_sprite_shoot_3': 1681, 'corpbeast_swiping_attack': 1683, 'corpbeast_doublestomp_spotanim': 1687}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (no wiki 100% section)
    ],
    "main": {
        "total": 512,
        "entries": [
            {"obj": "obj.mystic_robe_top", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_bottom", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.mystic_fire_staff", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.spirit_shield", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.soulrune", "weight": 32, "count": 250},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 24, "count": 250},   # wiki
            {"obj": "obj.deathrune", "weight": 22, "count": 300},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_onyx_enchanted", "weight": 20, "count": 175},   # wiki
            {"obj": "obj.mcannonball", "weight": 17, "count": 2000},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 17, "count": 750},   # wiki
            {"obj": "obj.lawrune", "weight": 17, "count": 250},   # wiki
            {"obj": "obj.cosmicrune", "weight": 17, "count": 500},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 21, "count": 70, "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 21, "count": 2500, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 18, "count": 35, "noted": True},   # wiki
            {"obj": "obj.cert_dragonhide_green", "weight": 18, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 17, "count": 125, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 12, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_plank_teak", "weight": 12, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_mahogany_logs", "weight": 12, "count": 150, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 12, "count": 75, "noted": True},   # wiki
            {"obj": "obj.potato_tuna+sweetcorn", "weight": 20, "count": 30},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 17, "count": 120, "noted": True},   # wiki
            {"obj": "obj.cert_desert_goat_horn", "weight": 17, "count": 120, "noted": True},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 15, "count": 24},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": "20000..50000"},   # wiki
            {"obj": "obj.cert_antidote++4", "weight": 10, "count": 40, "noted": True},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 5, "count": 10},   # wiki
            {"obj": "obj.holy_elixir", "weight": 3, "count": 1},   # wiki
            {"shared": "gem", "weight": 12},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 200, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_spirits", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.corepet", "num": 1, "den": 5000},   # wiki
    ],
}

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)
