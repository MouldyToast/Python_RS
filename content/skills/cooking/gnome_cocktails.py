"""
content/skills/cooking/gnome_cocktails.py — gnome cocktails (roadmap
Phase 5, section 4), fully standalone alongside gnome_cocktail_defs.

The state machine, its sources, and every reconstruction call are
documented in the defs module — read that first. In one line: Mix
(iop1 on the shaker, menu, consumes ingredients + shaker) -> Pour
(iop1 on the mixed shaker, needs the empty glass, garnish too for
the simple five) -> for dragon/saturday an Add-ingreds step and the
oven rows that Phase 1 already put in cooking_defs.py.

Wiring is all item ops (held_op1) — the rev-239 iops carry the whole
flow: Mix-cocktail on 2025, Pour on every mixed shaker, Add-ingreds
on 9575/9573. No held_u pairs, so no interaction with the combo
table's registrations.

The mix menu is the interface-270 skillmulti wire (sixth claimant,
same lazy chained claim + _forwarding reentrancy guard as the other
cooking standalones — cooking_combo.py module note). Buttons draw
the FINISHED drinks; picking one mixes ONE (a player holds one
shaker; the client quantity is ignored). Level and ingredients gate
at selection with Zenyte's failure line; success speaks Zenyte's
guidance line, garnish list and "(heat it)" clause included,
built the way GnomeCocktailInterface builds it (pot_of_cream reads
as "cream").

Mix/Pour/Add-ingreds are instant single transformations (no timed
run, matching the Zenyte interface handler's immediate applies), so
there is no production task and no exclusivity concern here.

Messages beyond the two Zenyte lines are best-effort live-style,
flagged for a live capture. Server-side trust: held ops re-verify
the item is actually held; every step re-checks its inputs before
consuming.
"""

