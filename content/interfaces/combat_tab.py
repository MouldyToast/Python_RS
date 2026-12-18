from functools import partial
import logging

from net import interface_output
from net.interface_codecs import pack_combined
from api.player_output.output import _flush_varps
from api.config import refs
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_overlay_button, on_player_login
from api.config.refs import components, interfaces, varps, \
    varbits as refs_varbits
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_open_overlay, if_set_events, mes, run_client_script
from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND, WEARPOS_RIGHTHAND
from api.spells_autocast.autocast_weapons import active_spellbook, clear_active_autocast
from api.combat.combat_commons import Spellbook
from api.combat.combat_weapon.special_attack_registry import registry_for

logger = logging.getLogger("rsprox.tabs")

VARBIT_AUTOCAST_SET = refs_varbits.autocast_set
VARBIT_AUTOCAST_SPELL = refs_varbits.autocast_spell
VARBIT_AUTOCAST_DEFMODE = refs_varbits.autocast_defmode
CS2_AUTOCAST_INIT = refs.client_scripts.autocast_init
_AC_UNIVERSE = pack_combined(*components.autocast_universe)
_AC_SPELLS = pack_combined(*components.autocast_spells)
_AC_INFO = pack_combined(*components.autocast_info)
VARP_SPITFIRE_COORD = varps.spitfire_coord
VARP_LASTCASTSPELL = varps.lastcastspell
VARP_AUTOCAST_SPELL_OBJ = varps.autocast_spell_obj
NULL_OBJ = -1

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
        loader = getattr(server, "dumps_loader", None)
        if loader is None:
            logger.warning("combat_tab: no dumps_loader — plugin disabled")
            return

        varp_com_mode = varps.com_mode
        varp_nodef = varps.option_nodef
        varp_sa_attack = varps.sa_attack
        varp_sa_energy = varps.sa_energy
        title = components.combat_interface_title
        category = components.combat_interface_category

        def stance(value, session):
            if session.varps.get_varbit(VARBIT_AUTOCAST_SET):
                if aw is not None:
                    aw.reset(session, session.worn[WEARPOS_RIGHTHAND])
                clear_active_autocast(session)
            session.varps.set_varp(varp_com_mode, value)

        for value, component in enumerate((
            components.combat_interface_0, components.combat_interface_1,
            components.combat_interface_2, components.combat_interface_3,
        )):
            on_overlay_button(bus, component, partial(stance, value))

        def retaliate(session):
            session.varps.set_varp(varp_nodef, int(not session.varps.get_varp(varp_nodef)))

        def special(session):
            session.varps.set_varp(varp_sa_attack, int(not session.varps.get_varp(varp_sa_attack)))

        def has_main_special(session):
            weapon = session.worn[WEARPOS_RIGHTHAND]
            return weapon and registry_for(server).has_special(weapon[0])

        def offhand_special(session):
            shield = session.worn[WEARPOS_LEFTHAND]
            if shield and (activate := registry_for(server).effects(shield[0]).offhand_special):
                activate(server, session)
                session.varps.resync_varp(varp_sa_attack)

        def primary_special(session):
            if has_main_special(session):
                special(session)
            else:
                offhand_special(session)

        def secondary_special(session):
            if has_main_special(session):
                offhand_special(session)

        on_overlay_button(bus, components.combat_interface_retaliate, retaliate)
        on_overlay_button(bus, components.combat_interface_special_attack, primary_special)
        on_overlay_button(bus, components.combat_interface_special_attack_mainhand, special)
        on_overlay_button(bus, components.combat_interface_special_attack_offhand, offhand_special)
        for orb in (components.orbs_specbutton, components.orbs_nomap_specbutton,
                    components.orbs_osm_specbutton, components.orbs_osm_nomap_specbutton):
            on_overlay_button(bus, orb, {1: primary_special, 2: secondary_special})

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

        selectors = {}
        for worn_sym, sel_sym in _AUTOCAST_SELECTOR_SYMS:
            worn_id, sel_id = _obj(worn_sym), _obj(sel_sym)
            if worn_id is not None and sel_id is not None:
                selectors[worn_id] = sel_id
        layouts = {
            Spellbook.Ancients: _obj("staff_of_zaros"),
            Spellbook.Arceuus: _obj("sos_skull_sceptre"),
        }
        empty_layout = _obj("coins")

        side0 = components.toplevel_osrs_stretch_side0

        def _open_autocast_ui(session, spitfire_obj, defensive):
            session.varps.set_varp(VARP_SPITFIRE_COORD, spitfire_obj)
            _flush_varps(session)
            if_open_overlay(session, interfaces.autocast, side0, data=defensive)
            run_client_script(session, CS2_AUTOCAST_INIT, _AC_UNIVERSE, _AC_SPELLS, _AC_INFO)
            if_set_events(session, components.autocast_spells, 0, 58, IfEvent.Op1)

        def _autocast_open(session, *, defensive):
            if not validated:
                _open_autocast_ui(session, NULL_OBJ, defensive)
                return
            weapon = session.worn[WEARPOS_RIGHTHAND]
            varbits = aw.get_var_bits_for(weapon)
            if weapon is None or varbits is None:
                mes(session, "You need to wield a staff to autocast "
                             "spells.")
                clear_active_autocast(session)
                return
            book = active_spellbook(session)
            if not aw.can_autocast_spellbook(weapon, book):
                mes(session, aw.unsupported_spellbook_message(book))
                clear_active_autocast(session)
                return
            selector = (selectors.get(weapon[0], NULL_OBJ) if book is Spellbook.Standard
                        else layouts.get(book, empty_layout))
            _open_autocast_ui(session, selector, defensive)

        on_overlay_button(bus, components.combat_interface_autocast_normal,
                          partial(_autocast_open, defensive=False))
        on_overlay_button(bus, components.combat_interface_autocast_defensive,
                          partial(_autocast_open, defensive=True))

        def _autocast_select(session, sub, defensive):
            if sub and validated:
                spell = registry.get_autocast_spell(sub)
                if spell is None or spell.spellbook is not active_spellbook(session):
                    return
            if_open_overlay(session, interfaces.combat_interface, side0)
            if sub == 0:
                return
            if validated:
                weapon = session.worn[WEARPOS_RIGHTHAND]
                varbits = aw.get_var_bits_for(weapon)
                if weapon is None or varbits is None:
                    mes(session, "You need to wield a staff to autocast spells.")
                    return
                if not aw.can_staff_autocast(session, weapon, sub) or not runes.can_cast_spell(session, spell):
                    return
                aw.set(session, varbits, sub, defensive)
                session.varps.set_varp(VARP_AUTOCAST_SPELL_OBJ, spell.obj)
            session.varps.set_varbit(VARBIT_AUTOCAST_SPELL, sub)
            session.varps.set_varbit(VARBIT_AUTOCAST_DEFMODE, int(defensive))
            session.varps.set_varbit(VARBIT_AUTOCAST_SET, 1)
            enum_1986 = loader.enums.get(1986, {}).get("values", {})
            logger.info("[%s] autocast set to %s (defensive=%s)", session.username,
                        enum_1986.get(sub, sub), defensive)

        on_overlay_button(bus, components.autocast_spells, _autocast_select, dynamic=True, with_data=True)

        def combat_login(session, send, **_):
            send(*interface_output.set_text(*title, "Unarmed"), "IF_SETTEXT(combat title)")
            send(*interface_output.set_text(*category, "Category: Unarmed"), "IF_SETTEXT(combat category)")
            session.varps.set_varp(varp_sa_energy, 1000)
            session.varps.set_varp(VARP_LASTCASTSPELL, 0)

        on_player_login(bus, combat_login)
