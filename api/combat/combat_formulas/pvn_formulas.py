"""
pvn_formulas.py — all PvN accuracy and max-hit formula chains (Merge 6
of the combat file consolidation; formerly pvn_magic_accuracy.py +
pvn_magic_max_hit.py + pvn_ranged_accuracy.py + pvn_ranged_max_hit.py,
Phase 6 of the magic port).

Mirrors OpenRune api/combat/combat-formulas:
- accuracy/magic/MagicAccuracyOperations.kt (offensive side),
  accuracy/magic/PvNMagicAccuracy.kt,
  accuracy/AccuracyOperations.kt (calculateHitChance +
  modifyDefenceRoll), InternalHelpers.kt (scale, HIT_CHANCE_SCALE,
  isSlayerTask), AccuracyFormulae.isSuccessfulHit;
  api/combat-accuracy player/PlayerMagicAccuracy.kt,
  npc/NpcMagicAccuracy.kt, InternalCalculations.kt
- maxhit/magic/MagicMaxHitOperations.kt (PvN overloads),
  maxhit/magic/PvNMagicMaxHit.kt
- accuracy/ranged/RangedAccuracyOperations.kt,
  accuracy/ranged/PvNRangedAccuracy.kt
- maxhit/ranged/RangedMaxHitOperations.kt (modifyBaseDamage,
  modifyPostSpec), maxhit/ranged/PvNRangedMaxHit.kt

The shared infrastructure (scale, calculate_hit_chance,
modify_defence_roll, is_slayer_task, HIT_CHANCE_SCALE,
is_successful_hit, _player_in_toa) is module-level — it lives in
OpenRune's style-agnostic AccuracyOperations/InternalHelpers.
PvP/NvP/NvN variants land with their layers.

Adaptation notes:
- Player = session: visible levels from session.stats[stat][0], vars
  from session.varps.get_varbit (prayer varbits are vanilla ids and
  read 0 until a prayer system lands — the bonus functions are ported
  verbatim anyway), gear from session.worn.
- Npc target: cache def via npc.defn (fallback
  npc_combat.defs.npcs.get), combat levels from NpcCombatDefs (rsprox
  NPCs have no stat drain, so def levels ARE the visible levels),
  current/base hp from npc.hp/npc.max_hp with the combat-def
  hitpoints as the pre-engagement fallback (hp is lazily initialized
  by _ensure_npc_hp on first engagement).
- isSlayerTask reads varp.slayer_target + the NPC's slayer_task_id
  param — rsprox has no slayer state, so it returns False (stub kept
  as a function for when slayer lands).
- WornBonuses.offensiveMagicBonus / magicDamageBonusBase live in
  combat_equipment (the Phase 6 home per migration_structure_v2).
- Hit chances are ints 0..10000 (HIT_CHANCE_SCALE) and use the dps
  calculator's ROUNDING (not flooring) — Kotlin note preserved.
- getSpellMaxHit returns a (min_hit, max_hit) tuple (Kotlin IntRange);
  min is 0 unless a modifier (Sunfire rune) raises it. The OpenRune
  com_maxhit varp write is omitted (rsprox has no such varp).
- Magic dart reads the source's CURRENT magic level.
- Void ranger: 1.1 accuracy for regular AND elite (elite's extra is
  damage-side only: regular 1.1, elite 1.125 in the max-hit chain).
- RangedAttackType.Heavy: rsprox has no RangedAttackType enum yet; the
  collector receives attack_type as a string from the swing. The
  defence roll dispatches blockType the same way.
- targetMagic for Twisted bow: max(npc.magic_level, npc.attack_magic)
  per OpenRune PvNRangedAccuracy.getHitChance.
- modifyPostSpec: bolt spec damage is 0 until bolt enchant procs land;
  Corp and Tormented Demon checks are present for completeness.
  Vampyre mods: TODO in OpenRune — omitted here too.
"""

__all__ = [
    "HIT_CHANCE_SCALE",
    "MagicAccuracyOperations",
    "MagicMaxHitOperations",
    "NpcMagicAccuracy",
    "PlayerMagicAccuracy",
    "PvNMagicAccuracy",
    "PvNMagicMaxHit",
    "PvNRangedAccuracy",
    "PvNRangedMaxHit",
    "RangedAccuracyOperations",
    "RangedMaxHitOperations",
    "_player_in_toa",
    "calculate_hit_chance",
    "is_successful_hit",
    "modify_defence_roll",
    "scale",
]

from api.npc.combat_npc_defs import ranged_defence_bonus
from api.stats.stats import STAT_MAGIC, STAT_RANGED, STAT_STRENGTH
from api.combat.weapon_profile import uses_melee_strength
from api.combat.combat_commons import MagicAttackStyle
from api.combat.combat_formulas.combat_attributes import (
    CombatNpcAttributes as NpcAttr,
    CombatRangedAttributes as RangeAttr,
    CombatSpellAttributes as SpellAttr,
    CombatStaffAttributes as StaffAttr,
    PARAM_ELEMENTAL_WEAKNESS_PERCENT,
)
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_RANGED, PARAM_MELEE_STRENGTH, PARAM_RANGED_STRENGTH, WEARPOS_HANDS,
    WEARPOS_HAT, WEARPOS_LEGS, WEARPOS_RIGHTHAND, WEARPOS_TORSO,
    magic_damage_bonus_base, offensive_magic_bonus,
    offensive_magic_bonus_raw, worn_bonuses,
)
from api.combat.combat_formulas.prayer_bonuses import (
    ranged_attack_prayer_pct, ranged_strength_prayer_pct,
)
from api.player.worn.equipment_checks import (
    is_elite_void_robe, is_elite_void_top,
    is_regular_void_robe, is_regular_void_top,
    is_void_gloves, is_void_mage_helm, is_void_ranger_helm,
    is_void_robe, is_void_top,
)

# ===========================================================================
# Shared helpers / constants — OpenRune InternalHelpers +
# AccuracyOperations (style-agnostic; formerly at the top of
# pvn_magic_accuracy.py, with the ToA varbit deduplicated from
# pvn_ranged_accuracy.py and the prayer varbits from
# pvn_magic_max_hit.py)
# ===========================================================================

# InternalHelpers.kt — hit chances scale 1% = 100 for integer parity:
HIT_CHANCE_SCALE = 10_000

# InternalCalculations.kt:
_PERCENT_SCALE = 100

# Prayer varbits (osrs-dumps symbols/varbit.sym — vanilla; read 0
# until a prayer system lands):
_VARBIT_PRAYER_MYSTICWILL = 4123
_VARBIT_PRAYER_MYSTICLORE = 4125
_VARBIT_PRAYER_MYSTICMIGHT = 4127
_VARBIT_PRAYER_AUGURY = 5465
_VARBIT_PRAYER_MYSTIC_VIGOUR_UNLOCKED = 16098

# ToA raid level (osrs-dumps varbit.sym — vanilla; reads 0 outside a
# raid, which leaves the Amascut defence modifier at x250/250):
_VARBIT_TOA_CLIENT_RAID_LEVEL = 14380


