"""
magic_rune_manager.py — cast requirement orchestrator (Phase 3 of
magic port).

Mirrors OpenRune api/combat/combat-manager/MagicRuneManager.kt:
  attemptCast / canCastSpell / hasRunes / delReqs / validateSpell and
  the CastResult sealed class. Pure service — called *by* plugins,
  never itself a plugin. Replaces combat_magic_ops._consume_runes and
  _rune_names.

Attached to server.magic_rune_manager during boot (after the six rune
repositories are initialized), before load_plugins.

Varbit / obj ids (osrs-dumps varbit.sym / obj.sym):
  spellbook=4070; rune pouch types 29/1622/1623/14285, quantities
  1624/1625/1626/14286; barbassault_areaexit_pending=3923,
  br_ingame=5314, fountain_of_rune_active=4145,
  blighted_items_allowed=11028; pouch objs bh_rune_pouch=12791,
  bh_rune_pouch_trouver=24416, divine_rune_pouch=27281,
  divine_rune_pouch_trouver=27509; sunfirerune=28929; staves
  ibanstaff=1409, saradomin_staff=2415, guthix_staff=2416,
  zamorak_staff=2417, slayer_staff=4170. Rune category=149.
"""

__all__ = [
    "CastResult",
    "MagicRuneManager",
    "VARBIT_SPELLBOOK",
]

import logging

from api.spells_runes import magic_runes
from api.stats.stats import STAT_MAGIC
from api.spells_runes.magic_runes import RequirementList, RunePouch, Source, Validation
from api.combat.combat_commons import Spellbook

logger = logging.getLogger(__name__)

VARBIT_SPELLBOOK = 4070

_VARBIT_POUCH_TYPE = (29, 1622, 1623, 14285)
_VARBIT_POUCH_QTY = (1624, 1625, 1626, 14286)
_VARBIT_BARBASSAULT_AREAEXIT = 3923
_VARBIT_BR_INGAME = 5314
_VARBIT_FOUNTAIN_OF_RUNE = 4145
_VARBIT_BLIGHTED_ALLOWED = 11028

_REGULAR_RUNE_POUCHES = frozenset({12791, 24416})   # bh_rune_pouch(+trouver)
_DIVINE_RUNE_POUCHES = frozenset({27281, 27509})    # divine(+trouver)
_SUNFIRE_RUNE = 28929

_IBAN_STAFF = 1409
_SARADOMIN_STAFF = 2415
_GUTHIX_STAFF = 2416
_ZAMORAK_STAFF = 2417
_SLAYER_STAFF = 4170

_RUNE_CATEGORY = "category_149"

MSG_LOW_MAGIC = "Your Magic level is not high enough for this spell."
MSG_NO_RUNES_GENERIC = "You do not have enough runes to cast this spell."


# ---------------------------------------------------------------------------
# CastResult sealed class
# ---------------------------------------------------------------------------

class CastResult:
    @property
    def is_success(self):
        return isinstance(self, CastResult.Success)

    @property
    def is_failure(self):
        return isinstance(self, CastResult.Failure)

    @property
    def consumed_rune(self):
        return isinstance(self, _Consumed)

    class Success:
        pass

    class Failure:
        pass


class _Success(CastResult, CastResult.Success):
    pass


class _Failure(CastResult, CastResult.Failure):
    def __repr__(self):
        return f"CastResult.Failure.{type(self).__name__}"


class _AllUnlimited(_Success):
    pass


class _Consumed(_Success):
    def __init__(self, used_sunfire):
        self.used_sunfire = used_sunfire

    def __repr__(self):
        return f"CastResult.Success.Consumed(used_sunfire={self.used_sunfire})"


class _NotEnoughVarBit(_Failure):
    pass


class _NotEnoughInvObj(_Failure):
    pass


class _MissingObjRequirements(_Failure):
    """Unlike NotEnoughVarBit / NotEnoughInvObj, this failure occurs
    before any consumption is attempted."""


class _MissingLevelRequirement(_Failure):
    pass


class _IncorrectSpellbook(_Failure):
    pass


CastResult.Success.AllUnlimited = _AllUnlimited()
CastResult.Success.Consumed = _Consumed
CastResult.Failure.NotEnoughVarBit = _NotEnoughVarBit()
CastResult.Failure.NotEnoughInvObj = _NotEnoughInvObj()
CastResult.Failure.MissingObjRequirements = _MissingObjRequirements()
CastResult.Failure.MissingLevelRequirement = _MissingLevelRequirement()
CastResult.Failure.IncorrectSpellbook = _IncorrectSpellbook()


# ---------------------------------------------------------------------------
# MagicRuneManager
# ---------------------------------------------------------------------------

