"""
content/combat_tab.py — combat tab UI: stance select, auto-retaliate,
special attack, autocast overlay.

Phase 4 of the event-bus migration. Ported verbatim from
tab_content._install_combat(); registrations moved from
BUTTON_HANDLERS.setdefault → on_if_button_id, combat_login moved
from LOGIN_UI_ACTIONS → on_player_login.

OpenRune equivalent: content/interfaces/combat-tab/ (CombatTabScript —
stance varp, special attack, autocast open/select flow).
rsmod behavioral reference: content/interfaces/combat-tab/CombatTabScript.kt.

Varps (dump.varp / varp.sym):
  43  com_mode      — selected stance 0..3 (top-left..bottom-right)
  46  com_stance    — melee attack style (accurate/aggressive/...)
  172 option_nodef  — auto-retaliate DISABLED (1 = retaliate off)
  300 sa_energy     — special attack energy, 0..1000 (1000 = 100%)
  301 sa_attack     — special attack armed (0/1)
Varbit 357 combat_weapon_category — weapon category id (0 = Unarmed);
  the tab's CS2 renders the stance layout from this.

Precedence note (verified against a live install_auto_handlers run):
orbs:specbutton (160:36) previously resolved to the AUTO-generated
handler (tab_content used setdefault and auto installed first). The
auto handler was `toggle varp sa_attack(301)` — identical semantics to
`special` below — so the bus taking precedence changes logging only.
"""

import logging

from api.config import refs
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_player_login
from api.config.refs import components, interfaces, varps, \
    varbits as refs_varbits
from api.player_output.interfaces import IfEvent, build_if_open_sub, build_if_set_text, \
    build_if_set_events_from_mask
from api.player_output.ui_api import _send_now, SUB_OVERLAY
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.combat.combat_scripts.combat_attack_resolver import spellbook as ac_spellbook
from api.combat.combat_commons import Spellbook
from api.player_output.ui_api import mes
from content.combat.effects.rondache import wears_rondache
from content.combat.specials import rondache
from content.combat.spec_attack_registry import get_spec
from content.items.zoryas_tome import TOME_IDS

logger = logging.getLogger("rsprox.tabs")

# Autocast varbits — declared in api/config/refs.py (dump.varbit id
# and backing varp kept in the comments).
VARBIT_AUTOCAST_SET = refs_varbits.autocast_set          # 275, varp 108 bit 0
VARBIT_AUTOCAST_SPELL = refs_varbits.autocast_spell      # 276, varp 108 bits 1-31
VARBIT_AUTOCAST_DEFMODE = refs_varbits.autocast_defmode  # 2668, varp 439 bit 8

CS2_AUTOCAST_INIT = refs.client_scripts.autocast_init          # autocast_init(universe, spells, info)


def _packed(comp):
    """(interface << 16) | child — the CS2 component argument form."""
    return (comp[0] << 16) | comp[1]


_AC_UNIVERSE = _packed(components.autocast_universe)
_AC_SPELLS = _packed(components.autocast_spells)
_AC_INFO = _packed(components.autocast_info)
VARP_SPITFIRE_COORD = varps.spitfire_coord      # 664 — obj varp, the
                                 # equipped staff for the autocast
                                 # layout. -1 = null = standard
                                 # spellbook grid.
VARP_LASTCASTSPELL = varps.lastcastspell        # 108 — engine
                                 # clientcode varp, must be SENT at
                                 # login (VARP_RESET doesn't fire
                                 # clientcode handlers).
VARP_AUTOCAST_SPELL_OBJ = varps.autocast_spell_obj  # 4720 — the ACTIVE
                                 # autocast spell's obj id
                                 # (CombatTabScript activeAutocast-
                                 # SpellObj); -1 = none.
NULL_OBJ = -1