__all__ = ["GnomeCocktailPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.script.script_dsl import on_op_held, resolve_sym
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_COOKING
from content.skills.cooking.gnome_cocktail_defs import (ADD_INGREDS,
                                                        COCKTAILS,
                                                        GLASS_SYM,
                                                        SHAKER_SYM)
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

logger = logging.getLogger("rsprox.skills")

FAIL_MSG = ("You either don't have all the ingredients, or the "
            "cooking level required (or both) to make this.")
NEED_GLASS_MSG = ("You need an empty cocktail glass to pour the "
                  "cocktail into.")
NEED_GARNISH_MSG = ("You don't have the ingredients needed to "
                    "garnish the cocktail.")
POUR_GARNISH_MSG = ("You pour the cocktail into the glass and add "
                    "the garnish.")
POUR_MSG = "You pour the cocktail into the glass."
INGREDS_MSG = "You add the finishing ingredients to the cocktail."

# ── skillmulti wire (cooking.py's block) ───────────────────────────
SKILLMULTI_IFACE = refs.interfaces.skillmulti
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_MAKE = 22
MENU_CAP = len(refs.SKILLMULTI_ITEMS)


@dataclass(frozen=True)
class _Cocktail:
    cocktail: object
    button_id: int
    mixed_id: int
    ingredient_ids: tuple   # ((obj_id, qty), ...)
    poured_id: int
    garnish_ids: tuple
    garnish_names: tuple    # for the guidance line


class GnomeCocktailPlugin(PluginScript):
    STAT = STAT_COOKING

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self._route_fn = self._menu_route
        self._prior_270 = None
        self._forwarding = False

        # Resolve ONCE, loudly.
        self._shaker_id = resolve_sym("obj", SHAKER_SYM)
        self._glass_id = resolve_sym("obj", GLASS_SYM)
        self._cocktails = []
        for c in COCKTAILS:
            rt = _Cocktail(
                cocktail=c,
                button_id=resolve_sym("obj", c.button),
                mixed_id=resolve_sym("obj", c.mixed),
                ingredient_ids=tuple(
                    (resolve_sym("obj", s), q)
                    for s, q in c.ingredients),
                poured_id=resolve_sym("obj", c.poured),
                garnish_ids=tuple(resolve_sym("obj", s)
                                  for s in c.garnish),
                garnish_names=tuple(self._garnish_name(server, s)
                                    for s in c.garnish))
            self._cocktails.append(rt)
            on_op_held(bus, 1, rt.mixed_id,
                       lambda session=None, _rt=rt, **kw:
                       self._pour(session, _rt))
        self._ingreds = []
        for step in ADD_INGREDS:
            rt = self._cocktails[step.cocktail]
            src = resolve_sym("obj", step.src)
            dst = resolve_sym("obj", step.dst)
            self._ingreds.append((src, dst, rt))
            on_op_held(bus, 1, src,
                       lambda session=None, _s=src, _d=dst, _rt=rt,
                              **kw:
                       self._add_ingreds(session, _s, _d, _rt))
        on_op_held(bus, 1, self._shaker_id, self._on_mix_op)
        logger.info(f"GnomeCocktailPlugin: {len(COCKTAILS)} "
                    f"cocktail(s)")

    def _garnish_name(self, server, sym):
        """Zenyte's guidance-line naming: obj name lowered, with the
        cream pot reading as plain 'cream'."""
        obj_id = resolve_sym("obj", sym)
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"GnomeCocktailPlugin: obj {sym!r} "
                             f"({obj_id}) has no definition/name")
        name = defn.name.lower()
        return "cream" if "pot" in name else name

    # ── Mix-cocktail: the 7-entry menu ──────────────────────────

    def _on_mix_op(self, session=None, slot=None, obj_id=None, **_):
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        session.pending_cocktail_menu = None
        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "cocktailmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        names = "|".join(["What would you like to mix?"]
                         + [c.cocktail.name for c in self._cocktails])
        objs = [c.button_id for c in self._cocktails]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_MAKE, names, 28, *objs, 28)
        for i in range(len(self._cocktails)):
            if_set_events(session,
                          refs.SKILLMULTI_ITEMS[i],
                          start=0, end=28, mask=EV_PAUSEBUTTON)
        session.pending_cocktail_menu = True

    def _claim_pausebutton(self):
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        if getattr(session, "pending_cocktail_menu", None) is not None:
            self._mix_resume(session, child, sub)
            return
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _mix_resume(self, session, child, sub):
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        pending = getattr(session, "pending_cocktail_menu", None)
        session.pending_cocktail_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1],
                   "cocktailmenu")
        if pending is None:
            return
        slot = refs.SKILLMULTI_ITEM_INDEX.get(child, -1)
        if not (0 <= slot < len(self._cocktails)):
            return
        self._mix(session, self._cocktails[slot])

    def _mix(self, session, rt):
        """Zenyte GnomeCocktailInterface 'Create': level +
        ingredients + shaker or the failure line; consume all, add
        the mixed shaker, mix xp, speak the guidance line."""
        c = rt.cocktail
        inv = _get_inv(session)
        ok = (session.stats[self.STAT][0] >= c.level
              and inv_has(inv, self._shaker_id))
        for obj_id, qty in rt.ingredient_ids:
            ok = ok and inv_count(inv, obj_id) >= qty
        if not ok:
            mes(session, FAIL_MSG)
            return
        for obj_id, qty in rt.ingredient_ids:
            inv_remove(inv, obj_id, qty)
        inv_remove(inv, self._shaker_id, 1)
        inv_add(inv, self.server, rt.mixed_id, 1)
        stat_advance(session, self.STAT, c.mix_xp)
        inv_send(session, inv)
        heat = ", (heat it)," if not c.garnish_at_pour else ""
        names = rt.garnish_names
        if len(names) == 1:
            query = names[0]
        else:
            query = ", ".join(names[:-1]) + ", and " + names[-1]
        mes(session, f"You just need to pour this into an empty "
                     f"cocktail glass{heat} and garnish it with "
                     f"{query} before serving.")

    # ── Pour ────────────────────────────────────────────────────

    def _pour(self, session, rt):
        """iop1 Pour on a mixed shaker. Simple five: glass + FULL
        garnish, all consumed, empty shaker back, drink + pour xp.
        Dragon/saturday: glass only; the shaker state item carries
        on (Zenyte hasGarnish exempts them at pour); their xp lands
        at Add-ingreds."""
        c = rt.cocktail
        inv = _get_inv(session)
        if not inv_has(inv, rt.mixed_id):
            return
        if not inv_has(inv, self._glass_id):
            mes(session, NEED_GLASS_MSG)
            return
        if c.garnish_at_pour:
            for g in rt.garnish_ids:
                if not inv_has(inv, g):
                    mes(session, NEED_GARNISH_MSG)
                    return
        inv_remove(inv, rt.mixed_id, 1)
        inv_remove(inv, self._glass_id, 1)
        if c.garnish_at_pour:
            for g in rt.garnish_ids:
                inv_remove(inv, g, 1)
            inv_add(inv, self.server, self._shaker_id, 1)
            inv_add(inv, self.server, rt.poured_id, 1)
            stat_advance(session, self.STAT, c.pour_xp)
            mes(session, POUR_GARNISH_MSG)
        else:
            inv_add(inv, self.server, rt.poured_id, 1)
            mes(session, POUR_MSG)
        inv_send(session, inv)

    # ── Add-ingreds (dragon 9575->9576, saturday 9573->final) ───

    def _add_ingreds(self, session, src_id, dst_id, rt):
        c = rt.cocktail
        inv = _get_inv(session)
        if not inv_has(inv, src_id):
            return
        for g in rt.garnish_ids:
            if not inv_has(inv, g):
                mes(session, NEED_GARNISH_MSG)
                return
        inv_remove(inv, src_id, 1)
        for g in rt.garnish_ids:
            inv_remove(inv, g, 1)
        inv_add(inv, self.server, dst_id, 1)
        inv_add(inv, self.server, self._shaker_id, 1)
        stat_advance(session, self.STAT, c.pour_xp)
        mes(session, INGREDS_MSG)
        inv_send(session, inv)
