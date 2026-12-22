"""
magic_spell_registry.py — spell definitions loaded from cache params
(Phase 2 of magic port).

Mirrors OpenRune api/spells/MagicSpellRegistry.kt 1:1:
  - loadObjSpells: walks the spellbooks enum (1981) -> per-book enums
    (1982 Standard / 1983 Ancients / 1984 Lunars / 1985 Arceuus) ->
    spell objs, converting each via cache params to a MagicSpell.
  - loadAutocastSpells: walks the autocast_spells enum (1986) mapping
    autocast id -> spell obj -> MagicSpell.
  - getObjSpell / getAutocastSpell / allSpells / autocastSpells /
    combatSpells -> snake_case equivalents.

Extra (from magic_port_plan_v3): get_by_component() — packed component
-> MagicSpell, used by combat_plugin's OPNPCT dispatch.

Cache params read off dump.obj (names from OpenRune param.rscm):
  336  spell_spellbook     605  spell_type       601  spell_name
  596  spell_button        1935 spell_maxhit     604  spell_levelreq
  365/366, 367/368, 369/370, 606/607  spell_runetype/-count 1-4
Cast xp (OpenRune custom param 65391) comes from magic_castxp.SPELL_CASTXP
since the vanilla cache lacks it.

Attached to server.magic_spell_registry during boot, initialized *before*
script startup so content plugins can iterate combat_spells() at startup.
Replaces: combat_magic.ELEMENTAL_SPELLS.
"""

__all__ = [
    "AUTOCAST_SPELLS_ENUM",
    "MagicSpellRegistry",
    "SPELLBOOKS_ENUM",
    "SUBLISTS_ENUM",
]

import logging

from api.spells.magic_castxp import SPELL_CASTXP
from api.combat.combat_commons import MagicSpell, MagicSpellType, Spellbook

logger = logging.getLogger(__name__)

# gamevals enum ids (OpenRune .data/gamevals/enum.rscm, verified against
# osrs-dumps config/dump.enum)
SPELLBOOKS_ENUM = 1981        # spellbook id -> per-book spell enum
SUBLISTS_ENUM = 5280          # spellbook id -> sublist table enum
                              # (rev-239 jewellery-enchant rework; the
                              # tables map sublist index -> spell enum,
                              # e.g. std sublist 1 -> enum_5285)
AUTOCAST_SPELLS_ENUM = 1986   # autocast id -> spell obj

# Spell params on dump.obj
_PARAM_SPELLBOOK = "param_336"
_PARAM_UI_ONLY = "param_1884"   # true on non-castable book UI entries
                                # (sublist switch + Back buttons)
_PARAM_BUTTON = "param_596"
_PARAM_NAME = "param_601"
_PARAM_LEVELREQ = "param_604"
_PARAM_TYPE = "param_605"
_PARAM_MAXHIT = "param_1935"
_PARAM_RUNE_REQS = (
    ("param_365", "param_366"),
    ("param_367", "param_368"),
    ("param_369", "param_370"),
    ("param_606", "param_607"),
)

# OpenRune emulation quirks (obj ids from osrs-dumps obj.sym):
# Claws of Guthix lists a non-usable visual staff obj — replace with the
# usable one for server-side validation.
_PEST_INTERFACE_STAFFS = 8843   # pest_interface_staffs
_GUTHIX_STAFF = 2416            # guthix_staff
# Magic Dart validates its staff requirement *last* even though it is
# listed first — shift the first requirement to the tail.
_MAGIC_DART = 4176              # 50_magic_dart