def _player_in_toa(session):
    """True if the player is inside a Tombs of Amascut instance.
    Used by the NPC attribute collector to set the Amascut flag —
    activates Tumeken's 4x, invocation defence scaling, etc."""
    from api.instances.instance_manager import get_instance_manager
    mgr = get_instance_manager()
    if mgr is None:
        return False
    inst_id = mgr.player_index.get(session.username.lower())
    if inst_id is None:
        return False
    inst_session = mgr.sessions.get(inst_id)
    return inst_session is not None and inst_session.key == "toa"


def scale(base, multiplier, divisor):
    """InternalHelpers.scale — int truncation toward zero like Kotlin
    Int division (all rolls here are non-negative, so // matches)."""
    return (base * multiplier) // divisor


def _safe_percent_scale(multiplier):
    """InternalCalculations.safePercentScale — epsilon-corrected
    (1.15 * 100).toInt() flooring."""
    return int(multiplier * _PERCENT_SCALE + 0.00001)


def _scale_by_percent(base, multiplier):
    return (base * multiplier) // _PERCENT_SCALE


def is_slayer_task(session, npc_def):
    """InternalHelpers.isSlayerTask: varp.slayer_target (395) vs the
    NPC's slayer_task_id param. rsprox has no slayer state — always
    False until slayer lands."""
    return False


def is_successful_hit(hit_chance, random):
    """AccuracyFormulae.isSuccessfulHit: hitChance > random roll of
    0..HIT_CHANCE_SCALE-1."""
    return hit_chance > random.randrange(HIT_CHANCE_SCALE)


# ===========================================================================
# AccuracyOperations (calculateHitChance + modifyDefenceRoll)
# ===========================================================================

def calculate_hit_chance(attack_roll, defence_roll):
    """AccuracyOperations.calculateHitChance -> int 0..10000 (0.01%
    units). Negative-roll quadrants + the dps calculator's rounding."""

    def std_roll(attack, defence):
        if attack > defence:
            return 1 - ((defence + 2) / (2 * (attack + 1)))
        return attack / (2 * (defence + 1))

    attack = float(attack_roll)
    defence = float(defence_roll)

    if attack < 0:
        attack = min(0.0, attack + 2)
    if defence < 0:
        defence = min(0.0, defence + 2)

    if attack >= 0 and defence >= 0:
        result = std_roll(attack, defence)
    elif attack >= 0:
        result = 1 - (1 / (-defence + 1) / (attack + 1))
    elif defence >= 0:
        result = 0.0
    else:
        result = std_roll(-defence, -attack)

    # Kotlin roundToInt: round-half-up (Python round() is banker's).
    return int(result * HIT_CHANCE_SCALE + 0.5)


def modify_defence_roll(defence_roll, amascut_invocation_lvl,
                        npc_attributes):
    """AccuracyOperations.modifyDefenceRoll — Amascut invocation
    scaling (x(250+lvl)/250)."""
    modified = defence_roll
    if NpcAttr.Amascut in npc_attributes:
        modified = scale(modified, 250 + amascut_invocation_lvl, 250)
    return modified


# ===========================================================================
# PlayerMagicAccuracy / NpcMagicAccuracy (base effective-level/rolls)
# ===========================================================================

class PlayerMagicAccuracy:
    @staticmethod
    def calculate_base_attack_roll(effective_magic, magic_bonus):
        return effective_magic * (magic_bonus + 64)

    @staticmethod
    def calculate_effective_magic(visible_magic_lvl, style_bonus,
                                  prayer_bonus, void_bonus):
        """prayer_bonus/void_bonus are multipliers >= 1.0 (e.g. 1.25);
        internally scaled to integer percents for emulation accuracy."""
        if prayer_bonus < 1.0:
            raise ValueError("Prayer bonus must be greater or equal to 1.")
        if void_bonus < 1.0:
            raise ValueError("Void bonus must be greater or equal to 1.")
        prayer_percent = _safe_percent_scale(prayer_bonus)
        void_percent = _safe_percent_scale(void_bonus)
        effective = visible_magic_lvl
        effective = _scale_by_percent(effective, prayer_percent)
        effective += style_bonus
        effective = _scale_by_percent(effective, void_percent)
        return effective


class NpcMagicAccuracy:
    # InternalNpcAccuracy: styleBonus is always 9 for npcs.
    @staticmethod
    def calculate_effective_defence(visible_defence_lvl, style_bonus=9):
        return visible_defence_lvl + style_bonus

    @staticmethod
    def calculate_base_defence_roll(effective_defence, defence_bonus):
        return effective_defence * (defence_bonus + 64)


# ===========================================================================
# MagicAccuracyOperations (offensive side)
# ===========================================================================

