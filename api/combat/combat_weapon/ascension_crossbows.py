"""Revision-243 Ascension crossbow shot data and enchanted bolt effects."""

import random

from api.player_output.output import _send_npc_spotanim, _synth_sound


ASCENSION_CROSSBOWS = 34681
DIAMOND_ASCENSION_BOLTS_ENCHANTED = 34696
ONYX_ASCENSION_BOLTS_ENCHANTED = 34708
ASCENSION_BOLT_PROJECTILES = {
    34684: 4437,  # Plain
    34690: 4439,  # Diamond
    DIAMOND_ASCENSION_BOLTS_ENCHANTED: 4439,
    34702: 4438,  # Onyx
    ONYX_ASCENSION_BOLTS_ENCHANTED: 4438,
}


def shot_animation(combat, left_sequence):
    """TSPS starts with the right crossbow and remembers the side across targets."""
    combat.ascension_last_shot_right = not combat.ascension_last_shot_right
    return 15116 if combat.ascension_last_shot_right else left_sequence


def _life_leech_on_land(session, _state, _npc, damage, _tick):
    from content.consumables.consumables import _heal

    _heal(session, damage // 4)


def roll_bolt_effect(session, npc, ammo_id, max_hit, accurate, damage, delay):
    """Apply TSPS's PvN bolt rules with the Ascension crossbows' 0.5 chance."""
    on_land = None
    if ammo_id == DIAMOND_ASCENSION_BOLTS_ENCHANTED and random.random() < 0.05:
        # Diamond ignores accuracy and rerolls from 115% max.
        damage = random.randint(0, max_hit * 115 // 100)
        _send_npc_spotanim(session, npc.index, 758, delay=delay)
        _synth_sound(session, 2913, delay=delay)
    elif ammo_id == ONYX_ASCENSION_BOLTS_ENCHANTED and accurate:
        from api.combat.combat_formulas.combat_attributes import PARAM_UNDEAD

        definition = getattr(npc, "defn", None)
        if random.random() < 0.055 and not (definition and definition.param_int(PARAM_UNDEAD)):
            damage = random.randint(0, max_hit * 120 // 100)
            _send_npc_spotanim(session, npc.index, 753, delay=delay)
            _synth_sound(session, 2917, delay=delay)
            on_land = _life_leech_on_land
    return damage, on_land
