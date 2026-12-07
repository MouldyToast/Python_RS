"""
combat_attack_resolver.py — attack-kind resolution + weapon
type/style tables + combat varbit accessors
"""

__all__ = [
    "MAGIC_ATTACK_RANGE",
    "MAX_ATTACK_RANGE",
    "VARP_COM_MODE",
    "attack_range",
    "autocast_enabled",
    "autocast_spell",
    "combat_stance",
    "defensive_casting",
    "get_attack_style",
    "get_attack_type",
    "resolve_attack_style",
    "resolve_attack_type",
    "resolve_autocast_spell",
    "resolve_combat_attack",
    "spellbook",
    "weapon_attack_range",
]

import logging

from api.combat.combat_commons import (
    AttackStyle, AttackType, CombatAttack, CombatStance, LONGRANGE_RANGE_BONUS, MAX_ATTACK_RANGE,
    MagicAttackStyle, MeleeAttackStyle, MeleeAttackType, RANGED_CATEGORIES,
    RangedAttackStyle, RangedAttackType, Spellbook,
    VARBIT_AUTOCAST_DEFMODE, VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL,
)
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.combat.combat_weapon.combat_equipment import WEAPON_CATEGORY_IDS
from api.combat.combat_manager.magic_rune_manager import VARBIT_SPELLBOOK

logger = logging.getLogger("rsprox.combat")

VARP_COM_MODE = 43           # varp.com_mode (combat stance 0..3)
MAGIC_ATTACK_RANGE = MAX_ATTACK_RANGE
_MELEE_ATTACK_TYPES = {"stab": AttackType.Stab, "slash": AttackType.Slash, "crush": AttackType.Crush}
_MELEE_XP_STYLES = {
    "accurate": AttackStyle.AccurateMelee,
    "aggressive": AttackStyle.AggressiveMelee,
    "controlled": AttackStyle.ControlledMelee,
    "defensive": AttackStyle.DefensiveMelee,
}
_RANGED_ATTACK_TYPES = {"light": AttackType.Light, "standard": AttackType.Standard, "heavy": AttackType.Heavy}
_RANGED_XP_STYLES = {
    "accurate": AttackStyle.AccurateRanged,
    "rapid": AttackStyle.RapidRanged,
    "longrange": AttackStyle.LongrangeRanged,
}

# ---------------------------------------------------------------------------
# Weapon category -> packed per-stance type/style tables.
# Generated from OpenRune-Server .data/raw-cache/server/enums.toml
# (enum.weapon_attack_types / enum.weapon_attack_styles, keyed by
# WeaponCategory id — matches combat_equipment.WEAPON_CATEGORY_IDS).
# Do not hand-edit; regenerate if OpenRune updates the data.
# ---------------------------------------------------------------------------

_WEAPON_ATTACK_TYPES = {
    0: 1563, 1: 1234, 2: 1563, 3: 3126, 4: 1106, 5: 3647, 6: 306,
    7: 3647, 8: 24, 9: 1106, 10: 1234, 11: 713, 12: 529, 13: 1563,
    14: 1234, 15: 721, 16: 1627, 17: 649, 18: 1563, 19: 2605,
    20: 1042, 21: 1553, 22: 1234, 24: 2084, 27: 1563, 28: 3,
}

_WEAPON_ATTACK_STYLES = {
    0: 16434, 1: 17202, 2: 16434, 3: 28773, 4: 16690, 5: 28773,
    6: 1123, 7: 28773, 8: 48, 9: 16690, 10: 17202, 11: 17202,
    12: 16433, 13: 16434, 14: 17202, 15: 16657, 16: 16690, 17: 17202,
    18: 16434, 19: 28773, 20: 16402, 21: 16434, 22: 17202, 24: 37000,
    27: 12339, 28: 12290,
}

# types/Internals.kt: 3 bits per stance; styles/Internals.kt: 4 bits.
_TYPE_BITS, _STYLE_BITS = 3, 4