class MagicAccuracyOperations:
    @staticmethod
    def modify_spell_attack_roll(attack_roll, target_weakness_percent,
                                 spell_attributes, npc_attributes):
        modified = attack_roll

        additive_bonus = 0
        apply_black_mask_mod = False

        if (SpellAttr.AmuletOfAvarice in spell_attributes
                and NpcAttr.Revenant in npc_attributes):
            additive_bonus += (35 if SpellAttr.ForinthrySurge
                               in spell_attributes else 20)
        elif (SpellAttr.SalveAmuletEi in spell_attributes
                and NpcAttr.Undead in npc_attributes):
            additive_bonus += 20
        elif (SpellAttr.SalveAmuletI in spell_attributes
                and NpcAttr.Undead in npc_attributes):
            additive_bonus += 15
        elif (SpellAttr.BlackMaskI in spell_attributes
                and NpcAttr.SlayerTask in npc_attributes):
            apply_black_mask_mod = True

        # Note (OpenRune): Efaritay's aid would be applied here, but no
        # magic attack counts as a "silver weapon" — assumed intentional.

        if (SpellAttr.SmokeStaff in spell_attributes
                and SpellAttr.StandardBook in spell_attributes):
            additive_bonus += 10

        modified = scale(modified, 100 + additive_bonus, 100)

        if NpcAttr.Draconic in npc_attributes:
            if SpellAttr.DragonHunterLance in spell_attributes:
                modified = scale(modified, 6, 5)
            elif SpellAttr.DragonHunterWand in spell_attributes:
                modified = scale(modified, 3, 2)
            elif SpellAttr.DragonHunterCrossbow in spell_attributes:
                modified = scale(modified, 13, 10)

        if apply_black_mask_mod:
            modified = scale(modified, 23, 20)

        if (SpellAttr.Demonbane in spell_attributes
                and NpcAttr.Demon in npc_attributes):
            if NpcAttr.DemonbaneResistance in npc_attributes:
                percent = (28 if SpellAttr.MarkOfDarkness
                           in spell_attributes else 14)
            else:
                percent = (40 if SpellAttr.MarkOfDarkness
                           in spell_attributes else 20)
            if SpellAttr.PurgingStaff in spell_attributes:
                percent *= 2
            modified = scale(modified, 100 + percent, 100)

        if (SpellAttr.RevenantWeapon in spell_attributes
                and NpcAttr.Revenant in npc_attributes):
            modified = scale(modified, 3, 2)

        # Note (OpenRune): wiki says Tome of water is +10% vs npcs; the
        # dps calculator uses 20% and includes bind spells — aligned
        # with the calculator like every other value here.
        apply_water_tome_mod = (SpellAttr.WaterSpell in spell_attributes
                                or SpellAttr.BindSpell in spell_attributes)
        if SpellAttr.WaterTome in spell_attributes and apply_water_tome_mod:
            modified = scale(modified, 6, 5)

        apply_spell_weakness_mod = (
            (NpcAttr.WindWeakness in npc_attributes
             and SpellAttr.WindSpell in spell_attributes)
            or (NpcAttr.EarthWeakness in npc_attributes
                and SpellAttr.EarthSpell in spell_attributes)
            or (NpcAttr.WaterWeakness in npc_attributes
                and SpellAttr.WaterSpell in spell_attributes)
            or (NpcAttr.FireWeakness in npc_attributes
                and SpellAttr.FireSpell in spell_attributes))
        if apply_spell_weakness_mod:
            modified += int(attack_roll * (target_weakness_percent / 100.0))

        return modified

    @staticmethod
    def modify_staff_attack_roll(attack_roll, staff_attributes,
                                 npc_attributes):
        modified = attack_roll

        additive_bonus = 0
        apply_black_mask_mod = False

        if (StaffAttr.AmuletOfAvarice in staff_attributes
                and NpcAttr.Revenant in npc_attributes):
            additive_bonus += (35 if StaffAttr.ForinthrySurge
                               in staff_attributes else 20)
        elif (StaffAttr.SalveAmuletEi in staff_attributes
                and NpcAttr.Undead in npc_attributes):
            additive_bonus += 20
        elif (StaffAttr.SalveAmuletI in staff_attributes
                and NpcAttr.Undead in npc_attributes):
            additive_bonus += 15
        elif (StaffAttr.BlackMaskI in staff_attributes
                and NpcAttr.SlayerTask in npc_attributes):
            apply_black_mask_mod = True

        modified = scale(modified, 100 + additive_bonus, 100)

        if apply_black_mask_mod:
            modified = scale(modified, 23, 20)

        if (StaffAttr.RevenantWeapon in staff_attributes
                and NpcAttr.Revenant in npc_attributes):
            modified = scale(modified, 3, 2)

        return modified

    @staticmethod
    def calculate_effective_magic(session, attack_style):
        """calculateEffectiveMagic(player, attackStyle): visible magic
        level, prayer bonus (varbits — read 0 today), void bonus
        (worn), style bonus (MagicAttackStyle.Accurate 11, else 9)."""
        style_bonus = MagicAccuracyOperations._offensive_style_bonus(
            attack_style)
        prayer_bonus = MagicAccuracyOperations._offensive_prayer_bonus(
            session)
        void_bonus = MagicAccuracyOperations._offensive_void_bonus(session)
        return PlayerMagicAccuracy.calculate_effective_magic(
            visible_magic_lvl=session.stats[STAT_MAGIC][0],
            style_bonus=style_bonus,
            prayer_bonus=prayer_bonus,
            void_bonus=void_bonus)

    @staticmethod
    def _offensive_style_bonus(attack_style):
        return 11 if attack_style is MagicAttackStyle.Accurate else 9

    @staticmethod
    def _offensive_prayer_bonus(session):
        get = session.varps.get_varbit
        if get(_VARBIT_PRAYER_MYSTICWILL) == 1:
            return 1.05
        if get(_VARBIT_PRAYER_MYSTICLORE) == 1:
            return 1.1
        if get(_VARBIT_PRAYER_MYSTICMIGHT) == 1:
            return (1.18 if get(_VARBIT_PRAYER_MYSTIC_VIGOUR_UNLOCKED) == 1
                    else 1.15)
        if get(_VARBIT_PRAYER_AUGURY) == 1:
            return 1.25
        return 1.0

    @staticmethod
    def _offensive_void_bonus(session):
        from api.combat.combat_weapon.combat_equipment import (
            WEARPOS_HANDS, WEARPOS_HAT, WEARPOS_LEGS, WEARPOS_TORSO,
        )
        if not is_void_mage_helm(session.worn[WEARPOS_HAT]):
            return 1.0
        if not is_void_top(session.worn[WEARPOS_TORSO]):
            return 1.0
        if not is_void_robe(session.worn[WEARPOS_LEGS]):
            return 1.0
        if not is_void_gloves(session.worn[WEARPOS_HANDS]):
            return 1.0
        return 1.45


# ===========================================================================
# PvNMagicAccuracy
# ===========================================================================