class MagicRuneManager:
    def __init__(self, fakes, combos, compact, unlimited, staff_subs,
                 rune_subs, entity_defs):
        self.fakes = fakes
        self.combos = combos
        self.compact = compact
        self.unlimited = unlimited
        self.staff_subs = staff_subs
        self.rune_subs = rune_subs
        self.entity_defs = entity_defs

    # -- player accessors --------------------------------------------------
    @staticmethod
    def spellbook(session):
        return (Spellbook.get(session.varps.get_varbit(VARBIT_SPELLBOOK))
                or Spellbook.Standard)

    # -- public API (OpenRune attemptCast / canCastSpell / ...) ------------
    def attempt_cast(self, session, spell, book=None):
        """Validate access + consume requirements. Sends the appropriate
        failure message. Does NOT perform the spell's effects."""
        if book is None:
            book = self.spellbook(session)
        access_failure = self._validate_access(session, spell, book)
        if access_failure is not None:
            return access_failure
        return self.del_reqs(session, spell)

    def can_cast_spell(self, session, spell, book=None):
        """True if all requirements are met. Consumes nothing."""
        if book is None:
            book = self.spellbook(session)
        if self._validate_access(session, spell, book) is not None:
            return False
        return self.has_runes(session, spell)

    def has_runes(self, session, spell):
        """True if all consumable requirements are present; otherwise
        sends the missing-requirement message and returns False."""
        invalid = next((v for v in self.validate_spell(session, spell)
                        if v.is_invalid), None)
        if invalid is not None:
            self._mes(session, self._requirement_message(invalid))
            return False
        return True

    def del_reqs(self, session, spell):
        """Consume all objs/varbits required by spell.obj_reqs (strict:
        all-or-nothing). Sends the failure message when short."""
        validations = self.validate_spell(session, spell)
        valid = [v for v in validations if v.is_valid]

        if len(valid) != len(validations):
            invalid = next((v for v in validations if v.is_invalid), None)
            if invalid is not None:
                self._mes(session, self._requirement_message(invalid))
            return CastResult.Failure.MissingObjRequirements

        return self._del_all(session, valid)

    def validate_spell(self, session, spell):
        rune_pack = magic_runes.validate_rune_pack(
            session, spell.obj,
            use_fake_runes=self._use_fake_runes(session),
            allow_blighted=self._allow_blighted(session))
        if rune_pack is not None:
            return [rune_pack]
        return self._validate_reqs(session, spell.obj_reqs)

    # -- internals ----------------------------------------------------------
    def _validate_reqs(self, session, obj_reqs):
        return magic_runes.validate_requirements(
            inv=self._inv(session),
            worn=session.worn,
            pouch=self._current_rune_pouch(session),
            requirements=RequirementList.from_reqs(obj_reqs),
            use_fake_runes=self._use_fake_runes(session),
            rune_fountain=self._near_fountain_of_rune(session),
            compact=self.compact,
            unlimited=self.unlimited,
            combos=self.combos,
            fakes=self.fakes,
            rune_subs=self.rune_subs,
            staff_subs=self.staff_subs)

    def _validate_access(self, session, spell, book):
        """Level + spellbook gate. Returns a CastResult.Failure or None."""
        if spell.spellbook is not book:
            # Official behavior: no message — it simply no-ops.
            return CastResult.Failure.IncorrectSpellbook
        if session.stats[STAT_MAGIC][0] < spell.level_req:
            self._mes(session, MSG_LOW_MAGIC)
            return CastResult.Failure.MissingLevelRequirement
        return None

    def _del_all(self, session, validations):
        if not validations:
            raise ValueError("`validations` should not be empty.")

        sourced = [v for v in validations
                   if isinstance(v, Validation.Valid.HasEnough)]

        # HasEnough and Unlimited are the only Valid types — if nothing
        # is sourced, everything was Unlimited and nothing is consumed.
        if not sourced:
            return CastResult.Success.AllUnlimited

        sources = [s for v in sourced for s in v.sources]

        varbit_sources = [s for s in sources
                          if isinstance(s, Source.VarBitSource)]
        for s in varbit_sources:
            if session.varps.get_varbit(s.varbit) < s.count:
                return CastResult.Failure.NotEnoughVarBit

        inv_sources = [s for s in sources
                       if isinstance(s, Source.InvSource)]

        inv = self._inv(session)
        # Aggregate per slot — the combo dual-pass can emit multiple
        # sources against the same stack (pass 2 revalidates against the
        # pristine inventory), and OpenRune's invDelAll(strict=true)
        # transaction fails on the summed total, not per entry.
        consume = {}  # {slot: (obj_id, total_count)}
        for source in inv_sources:
            inv_obj = inv[source.slot] if 0 <= source.slot < len(inv) else None
            if inv_obj is None or inv_obj[0] != source.obj:
                continue
            prev = consume.get(source.slot)
            total = source.count + (prev[1] if prev is not None else 0)
            consume[source.slot] = (source.obj, total)

        # Strict transaction (OpenRune invDelAll strict=true): verify
        # every slot has enough before mutating anything.
        for slot, (obj_id, count) in consume.items():
            if inv[slot] is None or inv[slot][1] < count:
                return CastResult.Failure.NotEnoughInvObj
        for slot, (obj_id, count) in consume.items():
            oid, have = inv[slot]
            inv[slot] = (oid, have - count) if have > count else None
        self._send_inv(session, inv)

        for source in varbit_sources:
            result = session.varps.get_varbit(source.varbit) - source.count
            if result < 0:
                raise RuntimeError(
                    f"Expected result to be positive: {result} "
                    f"(source={source}, validations={validations})")
            session.varps.set_varbit(source.varbit, result)

        used_sunfire = any(obj_id == _SUNFIRE_RUNE
                           for obj_id, _ in consume.values())
        return CastResult.Success.Consumed(used_sunfire)

    # -- varbit conditions ---------------------------------------------------
    @staticmethod
    def _use_fake_runes(session):
        pv = session.varps
        return (pv.get_varbit(_VARBIT_BARBASSAULT_AREAEXIT) == 1
                or pv.get_varbit(_VARBIT_BR_INGAME) == 1)

    @staticmethod
    def _allow_blighted(session):
        return session.varps.get_varbit(_VARBIT_BLIGHTED_ALLOWED) == 1

    @staticmethod
    def _near_fountain_of_rune(session):
        return session.varps.get_varbit(_VARBIT_FOUNTAIN_OF_RUNE) == 1

    # -- rune pouch -----------------------------------------------------------
    def _current_rune_pouch(self, session):
        inv = self._inv(session)
        has_pouch = any(item is not None and
                        (item[0] in _REGULAR_RUNE_POUCHES or
                         item[0] in _DIVINE_RUNE_POUCHES)
                        for item in inv)
        if not has_pouch:
            return None
        has_divine = any(item is not None and
                         item[0] in _DIVINE_RUNE_POUCHES
                         for item in inv)

        pv = session.varps
        if has_divine:
            compact4 = pv.get_varbit(_VARBIT_POUCH_TYPE[3])
            varbit4 = _VARBIT_POUCH_QTY[3]
            count4 = pv.get_varbit(varbit4)
        else:
            compact4, varbit4, count4 = 0, None, 0

        return RunePouch(
            compact_id1=pv.get_varbit(_VARBIT_POUCH_TYPE[0]),
            compact_id2=pv.get_varbit(_VARBIT_POUCH_TYPE[1]),
            compact_id3=pv.get_varbit(_VARBIT_POUCH_TYPE[2]),
            compact_id4=compact4,
            count_varbit1=_VARBIT_POUCH_QTY[0],
            count_varbit2=_VARBIT_POUCH_QTY[1],
            count_varbit3=_VARBIT_POUCH_QTY[2],
            count_varbit4=varbit4,
            count1=pv.get_varbit(_VARBIT_POUCH_QTY[0]),
            count2=pv.get_varbit(_VARBIT_POUCH_QTY[1]),
            count3=pv.get_varbit(_VARBIT_POUCH_QTY[2]),
            count4=count4)

    # -- messages ------------------------------------------------------------
    def _requirement_message(self, invalid):
        if isinstance(invalid, Validation.Invalid.NotEnoughRunes):
            return self._rune_requirement_message(invalid.obj)
        if isinstance(invalid, Validation.Invalid.NotWearing):
            return self._worn_requirement_message(invalid.obj)
        return MSG_NO_RUNES_GENERIC

    def _rune_requirement_message(self, obj_id):
        d = self.entity_defs.objs.get(obj_id)
        name = d.name if d is not None else f"obj_{obj_id}"
        if d is not None and d.raw.get("category") == _RUNE_CATEGORY:
            # "Air rune" -> "Air Runes"
            name = name[:-5] + " Runes"
            return f"You do not have enough {name} to cast this spell."
        name = name if name.endswith("s") else f"{name}s"
        return f"You do not have enough {name.lower()} to cast this spell."

    def _worn_requirement_message(self, obj_id):
        # OpenRune checks the spell_worn_req_message obj param first, but
        # no obj in the OpenRune overlay defines it — hardcoded messages
        # cover every current worn requirement.
        if obj_id == _IBAN_STAFF:
            return "You must wield Iban's Staff to cast this spell."
        if obj_id == _SARADOMIN_STAFF:
            return ("You must be wielding the Staff of Saradomin or the "
                    "Staff of Light to cast this spell.")
        if obj_id == _ZAMORAK_STAFF:
            return ("You must be wielding the Staff of Zamorak, Staff of "
                    "the Dead, Thammaron's Sceptre, or the Accursed "
                    "Sceptre to cast this spell.")
        if obj_id == _GUTHIX_STAFF:
            return ("You must wield the Staff of Guthix, Staff of Balance "
                    "or the Void Knight Mace to cast this spell.")
        if obj_id == _SLAYER_STAFF:
            return ("You need to be wielding a suitable staff to cast "
                    "this spell.")
        d = self.entity_defs.objs.get(obj_id)
        name = d.name if d is not None else f"obj_{obj_id}"
        return f"You need a {name} to cast this spell."

    # -- session plumbing ------------------------------------------------------
    @staticmethod
    def _inv(session):
        from engine.game.inv import _get_inv
        return _get_inv(session)

    @staticmethod
    def _send_inv(session, inv):
        from engine.game.inv import INV_INVENTORY
        from api.player_output.output import _send_inv
        _send_inv(session, INV_INVENTORY, inv)

    @staticmethod
    def _mes(session, text):
        from api.player_output.ui_api import mes
        mes(session, text)
