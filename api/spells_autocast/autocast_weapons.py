"""
autocast_weapons.py — weapon/spell autocast compatibility (Phase 5e of
magic port).

Mirrors OpenRune api/spells-autocast/:
  AutocastSpells.kt   -> AutocastSpells (autocast id -> spell,
                         restricted-spell set)
  AutocastWeapons.kt  -> AutocastWeapons (canStaffAutocast x2,
                         canAutocastSpellbook, unsupportedSpellbook-
                         Message, set/reset, getVarBits)

Server-only OpenRune data embedded here (keyed by obj sym name,
regenerated from OpenRune-Server .data — do not hand-edit):
  - enum.autocast_restricted_spells (65510, enums.toml): the 6 spells
    that need a specific staff to autocast.
  - param.additional_spell_autocast1/2/3 (65438-65440, items.toml):
    per-staff extra autocastable spells — 13 staves. This includes
    OpenRune's quirks verbatim (e.g. only the *_recol Thammaron/
    Accursed sceptre variants carry flames_of_zamorak; the plain
    charged objs do not) — mirrored, not fixed.
  - AncientAutocastWeapons / ArceuusAutocastWeapons sets
    (AutocastWeapons.kt companion). Syms absent from the rev-239
    obj.sym resolve as warnings and are skipped.
  - enum.weapon_last_stance_varbits + varbit.saved_autocast_spell_* /
    saved_defensive_casting_* (65486-65489): OpenRune persists the
    per-weapon-category autocast in CUSTOM varbits over custom varps.
    rsprox's varp table only knows cache varbits and has no cross-
    login persistence, so StaffVarBits degrades to a per-category
    storage key and values live in session.saved_autocast
    ({key: (autocast_id, defensive)}). Same lifetime as every other
    piece of rsprox player state.

Adaptation notes:
  - Kotlin overloads canStaffAutocast(player, weapon, id) /
    canStaffAutocast(weapon, id) become can_staff_autocast (messaging)
    / can_staff_autocast_silent.
  - `weapon` parameters are worn-slot tuples (obj_id, count), matching
    combat_attack_resolver / session.worn.
  - Weapon category comes from equipment.weapon_fx(obj).category
    (rsmod objs.toml enricher name, e.g. "Staff"/"BladedStaff") —
    OpenRune's WeaponCategory.getOrUnarmed(weaponCategory.id).
"""

__all__ = ["AutocastSpells", "AutocastWeapons", "StaffVarBits",
           "init_autocast_weapons"]

import logging
from collections import namedtuple

from api.combat.combat_commons import Spellbook

logger = logging.getLogger("rsprox.magic")

# OpenRune StaffVarBits(autocastId, defensiveCast) — varbit names
# collapse to one storage key per weapon category (see module doc).
StaffVarBits = namedtuple("StaffVarBits", ["key"])

_STAFF_VARBITS = StaffVarBits("staff")               # 65486/65487
_BLADED_STAFF_VARBITS = StaffVarBits("bladed_staff")  # 65488/65489

# enum.autocast_restricted_spells (65510) — spell obj syms
_RESTRICTED_SPELL_SYMS = (
    "39_crumble_undead",
    "50_iban_blast",
    "50_magic_dart",
    "60_flames_of_zamorak",
    "60_saradomin_strike",
    "60_claws_of_guthix",
)

# param.additional_spell_autocast1/2/3 — {staff sym: (spell syms,)}
_ADDITIONAL_AUTOCAST_SYMS = {
    "ibanstaff": ("50_iban_blast",),
    "ibanstaff_upgraded": ("50_iban_blast",),
    "pest_void_knight_mace": ("39_crumble_undead", "60_claws_of_guthix"),
    "pest_void_knight_mace_trouver": ("39_crumble_undead",
                                      "60_claws_of_guthix"),
    "slayer_staff": ("39_crumble_undead", "50_magic_dart"),
    "slayer_staff_enchanted": ("39_crumble_undead", "50_magic_dart"),
    "sos_skull_sceptre_imbued": ("39_crumble_undead",),
    "sotd": ("39_crumble_undead", "60_flames_of_zamorak",
             "50_magic_dart"),
    "staff_of_balance": ("39_crumble_undead", "60_claws_of_guthix",
                         "50_magic_dart"),
    "staff_of_light": ("39_crumble_undead", "60_saradomin_strike",
                       "50_magic_dart"),
    "toxic_sotd_charged": ("39_crumble_undead", "60_flames_of_zamorak",
                           "50_magic_dart"),
    "wild_cave_sceptre_charged_recol": ("60_flames_of_zamorak",),
    "wild_cave_accursed_charged_recol": ("60_flames_of_zamorak",),
}