class PvNMagicAccuracy:
    """PvNMagicAccuracy.kt + the AccuracyFormulae roll wrappers.

    Constructed at boot next to the attack managers; the managers'
    formerly-INTERIM methods delegate here (None-service fallback
    keeps the old paths alive)."""

    def __init__(self, random, equipment, npc_combat, magic_attributes,
                 npc_attributes):
        self.random = random
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.magic_attributes = magic_attributes
        self.npc_attributes = npc_attributes

    # -- target resolution (visType / live levels) ---------------------------
    def _npc_type(self, target):
        defn = getattr(target, "defn", None)
        if defn is not None:
            return defn
        return self.npc_combat.defs.npcs.get(target.type_id)

    def _target_hp(self, target, defs):
        """(currHp, maxHp): live values once engaged; combat-def
        hitpoints before _ensure_npc_hp has run (full health)."""
        if target.max_hp > 0:
            return target.hp, target.max_hp
        return defs.hitpoints, defs.hitpoints

    # -- roll wrappers (AccuracyFormulae.rollSpellAccuracy et al) ------------
    def roll_spell_accuracy(self, session, target, spell_obj, spellbook,
                            used_sunfire):
        hit_chance = self.get_spell_hit_chance(
            session, target, spell_obj, spellbook, used_sunfire)
        return is_successful_hit(hit_chance, self.random)

    def roll_staff_accuracy(self, session, target, attack_style,
                            special_multiplier):
        hit_chance = self.get_staff_hit_chance(
            session, target, attack_style, special_multiplier)
        return is_successful_hit(hit_chance, self.random)

    # -- getSpellHitChance ----------------------------------------------------
    def get_spell_hit_chance(self, session, target, spell_obj, spellbook,
                             used_sunfire):
        npc_def = self._npc_type(target)
        defs = self.npc_combat.get(target.type_id)
        curr_hp, max_hp = self._target_hp(target, defs)
        weakness_percent = (npc_def.param_int(
            PARAM_ELEMENTAL_WEAKNESS_PERCENT) if npc_def is not None else 0)

        spell_attributes = self.magic_attributes.spell_collect(
            session, spell_obj, spellbook, used_sunfire, self.random)
        slayer_task = is_slayer_task(session, npc_def)
        npc_attributes = self.npc_attributes.collect(
            npc_def, curr_hp, max_hp, slayer_task,
            in_toa=_player_in_toa(session))

        from engine.game.npc_world import npc_effective_level
        attack_roll = self.compute_spell_attack_roll(
            session, weakness_percent, spell_attributes, npc_attributes)

        base_defence_roll = self.compute_defence_roll(
            npc_def=npc_def,
            target_defence=npc_effective_level(target, defs, "defence"),
            target_magic=npc_effective_level(target, defs, "magic"),
            defence_bonus=defs.def_magic,
            amascut_invocation_lvl=session.varps.get_varbit(
                _VARBIT_TOA_CLIENT_RAID_LEVEL),
            npc_attributes=npc_attributes)
        defence_roll = self._modify_defence_roll_brimstone(
            base_defence_roll,
            SpellAttr.BrimstonePassive in spell_attributes)

        return calculate_hit_chance(attack_roll, defence_roll)

    def compute_spell_attack_roll(self, session, target_weakness_percent,
                                  spell_attributes, npc_attributes):
        effective_magic = MagicAccuracyOperations.calculate_effective_magic(
            session, None)
        magic_bonus = offensive_magic_bonus(self.equipment, session)
        attack_roll = PlayerMagicAccuracy.calculate_base_attack_roll(
            effective_magic, magic_bonus)
        return MagicAccuracyOperations.modify_spell_attack_roll(
            attack_roll, target_weakness_percent, spell_attributes,
            npc_attributes)

    # -- getStaffHitChance ----------------------------------------------------
    def get_staff_hit_chance(self, session, target, attack_style,
                             special_multiplier):
        npc_def = self._npc_type(target)
        defs = self.npc_combat.get(target.type_id)
        curr_hp, max_hp = self._target_hp(target, defs)

        staff_attributes = self.magic_attributes.staff_collect(
            session, self.random)
        slayer_task = is_slayer_task(session, npc_def)
        npc_attributes = self.npc_attributes.collect(
            npc_def, curr_hp, max_hp, slayer_task,
            in_toa=_player_in_toa(session))

        base_attack_roll = self.compute_staff_attack_roll(
            session, attack_style, staff_attributes, npc_attributes)
        from engine.game.npc_world import npc_effective_level
        attack_roll = int(base_attack_roll * special_multiplier)

        base_defence_roll = self.compute_defence_roll(
            npc_def=npc_def,
            target_defence=npc_effective_level(target, defs, "defence"),
            target_magic=npc_effective_level(target, defs, "magic"),
            defence_bonus=defs.def_magic,
            amascut_invocation_lvl=session.varps.get_varbit(
                _VARBIT_TOA_CLIENT_RAID_LEVEL),
            npc_attributes=npc_attributes)
        defence_roll = self._modify_defence_roll_brimstone(
            base_defence_roll,
            StaffAttr.BrimstonePassive in staff_attributes)

        return calculate_hit_chance(attack_roll, defence_roll)

    def compute_staff_attack_roll(self, session, attack_style,
                                  staff_attributes, npc_attributes):
        effective_magic = MagicAccuracyOperations.calculate_effective_magic(
            session, attack_style)
        # Tumeken's Shadow: resolve the correct multiplier here so the
        # +64 constant in calculate_base_attack_roll isn't inflated.
        # Normal path uses the pre-multiplied offensive_magic_bonus;
        # Tumeken's re-derives from the raw bonus with 3x (normal) or
        # 4x (Amascut/ToA).  Closes the OpenRune WornBonuses TODO.
        if StaffAttr.TumekensShadow in staff_attributes:
            raw = offensive_magic_bonus_raw(self.equipment, session)
            mult = 4 if NpcAttr.Amascut in npc_attributes else 3
            magic_bonus = int(raw * mult)
        else:
            magic_bonus = offensive_magic_bonus(self.equipment, session)
        attack_roll = PlayerMagicAccuracy.calculate_base_attack_roll(
            effective_magic, magic_bonus)
        return MagicAccuracyOperations.modify_staff_attack_roll(
            attack_roll, staff_attributes, npc_attributes)

    # -- computeDefenceRoll ---------------------------------------------------
    # magic_defence_uses_defence_level (OpenRune overlay param 65402,
    # absent from vanilla dump.npc -> False): NPCs defend spells with
    # their MAGIC level unless the param is set.
    _PARAM_MAGIC_DEFENCE_USES_DEFENCE_LEVEL = 65402

    def compute_defence_roll(self, npc_def, target_defence, target_magic,
                             defence_bonus, amascut_invocation_lvl,
                             npc_attributes):
        uses_defence = (npc_def is not None and npc_def.param_int(
            self._PARAM_MAGIC_DEFENCE_USES_DEFENCE_LEVEL) != 0)
        defence_level = target_defence if uses_defence else target_magic
        effective_defence = NpcMagicAccuracy.calculate_effective_defence(
            defence_level)
        defence_roll = NpcMagicAccuracy.calculate_base_defence_roll(
            effective_defence, defence_bonus)
        return modify_defence_roll(defence_roll, amascut_invocation_lvl,
                                   npc_attributes)

    @staticmethod
    def _modify_defence_roll_brimstone(defence_roll, brimstone_passive):
        """PvNMagicAccuracy.modifyDefenceRoll: Brimstone ring proc
        reduces the defence roll to 9/10."""
        modified = defence_roll
        if brimstone_passive:
            modified = scale(modified, 9, 10)
        return modified


# ===========================================================================
# Magic max hit (formerly pvn_magic_max_hit.py)
# ===========================================================================

