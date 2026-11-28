"""
magic_runes.py — core rune validation engine (Phase 3 of magic port).

Mirrors OpenRune api/spells-runes/MagicRunes.kt: a pure function from
(inventory, worn, rune pouch, requirement list) to a list of Validations.
No event bus, no session mutation — consumption happens in
magic_rune_manager.del_reqs using the Sources returned here.

Representation notes vs the Kotlin source:
  - Objs are plain int ids (OpenRune ItemServerType / internal names).
  - Inventories are lists of (id, count) | None (session inv / worn).
  - Varbits are int ids (OpenRune uses "varbit.*" name strings).

The dual-pass combo rune structure is replicated exactly — see the
OpenRune warning comment: combo runes that satisfy BOTH of their base
runes (with neither having an unlimited source) are prioritized early;
otherwise base runes validate first and combo runes act as fallback.
"""

__all__ = [
    "RequirementList",
    "RunePouch",
    "Source",
    "Validation",
    "validate_requirements",
    "validate_rune",
    "validate_rune_pack",
    "validate_worn",
]

from dataclasses import dataclass, field
from typing import Optional

from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND, WEARPOS_RIGHTHAND


# ---------------------------------------------------------------------------
# Validation / Source sealed classes
# ---------------------------------------------------------------------------

class Validation:
    @property
    def is_valid(self):
        return isinstance(self, Validation.Valid)

    @property
    def is_invalid(self):
        return isinstance(self, Validation.Invalid)

    class Valid:
        pass

    class Invalid:
        pass


class _Valid(Validation, Validation.Valid):
    pass


class _Invalid(Validation, Validation.Invalid):
    pass


@dataclass(frozen=True)
class _Unlimited(_Valid):
    pass


@dataclass(frozen=True)
class _HasEnough(_Valid):
    sources: tuple  # tuple[Source.InvSource | Source.VarBitSource, ...]


@dataclass(frozen=True)
class _NotEnoughRunes(_Invalid):
    obj: int


@dataclass(frozen=True)
class _NotWearing(_Invalid):
    obj: int


# Nested access mirroring Validation.Valid.Unlimited etc.
Validation.Valid.Unlimited = _Unlimited
Validation.Valid.HasEnough = _HasEnough
Validation.Invalid.NotEnoughRunes = _NotEnoughRunes
Validation.Invalid.NotWearing = _NotWearing

UNLIMITED = _Unlimited()


class Source:
    @dataclass(frozen=True)
    class InvSource:
        obj: int
        slot: int
        count: int

    @dataclass(frozen=True)
    class VarBitSource:
        varbit: int
        count: int


# ---------------------------------------------------------------------------
# RequirementList / RunePouch
# ---------------------------------------------------------------------------

@dataclass
class _Requirement:
    type: int
    remaining: int
    worn_slot: Optional[int]

    @property
    def is_worn(self):
        return self.worn_slot is not None


class RequirementList:
    def __init__(self, reqs):
        self.reqs = reqs  # list[_Requirement]

    @classmethod
    def from_reqs(cls, obj_reqs):
        """From MagicSpell.obj_reqs (tuple of MagicSpell.ObjRequirement)."""
        return cls([_Requirement(r.obj, r.count, r.worn_slot)
                    for r in obj_reqs])

    def find_with_remaining(self, obj_id):
        for req in self.reqs:
            if req.type == obj_id and req.remaining > 0:
                return req
        return None

    def __repr__(self):
        return f"RequirementList(reqs={self.reqs})"


@dataclass(frozen=True)
class RunePouch:
    compact_id1: int
    compact_id2: int
    compact_id3: int
    compact_id4: int
    count_varbit1: int
    count_varbit2: int
    count_varbit3: int
    count_varbit4: Optional[int]
    count1: int
    count2: int
    count3: int
    count4: int


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _inv_index_of(inv, obj_id):
    """indexOfFirst { it.isType(obj_id) } — -1 when absent."""
    for i, item in enumerate(inv):
        if item is not None and item[0] == obj_id:
            return i
    return -1


# ---------------------------------------------------------------------------
# validateRequirements
# ---------------------------------------------------------------------------

