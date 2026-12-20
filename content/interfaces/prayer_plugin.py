import logging
from functools import partial

from api.combat.combat_commons.combat_effects import replace_active_prayers, set_prayer_drain
from api.config.refs import client_scripts, components, interfaces, varbits
from api.player_output.interfaces import IfEvent
from api.player_output.output import _msg, _play_player_anim, _synth_sound
from api.player_output.ui_api import if_close_overlay, if_open_overlay, if_set_events, overlay_at, run_client_script
from api.script.script_dsl import on_if_open_id, on_op_loc_generic, on_overlay_button, on_player_login
from api.stats.player_regen import RAPID_HEAL_VARBIT, restart_health_regen
from api.stats.stats import STAT_DEFENCE, STAT_PRAYER, base_level, set_current_level
from engine.events.event_bus import PluginScript

from content.skills.prayer.prayer_defs import (
    COLLISION_GROUPS, DRAIN_BASE_RESISTANCE, PRAYERS, PRAYERS_BY_BIT,
    PRAYER_ACTIVE_MASK, PRAYERBOOK_IFACE, SEQ_HUMAN_PRAY,
    SYNTH_PRAYER_DEPLETE, SYNTH_PRAYER_DISABLE, VARBIT_KINGS_RANSOM,
    VARBIT_QP_ACTIVE, VARBIT_QP_SELECTED, VARBIT_UNLOCK_AUGURY,
    VARBIT_UNLOCK_PRESERVE, VARBIT_UNLOCK_RIGOUR, VARP_PRAYER0,
)

logger = logging.getLogger("rsprox.content.prayer")

PRAYER_TAB = components.toplevel_osrs_stretch_side5
FILTER_VARBITS = (
    varbits.prayer_filter_blocklowtier,
    varbits.prayer_filter_allowcombinedtier,
    varbits.prayer_filter_blockhealing,
    varbits.prayer_filter_blocklacklevel,
    varbits.prayer_filter_blocklocked,
)


def _grant_filters(session, send):
    if_set_events(session, components.prayerbook_filtermenu, 0, len(FILTER_VARBITS) - 1, IfEvent.Op1, send=send)


def _grant_picker(session, send):
    if_set_events(session, components.quickprayer_buttons, 0, len(PRAYERS) - 1, IfEvent.Op1, send=send)


def _toggle_filter(session, sub):
    if sub == 1 and not session.varps.get_varbit(varbits.prayer_filter_blocklowtier):
        _msg(session, 'This option can only be toggled when the "Show lower tiers of tiered prayers" is off.')
        return
    bit = FILTER_VARBITS[sub]
    session.varps.set_varbit(bit, 1 - session.varps.get_varbit(bit))


def _setup_quick_prayers(session):
    if overlay_at(session, PRAYER_TAB) != PRAYERBOOK_IFACE:
        return
    if_open_overlay(session, interfaces.quickprayer, PRAYER_TAB)
    run_client_script(session, client_scripts.toplevel_sidebutton_switch, 5)


def _close_qp_setup(session):
    if if_close_overlay(session, interfaces.quickprayer, PRAYER_TAB):
        if_open_overlay(session, PRAYERBOOK_IFACE, PRAYER_TAB)


def _collisions(pd):
    return {bit for group in COLLISION_GROUPS if pd.bit in group for bit in group if bit != pd.bit}