def _unpack(packed, stance, bits):
    return (packed >> (stance * bits)) & ((1 << bits) - 1)


def resolve_attack_type(category_id, stance):
    """AttackType for a weapon category + combat stance (0..3), or
    None (OpenRune AttackTypes.resolve)."""
    if category_id == WEAPON_CATEGORY_IDS["ExtendingChainmace"]:
        return AttackType.Crush
    packed = _WEAPON_ATTACK_TYPES.get(category_id)
    if packed is None:
        return None
    return AttackType.get(_unpack(packed, stance & 3, _TYPE_BITS))


def resolve_attack_style(category_id, stance):
    """AttackStyle for a weapon category + combat stance (0..3), or
    None (OpenRune AttackStyles.resolve)."""
    if category_id == WEAPON_CATEGORY_IDS["ExtendingChainmace"]:
        return AttackStyle.AggressiveMelee if stance & 3 in (1, 2) else AttackStyle.AccurateMelee
    packed = _WEAPON_ATTACK_STYLES.get(category_id)
    if packed is None:
        return None
    return AttackStyle.get(_unpack(packed, stance & 3, _STYLE_BITS))


def _weapon_category_id(equipment, weapon):
    obj_id = weapon[0] if weapon is not None else None
    category = equipment.weapon_fx(obj_id).category
    cat_id = WEAPON_CATEGORY_IDS.get(category)
    if cat_id is None:
        logger.warning("resolver: unknown weapon category %r (obj %s)",
                       category, obj_id)
        return 0  # Unarmed
    return cat_id