def validate_requirements(inv, worn, pouch, requirements, use_fake_runes,
                          rune_fountain, compact, unlimited, combos, fakes,
                          rune_subs, staff_subs):
    """Validate every requirement in `requirements`, returning a list of
    Validations. Replicates the official game's combo-rune priority and
    fallback behavior (see module docstring)."""
    validation_list = []

    righthand = worn[WEARPOS_RIGHTHAND]
    lefthand = worn[WEARPOS_LEFTHAND]

    # Pass 1: combo runes that can substitute exactly two required runes.
    for combo_rune in combos.combo_runes:
        rune_req1 = requirements.find_with_remaining(combo_rune.first)
        if rune_req1 is None:
            continue
        rune_req2 = requirements.find_with_remaining(combo_rune.second)
        if rune_req2 is None:
            continue

        # Combo runes are prioritized early only if both of their
        # associated runes are required. An unlimited source for either
        # rune removes that requirement, and with it the priority.
        if unlimited.is_source(combo_rune.first, righthand, lefthand):
            continue
        if unlimited.is_source(combo_rune.second, righthand, lefthand):
            continue

        min_remaining = min(rune_req1.remaining, rune_req2.remaining)
        validation = validate_rune(
            inv=inv, righthand=righthand, lefthand=lefthand, pouch=pouch,
            rune=combo_rune.rune, required=min_remaining,
            use_fake_runes=use_fake_runes, rune_fountain=rune_fountain,
            compact=compact, unlimited=unlimited, subs=rune_subs,
            fakes=fakes)
        if validation.is_valid:
            validation_list.append(validation)
            rune_req1.remaining -= min_remaining
            rune_req2.remaining -= min_remaining

    # Main pass: worn requirements + individual runes. Invalid rune
    # results are deferred in case a combo rune can still fulfill them.
    search_combo_runes = False
    for req in requirements.reqs:
        if req.remaining < 0:
            raise RuntimeError(f"Unexpected remain count: {req} "
                               f"(list={requirements})")
        if req.remaining == 0:
            continue

        if req.worn_slot is not None:
            validation = validate_worn(worn, req.type, req.worn_slot,
                                       staff_subs)
            validation_list.append(validation)
            if validation.is_valid:
                req.remaining = 0
            continue

        validation = validate_rune(
            inv=inv, righthand=righthand, lefthand=lefthand, pouch=pouch,
            rune=req.type, required=req.remaining,
            use_fake_runes=use_fake_runes, rune_fountain=rune_fountain,
            compact=compact, unlimited=unlimited, subs=rune_subs,
            fakes=fakes)

        if validation.is_invalid:
            search_combo_runes = True
            continue

        validation_list.append(validation)
        req.remaining = 0

    if not search_combo_runes:
        return validation_list

    # Pass 2: combo runes as fallback for single unfulfilled runes.
    for combo_rune in combos.combo_runes:
        rune_req1 = requirements.find_with_remaining(combo_rune.first)
        rune_req2 = requirements.find_with_remaining(combo_rune.second)
        if rune_req1 is None and rune_req2 is None:
            continue
        remaining1 = rune_req1.remaining if rune_req1 is not None else 0
        remaining2 = rune_req2.remaining if rune_req2 is not None else 0
        max_remaining = max(remaining1, remaining2)
        # find_with_remaining always checks remaining > 0.
        assert max_remaining > 0

        validation = validate_rune(
            inv=inv, righthand=righthand, lefthand=lefthand, pouch=pouch,
            rune=combo_rune.rune, required=max_remaining,
            use_fake_runes=use_fake_runes, rune_fountain=rune_fountain,
            compact=compact, unlimited=unlimited, subs=rune_subs,
            fakes=fakes)

        if validation.is_valid:
            validation_list.append(validation)
            if rune_req1 is not None:
                rune_req1.remaining -= max_remaining
            if rune_req2 is not None:
                rune_req2.remaining -= max_remaining

    # Final pass: anything still unfulfilled is reported missing.
    missing = [Validation.Invalid.NotEnoughRunes(req.type)
               for req in requirements.reqs
               if req.remaining > 0 and not req.is_worn]
    validation_list.extend(missing)
    return validation_list