class MagicSpellRegistry:
    """Spell map keyed by spell obj id, autocast id, and packed component."""

    def __init__(self):
        self._obj_spells = None       # {spell obj id: MagicSpell}
        self._autocast_spells = None  # {autocast id: MagicSpell}
        self._by_component = None     # {packed component: MagicSpell}

    # -- lookups (OpenRune getObjSpell / getAutocastSpell / ...) ----------
    def get_obj_spell(self, obj_id):
        return self._obj_spells.get(obj_id)

    def get_autocast_spell(self, autocast_id):
        return self._autocast_spells.get(autocast_id)

    def get_by_component(self, component):
        """Packed component int ((interface << 16) | child) -> MagicSpell."""
        return self._by_component.get(component)

    def all_spells(self):
        return self._obj_spells.values()

    def autocast_spells(self):
        return self._autocast_spells

    def combat_spells(self):
        return [s for s in self._obj_spells.values()
                if s.type is MagicSpellType.Combat]

    # -- init (OpenRune init / loadObjSpells / loadAutocastSpells) --------
    def init(self, dumps, entity_defs):
        """Build the spell maps. Call once during boot, after DumpsLoader
        and EntityDefs are loaded, before script startup."""
        if self._obj_spells is not None:
            raise RuntimeError("`init` already called for this repository.")

        self._obj_spells = self._load_obj_spells(dumps, entity_defs)
        self._autocast_spells = self._load_autocast_spells(dumps, entity_defs)
        self._by_component = {s.component: s
                              for s in self._obj_spells.values()}
        logger.info(
            "MagicSpellRegistry: %d spells (%d combat), %d autocast entries",
            len(self._obj_spells), len(self.combat_spells()),
            len(self._autocast_spells))
        return self

    def _load_obj_spells(self, dumps, entity_defs):
        spells = {}
        books = dumps.enums.get(SPELLBOOKS_ENUM)
        if books is None:
            raise RuntimeError(f"enum_{SPELLBOOKS_ENUM} (spellbooks) missing")
        for book_ref in books["values"].values():
            book_enum_id = dumps.resolve_enum(book_ref)
            book = dumps.enums.get(book_enum_id)
            if book is None:
                raise RuntimeError(f"spellbook enum {book_ref} missing")
            for spell_sym in book["values"].values():
                d = entity_defs.objs_by_sym.get(spell_sym)
                if d is None:
                    raise RuntimeError(f"spell obj sym not found: {spell_sym}")
                spells[d.id] = self._to_magic_spell(d, dumps, entity_defs)

        # Sublist chain (rev-239 jewellery-enchant rework): enum_5280
        # -> per-book sublist tables -> spell enums. Explicit values
        # only — the tables' DEFAULT falls back to the main book enum,
        # which the walk above already covered. UI-only entries
        # (param_1884: the Back button) are skipped; they are not
        # castable and carry no castxp.
        sublists = dumps.enums.get(SUBLISTS_ENUM)
        if sublists is not None:
            for table_ref in sublists["values"].values():
                table = dumps.enums.get(dumps.resolve_enum(table_ref))
                if table is None:
                    raise RuntimeError(
                        f"sublist table enum {table_ref} missing")
                for sublist_ref in table["values"].values():
                    sub = dumps.enums.get(
                        dumps.resolve_enum(sublist_ref))
                    if sub is None:
                        raise RuntimeError(
                            f"sublist enum {sublist_ref} missing")
                    for spell_sym in sub["values"].values():
                        d = entity_defs.objs_by_sym.get(spell_sym)
                        if d is None:
                            raise RuntimeError(
                                f"sublist spell obj sym not found: "
                                f"{spell_sym}")
                        if str(d.params.get(_PARAM_UI_ONLY, "")
                               ).lower() == "true":
                            continue
                        if d.id in spells:
                            continue
                        spells[d.id] = self._to_magic_spell(
                            d, dumps, entity_defs)
        return spells

    def _load_autocast_spells(self, dumps, entity_defs):
        spells = {}
        enum = dumps.enums.get(AUTOCAST_SPELLS_ENUM)
        if enum is None:
            raise RuntimeError(
                f"enum_{AUTOCAST_SPELLS_ENUM} (autocast_spells) missing")
        for autocast_id, spell_sym in enum["values"].items():
            d = entity_defs.objs_by_sym.get(spell_sym)
            if d is None:
                raise RuntimeError(f"autocast obj sym not found: {spell_sym}")
            spell = self._obj_spells.get(d.id)
            if spell is None:
                raise RuntimeError(f"Unexpected null spell for obj: "
                                   f"{spell_sym} ({d.id})")
            spells[autocast_id] = spell
        return spells

    # -- conversion (OpenRune ItemServerType.toMagicSpell) -----------------
    def _to_magic_spell(self, d, dumps, entity_defs):
        params = d.params
        sym = d.sym_name

        # Some spells have a default (-1) spellbook (teleport_to_target).
        spellbook = Spellbook.get(int(params.get(_PARAM_SPELLBOOK, -1)))

        type_id = int(params.get(_PARAM_TYPE, -1))
        spell_type = MagicSpellType.get(type_id)
        if spell_type is None:
            raise RuntimeError(f"Invalid MagicSpellType: {type_id} "
                               f"(spell={sym})")

        name = params.get(_PARAM_NAME, "")
        max_hit = int(params.get(_PARAM_MAXHIT, 0))
        level_req = int(params.get(_PARAM_LEVELREQ, 0))

        button_ref = params.get(_PARAM_BUTTON)
        pair = dumps.resolve_component_ref(button_ref) if button_ref else None
        if pair is None:
            raise RuntimeError(f"Unresolvable spell_button {button_ref!r} "
                               f"(spell={sym})")
        component = (pair[0] << 16) | pair[1]

        experience = SPELL_CASTXP.get(sym)
        if experience is None:
            raise RuntimeError(f"Cast xp not defined for spell obj: "
                               f"'{sym}' ({d.id})")

        obj_reqs = []
        for type_key, count_key in _PARAM_RUNE_REQS:
            req_sym = params.get(type_key)
            if req_sym is None:
                continue
            req_id = self._to_requirement_obj(req_sym, entity_defs)
            worn = self._wearpos1(req_id, entity_defs)
            count = int(params.get(count_key, 0))
            if worn is not None and count != 1:
                raise RuntimeError(f"Count for worn objs expected to be 1: "
                                   f"spell={sym}, obj={req_sym}, "
                                   f"count={count}")
            obj_reqs.append(MagicSpell.ObjRequirement(req_id, count, worn))

        if d.id == _MAGIC_DART and obj_reqs:
            obj_reqs = obj_reqs[1:] + obj_reqs[:1]

        return MagicSpell(
            obj=d.id,
            name=name,
            component=component,
            spellbook=spellbook,
            type=spell_type,
            max_hit=max_hit,
            level_req=level_req,
            cast_xp=experience / 10.0,
            obj_reqs=tuple(obj_reqs),
        )

    @staticmethod
    def _to_requirement_obj(req_sym, entity_defs):
        d = entity_defs.objs_by_sym.get(req_sym)
        if d is None:
            raise RuntimeError(f"requirement obj sym not found: {req_sym}")
        if d.id == _PEST_INTERFACE_STAFFS:
            return _GUTHIX_STAFF
        return d.id

    @staticmethod
    def _wearpos1(obj_id, entity_defs):
        """wearpos1 slot int, or None if the obj is not wearable
        (OpenRune: obj.wearpos1.takeIf { it != -1 })."""
        from api.combat.combat_weapon.combat_equipment import WEARPOS_BY_NAME
        d = entity_defs.objs.get(obj_id)
        if d is None:
            return None
        name = d.raw.get("wearpos")
        return WEARPOS_BY_NAME.get(name) if name else None
