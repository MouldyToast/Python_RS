"""
content/skills/prayer/prayer_plugin.py — prayer activation,
collision handling, per-tick drain, depletion, altar recharge, and
quick prayers, and tab filters (v3 — supersedes v2, drop-in
replacement).

Mirrors OpenRune content/skills/prayer:
  PrayerTabScript.kt   → _make_toggle / _enable / _disable
  PrayerDrainScript.kt → _drain_tick / _deplete
  QuickPrayerScript.kt → orb handler / _enable_quick_prayers /
                         _disable_quick_prayers / setup interface
  (PreservePrayerScript / rapid-restore regen effects still deferred.)

v3 changes over v2:
  - Prayer tab filter menu (541:42 prayerbook:filtermenu): comsubs
    0-4 toggle varbits 6574-6578 (prayer_filter_blocklowtier,
    allowcombinedtier, blockhealing, blocklacklevel, blocklocked —
    sequential in rev-239 varbit.sym, rsmod PrayerTabFilterScript
    comsub order). The client cs2 (prayer_filtertoggle_op) only does
    the visual fade — the toggle is fully server-authoritative and
    the menu re-renders on the varp transmit. Events authorized at
    login via COMPONENT_EVENTS (rsmod does ifSetEvents on tab open).

v2 changes over v1:
  - Quick prayers: orb (160:20) op1 toggles, op2 opens the setup
    overlay (interface 77) over the prayer tab slot (gameframe side5)
    with cs2 915 switching the visible tab; buttons 77:4 comsub = the
    prayer BIT id (OpenRune prayerList order == enum key order == bit
    order); close 77:5 reopens the prayerbook.
  - Manual disable of the last prayer and depletion now also clear
    quickprayer_active (varbit 4103) — v1 left the orb lit.
  - Login clears quickprayer_active (rsmod onPlayerLogin
    disableQuickPrayers).

UI plumbing (all verified in live source):
  - if_open_overlay / if_close_sub / if_set_events /
    run_client_script from api.player_output.ui_api
  - prayer tab target = (gameframe.toplevel_id,
    gameframe.tab_slots[5]) — gameframe_loader TAB_OVERLAYS side5
  - IfEvent.Op1 mask from api.player_output.interfaces
"""

import logging

from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from api.config.refs import components, interfaces
from api.script.script_dsl import (on_if_button_id, on_op_loc_generic,
                                   on_player_login)

from content.skills.prayer.prayer_defs import (
    COLLISION_GROUPS, DRAIN_BASE_RESISTANCE, PRAYERS, PRAYERS_BY_BIT,
    PRAYER_ACTIVE_MASK, PRAYERBOOK_IFACE, SEQ_HUMAN_PRAY,
    SYNTH_PRAYER_DEPLETE, SYNTH_PRAYER_DISABLE, VARBIT_KINGS_RANSOM,
    VARBIT_QP_ACTIVE, VARBIT_QP_SELECTED, VARBIT_UNLOCK_AUGURY,
    VARBIT_UNLOCK_PRESERVE, VARBIT_UNLOCK_RIGOUR, VARP_PRAYER0,
)

logger = logging.getLogger("rsprox.content.prayer")

# Quick-prayer UI — declared in api/config/refs.py
ORB_PRAYERBUTTON = components.orbs_prayerbutton
QUICKPRAYER_IFACE = interfaces.quickprayer
QP_BUTTONS = components.quickprayer_buttons   # comsub = prayer bit
QP_CLOSE = components.quickprayer_close
CS2_SIDEBUTTON_SWITCH = refs.client_scripts.toplevel_sidebutton_switch      # toplevel_sidebutton_switch
PRAYER_SIDE_TAB = 5              # gameframe side5 = prayerbook

# Prayer tab filter menu (PrayerTabFilterScript.kt):
FILTER_MENU = components.prayerbook_filtermenu
FILTER_VARBITS = (refs.varbits.prayer_filter_blocklowtier,          # comsub 0: prayer_filter_blocklowtier
                  refs.varbits.prayer_filter_allowcombinedtier,          # comsub 1: prayer_filter_allowcombinedtier
                  refs.varbits.prayer_filter_blockhealing,          # comsub 2: prayer_filter_blockhealing
                  refs.varbits.prayer_filter_blocklacklevel,          # comsub 3: prayer_filter_blocklacklevel
                  refs.varbits.prayer_filter_blocklocked)          # comsub 4: prayer_filter_blocklocked