# CombatTabScript companion StandardAutocastSelectors, keyed by obj
# sym (worn staff sym, selector sym). Uncharged/deadman/br variants
# map onto their base selector obj.
_AUTOCAST_SELECTOR_SYMS = (
    ("saradomin_staff", "saradomin_staff"),
    ("guthix_staff", "guthix_staff"),
    ("zamorak_staff", "zamorak_staff"),
    ("sos_skull_sceptre_imbued", "sos_skull_sceptre_imbued"),
    ("pest_void_knight_mace", "pest_void_knight_mace"),
    ("pest_void_knight_mace_trouver", "pest_void_knight_mace"),
    ("ibanstaff", "ibanstaff"),
    ("ibanstaff_upgraded", "ibanstaff"),
    ("slayer_staff", "slayer_staff"),
    ("slayer_staff_enchanted", "slayer_staff"),
    ("sotd", "sotd"),
    ("br_sotd", "sotd"),
    ("toxic_sotd", "sotd"),
    ("toxic_sotd_charged", "sotd"),
    ("toxic_sotd_deadman", "sotd"),
    ("toxic_sotd_charged_deadman", "sotd"),
    ("staff_of_light", "staff_of_light"),
    ("staff_of_balance", "staff_of_balance"),
    ("wild_cave_sceptre_uncharged", "wild_cave_sceptre_uncharged_recol"),
    ("wild_cave_sceptre_charged", "wild_cave_sceptre_charged_recol"),
    ("wild_cave_sceptre_uncharged_recol",
     "wild_cave_sceptre_uncharged_recol"),
    ("wild_cave_sceptre_charged_recol", "wild_cave_sceptre_charged_recol"),
    ("wild_cave_accursed_uncharged", "wild_cave_accursed_uncharged_recol"),
    ("wild_cave_accursed_charged", "wild_cave_accursed_charged_recol"),
    ("wild_cave_accursed_uncharged_recol",
     "wild_cave_accursed_uncharged_recol"),
    ("wild_cave_accursed_charged_recol",
     "wild_cave_accursed_charged_recol"),
)