class MagicMaxHitOperations:
    @staticmethod
    def modify_spell_base_damage(base_damage, source_magic,
                                 source_base_magic_dmg_bonus,
                                 source_magic_prayer_bonus,
                                 spell_attributes, npc_attributes):
        """source_magic = CURRENT magic level (Magic dart);
        source_base_magic_dmg_bonus in 0.1% units
        (magic_damage_bonus_base); source_magic_prayer_bonus from
        get_magic_damage_prayer_bonus."""
        modified = base_damage

        if SpellAttr.MagicDart in spell_attributes:
            slayer_staff_boost = (
                SpellAttr.SlayerStaffE in spell_attributes
                and NpcAttr.SlayerTask in npc_attributes)
            if slayer_staff_boost:
                modified = 13 + (source_magic // 6)
            else:
                modified = 10 + (source_magic // 10)

        if (SpellAttr.ChaosGauntlets in spell_attributes
                and SpellAttr.BoltSpell in spell_attributes):
            modified += 3

        if SpellAttr.ChargeSpell in spell_attributes:
            modified += 10

        modified_magic_dmg_bonus = source_base_magic_dmg_bonus

        if (SpellAttr.SmokeStaff in spell_attributes
                and SpellAttr.StandardBook in spell_attributes):
            modified_magic_dmg_bonus += 100

        apply_black_mask_mod = False

        if (SpellAttr.AmuletOfAvarice in spell_attributes
                and NpcAttr.Revenant in npc_attributes):
            modified_magic_dmg_bonus += (350 if SpellAttr.ForinthrySurge
                                         in spell_attributes else 200)
        elif (SpellAttr.SalveAmuletEi in spell_attributes
                and NpcAttr.Undead in npc_attributes):
            modified_magic_dmg_bonus += 200
        elif (SpellAttr.SalveAmuletI in spell_attributes
                and NpcAttr.Undead in npc_attributes):
            modified_magic_dmg_bonus += 150
        elif (SpellAttr.BlackMaskI in spell_attributes
                and NpcAttr.SlayerTask in npc_attributes):
            apply_black_mask_mod = True

        modified_magic_dmg_bonus += source_magic_prayer_bonus

        modified += scale(modified, modified_magic_dmg_bonus, 1000)

        if apply_black_mask_mod:
            modified = scale(modified, 23, 20)

        if NpcAttr.Draconic in npc_attributes:
            if SpellAttr.DragonHunterLance in spell_attributes:
                modified = scale(modified, 6, 5)
            elif SpellAttr.DragonHunterWand in spell_attributes:
                modified = scale(modified, 6, 5)
            elif SpellAttr.DragonHunterCrossbow in spell_attributes:
                modified = scale(modified, 5, 4)

        if (SpellAttr.RevenantWeapon in spell_attributes
                and NpcAttr.Wilderness in npc_attributes):
            modified = scale(modified, 3, 2)

        return modified

    @staticmethod
    def modify_spell_damage_range(modified_damage, base_damage, attack_rate,
                                  target_weakness_percent, spell_attributes,
                                  npc_attributes):
        """(min, max) after range modifiers. base_damage = the initial
        base as input into modify_spell_base_damage (elemental
        weakness reads the UNmodified base)."""
        modified_min = 0
        modified_max = modified_damage

        apply_spell_weakness_mod = (
            (NpcAttr.WindWeakness in npc_attributes
             and SpellAttr.WindSpell in spell_attributes)
            or (NpcAttr.EarthWeakness in npc_attributes
                and SpellAttr.EarthSpell in spell_attributes)
            or (NpcAttr.WaterWeakness in npc_attributes
                and SpellAttr.WaterSpell in spell_attributes)
            or (NpcAttr.FireWeakness in npc_attributes
                and SpellAttr.FireSpell in spell_attributes))
        if apply_spell_weakness_mod:
            modified_max += int(base_damage
                                * (target_weakness_percent / 100.0))

        if SpellAttr.SunfireRunePassive in spell_attributes:
            modified_min = modified_max // 10

        apply_tome_mod = (
            (SpellAttr.EarthTome in spell_attributes
             and SpellAttr.EarthSpell in spell_attributes)
            or (SpellAttr.WaterTome in spell_attributes
                and SpellAttr.WaterSpell in spell_attributes)
            or (SpellAttr.FireTome in spell_attributes
                and SpellAttr.FireSpell in spell_attributes))
        if apply_tome_mod:
            modified_max = scale(modified_max, 11, 10)

        apply_mark_of_darkness_mod = (
            SpellAttr.MarkOfDarkness in spell_attributes
            and SpellAttr.Demonbane in spell_attributes
            and NpcAttr.Demon in npc_attributes)
        if apply_mark_of_darkness_mod:
            multiplier = (50 if SpellAttr.PurgingStaff in spell_attributes
                          else 25)
            modified_max = scale(modified_max, 100 + multiplier, 100)

        if SpellAttr.AhrimPassive in spell_attributes:
            modified_max = scale(modified_max, 13, 10)

        if NpcAttr.TormentedDemonUnshielded in npc_attributes:
            modified_max += max(0, (attack_rate * attack_rate) - 16)

        return modified_min, modified_max

    @staticmethod
    def modify_staff_base_damage(base_damage, source_base_magic_dmg_bonus,
                                 source_magic_prayer_bonus, staff_attributes,
                                 npc_attributes):
        modified = base_damage

        modified_magic_dmg_bonus = source_base_magic_dmg_bonus

        if StaffAttr.TumekensShadow in staff_attributes:
            multiplier = 4 if NpcAttr.Amascut in npc_attributes else 3
            modified_magic_dmg_bonus *= multiplier

        apply_black_mask_mod = False

        if (StaffAttr.AmuletOfAvarice in staff_attributes
                and NpcAttr.Revenant in npc_attributes):
            modified_magic_dmg_bonus += (350 if StaffAttr.ForinthrySurge
                                         in staff_attributes else 200)
        elif (StaffAttr.SalveAmuletEi in staff_attributes
                and NpcAttr.Undead in npc_attributes):
            modified_magic_dmg_bonus += 200
        elif (StaffAttr.SalveAmuletI in staff_attributes
                and NpcAttr.Undead in npc_attributes):
            modified_magic_dmg_bonus += 150
        elif (StaffAttr.BlackMaskI in staff_attributes
                and NpcAttr.SlayerTask in npc_attributes):
            apply_black_mask_mod = True

        modified_magic_dmg_bonus += source_magic_prayer_bonus

        modified += scale(modified, modified_magic_dmg_bonus, 1000)

        if apply_black_mask_mod:
            modified = scale(modified, 23, 20)

        if (StaffAttr.RevenantWeapon in staff_attributes
                and NpcAttr.Wilderness in npc_attributes):
            modified = scale(modified, 3, 2)

        return modified

    @staticmethod
    def get_magic_damage_prayer_bonus(session):
        """Prayer magic-damage bonus in 0.1% units (Mystic lore +1%,
        might +2% / +3% with Vigour, Augury +4%)."""
        get = session.varps.get_varbit
        if get(_VARBIT_PRAYER_MYSTICLORE) == 1:
            return 10
        if get(_VARBIT_PRAYER_MYSTICMIGHT) == 1:
            return (30 if get(_VARBIT_PRAYER_MYSTIC_VIGOUR_UNLOCKED) == 1
                    else 20)
        if get(_VARBIT_PRAYER_AUGURY) == 1:
            return 40
        return 0


class PvNMagicMaxHit:
    """PvNMagicMaxHit.kt. Constructed at boot next to the attack
    managers; the managers' formerly-INTERIM methods delegate here."""

    def __init__(self, random, equipment, npc_combat, magic_attributes,
                 npc_attributes):
        self.random = random
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.magic_attributes = magic_attributes
        self.npc_attributes = npc_attributes

    # -- target resolution (same shape as PvNMagicAccuracy) ------------------
    def _npc_type(self, target):
        defn = getattr(target, "defn", None)
        if defn is not None:
            return defn
        return self.npc_combat.defs.npcs.get(target.type_id)

    def _target_hp(self, target, defs):
        if target.max_hp > 0:
            return target.hp, target.max_hp
        return defs.hitpoints, defs.hitpoints

    # -- getSpellMaxHit -------------------------------------------------------
    def get_spell_max_hit(self, session, target, spell_obj, spellbook,
                          base_max_hit, attack_rate, used_sunfire):
        """(min_hit, max_hit) for a spell cast at `target` (an NPC).
        (The com_maxhit varp write is an OpenRune-only side effect —
        omitted, see module docstring.)"""
        npc_def = self._npc_type(target)
        defs = self.npc_combat.get(target.type_id)
        curr_hp, max_hp = self._target_hp(target, defs)
        weakness_percent = (npc_def.param_int(
            PARAM_ELEMENTAL_WEAKNESS_PERCENT) if npc_def is not None else 0)

        spell_attributes = self.magic_attributes.spell_collect(
            session, spell_obj, spellbook, used_sunfire, self.random)
        slayer_task = is_slayer_task(session, npc_def)
        npc_attributes = self.npc_attributes.collect(
            npc_def, curr_hp, max_hp, slayer_task,
            in_toa=_player_in_toa(session))

        modified_damage = self.compute_spell_modified_damage(
            session, base_max_hit, spell_attributes, npc_attributes)
        return MagicMaxHitOperations.modify_spell_damage_range(
            modified_damage=modified_damage,
            base_damage=base_max_hit,
            attack_rate=attack_rate,
            target_weakness_percent=weakness_percent,
            spell_attributes=spell_attributes,
            npc_attributes=npc_attributes)

    def compute_spell_modified_damage(self, session, base_damage,
                                      spell_attributes, npc_attributes):
        magic_dmg_bonus = magic_damage_bonus_base(self.equipment, session)
        prayer_dmg_bonus = MagicMaxHitOperations.get_magic_damage_prayer_bonus(
            session)
        return MagicMaxHitOperations.modify_spell_base_damage(
            base_damage=base_damage,
            source_magic=session.stats[STAT_MAGIC][0],
            source_base_magic_dmg_bonus=magic_dmg_bonus,
            source_magic_prayer_bonus=prayer_dmg_bonus,
            spell_attributes=spell_attributes,
            npc_attributes=npc_attributes)

    # -- getStaffMaxHit -------------------------------------------------------
    def get_staff_max_hit(self, session, target, base_max_hit,
                          special_multiplier):
        npc_def = self._npc_type(target)
        defs = self.npc_combat.get(target.type_id)
        curr_hp, max_hp = self._target_hp(target, defs)

        staff_attributes = self.magic_attributes.staff_collect(
            session, self.random)
        slayer_task = is_slayer_task(session, npc_def)
        npc_attributes = self.npc_attributes.collect(
            npc_def, curr_hp, max_hp, slayer_task,
            in_toa=_player_in_toa(session))

        modified_damage = self.compute_staff_modified_damage(
            session, base_max_hit, staff_attributes, npc_attributes)
        return int(modified_damage * special_multiplier)

    def compute_staff_modified_damage(self, session, base_damage,
                                      staff_attributes, npc_attributes):
        magic_dmg_bonus = magic_damage_bonus_base(self.equipment, session)
        prayer_dmg_bonus = MagicMaxHitOperations.get_magic_damage_prayer_bonus(
            session)
        return MagicMaxHitOperations.modify_staff_base_damage(
            base_damage=base_damage,
            source_base_magic_dmg_bonus=magic_dmg_bonus,
            source_magic_prayer_bonus=prayer_dmg_bonus,
            staff_attributes=staff_attributes,
            npc_attributes=npc_attributes)


# ===========================================================================
# RangedAccuracyOperations
# ===========================================================================

class RangedAccuracyOperations:

    @staticmethod
    def modify_attack_roll(attack_roll, target_magic, target_distance,
                           ranged_attributes, npc_attributes):
        """RangedAccuracyOperations.modifyAttackRoll (PvN overload).

        target_magic: max(npc.magic_level, npc.attack_magic_bonus) —
        required for Twisted bow.
        target_distance: chebyshev distance between player and NPC
        south-west coords — required for chinchompa fuse."""
        modified = attack_roll

        # Crystal bow/Faerdhinen + crystal armour
        if RangeAttr.CrystalBow in ranged_attributes:
            helm_add = 1 if RangeAttr.CrystalHelm in ranged_attributes else 0
            body_add = 3 if RangeAttr.CrystalBody in ranged_attributes else 0
            legs_add = 2 if RangeAttr.CrystalLegs in ranged_attributes else 0
            armour_add = helm_add + body_add + legs_add
            modified = scale(modified, 20 + armour_add, 20)

        # Amulet chain (Avarice > Salve(ei) > Salve(i) > Black mask(i))
        if (RangeAttr.AmuletOfAvarice in ranged_attributes
                and NpcAttr.Revenant in npc_attributes):
            multiplier = (27 if RangeAttr.ForinthrySurge
                          in ranged_attributes else 24)
            modified = scale(modified, multiplier, 20)
        elif (RangeAttr.SalveAmuletEi in ranged_attributes
                and NpcAttr.Undead in npc_attributes):
            modified = scale(modified, 6, 5)
        elif (RangeAttr.SalveAmuletI in ranged_attributes
                and NpcAttr.Undead in npc_attributes):
            modified = scale(modified, 7, 6)
        elif (RangeAttr.BlackMaskI in ranged_attributes
                and NpcAttr.SlayerTask in npc_attributes):
            modified = scale(modified, 23, 20)

        # Twisted bow — accuracy scales with target magic
        if RangeAttr.TwistedBow in ranged_attributes:
            cap = 350 if NpcAttr.Xerician in npc_attributes else 250
            magic = min(cap, target_magic)

            factor = 10
            base = 140

            linear_bonus = (3 * magic - factor) // 100
            deviation = (3 * magic // 10) - (10 * factor)
            quadratic_penalty = (deviation * deviation) // 100

            multiplier = base + linear_bonus - quadratic_penalty
            modified = scale(modified, multiplier, 100)

        # Revenant weapon (Craw's bow / Webweaver)
        if (RangeAttr.RevenantWeapon in ranged_attributes
                and NpcAttr.Wilderness in npc_attributes):
            modified = scale(modified, 3, 2)

        # Dragon hunter crossbow
        if (RangeAttr.DragonHunterCrossbow in ranged_attributes
                and NpcAttr.Draconic in npc_attributes):
            modified = scale(modified, 13, 10)

        # Chinchompa fuse — distance-based multiplier
        if RangeAttr.ShortFuse in ranged_attributes:
            if target_distance >= 7:
                m = 2
            elif target_distance >= 4:
                m = 3
            else:
                m = 4
            modified = scale(modified, m, 4)
        elif RangeAttr.MediumFuse in ranged_attributes:
            m = 3 if (target_distance < 4 or target_distance >= 7) else 4
            modified = scale(modified, m, 4)
        elif RangeAttr.LongFuse in ranged_attributes:
            if target_distance < 4:
                m = 2
            elif target_distance < 7:
                m = 3
            else:
                m = 4
            modified = scale(modified, m, 4)

        # Scorching bow vs demons
        if (RangeAttr.ScorchingBow in ranged_attributes
                and NpcAttr.Demon in npc_attributes):
            if NpcAttr.DemonbaneResistance in npc_attributes:
                modified = scale(modified, 121, 100)
            else:
                modified = scale(modified, 130, 100)

        return modified

    @staticmethod
    def calculate_effective_ranged(session, attack_style):
        """RangedAccuracyOperations.calculateEffectiveRanged — visible
        ranged, prayer, style, void bonuses.

        Style bonus: Accurate 11, else 8 (OpenRune
        RangedAttackStyle?.offensiveStyleBonus).
        Prayer: integer percent from prayer_bonuses module (reads 100
        if no prayer active).
        Void: ranger helm + top + robe + gloves = 1.1 (regular or
        elite — no distinction for accuracy)."""
        vis_level = session.stats[STAT_RANGED][0]
        style_bonus = 11 if attack_style == "accurate" else 8
        prayer_pct = ranged_attack_prayer_pct(session)
        void_bonus = RangedAccuracyOperations._offensive_void_bonus(session)
        effective = vis_level * prayer_pct // 100
        effective += style_bonus
        effective = int(effective * void_bonus + 0.00001)
        return effective

    @staticmethod
    def _offensive_void_bonus(session):
        """1.1 if full void ranger set (any variant), else 1.0.
        Regular and elite both give 1.1 accuracy (elite's extra bonus
        is damage-side only)."""
        if not is_void_ranger_helm(session.worn[WEARPOS_HAT]):
            return 1.0
        if not (is_regular_void_top(session.worn[WEARPOS_TORSO])
                or is_elite_void_top(session.worn[WEARPOS_TORSO])):
            return 1.0
        if not (is_regular_void_robe(session.worn[WEARPOS_LEGS])
                or is_elite_void_robe(session.worn[WEARPOS_LEGS])):
            return 1.0
        if not is_void_gloves(session.worn[WEARPOS_HANDS]):
            return 1.0
        return 1.1


# ===========================================================================
# PvNRangedAccuracy
# ===========================================================================

class PvNRangedAccuracy:
    """PvNRangedAccuracy.kt — orchestrates attribute collection, base
    roll computation, modifier application, and hit-chance calculation.

    Constructed once at boot (like PvNMagicAccuracy) and injected into
    the ranged swing function."""

    def __init__(self, random, equipment, npc_combat,
                 ranged_attributes, npc_attributes):
        self.random = random
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.ranged_attributes = ranged_attributes
        self.npc_attributes = npc_attributes

    # -- target resolution ---------------------------------------------------
    def _npc_type(self, target):
        defn = getattr(target, "defn", None)
        if defn is not None:
            return defn
        return self.npc_combat.defs.npcs.get(target.type_id)

    def _target_hp(self, target, defs):
        if target.max_hp > 0:
            return target.hp, target.max_hp
        return defs.hitpoints, defs.hitpoints

    # -- roll wrapper --------------------------------------------------------
    def roll_ranged_accuracy(self, session, target, attack_type,
                             attack_style, special_multiplier=1.0, *, defence_level=None, bonuses=None):
        """True if the shot hits — AccuracyFormulae.isSuccessfulHit."""
        hit_chance = self.get_hit_chance(
            session, target, attack_type, attack_style,
            special_multiplier, defence_level=defence_level, bonuses=bonuses)
        return is_successful_hit(hit_chance, self.random)

    # -- getHitChance --------------------------------------------------------
    def get_hit_chance(self, session, target, attack_type, attack_style,
                       special_multiplier=1.0, *, defence_level=None, bonuses=None):
        """PvNRangedAccuracy.getHitChance — full pipeline."""
        npc_def = self._npc_type(target)
        defs = self.npc_combat.get(target.type_id)
        curr_hp, max_hp = self._target_hp(target, defs)

        from engine.game.npc_world import npc_effective_level
        # targetMagic = max(npc.magicLvl, npcType.param(attack_magic))
        target_magic = max(npc_effective_level(target, defs, "magic"),
                           defs.attack_magic)

        # Chebyshev distance (south-west to south-west)
        size = target.size
        nx = min(max(session.cur_x, target.cur_x),
                 target.cur_x + size - 1)
        nz = min(max(session.cur_z, target.cur_z),
                 target.cur_z + size - 1)
        target_distance = max(abs(session.cur_x - nx),
                              abs(session.cur_z - nz))

        ranged_attrs = self.ranged_attributes.collect(
            session, attack_type, attack_style)
        slayer_task = is_slayer_task(session, npc_def)
        npc_attrs = self.npc_attributes.collect(
            npc_def, curr_hp, max_hp, slayer_task,
            in_toa=_player_in_toa(session))

        base_attack_roll = self.compute_attack_roll(
            session, target_magic, target_distance,
            ranged_attrs, npc_attrs, attack_style, bonuses=bonuses)
        attack_roll = int(base_attack_roll * special_multiplier)

        amascut_lvl = session.varps.get_varbit(
            _VARBIT_TOA_CLIENT_RAID_LEVEL)
        if defence_level is None:
            defence_level = npc_effective_level(target, defs, "defence")
        defence_roll = self.compute_defence_roll(
            defs, amascut_lvl, npc_attrs, attack_type, defence_level=defence_level)

        return calculate_hit_chance(attack_roll, defence_roll)

    def compute_attack_roll(self, session, target_magic, target_distance,
                            ranged_attributes, npc_attributes, attack_style, *, bonuses=None):
        effective = RangedAccuracyOperations.calculate_effective_ranged(
            session, attack_style)
        if bonuses is None:
            bonuses = worn_bonuses(self.equipment, session)
        ranged_bonus = bonuses[PARAM_ATTACK_RANGED]
        attack_roll = effective * (ranged_bonus + 64)
        return RangedAccuracyOperations.modify_attack_roll(
            attack_roll, target_magic, target_distance,
            ranged_attributes, npc_attributes)

    def compute_defence_roll(self, defs, amascut_invocation_lvl, npc_attributes,
                             attack_type="standard", *, defence_level=None):
        """Roll against the selected light, standard or heavy ranged defence."""
        effective_defence = (defs.defence if defence_level is None else defence_level) + 9
        defence_roll = effective_defence * (ranged_defence_bonus(defs, attack_type) + 64)
        return modify_defence_roll(defence_roll, amascut_invocation_lvl,
                                   npc_attributes)


# ===========================================================================
# Ranged max hit (formerly pvn_ranged_max_hit.py)
# ===========================================================================

class RangedMaxHitOperations:

    @staticmethod
    def modify_base_damage(base_damage, target_magic,
                           ranged_attributes, npc_attributes):
        """RangedMaxHitOperations.modifyBaseDamage (PvN overload)."""
        modified = base_damage

        # Crystal bow/Faerdhinen + crystal armour (damage divisor = 40)
        if RangeAttr.CrystalBow in ranged_attributes:
            helm_add = 1 if RangeAttr.CrystalHelm in ranged_attributes else 0
            body_add = 3 if RangeAttr.CrystalBody in ranged_attributes else 0
            legs_add = 2 if RangeAttr.CrystalLegs in ranged_attributes else 0
            armour_add = helm_add + body_add + legs_add
            modified = scale(modified, 40 + armour_add, 40)

        # --- stacking flags ---
        apply_rev_weapon_mod = (
            RangeAttr.RevenantWeapon in ranged_attributes
            and NpcAttr.Wilderness in npc_attributes)
        apply_dragonbane_mod = (
            RangeAttr.DragonHunterCrossbow in ranged_attributes
            and NpcAttr.Draconic in npc_attributes)
        apply_demonbane_mod = (
            RangeAttr.ScorchingBow in ranged_attributes
            and NpcAttr.Demon in npc_attributes)

        # Amulet chain — black mask stacking fold (OpenRune's combined
        # multiplier pattern: slayer + rev + dragonbane + demonbane
        # are additive within the /20 fraction when black mask applies)
        if (RangeAttr.AmuletOfAvarice in ranged_attributes
                and NpcAttr.Revenant in npc_attributes):
            multiplier = (27 if RangeAttr.ForinthrySurge
                          in ranged_attributes else 24)
            modified = scale(modified, multiplier, 20)
        elif (RangeAttr.SalveAmuletEi in ranged_attributes
                and NpcAttr.Undead in npc_attributes):
            modified = scale(modified, 6, 5)
        elif (RangeAttr.SalveAmuletI in ranged_attributes
                and NpcAttr.Undead in npc_attributes):
            modified = scale(modified, 7, 6)
        elif (RangeAttr.BlackMaskI in ranged_attributes
                and NpcAttr.SlayerTask in npc_attributes):
            multiplier = 23
            if apply_rev_weapon_mod:
                apply_rev_weapon_mod = False
                multiplier += 10
            if apply_dragonbane_mod:
                apply_dragonbane_mod = False
                multiplier += 5
            if apply_demonbane_mod:
                apply_demonbane_mod = False
                multiplier += 6
            modified = scale(modified, multiplier, 20)

        # Twisted bow — damage scales with target magic
        if RangeAttr.TwistedBow in ranged_attributes:
            cap = 350 if NpcAttr.Xerician in npc_attributes else 250
            magic = min(cap, target_magic)

            factor = 14
            base = 250

            linear_bonus = (3 * magic - factor) // 100
            deviation = (3 * magic // 10) - (10 * factor)
            quadratic_penalty = (deviation * deviation) // 100

            multiplier = base + linear_bonus - quadratic_penalty
            modified = scale(modified, multiplier, 100)

        # Remaining independent mods (not folded into black mask above)
        if apply_rev_weapon_mod:
            modified = scale(modified, 3, 2)

        if apply_dragonbane_mod:
            modified = scale(modified, 5, 4)

        if apply_demonbane_mod:
            if NpcAttr.DemonbaneResistance in npc_attributes:
                modified = scale(modified, 121, 100)
            else:
                modified = scale(modified, 130, 100)

        # Rat bone weapon flat +10 vs rats
        if (RangeAttr.RatBoneWeapon in ranged_attributes
                and NpcAttr.Rat in npc_attributes):
            modified += 10

        return modified

    @staticmethod
    def modify_post_spec(modified_damage, bolt_spec_damage, attack_rate,
                         ranged_attributes, npc_attributes):
        """RangedMaxHitOperations.modifyPostSpec — post-roll modifiers:
        Tormented Demon unshielded bonus, Vampyre (TODO), bolt spec
        addition, Corp reduction."""
        modified = modified_damage

        # Tormented Demon unshielded + heavy weapon
        if (RangeAttr.Heavy in ranged_attributes
                and NpcAttr.TormentedDemonUnshielded in npc_attributes):
            bonus_damage = max(0, (attack_rate * attack_rate) - 16)
            modified += bonus_damage

        # TODO(combat): Vampyre mods

        modified += bolt_spec_damage

        # Corp beast — non-bane ranged halved
        if (NpcAttr.CorporealBeast in npc_attributes
                and RangeAttr.CorpBaneWeapon not in ranged_attributes):
            modified //= 2

        return modified

    @staticmethod
    def calculate_effective_ranged(session, attack_style, damage_stat=STAT_RANGED):
        """Effective ranged for max-hit — same effective level as
        accuracy, separate void bonus (damage side: elite 1.125)."""
        vis_level = session.stats[damage_stat][0]
        style_bonus = 11 if attack_style == "accurate" else 8
        prayer_pct = ranged_strength_prayer_pct(session)
        void_bonus = RangedMaxHitOperations._void_bonus(session)
        effective = vis_level * prayer_pct // 100
        effective += style_bonus
        effective = int(effective * void_bonus + 0.00001)
        return effective

    @staticmethod
    def _void_bonus(session):
        """Void ranger damage: regular 1.1, elite 1.125."""
        if not is_void_ranger_helm(session.worn[WEARPOS_HAT]):
            return 1.0
        if not is_void_gloves(session.worn[WEARPOS_HANDS]):
            return 1.0
        top = session.worn[WEARPOS_TORSO]
        legs = session.worn[WEARPOS_LEGS]
        if is_elite_void_top(top) and is_elite_void_robe(legs):
            return 1.125
        if is_regular_void_top(top) and is_regular_void_robe(legs):
            return 1.1
        return 1.0


# ===========================================================================
# PvNRangedMaxHit
# ===========================================================================

class PvNRangedMaxHit:
    """PvNRangedMaxHit.kt — orchestrates max-hit calculation with
    attribute-based modifiers.

    Constructed once at boot (like PvNMagicMaxHit) and injected into
    the ranged swing function."""

    def __init__(self, random, equipment, npc_combat,
                 ranged_attributes, npc_attributes):
        self.random = random
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.ranged_attributes = ranged_attributes
        self.npc_attributes = npc_attributes

    # -- target resolution ---------------------------------------------------
    def _npc_type(self, target):
        defn = getattr(target, "defn", None)
        if defn is not None:
            return defn
        return self.npc_combat.defs.npcs.get(target.type_id)

    def _target_hp(self, target, defs):
        if target.max_hp > 0:
            return target.hp, target.max_hp
        return defs.hitpoints, defs.hitpoints

    # -- getMaxHit -----------------------------------------------------------
    def get_max_hit(self, session, target, attack_type, attack_style,
                    special_multiplier=1.0, *, bonuses=None):
        """PvNRangedMaxHit.getMaxHit — returns the final max hit
        (int) after all modifiers."""
        npc_def = self._npc_type(target)
        defs = self.npc_combat.get(target.type_id)
        from engine.game.npc_world import npc_effective_level
        curr_hp, max_hp = self._target_hp(target, defs)

        target_magic = max(npc_effective_level(target, defs, "magic"),
                           defs.attack_magic)

        ranged_attrs = self.ranged_attributes.collect(
            session, attack_type, attack_style)
        slayer_task = is_slayer_task(session, npc_def)
        npc_attrs = self.npc_attributes.collect(
            npc_def, curr_hp, max_hp, slayer_task,
            in_toa=_player_in_toa(session))

        base_max = self.compute_base_max_hit(session, attack_style, bonuses=bonuses)
        modified = RangedMaxHitOperations.modify_base_damage(
            base_max, target_magic, ranged_attrs, npc_attrs)

        modified = int(modified * special_multiplier)

        # modifyPostSpec (bolt spec = 0 for now)
        weapon = session.worn[WEARPOS_RIGHTHAND]
        wid = weapon[0] if weapon is not None else None
        fx = self.equipment.weapon_fx(wid)
        attack_rate = fx.speed if fx else 4
        modified = RangedMaxHitOperations.modify_post_spec(
            modified, bolt_spec_damage=0, attack_rate=attack_rate,
            ranged_attributes=ranged_attrs, npc_attributes=npc_attrs)

        return modified

    def compute_base_max_hit(self, session, attack_style, *, bonuses=None):
        """PlayerRangedMaxHit.calculateBaseDamage — effective ranged
        with damage-side void, times (ranged_strength + 64)."""
        weapon = session.worn[WEARPOS_RIGHTHAND]
        melee_strength = weapon is not None and uses_melee_strength(weapon[0])
        effective = RangedMaxHitOperations.calculate_effective_ranged(
            session, attack_style, STAT_STRENGTH if melee_strength else STAT_RANGED)
        if bonuses is None:
            bonuses = worn_bonuses(self.equipment, session)
        strength = bonuses[PARAM_MELEE_STRENGTH if melee_strength else PARAM_RANGED_STRENGTH]
        return (effective * (strength + 64) + 320) // 640
