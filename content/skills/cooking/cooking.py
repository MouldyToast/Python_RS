"""
content/skills/cooking/cooking.py — Cooking, fully standalone.

Auto-discovered by load_plugins("content", ...) like Mining and
Woodcutting. Two files (this + cooking_defs.py), no api/skills
additions — the chatbox cook-menu wire and the timed production loop
live HERE, in Smithing's image (content/skills/smithing/smithing.py is
the standalone this mirrors section-for-section: same _Task loop off
"player_tick", same interface-270 wire constants, same
PAUSEBUTTON_HANDLERS seam). If the shared pieces are ever lifted into
api/skills/, both files' clearly-marked sections lift together;
nothing outside these files knows they exist.

  USE RAW FOOD ON A FIRE/RANGE — OPLOCT (item-on-loc, rev 204+; the
      dispatcher patch already applied for this contract). Routed by
      the USED obj id on bus event "loc_u_obj"; one subscription per
      raw food. A non-surface loc never reaches us — the engine's
      "loc_u_default" answers it.

  "Cook" CLICK (op1, 44 surface locs) — registry.bind_verb, the
      shared verb router, exactly like Smith/Smelt/Mine/Chop. The
      surfaces are a second registered table (kind="loc") so the
      per-type collision check protects the ranges the way it
      protects anvils and rocks.

Both paths converge on the chatbox skillmulti menu (interface 270,
cs2 2046, mode 6 = "Cook" per enum_1809 — same enum row Smithing's
mode 13 lives in), or skip it for the live shortcut of one raw of one
type. Quantity is fully CLIENT-side and arrives as the
RESUME_PAUSEBUTTON sub. The reply starts a _Task on the "player_tick"
unbound event — Smithing's production loop verbatim, 4-tick cycle
(OpenRune's cook cadence; Smithing's is 5). No keep_alive anywhere:
the loc interaction completes when the menu opens, and movement
cancels the run via the anchor-tile check, matching Smithing.

INTERFACE-270 SHARING: Smithing registers PAUSEBUTTON_HANDLERS[270]
unconditionally at startup, and that registry is a plain dict — a
second unconditional claim would silently kill whichever plugin loads
first. So this plugin claims LAZILY at every menu open and CHAINS:
its route answers only when session.pending_cook_menu is live and
forwards everything else to whatever handler it displaced (Smithing's
smelt resume keeps working whichever order the plugins load in, and
whichever menu opened most recently owns the modal). Residual edge:
a cook menu abandoned WITHOUT any click, followed by a smelt menu
reply, is consumed by the stale cook pending — both interfaces are
270 and the reply carries no menu identity. Narrow (needs an
unanswered menu left open across a surface change); the clean fix if
it ever bites is the api/skills lift both standalones reserve.

BURN MODEL (OpenRune isBurned, wiki-faithful):
    cooking cape worn                -> never burn
    stop = per-surface stop level - range perk (Lumbridge/Hosidius 5)
                                    - gauntlets 6 (flagged foods only)
    level >= stop                    -> never burn
    else one stat_random(low, high)  -> success = cooked, fail = burnt

Server-side trust: OPLOCT's used-obj id and the pausebutton sub are
client words. Every production step re-checks the raw item before
consuming, and the sub is clamped 1..28; spoofed values can at most
open the flow and stall.

Reference: OpenRune content/skills/cooking/CookingEvents.kt for flow,
burn model and messages (rsmod has no cooking); rev-239 osrs-dumps
for every id (see cooking_defs); smithing.py for every structural
convention here.
"""

__all__ = ["CookingPlugin"]

import logging
from dataclasses import dataclass

from api.config import refs
from api.player_output.output import (_flush_varps, _play_player_anim,
                                      _synth_sound)
from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                      if_set_events, mes,
                                      run_client_script)
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import invisible_levels, stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_COOKING
from content.skills.cooking.cooking_defs import (ANIM_FIRE, ANIM_RANGE,
                                                CAPE_SYMS, FOODS,
                                                GAUNTLETS_SYM,
                                                KARAMBWAN_CHOICE_LEVEL,
                                                KARAMBWAN_POISON,
                                                SINEW_SYM, SURFACES)
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)