class CombatTabPlugin(PluginScript):
    def startup(self, bus, server):
        # dumps_loader survives the refs migration: the enum-1986
        # autocast name lookup below is a bulk content enum and stays
        # cache-driven (rsmod does the same via EnumTypeMapResolver).
        loader = getattr(server, "dumps_loader", None)
        if loader is None:
            logger.warning("combat_tab: no dumps_loader — plugin disabled")
            return
        L = loader

        varp_com_mode = varps.com_mode
        varp_nodef = varps.option_nodef
        varp_sa_attack = varps.sa_attack
        varp_sa_energy = varps.sa_energy
        title = components.combat_interface_title
        category = components.combat_interface_category

        # ── stance buttons 593:0..3 → varp com_mode ────────────────
        def make_stance(value):
            def stance(session, op, sub=-1, _v=value, **_):
                if session.varps.get_varbit(VARBIT_AUTOCAST_SET):
                    if aw is not None:
                        aw.reset(session, session.worn[WEARPOS_RIGHTHAND])
                    _clear_active_autocast(session)
                session.varps.set_varp(varp_com_mode, _v)
                logger.info(f"[{session.username}] combat stance → {_v}")
            stance.__name__ = f"combat_stance_{value}"
            return stance

        stance_comps = (components.combat_interface_0,
                        components.combat_interface_1,
                        components.combat_interface_2,
                        components.combat_interface_3)
        for i, comp in enumerate(stance_comps):
            on_if_button_id(bus, *comp, make_stance(i))

        # ── auto-retaliate + special attack ────────────────────────
        def retaliate(session, op, sub=-1, **_):
            cur = session.varps.get_varp(varp_nodef)
            session.varps.set_varp(varp_nodef, 0 if cur else 1)
            logger.info(f"[{session.username}] auto-retaliate → "
                        f"{'OFF' if not cur else 'ON'} "
                        f"(option_nodef={0 if cur else 1})")

        def special(session, op, sub=-1, **_):
            cur = session.varps.get_varp(varp_sa_attack)
            session.varps.set_varp(varp_sa_attack, 0 if cur else 1)
            logger.info(f"[{session.username}] special attack armed → "
                        f"{0 if cur else 1}")

        def shield_slam(session, op, sub=-1, **_):
            if op == 1:
                rondache.activate(server, session)

        def primary_special(session, op, sub=-1, **_):
            # TSPS CombatSpecial.assign prefers the weapon before the shield.
            if wears_rondache(session):
                weapon = session.worn[WEARPOS_RIGHTHAND]
                if weapon is None or (weapon[0] not in TOME_IDS and get_spec(weapon[0]) is None):
                    shield_slam(session, op, sub)
                    return
            special(session, op, sub)

        on_if_button_id(bus, *components.combat_interface_retaliate,
                        retaliate)
        on_if_button_id(bus, *components.combat_interface_special_attack,
                        primary_special)
        on_if_button_id(bus, *components.combat_interface_special_attack_mainhand,
                        special)
        on_if_button_id(bus, *components.combat_interface_special_attack_offhand,
                        shield_slam)
        on_if_button_id(bus, *components.orbs_specbutton, primary_special)

        # ── autocast picker (Phase 5e — CombatTabScript.kt flow) ───
        # openAutocastSelection / selectAutocastSpell /
        # cancelAutocastSelection, backed by server.autocast_weapons
        # (AutocastWeapons.kt). Falls back to the Phase-4 unvalidated
        # open/select when the service is missing.
        aw = getattr(server, "autocast_weapons", None)
        registry = getattr(server, "magic_spell_registry", None)
        runes = getattr(server, "magic_rune_manager", None)
        validated = None not in (aw, registry, runes)
        if not validated:
            logger.warning("combat_tab: autocast services missing — "
                           "picker runs unvalidated")

        by_sym = getattr(getattr(server, "entity_defs", None),
                         "objs_by_sym", {}) or {}

        def _obj(sym):
            d = by_sym.get(sym)
            return d.id if d is not None else None

        # CombatTabScript companion: StandardAutocastSelectors —
        # worn staff obj -> selector obj written to spitfire_coord so
        # the picker CS2 shows the staff's extra spells.
        selectors = {}
        for worn_sym, sel_sym in _AUTOCAST_SELECTOR_SYMS:
            worn_id, sel_id = _obj(worn_sym), _obj(sel_sym)
            if worn_id is not None and sel_id is not None:
                selectors[worn_id] = sel_id
        empty_layout = _obj("coins")                    # EmptyLayoutObj
        ancient_layout = _obj("staff_of_zaros")         # AncientLayoutObj
        arceuus_layout = _obj("sos_skull_sceptre")      # ArceuusLayoutObj

        def _clear_active_autocast(session):
            """CombatTabScript.clearActiveAutocast."""
            session.varps.set_varbit(VARBIT_AUTOCAST_SET, 0)
            session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, 0)
            session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE, 0)
            session.varps.set_varp(VARP_AUTOCAST_SPELL_OBJ, NULL_OBJ)

        def _resolve_autocast_setup_obj(session, weapon):
            """CombatTabScript.resolveAutocastSetupObj — the obj id
            for varp spitfire_coord (picker layout selector)."""
            if weapon is None:
                return NULL_OBJ
            book = ac_spellbook(session)
            if book is Spellbook.Standard:
                sel = selectors.get(weapon[0])
                return sel if sel is not None else NULL_OBJ
            if book is Spellbook.Ancients:
                return (ancient_layout
                        if aw.can_autocast_spellbook(weapon, book)
                        else empty_layout)
            if book is Spellbook.Arceuus:
                return (arceuus_layout
                        if aw.can_autocast_spellbook(weapon, book)
                        else empty_layout)
            return empty_layout

        def _open_autocast_ui(session, spitfire_obj):
            """Wire mechanics: open 201 on side0, populate grid, enable
            ops (unchanged from Phase 4)."""
            from net.protocol_defs_r243 import ServerProt
            from api.player_output.output import _build_runclientscript, _flush_varps
            gf = getattr(session, '_gameframe', None)
            side0_default = components.toplevel_osrs_stretch_side0.child
            toplevel = (gf.toplevel_id if gf
                        else interfaces.toplevel_osrs_stretch)
            side0 = gf.tab_slots.get(0, side0_default) if gf else side0_default
            session.varps.set_varp(VARP_SPITFIRE_COORD, spitfire_obj)
            _flush_varps(session)
            session.ui.open_overlay(interfaces.autocast, toplevel, side0)
            _send_now(session, ServerProt.IF_OPENSUB,
                      build_if_open_sub(interfaces.autocast, toplevel,
                                        side0, SUB_OVERLAY),
                      "IF_OPENSUB(autocast→side0)")
            _send_now(session, ServerProt.RUNCLIENTSCRIPT,
                      _build_runclientscript(CS2_AUTOCAST_INIT,
                                             _AC_UNIVERSE, _AC_SPELLS,
                                             _AC_INFO),
                      "RUNCLIENTSCRIPT(autocast_init)")
            _send_now(session, ServerProt.IF_SETEVENTS_V2,
                      build_if_set_events_from_mask(*components.autocast_spells,
                                                    start=0, end=58,
                                                    mask=IfEvent.Op1),
                      "IF_SETEVENTS(autocast:spells ops)")

        def _restore_combat_tab(session):
            """CombatTabScript.restoreCombatTabOverlay — reopen the
            combat tab on side0, replacing the picker."""
            from net.protocol_defs_r243 import ServerProt
            gf = getattr(session, '_gameframe', None)
            side0_default = components.toplevel_osrs_stretch_side0.child
            toplevel = (gf.toplevel_id if gf
                        else interfaces.toplevel_osrs_stretch)
            side0 = gf.tab_slots.get(0, side0_default) if gf else side0_default
            session.ui.open_overlay(interfaces.combat_interface, toplevel, side0)
            _send_now(session, ServerProt.IF_OPENSUB,
                      build_if_open_sub(interfaces.combat_interface, toplevel,
                                        side0, SUB_OVERLAY),
                      "IF_OPENSUB(combat_interface→side0 restore)")

        def _autocast_open(session, op, sub=-1, *, defensive=False):
            """CombatTabScript.openAutocastSelection."""
            if not validated:
                session._autocast_defensive = defensive
                session.varps.set_varp(VARP_SPITFIRE_COORD, NULL_OBJ)
                _open_autocast_ui(session, NULL_OBJ)
                return
            weapon = session.worn[WEARPOS_RIGHTHAND]
            varbits = aw.get_var_bits_for(weapon)
            if weapon is None or varbits is None:
                mes(session, "You need to wield a staff to autocast "
                             "spells.")
                _clear_active_autocast(session)
                return
            book = ac_spellbook(session)
            if not aw.can_autocast_spellbook(weapon, book):
                mes(session, aw.unsupported_spellbook_message(book))
                _clear_active_autocast(session)
                return
            session._autocast_defensive = defensive
            _open_autocast_ui(session,
                              _resolve_autocast_setup_obj(session, weapon))
            logger.info(f"[{session.username}] autocast overlay opened "
                        f"(defensive={defensive})")

        def _autocast_normal(session, op, sub=-1, **_):
            _autocast_open(session, op, sub, defensive=False)

        def _autocast_defensive(session, op, sub=-1, **_):
            _autocast_open(session, op, sub, defensive=True)

        on_if_button_id(bus, *components.combat_interface_autocast_normal,
                        _autocast_normal)
        on_if_button_id(bus, *components.combat_interface_autocast_defensive,
                        _autocast_defensive)

        # ── autocast spell selection — IF_BUTTONX on 201:1 ─────────
        # sub = enum_1986 autocast id (1-58), sub = 0 is Cancel.

        def _cancel_autocast_selection(session):
            """CombatTabScript.cancelAutocastSelection."""
            session._autocast_defensive = None
            _restore_combat_tab(session)
            logger.info(f"[{session.username}] autocast picker closed")

        def _autocast_select(session, op, sub=-1, **_):
            """CombatTabScript.selectAutocastSpell(event) — Op1 only,
            comsub 0 cancels; a click with no pending selection (e.g.
            after the picker was replaced client-side) is discarded.
            OpenRune clears the pending flag from onIfClose(autocast);
            rsprox has no interface-close events, so the flag clears
            on selection/cancel instead."""
            pending = getattr(session, '_autocast_defensive', None)
            if pending is None:
                return
            if op not in (-1, 1):        # IfButtonOp.Op1 gate
                return
            if sub <= 0:
                _cancel_autocast_selection(session)
                return
            if not validated:
                session._autocast_defensive = None
                session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, sub)
                session.varps.set_varbit(VARBIT_AUTOCAST_SET, 1)
                session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE,
                                         1 if pending else 0)
                _restore_combat_tab(session)
                return

            # resolveAutocastSelection: autocast id -> spell, current
            # spellbook only.
            spell = registry.get_autocast_spell(sub)
            if spell is None or spell.spellbook is not ac_spellbook(session):
                return

            # selectAutocastSpell(autocastId, spell, defensiveCast,
            # restoreCombatTab=true) — restore first, validate after
            # (messages land on the restored tab).
            session._autocast_defensive = None
            _restore_combat_tab(session)

            weapon = session.worn[WEARPOS_RIGHTHAND]
            varbits = aw.get_var_bits_for(weapon)
            if weapon is None or varbits is None:
                mes(session, "You need to wield a staff to autocast "
                             "spells.")
                return
            if spell.spellbook is not ac_spellbook(session):
                mes(session, "You can't autocast that spell with your "
                             "current active spellbook.")
                return
            if not aw.can_staff_autocast(session, weapon, sub):
                return
            if not runes.can_cast_spell(session, spell):
                return

            aw.set(session, varbits, sub, pending)
            session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, sub)
            session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE,
                                     1 if pending else 0)
            session.varps.set_varbit(VARBIT_AUTOCAST_SET, 1)
            session.varps.set_varp(VARP_AUTOCAST_SPELL_OBJ, spell.obj)
            enum_1986 = L.enums.get(1986, {}).get("values", {})
            logger.info(f"[{session.username}] autocast set: "
                        f"{enum_1986.get(sub, f'slot {sub}')} "
                        f"(id={sub}, defensive={pending})")

        on_if_button_id(bus, *components.autocast_spells, _autocast_select)

        # ── login: title texts + special energy + autocast varp ────
        def combat_login(session, send, **_):
            # Weapon title texts — the .if3 defaults are placeholders;
            # rsmod PlayerInterfaceUpdates.updateCombatTab sets them
            # at login.
            from net.protocol_defs_r243 import ServerProt
            send(ServerProt.IF_SETTEXT,
                 build_if_set_text(*title, "Unarmed"),
                 "IF_SETTEXT(combat title)")
            send(ServerProt.IF_SETTEXT,
                 build_if_set_text(*category, "Category: Unarmed"),
                 "IF_SETTEXT(combat category)")
            # Special attack bar at 100% (sa_energy is 0 after
            # VARP_RESET, which renders an empty bar).
            session.varps.set_varp(varp_sa_energy, 1000)
            # Autocast starts cleared (no spell selected).
            # varp 108 (lastcastspell) defaults to 0 after VARP_RESET,
            # but we must send it explicitly so the clientcode handler
            # fires (same principle as attack_priority varps).
            session.varps.set_varp(VARP_LASTCASTSPELL, 0)

        on_player_login(bus, combat_login)
