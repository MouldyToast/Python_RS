"""
magic_rune_repos.py — the six rune repositories (Phase 3 of magic port).

Mirrors OpenRune api/spells-runes/{combo,compact,unlimited,subs,staves,fake}:
  ComboRuneRepository, CompactRuneRepository, UnlimitedRuneRepository,
  RuneSubstituteRepository, StaffSubstituteRepository, FakeRuneRepository.

Data sources:
  - Vanilla cache enums via DumpsLoader (requires the str_values loader
    patch for obj-keyed enums): fake_runes (13), rune_compact_ids (55),
    air/water/earth/fire_rune_staves (988/989/996/997 — ids from
    OpenRune gamevals enum.rscm).
  - OpenRune server-only enums embedded in magic_rune_data (combo runes,
    staff/rune substitutes, unlimited hi/lo priority sources).

Sym -> obj id resolution goes through EntityDefs.objs_by_sym. Unresolvable
syms are skipped with a warning, mirroring OpenRune's filterValuesNotNull
(silently drops null-resolved entries).

OpenRune's six trivial *Script.kt init wrappers have no Python
counterpart — init_rune_repositories() is called directly during server
boot, before script startup.
"""

__all__ = [
    "ComboRune",
    "ComboRuneRepository",
    "CompactRuneRepository",
    "FakeRuneRepository",
    "RuneSubstituteRepository",
    "StaffSubstituteRepository",
    "UnlimitedRuneRepository",
    "init_rune_repositories",
]

import logging
from dataclasses import dataclass

from api.spells_runes.magic_rune_data import (
    COMBO_RUNES, RUNE_SUBSTITUTES, STAFF_SUBSTITUTES,
    UNLIMITED_RUNES_HIPRIO, UNLIMITED_RUNES_LOPRIO,
)

logger = logging.getLogger(__name__)

# Vanilla enum ids (OpenRune .data/gamevals/enum.rscm, verified against
# osrs-dumps config/dump.enum)
FAKE_RUNES_ENUM = 13
RUNE_COMPACT_IDS_ENUM = 55
# rune_staves: rune sym -> vanilla staff-affinity enum (obj -> boolean)
RUNE_STAVES_ENUMS = {
    "airrune": 988,     # air_rune_staves
    "waterrune": 989,   # water_rune_staves
    "earthrune": 996,   # earth_rune_staves
    "firerune": 997,    # fire_rune_staves
}


def _resolve(entity_defs, sym, context):
    """Sym name -> obj id, or None with a warning (mirrors OpenRune's
    filterValuesNotNull skip semantics)."""
    d = entity_defs.objs_by_sym.get(sym)
    if d is None:
        logger.warning("magic_rune_repos: unresolved obj sym %r (%s)",
                       sym, context)
        return None
    return d.id


def _str_values(dumps, enum_id, context):
    """Obj-keyed enum values ({sym: value_str}) off DumpsLoader.
    Requires the str_values loader patch."""
    enum = dumps.enums.get(enum_id)
    if enum is None:
        logger.warning("magic_rune_repos: enum_%d missing (%s)",
                       enum_id, context)
        return {}
    values = enum.get("str_values")
    if values is None:
        logger.warning("magic_rune_repos: enum_%d has no str_values — "
                       "is the dumps_loader str_values patch applied? (%s)",
                       enum_id, context)
        return {}
    return values


# ---------------------------------------------------------------------------
# combo/ComboRune.kt + ComboRuneRepository.kt
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ComboRune:
    rune: int    # combo rune obj id
    first: int   # first base rune obj id
    second: int  # second base rune obj id


class ComboRuneRepository:
    def __init__(self):
        self._combos = {}      # {combo obj id: ComboRune}
        self.combo_runes = []  # list[ComboRune] (iteration order)

    def get(self, combo_id):
        return self._combos.get(combo_id)

    def init(self, entity_defs):
        for combo_sym, (sym1, sym2) in COMBO_RUNES.items():
            combo = _resolve(entity_defs, combo_sym, "combo_runes")
            r1 = _resolve(entity_defs, sym1, "combo_runes")
            r2 = _resolve(entity_defs, sym2, "combo_runes")
            if combo is None or r1 is None or r2 is None:
                continue
            entry = ComboRune(combo, r1, r2)
            self._combos[combo] = entry
            self.combo_runes.append(entry)
        return self


# ---------------------------------------------------------------------------
# compact/CompactRuneRepository.kt — rune obj id <-> compact id (used by
# rune pouch varbit storage)
# ---------------------------------------------------------------------------

class CompactRuneRepository:
    def __init__(self):
        self._compact_ids = {}     # {rune obj id: compact id}
        self._reverse_lookup = {}  # {compact id: rune obj id}

    def get(self, rune_id):
        return self._compact_ids.get(rune_id)

    def rune_for_compact(self, compact_id):
        return self._reverse_lookup.get(compact_id)

    def init(self, dumps, entity_defs):
        for sym, value in _str_values(dumps, RUNE_COMPACT_IDS_ENUM,
                                      "rune_compact_ids").items():
            rune = _resolve(entity_defs, sym, "rune_compact_ids")
            if rune is None:
                continue
            compact = int(value)
            self._compact_ids[rune] = compact
            self._reverse_lookup[compact] = rune
        return self


# ---------------------------------------------------------------------------
# unlimited/UnlimitedRuneRepository.kt — "unlimited source" worn objs.
# High-priority sources are checked BEFORE the fake-runes condition,
# low-priority AFTER (order matters for official behavior parity).
# ---------------------------------------------------------------------------