def get_attack_type(session, equipment):
    """AttackType for the wielded weapon at the current combat stance
    (OpenRune AttackTypes.get)."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    stance = session.varps.get_varp(VARP_COM_MODE)
    if weapon and equipment.weapon_fx(weapon[0]).category in RANGED_CATEGORIES:
        return _RANGED_ATTACK_TYPES[equipment.ranged_fight_style(weapon[0], stance).attack_type]
    style = equipment.melee_fight_style(weapon[0], stance) if weapon else None
    if style is not None:
        return _MELEE_ATTACK_TYPES[style.attack_type]
    return resolve_attack_type(_weapon_category_id(equipment, weapon),
                               stance)


def get_attack_style(session, equipment):
    """AttackStyle for the wielded weapon at the current combat stance
    (OpenRune AttackStyles.get)."""
    weapon = session.worn[WEARPOS_RIGHTHAND]
    stance = session.varps.get_varp(VARP_COM_MODE)
    if weapon and equipment.weapon_fx(weapon[0]).category in RANGED_CATEGORIES:
        return _RANGED_XP_STYLES[equipment.ranged_fight_style(weapon[0], stance).name]
    style = equipment.melee_fight_style(weapon[0], stance) if weapon else None
    if style is not None:
        return _MELEE_XP_STYLES[style.xp_style]
    return resolve_attack_style(_weapon_category_id(equipment, weapon),
                                stance)


# ---------------------------------------------------------------------------
# Varbit / varp accessors (OpenRune PlayerProperties.kt)
# ---------------------------------------------------------------------------

def spellbook(session):
    return (Spellbook.get(session.varps.get_varbit(VARBIT_SPELLBOOK))
            or Spellbook.Standard)


def autocast_enabled(session):
    return session.varps.get_varbit(VARBIT_AUTOCAST_SET) == 1


def autocast_spell(session):
    return session.varps.get_varbit(VARBIT_AUTOCAST_SPELL)


def defensive_casting(session):
    return session.varps.get_varbit(VARBIT_AUTOCAST_DEFMODE) == 1


def combat_stance(session):
    return (CombatStance.get(session.varps.get_varp(VARP_COM_MODE))
            or CombatStance.Stance1)


# ---------------------------------------------------------------------------
# Attack range (OpenRune PlayerCommons.attackRange/weaponAttackRange)
# ---------------------------------------------------------------------------

def attack_range(session, equipment, style):
    if autocast_enabled(session) and autocast_spell(session) > 0:
        return MAGIC_ATTACK_RANGE
    return weapon_attack_range(session, equipment, style)


def weapon_attack_range(session, equipment, style):
    weapon = session.worn[WEARPOS_RIGHTHAND]
    rng = 1
    if weapon is not None:
        rng = equipment.weapon_fx(weapon[0]).attack_range
        if style is AttackStyle.LongrangeRanged:
            rng += LONGRANGE_RANGE_BONUS
    return min(MAX_ATTACK_RANGE, max(1, rng))


# ---------------------------------------------------------------------------
# resolve_combat_attack (OpenRune PlayerCommons.resolveCombatAttack)
# ---------------------------------------------------------------------------

def resolve_combat_attack(weapon, atk_type, style, spell,
                          defensive=False, stance=None):
    """Decide the CombatAttack kind:
      spell selected           -> Spell(weapon, spell, defensive)
      magic-typed weapon       -> Staff(weapon, magic style)
      ranged-typed weapon      -> Ranged(weapon, ranged type, style)
      otherwise                -> Melee(weapon, melee type, style, stance)
    """
    if spell is not None:
        return CombatAttack.Spell(weapon=weapon, spell=spell,
                                  defensive=defensive)

    if atk_type is not None and atk_type.is_magic:
        if style is not None and not style.is_magic:
            raise RuntimeError(
                f"Expected attack style to be magic-based: style={style}, "
                f"type={atk_type}, weapon={weapon}")
        if weapon is None:
            raise RuntimeError(
                f"Expected valid weapon for magic-staff-based attack: "
                f"style={style}, type={atk_type}")
        return CombatAttack.Staff(weapon=weapon,
                                  style=MagicAttackStyle.from_style(style))

    if atk_type is not None and atk_type.is_ranged:
        if style is not None and not style.is_ranged:
            raise RuntimeError(
                f"Expected attack style to be ranged-based: style={style}, "
                f"type={atk_type}, weapon={weapon}")
        if weapon is None:
            raise RuntimeError(
                f"Expected valid weapon for ranged-based attack: "
                f"style={style}, type={atk_type}")
        return CombatAttack.Ranged(
            weapon=weapon,
            type=RangedAttackType.from_type(atk_type),
            style=RangedAttackStyle.from_style(style))

    return CombatAttack.Melee(
        weapon=weapon,
        type=MeleeAttackType.from_type(atk_type),
        style=MeleeAttackStyle.from_style(style),
        stance=stance)


# ---------------------------------------------------------------------------
# resolve_autocast_spell (OpenRune PlayerCommons.resolveAutocastSpell)
# ---------------------------------------------------------------------------

def resolve_autocast_spell(session, spells, runes, autocast_weapons=None):
    """The autocast MagicSpell for this swing, or None. Mirrors
    OpenRune: requires autocast enabled + a wielded weapon + a
    registered autocast id; wrong-spellbook clears autocast with a
    message; rune shortage clears autocast silently (can_cast_spell
    sends its own missing-rune message)."""
    if not autocast_enabled(session):
        return None
    weapon = session.worn[WEARPOS_RIGHTHAND]
    if weapon is None:
        return None
    spell = spells.get_autocast_spell(autocast_spell(session))
    if spell is None:
        return None

    if spell.spellbook is not spellbook(session):
        from api.player_output.ui_api import mes
        mes(session, "You can't autocast that spell with your current "
                     "active spellbook.")
        _reset_autocast(session, autocast_weapons, weapon)
        return None

    if autocast_weapons is not None:
        if not autocast_weapons.can_staff_autocast(
                session, weapon, autocast_spell(session)):
            return None

    if not runes.can_cast_spell(session, spell):
        _reset_autocast(session, autocast_weapons, weapon)
        return None

    return spell


def _reset_autocast(session, autocast_weapons, weapon):
    session.varps.set_varbit(VARBIT_AUTOCAST_SET, 0)
    if autocast_weapons is not None:
        autocast_weapons.reset(session, weapon)
    else:
        session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, 0)