def _base_level(session, stat_id):
    """Level implied by xp alone — the requirement-check level
    (OpenRune basePrayerLvl / baseDefenceLvl), independent of
    drain/boost on stats[stat_id][0]."""
    from api.stats.stats import xp_for_level
    cx = session.stats[stat_id][1]
    lvl = 1
    while lvl < 99 and cx // 100 >= xp_for_level(lvl + 1):
        lvl += 1
    return lvl


def _resync(session, varbit_id):
    """Force-resend a varbit's parent varp even though our value is
    unchanged — the client optimistically toggles (prayer buttons AND
    the quick-prayer orb), so a rejected click needs the authoritative
    value pushed back (rsmod resyncVar)."""
    defn = session.varps.store.get(varbit_id)
    if defn is not None:
        session.varps.dirty.add(defn[0])


class PrayerTabScript(PluginScript):

    def startup(self, context, server):
        bus = context.event_bus
        self.equipment = server.combat_system.equipment
        self.gameframe = server.gameframe

        for pd in PRAYERS:
            on_if_button_id(bus, PRAYERBOOK_IFACE, pd.comsub,
                            self._make_toggle(pd))

        bus.subscribe_unbound("player_tick", self._drain_tick)
        on_player_login(bus, self._on_login)

        # Altar recharge — generic op-text handler like doors.py.
        for _op in (1, 2, 3):
            on_op_loc_generic(bus, _op, "pray-at", self._altar)
            on_op_loc_generic(bus, _op, "pray", self._altar)

        # ── Quick prayers (QuickPrayerScript.kt) ───────────────────
        def orb(session, op, sub=-1, **_):
            if op == 2:
                self._setup_quick_prayers(session)
            else:
                self._toggle_quick_prayers(session)
        on_if_button_id(bus, *ORB_PRAYERBUTTON, orb)

        def qp_button(session, op, sub=-1, **_):
            pd = PRAYERS_BY_BIT.get(sub)
            if pd is None:
                logger.warning(f"[{session.username}] quickprayer "
                               f"button with unknown comsub {sub}")
                return
            self._toggle_qp_selection(session, pd)
        on_if_button_id(bus, *QP_BUTTONS, qp_button)

        def qp_close(session, op, sub=-1, **_):
            self._close_qp_setup(session)
        on_if_button_id(bus, *QP_CLOSE, qp_close)

        # ── Prayer tab filters (PrayerTabFilterScript.kt) ──────────
        from api.parsers.component_names import COMPONENT_EVENTS
        from api.player_output.interfaces import IfEvent
        # login-time authorization — send_login_packets iterates this
        COMPONENT_EVENTS[FILTER_MENU] = (0, len(FILTER_VARBITS) - 1,
                                         IfEvent.Op1)

        def filter_toggle(session, op, sub=-1, **_):
            if not (0 <= sub < len(FILTER_VARBITS)):
                return
            vb = FILTER_VARBITS[sub]
            new = 0 if session.varps.get_varbit(vb) else 1
            session.varps.set_varbit(vb, new)
            logger.info(f"[{session.username}] prayer filter "
                        f"comsub={sub} varbit={vb} -> {new}")
        on_if_button_id(bus, *FILTER_MENU, filter_toggle)

        logger.info("PrayerTabScript v3: 29 prayers on interface "
                    f"{PRAYERBOOK_IFACE}, drain on player_tick, altar "
                    "recharge, quick prayers on orb 160:20 / setup 77, "
                    "filters on 541:42")

    # ── activation (PrayerTabScript.kt) ────────────────────────────

    def _make_toggle(self, pd):
        def toggle(session, op, sub=-1, **_):
            if session.varps.get_varbit(pd.varbit):
                self._disable(session, pd)
            else:
                self._enable(session, pd)
        toggle.__name__ = ("prayer_"
                           + pd.name.lower().replace(" ", "_"))
        return toggle

    def _check_requirements(self, session, pd):
        """Shared by tab activation and quick-prayer selection.
        Returns None if usable, else the failure message."""
        from api.stats.stats import STAT_DEFENCE, STAT_PRAYER
        if _base_level(session, STAT_PRAYER) < pd.level:
            return (f"You need a Prayer level of {pd.level} "
                    f"to use {pd.name}.")
        if (pd.defence_req is not None
                and _base_level(session, STAT_DEFENCE) < pd.defence_req):
            return (f"You need a Defence level of {pd.defence_req} "
                    f"to use {pd.name}.")
        if (pd.unlock_varbit is not None
                and session.varps.get_varbit(pd.unlock_varbit)
                < pd.unlock_state):
            return f"You have not unlocked {pd.name}."
        return None

    def _enable(self, session, pd):
        from api.player_output.output import _msg, _synth_sound
        from api.stats.stats import STAT_PRAYER

        if session.stats[STAT_PRAYER][0] <= 0:
            _msg(session, "You've run out of prayer points; you can "
                          "recharge at an altar.")
            _resync(session, pd.varbit)
            _synth_sound(session, SYNTH_PRAYER_DISABLE)
            return
        failure = self._check_requirements(session, pd)
        if failure is not None:
            _msg(session, failure)
            _resync(session, pd.varbit)
            _synth_sound(session, SYNTH_PRAYER_DISABLE)
            return

        self._clear_collisions(session, pd)
        session.varps.set_varbit(pd.varbit, 1)
        _synth_sound(session, pd.sound)
        if pd.overhead is not None:
            self._set_overhead(session, pd.overhead)
        # OpenRune enablePrayerStatRegen: Rapid Heal restarts the
        # health regen timer at half interval (softTimer replaces).
        if pd.varbit == 4111:
            from api.combat.combat_commons import PLAYER_HEALTH_REGEN_INTERVAL
            session.regen_clock = PLAYER_HEALTH_REGEN_INTERVAL // 2
        logger.info(f"[{session.username}] prayer ON: {pd.name}")

    def _disable(self, session, pd):
        from api.player_output.output import _synth_sound
        session.varps.set_varbit(pd.varbit, 0)
        _synth_sound(session, SYNTH_PRAYER_DISABLE)
        # OpenRune disablePrayerStatRegen: Rapid Heal restarts the
        # health regen timer at full interval (softTimer replaces).
        if pd.varbit == 4111:
            from api.combat.combat_commons import PLAYER_HEALTH_REGEN_INTERVAL
            session.regen_clock = PLAYER_HEALTH_REGEN_INTERVAL
        pis = session.player_info_state
        if pd.overhead is not None and pis.overhead_icon == pd.overhead:
            self._set_overhead(session, None)
        if not (session.varps.get_varp(VARP_PRAYER0)
                & PRAYER_ACTIVE_MASK):
            # All prayers manually off → quick-prayer flag off too
            # (PrayerTabScript.disablePrayer's allactive==0 branch).
            session.varps.set_varbit(VARBIT_QP_ACTIVE, 0)
            session.prayer_drain_counter = 0
        logger.info(f"[{session.username}] prayer OFF: {pd.name}")

    def _clear_collisions(self, session, pd):
        """Disable every OTHER active prayer sharing a collision group
        with pd.  Overhead-group prayers only collide within the
        overhead group, so enabling a non-overhead prayer never
        touches the current headicon."""
        varps = session.varps
        for group in COLLISION_GROUPS:
            if pd.bit not in group:
                continue
            for bit in group:
                if bit == pd.bit:
                    continue
                other = PRAYERS_BY_BIT[bit]
                if varps.get_varbit(other.varbit):
                    varps.set_varbit(other.varbit, 0)
                    if (other.overhead is not None
                            and session.player_info_state.overhead_icon
                            == other.overhead):
                        self._set_overhead(session, None)

    def _set_overhead(self, session, icon):
        pis = session.player_info_state
        if pis.overhead_icon != icon:
            pis.overhead_icon = icon
            pis.needs_appearance = True

    def _clear_prayer_overhead(self, session):
        pis = session.player_info_state
        if pis.overhead_icon is not None and 0 <= pis.overhead_icon <= 5:
            self._set_overhead(session, None)

    # ── quick prayers (QuickPrayerScript.kt) ───────────────────────

    def _toggle_quick_prayers(self, session):
        if session.varps.get_varbit(VARBIT_QP_ACTIVE):
            self._disable_quick_prayers(session)
        else:
            self._enable_quick_prayers(session)

    def _enable_quick_prayers(self, session):
        from api.player_output.output import _msg, _synth_sound
        from api.stats.stats import STAT_PRAYER
        varps = session.varps

        selected = (varps.get_varbit(VARBIT_QP_SELECTED)
                    & PRAYER_ACTIVE_MASK)
        if selected == 0:
            _msg(session, "You haven't selected any quick-prayers.")
            _resync(session, VARBIT_QP_ACTIVE)
            return
        if session.stats[STAT_PRAYER][0] <= 0:
            _msg(session, "You've run out of prayer points.")
            _resync(session, VARBIT_QP_ACTIVE)
            return

        # Wholesale replacement (QuickPrayerScript.enableQuickPrayers:
        # prayer_allactive = quickPrayerVars) — whatever was on and
        # isn't selected turns off, selection turns on.
        self._clear_prayer_overhead(session)
        varps.set_varp(VARP_PRAYER0, selected)
        varps.set_varbit(VARBIT_QP_ACTIVE, 1)
        for pd in PRAYERS:
            if selected & (1 << pd.bit):
                _synth_sound(session, pd.sound)
                if pd.overhead is not None:
                    self._set_overhead(session, pd.overhead)
        logger.info(f"[{session.username}] quick prayers ON "
                    f"(mask=0x{selected:x})")

    def _disable_quick_prayers(self, session):
        from api.player_output.output import _synth_sound
        varps = session.varps
        varps.set_varp(VARP_PRAYER0, 0)
        varps.set_varbit(VARBIT_QP_ACTIVE, 0)
        session.prayer_drain_counter = 0
        self._clear_prayer_overhead(session)
        _synth_sound(session, SYNTH_PRAYER_DISABLE)
        logger.info(f"[{session.username}] quick prayers OFF")

    def _setup_quick_prayers(self, session):
        """Orb op2 — open the selection overlay over the prayer tab
        slot and switch the visible side tab (QuickPrayerScript.
        setUpQuickPrayers: ifOpenOverlay(quickprayer, side5) +
        toplevelSidebuttonSwitch)."""
        from api.player_output.interfaces import IfEvent
        from api.player_output.ui_api import (if_open_overlay,
                                              if_set_events,
                                              run_client_script)
        target = self._prayer_tab_target()
        if target is None:
            return
        if_open_overlay(session, QUICKPRAYER_IFACE, target)
        # rsmod onOpenQuickPrayerSetUp: Op1 on buttons comsubs 0..28.
        if_set_events(session, QP_BUTTONS, 0, len(PRAYERS) - 1,
                      IfEvent.Op1)
        run_client_script(session, CS2_SIDEBUTTON_SWITCH,
                          PRAYER_SIDE_TAB)
        logger.info(f"[{session.username}] quick-prayer setup opened")

    def _close_qp_setup(self, session):
        """Close button — reopen the prayerbook into the tab slot
        (rsmod closeQuickPrayerSetUp -> onCloseQuickPrayerSetUp)."""
        from api.player_output.ui_api import (if_close_sub,
                                              if_open_overlay)
        target = self._prayer_tab_target()
        if target is None:
            return
        if_close_sub(session, target, "quickprayer")
        if_open_overlay(session, PRAYERBOOK_IFACE, target)
        logger.info(f"[{session.username}] quick-prayer setup closed")

    def _prayer_tab_target(self):
        gf = self.gameframe
        child = gf.tab_slots.get(PRAYER_SIDE_TAB)
        if gf.toplevel_id is None or child is None:
            logger.warning("gameframe has no side5 tab slot — "
                           "quick-prayer setup unavailable")
            return None
        return (gf.toplevel_id, child)

    def _toggle_qp_selection(self, session, pd):
        """Setup-interface button — toggle a bit in
        quickprayer_selected (varp 84), clearing colliding selections
        (QuickPrayerScript.toggleQuickPrayer / enableQuickPrayer).
        The client checks availability and mirrors the bit locally
        (quickprayer_button_op cs2); the server varp transmit is the
        authoritative reconcile."""
        from api.player_output.output import _msg
        varps = session.varps
        selected = varps.get_varbit(VARBIT_QP_SELECTED)
        bitmask = 1 << pd.bit
        if selected & bitmask:
            selected &= ~bitmask
        else:
            failure = self._check_requirements(session, pd)
            if failure is not None:
                _msg(session, failure)
                return
            for group in COLLISION_GROUPS:
                if pd.bit not in group:
                    continue
                for bit in group:
                    if bit != pd.bit:
                        selected &= ~(1 << bit)
            selected |= bitmask
        varps.set_varbit(VARBIT_QP_SELECTED, selected)
        logger.info(f"[{session.username}] quick-prayer selection: "
                    f"{pd.name} -> mask=0x{selected & 0x1FFFFFFF:x}")

    # ── drain (PrayerDrainScript.kt) ───────────────────────────────

    def _drain_tick(self, session=None, tick=0, **_):
        from api.stats.stats import STAT_PRAYER

        active = (session.varps.get_varp(VARP_PRAYER0)
                  & PRAYER_ACTIVE_MASK)
        if not active:
            if getattr(session, "prayer_drain_counter", 0):
                session.prayer_drain_counter = 0
            return

        cur, centi_xp = session.stats[STAT_PRAYER]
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
            sub = min(cur, cost)
            self._sub_prayer_points(session, sub)
        session.prayer_drain_counter = counter

    def _prayer_bonus(self, session):
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_PRAYER_BONUS, worn_bonuses)
        return worn_bonuses(self.equipment, session)[PARAM_PRAYER_BONUS]

    def _sub_prayer_points(self, session, amount):
        from api.stats.stats import STAT_PRAYER, _send_stat
        cur, centi_xp = session.stats[STAT_PRAYER]
        new = max(0, cur - amount)
        session.stats[STAT_PRAYER] = [new, centi_xp]
        # explicit xp (real, not centi) — the xp=None path is the
        # debug level-set path and would clobber centi precision
        _send_stat(session, STAT_PRAYER, new, centi_xp // 100)

    def _deplete(self, session):
        from api.player_output.output import _msg, _synth_sound
        _msg(session, "You have run out of prayer points, you can "
                      "recharge at an altar.")
        _synth_sound(session, SYNTH_PRAYER_DEPLETE)
        session.varps.set_varp(VARP_PRAYER0, 0)
        session.varps.set_varbit(VARBIT_QP_ACTIVE, 0)
        session.prayer_drain_counter = 0
        self._clear_prayer_overhead(session)
        logger.info(f"[{session.username}] prayer depleted — "
                    "all prayers disabled")

    # ── login (unlocks + state reset) ──────────────────────────────

    def _on_login(self, session=None, **_):
        session.prayer_drain_counter = 0
        varps = session.varps
        # rsmod QuickPrayerScript onPlayerLogin: disableQuickPrayers.
        varps.set_varbit(VARBIT_QP_ACTIVE, 0)
        # "New character defaults" — same approach as
        # quest_completion_varps: an offline account has everything
        # unlocked.  Guarded so a future saved-varp restore wins.
        if varps.get_varbit(VARBIT_KINGS_RANSOM) < 8:
            varps.set_varbit(VARBIT_KINGS_RANSOM, 8)   # Chivalry/Piety
        for vb in (VARBIT_UNLOCK_RIGOUR, VARBIT_UNLOCK_AUGURY,
                   VARBIT_UNLOCK_PRESERVE):
            if not varps.get_varbit(vb):
                varps.set_varbit(vb, 1)
        # Dirty varps reach the client on the next player_tick flush.

    # ── altar recharge ─────────────────────────────────────────────

    def _altar(self, session, dispatcher, info, **_):
        from api.player_output.output import _msg, _play_player_anim
        from api.combat.combat_commons import ANIM_PRIO_ATTACK
        from api.stats.stats import STAT_PRAYER

        st = getattr(session, "combat", None)
        if st is not None:
            _play_player_anim(session, st, SEQ_HUMAN_PRAY,
                              ANIM_PRIO_ATTACK)
        base = _base_level(session, STAT_PRAYER)
        cur, centi_xp = session.stats[STAT_PRAYER]
        if cur < base:
            from api.stats.stats import _send_stat
            session.stats[STAT_PRAYER] = [base, centi_xp]
            _send_stat(session, STAT_PRAYER, base, centi_xp // 100)
            _msg(session, "You recharge your Prayer.")
        else:
            _msg(session, "You already have full Prayer points.")