# AutocastWeapons.kt AncientAutocastWeapons
_ANCIENT_WEAPON_SYMS = (
    "staff_of_zaros", "beta_item_6", "beta_item_7", "beta_item_8",
    "beta_item_9", "ancient_sceptre", "ancient_sceptre_trouver",
    "ancient_sceptre_blood", "ancient_sceptre_ice",
    "ancient_sceptre_smoke", "ancient_sceptre_shadow",
    "ancient_sceptre_blood_trouver", "ancient_sceptre_ice_trouver",
    "ancient_sceptre_smoke_trouver", "ancient_sceptre_shadow_trouver",
    "wild_cave_sceptre_charged", "wild_cave_sceptre_charged_recol",
    "wild_cave_accursed_charged", "wild_cave_accursed_charged_recol",
    "barrows_ahrim_weapon", "barrows_ahrim_weapon_100",
    "barrows_ahrim_weapon_75", "barrows_ahrim_weapon_50",
    "barrows_ahrim_weapon_25", "barrows_ahrim_weapon_ornament",
    "barrows_ahrim_weapon_ornament_100",
    "barrows_ahrim_weapon_ornament_75",
    "barrows_ahrim_weapon_ornament_50",
    "barrows_ahrim_weapon_ornament_25", "br_barrows_ahrim_weapon",
    "frostmoon_spear", "br_frostmoon_spear",
    "magictraining_wand_master", "br_master_wand", "dragonhunter_wand",
    "kodai_wand", "br_kodai_wand", "nightmare_staff",
    "nightmare_staff_volatile", "nightmare_staff_eldritch",
    "br_nightmare_staff_volatile", "deadman_blighted_volatile_staff",
    "deadman_nightmare_staff_volatile",
)

# AutocastWeapons.kt ArceuusAutocastWeapons
_ARCEUUS_WEAPON_SYMS = (
    "sos_skull_sceptre_imbued", "slayer_staff",
    "slayer_staff_enchanted", "barrows_ahrim_weapon",
    "barrows_ahrim_weapon_100", "barrows_ahrim_weapon_75",
    "barrows_ahrim_weapon_50", "barrows_ahrim_weapon_25",
    "barrows_ahrim_weapon_ornament", "barrows_ahrim_weapon_ornament_100",
    "barrows_ahrim_weapon_ornament_75",
    "barrows_ahrim_weapon_ornament_50",
    "barrows_ahrim_weapon_ornament_25", "br_barrows_ahrim_weapon",
    "frostmoon_spear", "br_frostmoon_spear", "sotd", "br_sotd",
    "toxic_sotd", "toxic_sotd_charged", "toxic_sotd_deadman",
    "toxic_sotd_charged_deadman", "purging_staff", "br_purging_staff",
    "magictraining_wand_master", "br_master_wand", "kodai_wand",
    "br_kodai_wand",
)

_MSG_INVALID_STAFF = "You can't autocast that spell with this staff."


def _resolve_objs(by_sym, syms, ctx):
    out = set()
    for sym in syms:
        d = by_sym.get(sym)
        if d is None:
            logger.info(f"autocast_weapons: {ctx} sym {sym!r} not in "
                        f"this revision — skipped")
            continue
        out.add(d.id)
    return out


class AutocastSpells:
    """AutocastSpells.kt — autocast id -> MagicSpell + restricted set.

    OpenRune loads enum 1986 (autocast_spells) itself; here the map
    reuses MagicSpellRegistry's already-loaded autocast entries."""

    def __init__(self, spell_registry, entity_defs):
        self._registry = spell_registry
        self._restricted = _resolve_objs(
            entity_defs.objs_by_sym, _RESTRICTED_SPELL_SYMS,
            "restricted spell")

    def get(self, autocast_id):
        return self._registry.get_autocast_spell(autocast_id)

    def is_restricted_spell(self, spell):
        return spell.obj in self._restricted