# ---------------------------------------------------------------------------
# validateWorn
# ---------------------------------------------------------------------------

def validate_worn(worn, type_id, worn_slot, staff_subs):
    obj = worn[worn_slot]
    if obj is not None and obj[0] == type_id:
        return UNLIMITED
    if obj is not None and staff_subs.is_valid_substitute(type_id, obj):
        return UNLIMITED
    return Validation.Invalid.NotWearing(type_id)


# ---------------------------------------------------------------------------
# validateRune
# ---------------------------------------------------------------------------

def validate_rune(inv, righthand, lefthand, pouch, rune, required,
                  use_fake_runes, rune_fountain, compact, unlimited, subs,
                  fakes):
    if required <= 0:
        raise ValueError(f"`required` must be greater than 0. "
                         f"(required={required})")

    compact_id = compact.get(rune)

    # Note (OpenRune): other conditions belong here alongside
    # rune_fountain, but their use cases are currently unclear.
    if compact_id is not None and rune_fountain:
        return UNLIMITED

    if unlimited.is_high_priority_source(rune, righthand, lefthand):
        return UNLIMITED

    if use_fake_runes:
        fake = fakes.get(rune)
        if fake is not None:
            fake_slot = _inv_index_of(inv, fake)
            fake_obj = inv[fake_slot] if fake_slot >= 0 else None
            count = fake_obj[1] if fake_obj is not None else 0
            if count >= required:
                sources = (Source.InvSource(fake, fake_slot, required),)
                return Validation.Valid.HasEnough(sources)
            return Validation.Invalid.NotEnoughRunes(rune)

    if unlimited.is_low_priority_source(rune, righthand, lefthand):
        return UNLIMITED

    rune_slot = _inv_index_of(inv, rune)
    rune_obj = inv[rune_slot] if rune_slot >= 0 else None

    # Fast path: single-source HasEnough when inv alone suffices.
    if rune_obj is not None and rune_obj[1] >= required:
        sources = (Source.InvSource(rune, rune_slot, required),)
        return Validation.Valid.HasEnough(sources)

    sources = []
    remaining = required

    # Reduce remaining count from existing inv rune (if available).
    if rune_obj is not None:
        remaining -= rune_obj[1]
        sources.append(Source.InvSource(rune, rune_slot, rune_obj[1]))

    if pouch is not None:
        if pouch.compact_id1 == compact_id:
            pouch_count, pouch_varbit = pouch.count1, pouch.count_varbit1
        elif pouch.compact_id2 == compact_id:
            pouch_count, pouch_varbit = pouch.count2, pouch.count_varbit2
        elif pouch.compact_id3 == compact_id:
            pouch_count, pouch_varbit = pouch.count3, pouch.count_varbit3
        elif pouch.compact_id4 == compact_id:
            pouch_count, pouch_varbit = pouch.count4, pouch.count_varbit4
        else:
            pouch_count, pouch_varbit = 0, None

        if pouch_varbit is not None and pouch_count >= remaining:
            sources.append(Source.VarBitSource(pouch_varbit, remaining))
            return Validation.Valid.HasEnough(tuple(sources))

    substitutes = subs.get(rune)
    if substitutes is not None:
        for sub in substitutes:
            validation = validate_rune(
                inv=inv, righthand=righthand, lefthand=lefthand,
                pouch=pouch, rune=sub, required=remaining,
                use_fake_runes=use_fake_runes, rune_fountain=rune_fountain,
                compact=compact, unlimited=unlimited, subs=subs,
                fakes=fakes)
            if not validation.is_valid:
                continue
            if isinstance(validation, Validation.Valid.Unlimited):
                # An unlimited substitute source means the base rune is
                # not consumed either.
                return UNLIMITED
            # HasEnough: merge substitute sources into the current list.
            sources.extend(validation.sources)
            return Validation.Valid.HasEnough(tuple(sources))

    return Validation.Invalid.NotEnoughRunes(rune)


# ---------------------------------------------------------------------------
# validateRunePack — OpenRune stub ("rune packs" not yet emulated)
# ---------------------------------------------------------------------------

def validate_rune_pack(session, spell_obj, use_fake_runes, allow_blighted):
    return None
