"""Osmumten's fang passives from TSPS OsmumtensFang.EquipmentEffects.js."""

from random import randint

from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from content.bosses.instances.toa_shared import in_tombs

FANG_NAMES = {"osmumten's fang", "osmumten's fang (or)"}


def fang_wielder(equipment, session):
    weapon = session.worn[WEARPOS_RIGHTHAND]
    return weapon is not None and str(equipment.name(weapon[0]) or "").lower() in FANG_NAMES


def roll_up_to(maximum):
    return randint(0, max(0, maximum))


def second_accuracy_roll(session, attack_type, attack, defence, defence_rolled):
    if attack_type != "stab":
        return False
    if in_tombs(session):
        defence_rolled = roll_up_to(defence)
    return roll_up_to(attack) > defence_rolled


def narrowed_damage(maximum):
    shrink = maximum * 3 // 20
    return shrink + roll_up_to(maximum - 2 * shrink)


def roll_damage(session, attack_type, attack, defence, maximum, *, eviscerate=False):
    if eviscerate:
        attack = attack * 3 // 2
    attack_rolled = roll_up_to(attack)
    defence_rolled = roll_up_to(defence)
    if attack_rolled <= defence_rolled and not second_accuracy_roll(
            session, attack_type, attack, defence, defence_rolled):
        return 0

    if eviscerate:
        minimum = maximum * 3 // 20
        rolled = minimum + roll_up_to(maximum - minimum)
    else:
        # CombatFactory rolls the ordinary bound before the hit-rolled hook replaces it.
        rolled = roll_up_to(maximum)
        if maximum > 0:
            rolled = narrowed_damage(maximum)
    # TSPS converts a successful zero to one when the hit has a positive maximum.
    return max(1, rolled) if maximum > 0 else rolled