class UnlimitedRuneRepository:
    def __init__(self):
        self._high_priority = {}  # {rune obj id: set of source obj ids}
        self._low_priority = {}

    def is_high_priority_source(self, rune_id, righthand, lefthand):
        sources = self._high_priority.get(rune_id)
        if not sources:
            return False
        return ((righthand is not None and righthand[0] in sources) or
                (lefthand is not None and lefthand[0] in sources))

    def is_low_priority_source(self, rune_id, righthand, lefthand):
        sources = self._low_priority.get(rune_id)
        if not sources:
            return False
        return ((righthand is not None and righthand[0] in sources) or
                (lefthand is not None and lefthand[0] in sources))

    def is_source(self, rune_id, righthand, lefthand):
        return (self.is_high_priority_source(rune_id, righthand, lefthand)
                or self.is_low_priority_source(rune_id, righthand, lefthand))

    def init(self, dumps, entity_defs):
        # High priority: vanilla rune_staves enums (keep only value=true)...
        for rune_sym, enum_id in RUNE_STAVES_ENUMS.items():
            rune = _resolve(entity_defs, rune_sym, "rune_staves")
            if rune is None:
                continue
            target = self._high_priority.setdefault(rune, set())
            for staff_sym, value in _str_values(dumps, enum_id,
                                                "rune_staves").items():
                if value != "true":
                    continue
                staff = _resolve(entity_defs, staff_sym, "rune_staves")
                if staff is not None:
                    target.add(staff)
        # ...merged with the OpenRune custom hi-prio sources.
        for rune_sym, source_syms in UNLIMITED_RUNES_HIPRIO.items():
            rune = _resolve(entity_defs, rune_sym, "unlimited_hiprio")
            if rune is None:
                continue
            target = self._high_priority.setdefault(rune, set())
            for sym in source_syms:
                source = _resolve(entity_defs, sym, "unlimited_hiprio")
                if source is not None:
                    target.add(source)
        # Low priority: OpenRune custom data only.
        for rune_sym, source_syms in UNLIMITED_RUNES_LOPRIO.items():
            rune = _resolve(entity_defs, rune_sym, "unlimited_loprio")
            if rune is None:
                continue
            sources = {s for s in
                       (_resolve(entity_defs, sym, "unlimited_loprio")
                        for sym in source_syms)
                       if s is not None}
            self._low_priority[rune] = sources
        return self


# ---------------------------------------------------------------------------
# fake/FakeRuneRepository.kt — real rune -> "fake" variant (Barbarian
# Assault / LMS safeguard objs)
# ---------------------------------------------------------------------------

class FakeRuneRepository:
    def __init__(self):
        self._fakes = {}  # {rune obj id: fake obj id}

    def get(self, rune_id):
        return self._fakes.get(rune_id)

    def init(self, dumps, entity_defs):
        for sym, fake_sym in _str_values(dumps, FAKE_RUNES_ENUM,
                                         "fake_runes").items():
            rune = _resolve(entity_defs, sym, "fake_runes")
            fake = _resolve(entity_defs, fake_sym, "fake_runes")
            if rune is not None and fake is not None:
                self._fakes[rune] = fake
        return self


# ---------------------------------------------------------------------------
# subs/RuneSubstituteRepository.kt — base rune -> substitute objs
# (nightmare-zone runes, sunfire runes), checked in list order
# ---------------------------------------------------------------------------

class RuneSubstituteRepository:
    def __init__(self):
        self._subs = {}  # {rune obj id: list of substitute obj ids}

    def get(self, rune_id):
        return self._subs.get(rune_id)

    def init(self, entity_defs):
        for rune_sym, sub_syms in RUNE_SUBSTITUTES.items():
            rune = _resolve(entity_defs, rune_sym, "rune_substitutes")
            if rune is None:
                continue
            subs = [s for s in
                    (_resolve(entity_defs, sym, "rune_substitutes")
                     for sym in sub_syms)
                    if s is not None]
            self._subs[rune] = subs
        return self


# ---------------------------------------------------------------------------
# staves/StaffSubstituteRepository.kt — base staff -> equivalent staves
# accepted for worn spell requirements (e.g. Staff of Light for Slayer
# Dart's slayer_staff requirement)
# ---------------------------------------------------------------------------

class StaffSubstituteRepository:
    def __init__(self):
        self._subs = {}  # {base staff obj id: set of substitute obj ids}

    def is_valid_substitute(self, base_staff_id, other):
        """`other` is a worn-slot tuple (id, count)."""
        substitutes = self._subs.get(base_staff_id)
        if not substitutes:
            return False
        return other[0] in substitutes

    def init(self, entity_defs):
        for staff_sym, sub_syms in STAFF_SUBSTITUTES.items():
            staff = _resolve(entity_defs, staff_sym, "staff_substitutes")
            if staff is None:
                continue
            subs = {s for s in
                    (_resolve(entity_defs, sym, "staff_substitutes")
                     for sym in sub_syms)
                    if s is not None}
            self._subs[staff] = subs
        return self


# ---------------------------------------------------------------------------
# boot helper — replaces OpenRune's six *Script.kt repo.init() wrappers
# ---------------------------------------------------------------------------

def init_rune_repositories(dumps, entity_defs):
    """Build all six repositories. Returns them as a dict suitable for
    MagicRuneManager(**repos)."""
    return {
        "fakes": FakeRuneRepository().init(dumps, entity_defs),
        "combos": ComboRuneRepository().init(entity_defs),
        "compact": CompactRuneRepository().init(dumps, entity_defs),
        "unlimited": UnlimitedRuneRepository().init(dumps, entity_defs),
        "staff_subs": StaffSubstituteRepository().init(entity_defs),
        "rune_subs": RuneSubstituteRepository().init(entity_defs),
    }