class PrayerTabScript(PluginScript):

    def startup(self, bus, server):
        self.equipment = server.combat_system.equipment
        on_if_open_id(bus, PRAYERBOOK_IFACE, _grant_filters)
        on_if_open_id(bus, interfaces.quickprayer, _grant_picker)
        for pd in PRAYERS:
            on_overlay_button(bus, (PRAYERBOOK_IFACE, pd.comsub), partial(self._toggle, pd))
        for orb in (components.orbs_prayerbutton, components.orbs_nomap_prayerbutton):
            on_overlay_button(bus, orb, {1: self._toggle_quick_prayers, 2: _setup_quick_prayers})
        on_overlay_button(bus, components.quickprayer_buttons, self._toggle_qp_selection, dynamic=True)
        on_overlay_button(bus, components.quickprayer_close, _close_qp_setup)
        on_overlay_button(bus, components.prayerbook_filtermenu, _toggle_filter, dynamic=True)
        bus.subscribe_unbound("session_engine_login", self._resume_drain)
        on_player_login(bus, self._on_login)
        for op in (1, 2, 3):
            on_op_loc_generic(bus, op, "pray-at", self._altar)
            on_op_loc_generic(bus, op, "pray", self._altar)

    def _toggle(self, pd, session):
        if session.varps.get_varbit(pd.varbit):
            self._disable(session, pd)
        else:
            self._enable(session, pd)

    def _check_requirements(self, session, pd):
        if base_level(session.stats, STAT_PRAYER) < pd.level:
            return (f"You need a Prayer level of {pd.level} "
                    f"to use {pd.name}.")
        if (pd.defence_req is not None
                and base_level(session.stats, STAT_DEFENCE) < pd.defence_req):
            return (f"You need a Defence level of {pd.defence_req} "
                    f"to use {pd.name}.")
        if (pd.unlock_varbit is not None
                and session.varps.get_varbit(pd.unlock_varbit)
                < pd.unlock_state):
            return f"You have not unlocked {pd.name}."
        return None

    def _enable(self, session, pd):
        if session.stats[STAT_PRAYER][0] <= 0:
            _msg(session, "You've run out of prayer points; you can "
                          "recharge at an altar.")
            session.varps.resync_varbit(pd.varbit)
            _synth_sound(session, SYNTH_PRAYER_DISABLE)
            return
        failure = self._check_requirements(session, pd)
        if failure is not None:
            _msg(session, failure)
            session.varps.resync_varbit(pd.varbit)
            _synth_sound(session, SYNTH_PRAYER_DISABLE)
            return

        self._clear_collisions(session, pd)
        session.varps.set_varbit(pd.varbit, 1)
        set_prayer_drain(session, self._drain_tick)
        _synth_sound(session, pd.sound)
        if pd.overhead is not None:
            self._set_overhead(session, pd.overhead)
        if pd.varbit == RAPID_HEAL_VARBIT:
            restart_health_regen(session)
        logger.info(f"[{session.username}] prayer ON: {pd.name}")

    def _disable(self, session, pd):
        session.varps.set_varbit(pd.varbit, 0)
        _synth_sound(session, SYNTH_PRAYER_DISABLE)
        if pd.varbit == RAPID_HEAL_VARBIT:
            restart_health_regen(session)
        pis = session.player_info_state
        if pd.overhead is not None and pis.overhead_icon == pd.overhead:
            self._set_overhead(session, None)
        if not (session.varps.get_varp(VARP_PRAYER0)
                & PRAYER_ACTIVE_MASK):
            session.varps.set_varbit(VARBIT_QP_ACTIVE, 0)
            set_prayer_drain(session, None)
        logger.info(f"[{session.username}] prayer OFF: {pd.name}")

    def _clear_collisions(self, session, pd):
        for bit in _collisions(pd):
            other = PRAYERS_BY_BIT[bit]
            if session.varps.get_varbit(other.varbit):
                session.varps.set_varbit(other.varbit, 0)
                if other.overhead is not None and session.player_info_state.overhead_icon == other.overhead:
                    self._set_overhead(session, None)

    def _set_overhead(self, session, icon):
        pis = session.player_info_state
        if pis.overhead_icon != icon:
            pis.overhead_icon = icon
            pis.needs_appearance = True

    def _toggle_quick_prayers(self, session):
        if session.varps.get_varbit(VARBIT_QP_ACTIVE):
            self._disable_quick_prayers(session)
        else:
            self._enable_quick_prayers(session)

    def _enable_quick_prayers(self, session):
        varps = session.varps

        selected = (varps.get_varbit(VARBIT_QP_SELECTED)
                    & PRAYER_ACTIVE_MASK)
        if selected == 0:
            _msg(session, "You haven't selected any quick-prayers.")
            session.varps.resync_varbit(VARBIT_QP_ACTIVE)
            return
        if session.stats[STAT_PRAYER][0] <= 0:
            _msg(session, "You've run out of prayer points.")
            session.varps.resync_varbit(VARBIT_QP_ACTIVE)
            return

        replace_active_prayers(session, selected, drain=self._drain_tick)
        for pd in PRAYERS:
            if selected & (1 << pd.bit):
                _synth_sound(session, pd.sound)
                if pd.overhead is not None:
                    self._set_overhead(session, pd.overhead)
        logger.info(f"[{session.username}] quick prayers ON "
                    f"(mask=0x{selected:x})")

    def _disable_quick_prayers(self, session):
        replace_active_prayers(session)
        _synth_sound(session, SYNTH_PRAYER_DISABLE)
        logger.info(f"[{session.username}] quick prayers OFF")

    def _toggle_qp_selection(self, session, sub):
        pd = PRAYERS_BY_BIT[sub]
        varps = session.varps
        selected = varps.get_varbit(VARBIT_QP_SELECTED)
        bitmask = 1 << pd.bit
        if selected & bitmask:
            selected &= ~bitmask
        else:
            failure = self._check_requirements(session, pd)
            if failure is not None:
                _msg(session, failure)
                session.varps.resync_varbit(VARBIT_QP_SELECTED)
                return
            for bit in _collisions(pd):
                selected &= ~(1 << bit)
            selected |= bitmask
        varps.set_varbit(VARBIT_QP_SELECTED, selected)
        logger.info(f"[{session.username}] quick-prayer selection: "
                    f"{pd.name} -> mask=0x{selected & 0x1FFFFFFF:x}")

    def _resume_drain(self, session, **_):
        if session.varps.get_varp(VARP_PRAYER0) & PRAYER_ACTIVE_MASK:
            set_prayer_drain(session, self._drain_tick)

    def _drain_tick(self, session):
        active = session.varps.get_varp(VARP_PRAYER0) & PRAYER_ACTIVE_MASK
        cur = session.stats[STAT_PRAYER][0]
        if cur <= 0:
            self._deplete(session)
            return

        effect = sum(p.drain for p in PRAYERS if active & (1 << p.bit))
        counter = getattr(session, "prayer_drain_counter", 0) + effect

        resistance = max(1, DRAIN_BASE_RESISTANCE
                         + 2 * self._prayer_bonus(session))
        cost = (counter - 1) // resistance
        if cost > 0:
            counter -= cost * resistance
            set_current_level(session, STAT_PRAYER, cur - cost)
        session.prayer_drain_counter = counter

    def _prayer_bonus(self, session):
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_PRAYER_BONUS, worn_bonuses)
        return worn_bonuses(self.equipment, session)[PARAM_PRAYER_BONUS]

    def _deplete(self, session):
        _msg(session, "You have run out of prayer points, you can "
                      "recharge at an altar.")
        _synth_sound(session, SYNTH_PRAYER_DEPLETE)
        replace_active_prayers(session)
        logger.info(f"[{session.username}] prayer depleted — "
                    "all prayers disabled")

    def _on_login(self, session, **_):
        session.prayer_drain_counter = 0
        varps = session.varps
        varps.set_varbit(VARBIT_QP_ACTIVE, 0)
        if varps.get_varbit(VARBIT_KINGS_RANSOM) < 8:
            varps.set_varbit(VARBIT_KINGS_RANSOM, 8)
        for vb in (VARBIT_UNLOCK_RIGOUR, VARBIT_UNLOCK_AUGURY,
                   VARBIT_UNLOCK_PRESERVE):
            if not varps.get_varbit(vb):
                varps.set_varbit(vb, 1)

    def _altar(self, session, dispatcher, info, **_):
        from api.combat.combat_commons import ANIM_PRIO_ATTACK

        st = getattr(session, "combat", None)
        if st is not None:
            _play_player_anim(session, st, SEQ_HUMAN_PRAY,
                              ANIM_PRIO_ATTACK)
        base = base_level(session.stats, STAT_PRAYER)
        if session.stats[STAT_PRAYER][0] < base:
            set_current_level(session, STAT_PRAYER, base)
            _msg(session, "You recharge your Prayer.")
        else:
            _msg(session, "You already have full Prayer points.")