logger = logging.getLogger("rsprox.skills")

# ════════════════════════════════════════════════════════════════
# Chatbox cook menu — interface 270 `skillmulti` wire constants.
# Same wire as smithing.py's smelt menu; verified against rev-239
# osrs-dumps (symbols/component.sym 270:15..32 = skillmulti:a..r,
# cs2 2046/2048/2052 + the itembutton procs). NOTE for any future
# lift: rsmod's curated component.sym disagrees (a=14) — it is stale
# for rev 239, which inserts bottom_holder at 13. The osrs-dumps
# symbol table is the authority.
# ════════════════════════════════════════════════════════════════
SKILLMULTI_IFACE = refs.interfaces.skillmulti          # symbols/interface.sym
_ITEM_CHILD_BASE = refs.components.skillmulti_a.child           # 270:15 skillmulti:a … 270:32 :r
CS2_SKILLMULTI_SETUP = refs.client_scripts.skillmulti_setup
MODE_COOK = 6                   # enum_1809 op text "Cook"; quantity
                                # row on (enum_5178 default true),
                                # free X on (enum_1810 default true)
MENU_CAP = 18                   # item slots a..r

# ════════════════════════════════════════════════════════════════
# Production loop — one timed make-X run per session. Smithing's
# _Task/_production_tick pattern verbatim; only the cycle differs
# (4 ticks — OpenRune weakQueue("queue.cooking_cook", 4)).
# ════════════════════════════════════════════════════════════════
COOK_CYCLE = 4


@dataclass
class _Task:
    """One queued cook-X run. step(session) -> bool does ONE item:
    re-check gates, remove the raw, roll the burn, add the product,
    award xp, message. Return False to stop (the step owns its
    failure messages). The loop owns anim/cadence only.

        t == 1        anim (cycle start)
        t == cycle    step(); re-arm (t = 0) or clear.
    """
    count: int
    step: object                 # callable(session) -> bool
    anim: int
    sound: int = None            # cooking has no synth (OpenRune)
    anchor: tuple = None         # (x, z) at start — movement cancels
    cycle: int = COOK_CYCLE
    t: int = 0
    done: int = 0
    guard: object = None         # callable(session)->bool; checked before anim


@dataclass(frozen=True)
class _Food:
    """A CookFood with every sym turned into an id. Built once at
    registration; the click path only ever reads this."""
    food: object
    raw_id: int
    cooked_id: int
    burnt_id: int
    byproduct_id: int   # None for all but cake
    name: str           # cooked obj name, e.g. "Lobster"