class AutocastWeapons:
    """AutocastWeapons.kt — staff/spell/spellbook compatibility +
    per-weapon-category autocast persistence."""

    def __init__(self, spells, equipment, entity_defs):
        self.spells = spells
        self.equipment = equipment
        by_sym = entity_defs.objs_by_sym
        self._ancient = _resolve_objs(by_sym, _ANCIENT_WEAPON_SYMS,
                                      "ancient weapon")
        self._arceuus = _resolve_objs(by_sym, _ARCEUUS_WEAPON_SYMS,
                                      "arceuus weapon")
        self._additional = {}
        for staff_sym, spell_syms in _ADDITIONAL_AUTOCAST_SYMS.items():
            staff = by_sym.get(staff_sym)
            if staff is None:
                logger.info(f"autocast_weapons: staff sym {staff_sym!r} "
                            f"not in this revision — skipped")
                continue
            self._additional[staff.id] = _resolve_objs(
                by_sym, spell_syms, f"{staff_sym} additional spell")

    # -- validation (canStaffAutocast overloads) --------------------------

    def can_staff_autocast(self, session, weapon, autocast_id):
        """Messaging variant: valid staff for the autocast spell, else
        sends the missing-requirement message and returns False."""
        spell = self.spells.get(autocast_id)
        if spell is not None:
            book = spell.spellbook
            if not self.can_autocast_spellbook(weapon, book):
                self._mes(session, self.unsupported_spellbook_message(book))
                return False
        if not self.can_staff_autocast_silent(weapon, autocast_id):
            self._mes(session, _MSG_INVALID_STAFF)
            return False
        return True

    def can_staff_autocast_silent(self, weapon, autocast_id):
        spell = self.spells.get(autocast_id)
        # A previously-saved autocast id may no longer be registered —
        # return False so the caller clears it.
        if spell is None:
            return False
        if not self.can_autocast_spellbook(weapon, spell.spellbook):
            return False
        # Standard (unrestricted) autocast spells work with any staff.
        if not self.spells.is_restricted_spell(spell):
            return True
        # Restricted spells need the staff's additional-autocast param.
        additional = self._additional.get(self._obj_id(weapon), ())
        return spell.obj in additional

    def can_autocast_spellbook(self, weapon, spellbook):
        if self.get_var_bits(self._category(weapon)) is None:
            return False
        if spellbook is Spellbook.Standard:
            return True
        if spellbook is Spellbook.Ancients:
            return self._obj_id(weapon) in self._ancient
        if spellbook is Spellbook.Arceuus:
            return self._obj_id(weapon) in self._arceuus
        return False

    @staticmethod
    def unsupported_spellbook_message(spellbook):
        if spellbook is Spellbook.Ancients:
            return "You cannot autocast Ancient Magicks with that."
        if spellbook is Spellbook.Arceuus:
            return "You cannot autocast Arceuus spells with that."
        if spellbook is Spellbook.Lunars:
            return "You cannot autocast Lunar spells with that."
        return _MSG_INVALID_STAFF

    # -- per-category persistence (custom-varbit stand-in) ----------------

    def get_var_bits(self, category):
        """OpenRune getVarBits(WeaponCategory) — only Staff and
        BladedStaff categories can autocast."""
        if category == "Staff":
            return _STAFF_VARBITS
        if category == "BladedStaff":
            return _BLADED_STAFF_VARBITS
        return None

    def get_var_bits_for(self, weapon):
        """Convenience: worn tuple -> StaffVarBits | None."""
        return self.get_var_bits(self._category(weapon))

    @staticmethod
    def set(session, varbits, autocast_id, defensive_cast):
        saved = getattr(session, "saved_autocast", None)
        if saved is None:
            saved = session.saved_autocast = {}
        saved[varbits.key] = (autocast_id, bool(defensive_cast))

    @staticmethod
    def get_saved(session, varbits):
        """Read the saved (autocast_id, defensive) for a category —
        OpenRune reads player.vars[varbit] inline."""
        saved = getattr(session, "saved_autocast", None) or {}
        return saved.get(varbits.key, (0, False))

    def reset(self, session, varbits_or_weapon):
        """reset(player, varbits) / reset(player, weapon) overloads."""
        varbits = varbits_or_weapon
        if not isinstance(varbits, StaffVarBits):
            varbits = self.get_var_bits_for(varbits_or_weapon)
            if varbits is None:
                return
        self.set(session, varbits, 0, False)

    # -- plumbing ----------------------------------------------------------

    def _category(self, weapon):
        return self.equipment.weapon_fx(self._obj_id(weapon)).category

    @staticmethod
    def _obj_id(weapon):
        return weapon[0] if weapon is not None else None

    @staticmethod
    def _mes(session, text):
        from api.player_output.ui_api import mes
        mes(session, text)


def init_autocast_weapons(spell_registry, equipment, entity_defs):
    """Boot helper: build AutocastSpells + AutocastWeapons (OpenRune
    AutocastScript.startup)."""
    spells = AutocastSpells(spell_registry, entity_defs)
    return AutocastWeapons(spells, equipment, entity_defs)