class CookingPlugin(SkillPlugin):
    STAT = STAT_COOKING
    TABLE_KIND = "use"          # foods, keyed by raw obj id
    NODES = FOODS

    LEVEL_MSG = "You need a Cooking level of {level} to cook {name}."
    RANGE_ONLY_MSG = "You can only cook that on a range."
    NOTHING_MSG = "You have nothing to cook on this {surface}."
    FULL_MSG = "You don't have enough inventory space."
    SUCCESS_MSG = "You successfully cook the {name}."
    BURN_MSG = "You accidentally burn the {name}."
    UNKNOWN_MSG = "You can't cook on that."

    def __init__(self):
        super().__init__()
        self._surfaces = {}         # {loc_id: CookSurface}
        self._cape_ids = frozenset()
        self._gauntlets_id = None
        self._sinew_variants = {}   # {raw_id: _Food(cooked=sinew)}
        self._poison_karambwan = None   # _Food for the rushed cook
        # ONE stable bound-method object for the 270 chain — a fresh
        # `self._menu_route` access builds a new bound method each
        # time, so identity checks need this stored copy.
        self._route_fn = self._menu_route
        self._prior_270 = None      # displaced 270 handler (Smithing)
        self._forwarding = False    # reentrancy guard — see
                                    # cooking_combo.py's 270 note

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        """Food table plus surfaces and equipment.

        Everything resolves HERE, once, loudly — a missing sym is a
        startup error naming it, never a silent wrong item at click
        time (same discipline as the gathering drivers)."""
        nodes = {}
        for food in self.NODES:
            raw_id = self.resolve(server, food.raw, "obj")
            if raw_id in nodes:
                raise ValueError(
                    f"{type(self).__name__}: duplicate raw obj "
                    f"{food.raw!r} (id {raw_id})")
            cooked_id = self.resolve(server, food.cooked, "obj")
            nodes[raw_id] = _Food(
                food=food,
                raw_id=raw_id,
                cooked_id=cooked_id,
                burnt_id=(self.resolve(server, food.burnt, "obj")
                          if food.burnt else None),
                byproduct_id=(self.resolve(server, food.byproduct, "obj")
                              if food.byproduct else None),
                name=self._obj_name(server, cooked_id, food.cooked),
            )
        # Variant _Foods share a FOODS raw, so they resolve here but
        # live OUTSIDE the nodes dict (its duplicate-raw check must
        # keep protecting the base table). _offers() merges them in.
        sinew_id = self.resolve(server, SINEW_SYM, "obj")
        sinew_name = self._obj_name(server, sinew_id, SINEW_SYM)
        for entry in nodes.values():
            if entry.food.sinew:
                # Same food row (level/xp/burn), product = sinew.
                self._sinew_variants[entry.raw_id] = _Food(
                    food=entry.food, raw_id=entry.raw_id,
                    cooked_id=sinew_id, burnt_id=entry.burnt_id,
                    byproduct_id=None, name=sinew_name)
        pk = KARAMBWAN_POISON
        pk_raw = self.resolve(server, pk.raw, "obj")
        pk_cooked = self.resolve(server, pk.cooked, "obj")
        self._poison_karambwan = _Food(
            food=pk, raw_id=pk_raw, cooked_id=pk_cooked,
            burnt_id=self.resolve(server, pk.burnt, "obj"),
            byproduct_id=None,
            name=self._obj_name(server, pk_cooked, pk.cooked))
        for surf in SURFACES:
            loc_id = self.resolve(server, surf.loc, "loc")
            if loc_id in self._surfaces:
                raise ValueError(
                    f"{type(self).__name__}: duplicate surface loc "
                    f"{surf.loc!r} (id {loc_id})")
            self._surfaces[loc_id] = surf
        self._cape_ids = frozenset(
            self.resolve(server, s, "obj") for s in CAPE_SYMS)
        self._gauntlets_id = self.resolve(server, GAUNTLETS_SYM, "obj")
        return nodes

    @staticmethod
    def _obj_name(server, obj_id, sym):
        defn = server.entity_defs.objs.get(obj_id)
        if defn is None or not defn.name:
            raise ValueError(f"CookingPlugin: obj {sym!r} ({obj_id}) "
                             f"has no definition/name")
        return defn.name

    def _register_hooks(self, bus, server):
        # Table 2: the surfaces, kind="loc". Claims every range/fire
        # against the other skills' loc tables at boot — two skills
        # cannot own one loc, same guarantee anvils and rocks get.
        self.registry.register_table(
            self.STAT, "loc", self._surfaces,
            source=type(self).__module__, plugin=self)
        # The Cook click. op1 only: the dump.loc sweep shows every
        # general-purpose surface carries Cook on op1 (POH stoves put
        # it on op2 and are out of scope with the rest of POH).
        self.registry.bind_verb(bus, "loc", 1, "Cook", self)
        # The use-item path: one subscription per raw food, keyed by
        # the used obj id (the applied OPLOCT dispatcher contract:
        # loc_u_obj -> loc_u -> loc_u_default). Keys are this
        # plugin's own table keys, so EventBus's duplicate check can
        # only trip on a genuine double-claim.
        for raw_id in self._nodes:
            bus.subscribe("loc_u_obj", raw_id, self._on_use)
        # NOTE: no PAUSEBUTTON_HANDLERS registration here — the 270
        # claim is lazy, at menu open, so Smithing's unconditional
        # startup claim survives either load order (see module note).
        bus.subscribe_unbound("player_tick", self._production_tick)

        from api.skills.production_task import register
        register("cooking_task")

    def _register_bonuses(self, server):
        # No cooking outfit on live (chef's hat is cosmetic), no
        # invisible boosts. Registered as zero for uniformity.
        invisible_levels.register(self.STAT, lambda session: 0)

    # ── routing entry points ────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 dispatcher=None, info=None, interaction=None, **_):
        """A "Cook" click on a surface in our loc table. `node` is the
        CookSurface the verb router pulled from the registry. No
        keep_alive: the interaction completes when the menu opens; the
        production loop takes over from the button click (Smithing)."""
        session.pending_cook_menu = None        # fresh flow
        inv = _get_inv(session)
        cookable = [e for e in self._nodes.values()
                    if inv_has(inv, e.raw_id)
                    and (node.kind == "range" or e.food.fire_ok)]
        if not cookable:
            mes(session, self.NOTHING_MSG.format(surface=node.kind))
            return
        offers = []
        for e in cookable:
            offers.extend(self._offers(session, e, node))
        if (len(offers) == 1
                and inv_count(inv, offers[0].raw_id) == 1):
            # Live shortcut (OpenRune cookInstant): one raw of one
            # type — and no variant choice — skips the menu.
            self._begin(session, offers[0], node, 1)
            return
        self._open_cook_menu(session, offers[:MENU_CAP], node)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        """A "Cook" click on a loc outside the surface table (Gauntlet
        range, some minigame prop). Worklist it — ::skillgaps is how
        missing surfaces get found — and say something."""
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, self.UNKNOWN_MSG)

    def _on_use(self, session=None, info=None, interaction=None,
                dispatcher=None, **_):
        """Raw food (OPLOCT) used on some loc. The dispatcher routed
        by the USED obj id, so the loc can be anything — a
        non-surface gets the classic line and the flow ends."""
        entry = self._nodes.get(info.get("obj"))
        if entry is None:       # can't happen via our subscriptions
            return
        surface = self._surfaces.get(info["id"])
        if surface is None:
            mes(session, "Nothing interesting happens.")
            return
        session.pending_cook_menu = None        # fresh flow
        inv = _get_inv(session)
        count = inv_count(inv, entry.raw_id)
        if count <= 0:
            return
        offers = self._offers(session, entry, surface)
        if count == 1 and len(offers) == 1:
            self._begin(session, offers[0], surface, 1)
            return
        self._open_cook_menu(session, offers[:MENU_CAP], surface)

    def _offers(self, session, entry, surface):
        """The menu rows one raw contributes on this surface: the base
        entry plus variants. Two variant families exist (roadmap
        1d/1e):

          karambwan — below KARAMBWAN_CHOICE_LEVEL the rushed poison
              cook is the ONLY row (the base 30+ entry is withheld,
              so a low-level cook is never teased with a locked
              option); at 30+ both rows show. Applies on fires AND
              ranges (karambwan cooks on both).
          sinew meats — the sinew row appears on RANGES only (Zenyte
              isCooking filters SINEW out on fires).
        """
        pk = self._poison_karambwan
        if pk is not None and entry.raw_id == pk.raw_id:
            if session.stats[self.STAT][0] >= KARAMBWAN_CHOICE_LEVEL:
                return [entry, pk]
            return [pk]
        out = [entry]
        if surface.kind == "range":
            var = self._sinew_variants.get(entry.raw_id)
            if var is not None:
                out.append(var)
        return out

    # ── the chatbox cook menu (skillmulti wire) ─────────────────

    def _open_cook_menu(self, session, entries, surface):
        """Open interface 270 with `entries` (list of _Food, <= 18).

        Wire (Smithing's _open_smelt verbatim, mode 6):
          1. varbit 10670 chatmodal_unclamp = 1, flush
          2. RUNCLIENTSCRIPT 2379 (chatbox reset background)
          3. IF_OPENSUB 270 → chatbox:chatmodal (162:567), Modal
          4. RUNCLIENTSCRIPT 924 (~chat_onsetupchange)
          5. RUNCLIENTSCRIPT 2046:
                 (mode, "Title|name1|…", max_qty,
                  obj0..obj17 (−1 = null terminator), suggested_qty)
             Buttons draw the COOKED product (live/OpenRune).
          6. IF_SETEVENTS 270:15+i, subs 0..28, PauseButton — the
             draw proc creates 29 hidden ccs per item button so the
             click resumes with %skillmulti_quantity as the sub.
        """
        from api.player_output.dialogs import (
            CHAT_MODAL, CS2_CHATBOX_RESET_BACKGROUND,
            CS2_CHAT_ONSETUPCHANGE, EV_PAUSEBUTTON,
            VARBIT_CHATMODAL_UNCLAMP)

        self._claim_pausebutton()

        session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
        _flush_varps(session)

        run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
        _open_sub(session, SKILLMULTI_IFACE, CHAT_MODAL[0],
                  CHAT_MODAL[1], SUB_MODAL, "cookmenu")
        run_client_script(session, CS2_CHAT_ONSETUPCHANGE)

        title = ("How many would you like to cook?" if len(entries) == 1
                 else "What would you like to cook?")
        names = "|".join([title] + [e.name for e in entries])
        objs = [e.cooked_id for e in entries]
        objs += [-1] * (MENU_CAP - len(objs))
        run_client_script(session, CS2_SKILLMULTI_SETUP,
                          MODE_COOK, names, 28, *objs, 28)

        for i in range(len(entries)):
            if_set_events(session,
                          (SKILLMULTI_IFACE, _ITEM_CHILD_BASE + i),
                          start=0, end=28, mask=EV_PAUSEBUTTON)

        session.pending_cook_menu = (list(entries), surface)

    def _claim_pausebutton(self):
        """Install (or re-install) the chained 270 route. Lazy — runs
        at every menu open — so it wins back the slot even when
        Smithing's unconditional startup claim landed after ours,
        while _menu_route keeps forwarding to the displaced handler
        (see the module note on INTERFACE-270 SHARING)."""
        from api.player_output.dialogs import (
            PAUSEBUTTON_HANDLERS, register_pausebutton_handler)
        cur = PAUSEBUTTON_HANDLERS.get(SKILLMULTI_IFACE)
        if cur is self._route_fn:
            return
        self._prior_270 = cur
        register_pausebutton_handler(SKILLMULTI_IFACE, self._route_fn)

    def _menu_route(self, session, child, sub):
        """PAUSEBUTTON_HANDLERS entry for iface 270 while chained:
        ours when a cook menu is pending, otherwise forwarded to the
        displaced handler (Smithing's smelt resume)."""
        if getattr(session, "pending_cook_menu", None) is not None:
            self._cook_resume(session, child, sub)
            return
        # Two lazy 270 claimants (this + cooking_combo) alternating
        # menu opens can hold each other as displaced handler; the
        # guard makes the second visit in one resume a no-op instead
        # of recursing (cooking_combo.py module note).
        if self._prior_270 is None or self._forwarding:
            return
        self._forwarding = True
        try:
            self._prior_270(session, child, sub)
        finally:
            self._forwarding = False

    def _cook_resume(self, session, child, sub):
        """child = 15+slot (which food), sub = quantity chosen
        client-side (0 arrives in no-quantity modes — treated as 1)."""
        from api.player_output.dialogs import CHAT_MODAL
        from api.player_output.ui_api import _close_sub

        pending = getattr(session, "pending_cook_menu", None)
        session.pending_cook_menu = None
        _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "cookmenu")
        if pending is None:
            return
        entries, surface = pending
        slot = child - _ITEM_CHILD_BASE
        if not (0 <= slot < len(entries)):
            return
        qty = sub if 1 <= sub <= 28 else 1
        self._begin(session, entries[slot], surface, qty)

    # ── the cook loop ───────────────────────────────────────────

    def _begin(self, session, entry, surface, count):
        """Gate once, then queue the run. The per-item step re-gates,
        so mid-run drains/unequips are caught too."""
        if not self._gate(session, entry, surface):
            return
        anim = ANIM_RANGE if surface.kind == "range" else ANIM_FIRE
        # Production runs are exclusive on live — a fresh cook run
        # displaces a still-anchored smelt/smith run the same way a
        from api.skills.production_task import cancel_others
        cancel_others(session, keep="cooking_task")
        self._start_task(session, _Task(
            count=count,
            step=lambda s, e=entry, f=surface: self._cook_step(s, e, f),
            anim=anim,
            guard=lambda s, r=entry.raw_id: inv_has(_get_inv(s), r)))

    def _start_task(self, session, task):
        """Begin (or replace) this session's run. Per-session state
        lives in session.cooking_task — PlayerSession routes unknown
        attrs to the instance __dict__, the same way dialogs'
        pending_choice_input works (Smithing convention)."""
        task.anchor = (session.cur_x, session.cur_z)
        session.cooking_task = task

    def _production_tick(self, session=None, **_):
        from api.skills.production_task import tick
        tick(session, "cooking_task")

    def _cook_step(self, session, entry, surface):
        """One item: gates, burn roll, swap, xp, message. Return False
        to end the run (out of raws ends silently — the natural
        stop; gate failures message themselves)."""
        inv = _get_inv(session)
        if not inv_has(inv, entry.raw_id):
            return False
        if not self._gate(session, entry, surface):
            return False
        # The cake tin needs a free slot beyond the raw->product swap.
        if (entry.byproduct_id is not None
                and inv.free_space() <= 0):
            mes(session, self.FULL_MSG)
            return False

        name = self._display_name(entry)
        # burnt=None (the oven warmers) never rolls — always cooked.
        burned = (entry.burnt_id is not None
                  and self._is_burned(session, entry.food, surface))
        inv_remove(inv, entry.raw_id, 1)
        if burned:
            inv_add(inv, self.server, entry.burnt_id, 1)
            mes(session, self.BURN_MSG.format(name=name))
        else:
            inv_add(inv, self.server, entry.cooked_id, 1)
            stat_advance(session, self.STAT, entry.food.xp)
            mes(session, entry.food.msg if entry.food.msg
                else self.SUCCESS_MSG.format(name=name))
        if entry.byproduct_id is not None:
            # The tin comes back on success AND burn (live; the
            # Zenyte reference returns it on burn only — wrong).
            inv_add(inv, self.server, entry.byproduct_id, 1)
        inv_send(session, inv)
        return True

    # ── gates & rolls ───────────────────────────────────────────

    def _gate(self, session, entry, surface):
        """Level + surface legality, with the reason mes'd. True = go."""
        if surface.kind == "fire" and not entry.food.fire_ok:
            mes(session, self.RANGE_ONLY_MSG)
            return False
        if session.stats[self.STAT][0] < entry.food.level:
            mes(session, self.LEVEL_MSG.format(
                level=entry.food.level,
                name=self._raw_name(entry)))
            return False
        return True

    def _worn(self, session, ids):
        for e in (getattr(session, "worn", None) or []):
            if e is not None and e[0] in ids:
                return True
        return False

    def _is_burned(self, session, food, surface):
        """OpenRune isBurned. False = cooked, True = burnt."""
        if self._worn(session, self._cape_ids):
            return False
        stop = (food.stop_range if surface.kind == "range"
                else food.stop_fire)
        stop -= surface.burn_reduction
        if food.gauntlets and self._worn(session,
                                         (self._gauntlets_id,)):
            stop -= 6
        if session.stats[self.STAT][0] >= stop:
            return False
        return not stat_random(
            session, self.STAT, food.low, food.high, self.rng,
            invisible_levels.get(session, self.STAT))

    # ── helpers ─────────────────────────────────────────────────

    def _display_name(self, entry):
        """Message name from the COOKED obj, minus any 'Cooked '
        prefix: 'Cooked meat' -> 'meat', 'Cooked karambwan' ->
        'karambwan', plain 'Shark' -> 'shark'. Matches the live
        "You successfully cook the shrimps." family without a
        per-food message column."""
        name = entry.name.lower()
        if name.startswith("cooked "):
            name = name[len("cooked "):]
        return name

    def _raw_name(self, entry):
        defn = self.server.entity_defs.objs.get(entry.raw_id)
        return (defn.name if defn and defn.name else "that").lower()