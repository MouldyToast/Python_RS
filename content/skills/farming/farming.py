"""
content/skills/farming/farming.py — Farming.

The entire skill. Auto-discovered by load_plugins("content", ...) — no
wiring anywhere. All the data is in farming_defs.py; this file is the
state machine (a port of the Zenyte skill archive's FarmingSpot /
FarmingProduct.transform / action classes, retargeted onto rsprox-py's
mechanisms).

REQUIRES oploct_dispatcher_patch_v1 (OPLOCT wiring). Without it,
clicking patches still works (rake/harvest/cure/clear/inspect), but
using an item on a patch — planting, watering, composting — never
reaches the server: the client sends OPLOCT (62), which the dispatcher
currently drops. The inventory's IF_SETEVENTS mask already includes
TgtLoc (combat_equipment.inventory_events_mask), so no login change is
needed.

HOW FARMING FITS THE SKILL FRAMEWORK
    Patches are per-player varbit multilocs. The dispatcher already
    resolves a patch click to the variant the player currently sees
    (herb_patch_weeds_3, oak_tree_fullygrown_2, ...) and dispatches on
    the VARIANT id with info["base_id"] preserving the physical patch.
    So this plugin registers every variant id as its table nodes —
    routing reaches dispatch() for any op on any farming visual — and
    identifies WHICH patch from base_id. Variant ids are shared across
    patches of a family (every herb patch lists the same children),
    which is exactly why they cannot key patch identity, and why no
    other skill can own them (the registry's collision check enforces
    that).

    Verbs are claimed through registry.bind_verb like every skill, so
    sharing "Chop down" with Woodcutting (or "Clear"/"Pick" with future
    skills) is safe: the router sends wild-tree ids to Woodcutting's
    table and farming-variant ids here.

THE TRANSMIT REFRESH (see farming_defs docstring)
    ~30 shared farming_transmit_* varbits carry every patch. Each
    player tick, patches whose ±PATCH_RECT rectangle contains the
    player get their stored value pushed into their transmit varbit
    (0 = full weeds for untouched patches — the client default, but it
    must still be sent when ENTERING a patch's rect, because the same
    varbit may hold another patch's value from the last farm run).
    Varbits set here flush in the same tick (player_main_process
    flushes right after the player_tick publish); values changed by
    actions (which fire later, in interaction processing) flush next
    tick — one 600 ms visual lag, same ordering rsmod lives with.

GROWTH
    Wall-clock, Zenyte's catch-up loop verbatim: while the stamp is in
    the past, advance one stage per cycle, rolling disease per stage
    (blocked on the first form, while WATERED, and by compost tiers),
    stopping on the DISEASED->DEAD transition so an offline patch dies
    rather than skipping past it. GROWTH_MULTIPLIER in the defs scales
    everything for testing (there is no ::farm debug command in v1 —
    set the multiplier low instead).

COMPOST BINS
    Same infrastructure as a patch (transmit varbit -> multiloc), so
    the bin rides the proximity refresh and the save segment with no
    new engine work. It does NOT ride registry.bind_verb: doors.py
    already owns loc_op1_text "open"/"close" and EventBus.subscribe
    raises on a duplicate, so binding those verbs would take the
    server down at boot. Bins subscribe their VARIANT ids on loc_op1 /
    loc_op5 / loc_u instead, which the dispatcher checks BEFORE the
    op-text fallback — so a bin also shadows the door system's generic
    handler rather than feeding it a compost bin.

V1 DIVERGENCES (all flagged inline):
    * "Chop down" is a single 3-tick swing granting one log, then the
      stump; routing farmed trees through the Woodcutting gather loop
      is TODO(farming-woodcutting).
    * No gardener protection/payments, no seedling growing (plant
      saplings directly), no scarecrows, no Lunar cure spell, no
      amulet of bounty / farming outfit / diary boosts.
    * Compost bins ship (see COMPOST BINS below), minus the 30-slot
      guild big bin and the compost-potion upgrade.
    * Fruit regrowth runs at FRUIT_REGROW_MIN per fruit (wiki 45;
      Zenyte mixed 30 with the 160-min crop cycle).
"""

__all__ = ["FarmingPlugin"]

import logging
import time

from api.account.character.persistence_registry import PersistenceSegment
from api.player_output.output import (_play_player_anim,
                                      _send_player_spotanim, _synth_sound)
from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_FARMING, STAT_WOODCUTTING
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                            inv_remove, inv_send)

from content.skills.farming import farming_defs as fd
from content.skills.farming.farming_defs import TREE_TYPES

logger = logging.getLogger("rsprox.skills")

# ── states (FarmingSpot.PatchState) ────────────────────────────────
WEEDS, GROWING, WATERED, DISEASED, DEAD = ("weeds", "growing", "watered",
                                           "diseased", "dead")
GROWN, STUMP, HEALTH, REGAIN = "grown", "stump", "health", "regain"

# ── compost bin states (BinSpot.state) ─────────────────────────────
BIN_EMPTY, BIN_FILLING, BIN_ROTTING, BIN_READY, BIN_OPEN = (
    "bin_empty", "bin_filling", "bin_rotting", "bin_ready", "bin_open")

_SEC = 60.0  # minutes -> seconds


def _cycle_s(crop):
    return crop.cycle_min * _SEC * fd.GROWTH_MULTIPLIER


class FarmSpot:
    """Per-player state of one patch. The varbit VALUE is the whole
    visual truth; crop/lives/compost/time are the server-side rest.
    Zenyte FarmingSpot with the player/member/diary layers removed."""

    __slots__ = ("patch", "crop", "v", "t", "lives", "compost")

    def __init__(self, patch, crop=None, v=0, t=-1.0, lives=0, compost=0):
        self.patch = patch      # Patch
        self.crop = crop        # Crop | None (None = weeds mode)
        self.v = v              # varbit value 0..255
        self.t = t              # epoch seconds of next growth, -1 blocked
        self.lives = lives
        self.compost = compost  # 0 none / 1 / 2 / 3

    # ── classification (FarmingProduct.getState) ────────────────
    def state(self):
        c = self.crop
        if c is None:
            return WEEDS
        if self.v == c.grown or self.v in c.grown_alts:
            return GROWN
        if self.v == c.clear:
            return STUMP
        if self.v == c.check:
            return HEALTH
        if self.v in c.grow:
            return GROWING
        if c.watered and self.v in c.watered:
            return WATERED
        if c.diseased and self.v in c.diseased:
            return DISEASED
        if c.dead and self.v in c.dead:
            return DEAD
        if self.v in c.regrow:
            return REGAIN
        logger.warning(f"farming: {c.name} unclassified value {self.v}")
        return DEAD

    def is_clear(self):
        return self.crop is None and self.v == 3

    def full_of_weeds(self):
        return self.crop is None and self.v < 3

    # ── transitions (FarmingProduct.transform) ──────────────────
    def _arr(self, st):
        c = self.crop
        return {GROWING: c.grow, WATERED: c.watered,
                DISEASED: c.diseased, DEAD: c.dead}.get(st)

    def transform(self, cur, target):
        """Returns the new value; the arrays are index-aligned (see
        the defs docstring), which is the whole trick."""
        c = self.crop
        src, dst = self._arr(cur), self._arr(target)
        if src is not None and dst is not None:
            # GROWING->GROWING advances one stage; every cross-track
            # move (water, disease, disease->dead, watered->growing)
            # lands on the same index (watered->growing +1: the
            # watered stage grows INTO the next dry stage).
            off = 1 if (target == GROWING and cur != DISEASED) else 0
            i = src.index(self.v) + off
            if i >= len(dst):
                # grew past the ladder: matured
                return c.check if c.check != -1 else c.grown
            return dst[i]
        if target == REGAIN:
            stages = c.regrow
            i = stages.index(self.v)
            return c.grown if self.v == stages[-1] else stages[i + 1]
        if target == STUMP:
            return c.clear
        if target == GROWN:
            # fruit-type stump regrows into the empty-fruit ladder
            if cur == STUMP and c.regrow and self.patch.type in TREE_TYPES:
                return c.regrow[0]
            return c.grown
        raise ValueError(f"transform {cur}->{target} @ {self.v}")

    # ── growth (FarmingSpot.process) ────────────────────────────
    def process(self, now, rng, bush_max):
        """Catch-up loop. Returns True if the value changed."""
        if self.t < 0:
            return False
        before = self.v
        if self.crop is None:                       # weeds regrow
            while 0 <= self.t < now and self.v > 0:
                self.v -= 1
                self.t += fd.WEEDS_CYCLE_MIN * _SEC * fd.GROWTH_MULTIPLIER
            if self.v == 0:
                self.t = -1.0
            return self.v != before

        c = self.crop
        was_grown = self.state() in (GROWN, REGAIN, HEALTH)
        while 0 <= self.t < now:
            st = self.state()
            # bush berry regeneration (lives climb back on the bush)
            if (self.patch.type == fd.BUSH and self.lives < bush_max
                    and st in (STUMP, GROWN, REGAIN)):
                self.lives += 1
                self.v = c.grown
                if self.lives >= bush_max:
                    self.t = -1.0
                else:
                    self.t = now + fd.FRUIT_REGROW_MIN * _SEC \
                        * fd.GROWTH_MULTIPLIER
                break
            if st in (DEAD, GROWN, HEALTH) or (
                    st == REGAIN and not c.regrow):
                self.t = -1.0
                break
            # regain ladder climbs on the fruit timer, not the crop
            # cycle (wiki: 1 fruit / 45 min; Zenyte mixed the two)
            self.t += (fd.FRUIT_REGROW_MIN if st == REGAIN
                       else c.cycle_min) * _SEC * fd.GROWTH_MULTIPLIER
            if st == DISEASED or self._disease_roll(st, rng):
                self.v = self.transform(
                    st, DEAD if st == DISEASED else DISEASED)
                break
            if st == STUMP:
                self.v = self.transform(st, GROWN)
                break
            if st == REGAIN:
                self.v = self.transform(st, REGAIN)
                continue
            self.v = self.transform(st, GROWING)
        # compost lives bonus lands ONCE, on reaching grown
        if not was_grown and self.state() in (GROWN, HEALTH) \
                and self.compost:
            self.lives += fd.COMPOST_LIVES[self.compost]
        return self.v != before

    def _disease_roll(self, st, rng):
        c = self.crop
        if c.diseased is None or st != GROWING:
            return False
        if self.v == c.grow[0]:      # first form has no diseased child
            return False
        chance = float(c.disease)
        if self.compost:
            chance *= fd.COMPOST_DISEASE[self.compost]
        return rng.randint(0, 127) < chance


class BinSpot:
    """Per-player state of one compost bin. Not a FarmSpot: a bin has
    no crop, no disease ladder, no lives and no compost tier, so the
    two share only `patch` and `v` (which is all _refresh touches).

    `kind` is Zenyte CompostBin.getType() tracked incrementally. The
    bin is tomatoes/supercompost only while EVERY item qualifies, so
    the kind is set by the first item and can afterwards only DOWNGRADE
    to plain compost — never climb back up.

    `_vals` points at fd.BIN_VALUES or fd.BIG_BIN_VALUES so state()
    and rot() resolve the right arrays without knowing which table
    type it is."""

    __slots__ = ("patch", "v", "t", "items", "kind", "_vals")

    def __init__(self, patch, v=0, t=-1.0, items=0, kind=None,
                 vals=None):
        self.patch = patch      # Patch (type == fd.COMPOST_BIN)
        self.v = v              # varbit value 0..255
        self.t = t              # epoch seconds rot completes, -1 idle
        self.items = items      # 0..fd.BIN_CAPACITY or BIG_BIN_CAPACITY
        self.kind = kind        # None | a fd.BIN_VALUES key
        self._vals = vals or fd.BIN_VALUES

    def state(self):
        if self.items <= 0 or self.kind is None:
            return BIN_EMPTY
        vals = self._vals[self.kind]
        if self.v in vals["opened"]:
            return BIN_OPEN
        if self.v in vals["filling"]:
            return BIN_FILLING
        if self.v == vals["rotting"]:
            return BIN_ROTTING
        if self.v in vals["ready"]:
            return BIN_READY
        logger.warning(f"farming: bin {self.patch.key} unclassified "
                       f"value {self.v} ({self.kind})")
        return BIN_EMPTY

    def reset(self):
        self.v, self.t, self.items, self.kind = 0, -1.0, 0, None

    def rot(self, now):
        """One-shot: the closed bin finishes rotting. True if changed."""
        if self.t < 0 or now < self.t or self.kind is None:
            return False
        self.v = self._vals[self.kind]["ready"][self.items - 1]
        self.t = -1.0
        return True


# ── persistence ────────────────────────────────────────────────────
class FarmingPersistence(PersistenceSegment):
    """"farming": {patch_key: record}, one flat map of both patches and
    compost bins — they share the key namespace, and patch.type on load
    says which record shape to expect:

        patch  {"c","v","t","l","cp"}      crop / value / stamp / lives
        bin    {"v","t","i","k"}           value / stamp / items / kind

    Unknown patch keys, crop names or bin kinds are dropped on load
    (content removed between saves degrades to a weedy patch or an
    empty bin, never a crash)."""
    key = "farming"

    def __init__(self, plugin):
        self.plugin = plugin

    def save(self, session):
        st = getattr(session, "_farming", None)
        if not st or not (st["spots"] or st["bins"]):
            return None
        data = {k: {"c": s.crop.name if s.crop else None, "v": s.v,
                    "t": s.t, "l": s.lives, "cp": s.compost}
                for k, s in st["spots"].items()}
        data.update({k: {"v": b.v, "t": b.t, "i": b.items, "k": b.kind}
                     for k, b in st["bins"].items()})
        return data

    def load(self, session, data):
        st = self.plugin._st(session)
        for key, d in (data or {}).items():
            patch = self.plugin._patch_by_key.get(key)
            if patch is None:
                continue
            if patch.type == fd.COMPOST_BIN:
                kind = d.get("k")
                is_big = key in self.plugin._big_bins
                vals = fd.BIG_BIN_VALUES if is_big else fd.BIN_VALUES
                cap = fd.BIG_BIN_CAPACITY if is_big else fd.BIN_CAPACITY
                b = BinSpot(patch, int(d.get("v", 0)),
                            float(d.get("t", -1)), int(d.get("i", 0)),
                            kind if kind in vals else None,
                            vals=vals)
                if b.kind is None or not 0 < b.items <= cap:
                    b.reset()
                st["bins"][key] = b
                continue
            crop = self.plugin._crop_by_name.get(d.get("c"))
            st["spots"][key] = FarmSpot(
                patch, crop, int(d.get("v", 0)), float(d.get("t", -1)),
                int(d.get("l", 0)), int(d.get("cp", 0)))


# ── the plugin ─────────────────────────────────────────────────────
class FarmingPlugin(SkillPlugin):
    STAT = STAT_FARMING
    TABLE_KIND = "loc"

    # every op1 the 13 families carry (dump-swept); Inspect/Guide are
    # op2/op4 on ALL variants. "Remove" (scarecrow) deferred.
    OP1_VERBS = ("Rake", "Harvest", "Pick", "Pick-from", "Cure", "Prune",
                 "Clear", "Check-health", "Chop down", "Chop-down",
                 "Pick-apple", "Pick-banana", "Pick-orange", "Pick-leaf",
                 "Pick-pineapple", "Pick-fruit", "Pick-coconut",
                 "Pick-dragonfruit", "Pick-spine")

    ACT_TICKS = 3            # one farming action cycle (Zenyte delay 3)

    def __init__(self):
        super().__init__()
        self._patch_by_base = {}   # base loc id -> Patch
        self._patch_by_key = {}
        self._varbit_of = {}       # patch.key -> transmit varbit id
        self._crop_by_seed = {}    # seed obj id -> Crop
        self._crop_by_name = {}
        self._obj = {}             # resolved tool/consumable ids
        self._cans = {}            # can obj id -> charges
        self._can_down = {}        # can obj id -> next-lower can id
        self._composts = {}        # compost obj id -> tier
        self._axes = []            # [(obj_id, level, anim)] best first
        self._products = {}        # crop name -> product obj id
        self._seed_of = {}         # crop name -> seed obj id
        self._logs = {}            # crop name -> log obj id
        self._bin_by_base = {}     # base loc id -> Patch (compost bin)
        self._bin_variants = set()  # every bin multiloc child loc id
        self._bin_super = set()    # obj ids that make supercompost
        self._bin_plain = set()    # obj ids that make plain compost
        self._bin_product = {}     # bin kind -> product obj id
        self._big_bins = set()     # patch keys that are 30-slot bins
        self._potion_ids = {}      # compost potion obj id -> next-dose id
        self._bottomless_ids = frozenset()  # {empty_id, filled_id}

    # ── registration ────────────────────────────────────────────
    def _resolve_nodes(self, server):
        mlt = getattr(getattr(server, "interactions", None),
                      "_multiloc_table", None) or {}
        nodes = {}
        for p in fd.PATCHES:
            try:
                base = self.resolve(server, p.loc, "loc")
            except KeyError:
                logger.warning(f"farming: patch loc {p.loc!r} missing")
                continue
            entry = mlt.get(base)
            if entry is None or entry[0] != "varbit":
                logger.warning(f"farming: {p.key} ({p.loc}) not in the "
                               f"multiloc table — patch skipped")
                continue
            self._patch_by_base[base] = p
            self._patch_by_key[p.key] = p
            self._varbit_of[p.key] = entry[1]
            for child_id in entry[2].values():
                nodes.setdefault(child_id, "farming")

        # Compost bins: identical resolution (they are transmit-varbit
        # multilocs like every patch) into a SEPARATE base map, because
        # dispatch has to tell a bin from a patch before it touches
        # spot state. The key namespace is shared, so _varbit_of,
        # _patch_by_key, the proximity refresh and the save segment all
        # keep working with no special case.
        for p in fd.BIN_PATCHES:
            try:
                base = self.resolve(server, p.loc, "loc")
            except KeyError:
                logger.warning(f"farming: compost bin loc {p.loc!r} "
                               f"missing")
                continue
            entry = mlt.get(base)
            if entry is None or entry[0] != "varbit":
                logger.warning(f"farming: {p.key} ({p.loc}) not in the "
                               f"multiloc table — bin skipped")
                continue
            self._bin_by_base[base] = p
            self._patch_by_key[p.key] = p
            self._varbit_of[p.key] = entry[1]
            for child_id in entry[2].values():
                nodes.setdefault(child_id, "farming")
                self._bin_variants.add(child_id)

        for p in getattr(fd, "BIG_BIN_PATCHES", []):
            try:
                base = self.resolve(server, p.loc, "loc")
            except KeyError:
                logger.warning(f"farming: big compost bin loc {p.loc!r} "
                               f"missing")
                continue
            entry = mlt.get(base)
            if entry is None or entry[0] != "varbit":
                logger.warning(f"farming: {p.key} ({p.loc}) not in the "
                               f"multiloc table — big bin skipped")
                continue
            self._bin_by_base[base] = p
            self._patch_by_key[p.key] = p
            self._varbit_of[p.key] = entry[1]
            self._big_bins.add(p.key)
            for child_id in entry[2].values():
                nodes.setdefault(child_id, "farming")
                self._bin_variants.add(child_id)

        for c in fd.CROPS:
            self._crop_by_name[c.name] = c
            sid = self.resolve(server, c.seed, "obj")
            self._crop_by_seed[sid] = c
            self._seed_of[c.name] = sid
            self._products[c.name] = self.resolve(server, c.product, "obj")
            if c.log:
                self._logs[c.name] = self.resolve(server, c.log, "obj")

        for name in ("RAKE", "DIBBER", "SPADE", "SECATEURS",
                     "MAGIC_SECATEURS", "PLANT_CURE", "BUCKET",
                     "WEEDS_ITEM", "EMPTY_CAN", "ZEAH_CAN"):
            self._obj[name] = self.resolve(server, getattr(fd, name), "obj")
        for sym, tier in fd.COMPOSTS.items():
            self._composts[self.resolve(server, sym, "obj")] = tier
        prev = self._obj["EMPTY_CAN"]
        for n in range(1, 9):
            cid = self.resolve(server, f"watering_can_{n}", "obj")
            self._cans[cid] = n
            self._can_down[cid] = prev
            prev = cid
        self._cans[self._obj["ZEAH_CAN"]] = 999
        for sym in ("vial_empty", "plantpot"):     # lenient extras
            try:
                self._obj[sym] = self.resolve(server, sym, "obj")
            except KeyError:
                self._obj[sym] = None

        # What goes in a compost bin. Derived from the crop table, so a
        # crop added later is compostable for free: its product makes
        # supercompost if the crop is named in BIN_SUPER_CROPS, plain
        # compost otherwise. The _EXTRA tuples are items no crop row
        # produces (clean herbs, coconut shells, weeds).
        for name, oid in self._products.items():
            (self._bin_super if name in fd.BIN_SUPER_CROPS
             else self._bin_plain).add(oid)
        for syms, target in ((fd.BIN_SUPER_EXTRA, self._bin_super),
                             (fd.BIN_COMPOST_EXTRA, self._bin_plain)):
            for sym in syms:
                try:
                    target.add(self.resolve(server, sym, "obj"))
                except KeyError:
                    logger.warning(f"farming: compostable {sym!r} missing")
        self._bin_plain -= self._bin_super         # super wins a tie
        for kind, vals in fd.BIN_VALUES.items():
            self._bin_product[kind] = self.resolve(
                server, vals["product"], "obj")
        self._obj["TOMATO"] = self.resolve(server, fd.BIN_TOMATO, "obj")
        self._obj["VOLCANIC_ASH"] = self.resolve(
            server, fd.VOLCANIC_ASH, "obj")

        # Compost potion (4→3→2→1→vial). Each dose resolves to its
        # next-lower id; the 1-dose resolves to an empty vial.
        vial = self._obj.get("vial_empty")
        for sym, nxt in fd.COMPOST_POTION.items():
            try:
                pid = self.resolve(server, sym, "obj")
                nid = self.resolve(server, nxt, "obj") if nxt else vial
                self._potion_ids[pid] = nid
            except KeyError:
                pass
        # Bottomless compost bucket. Only its ids live here — the charge
        # bookkeeping is content/skills/farming/bottomless_bucket.py,
        # reached lazily through server.bottomless_bucket in _compost.
        try:
            self._bottomless_ids = frozenset((
                self.resolve(server, fd.BOTTOMLESS_EMPTY, "obj"),
                self.resolve(server, fd.BOTTOMLESS_FILLED, "obj"),
            ))
        except KeyError:
            self._bottomless_ids = frozenset()
            logger.warning("farming: bottomless bucket syms missing")

        # Chop-down borrows Woodcutting's axe table (ids + anims).
        try:
            from content.skills.woodcutting.woodcutting_defs import AXES
            from api.skills.gathering_loc import PARAM_LEVELREQUIRE
            for tool in AXES:
                oid = self.resolve(server, tool.obj, "obj")
                lvl = tool.level
                if lvl is None:
                    defn = server.entity_defs.objs.get(oid)
                    lvl = defn.param_int(PARAM_LEVELREQUIRE, 0) if defn else 0
                self._axes.append((oid, max(1, lvl), tool.anim))
            self._axes.sort(key=lambda t: -t[1])
        except Exception as e:                       # never block boot
            logger.warning(f"farming: axe table unavailable ({e}) — "
                           f"Chop down will ask for an axe it can't see")
        return nodes

    def _register_hooks(self, bus, server):
        for verb in self.OP1_VERBS:
            self.registry.bind_verb(bus, "loc", 1, verb, self)
        self.registry.bind_verb(bus, "loc", 2, "Inspect", self)
        self.registry.bind_verb(bus, "loc", 4, "Guide", self)
        # Register every item that farming wants to intercept when used
        # on a loc. The dispatcher routes OPLOCT to "loc_u_obj" keyed
        # by the used item id; the handler then checks base_id to confirm
        # the target is actually a farming patch.
        _item_h = self._on_item_on_patch
        for seed_id in self._crop_by_seed:
            bus.subscribe_if_absent("loc_u_obj", seed_id, _item_h)
        for can_id in self._cans:
            bus.subscribe_if_absent("loc_u_obj", can_id, _item_h)
        for compost_id in self._composts:
            bus.subscribe_if_absent("loc_u_obj", compost_id, _item_h)
        for sym in ("RAKE", "SPADE", "SECATEURS", "MAGIC_SECATEURS",
                    "PLANT_CURE"):
            oid = self._obj.get(sym)
            if oid is not None:
                bus.subscribe_if_absent("loc_u_obj", oid, _item_h)
        # Compost bins route by VARIANT ID, never through bind_verb —
        # see the COMPOST BINS note at the top of the module. Op1 is
        # Close / Open / Take depending on the variant the player is
        # looking at, so the handler resolves it from stored state
        # rather than from the op text; op5 is always Dump. loc_u
        # catches every item used on the bin EXCEPT the ones farming
        # already claims on loc_u_obj (seeds, cans, buckets, tools) —
        # the dispatcher checks loc_u_obj first, so _on_item_on_patch
        # forwards those.
        taken = 0
        for vid in self._bin_variants:
            for ev, handler in (("loc_op1", self._on_bin_op),
                                ("loc_op5", self._on_bin_op),
                                ("loc_u", self._on_item_on_bin)):
                if not bus.subscribe_if_absent(ev, vid, handler):
                    taken += 1
        if taken:
            logger.warning(f"farming: {taken} compost bin handler slot(s) "
                           f"already claimed — those clicks go elsewhere")
        # Compost potion on a bin (OPLOCT: potion item on bin loc).
        for pid in self._potion_ids:
            bus.subscribe_if_absent("loc_u_obj", pid, self._on_item_on_patch)
        # Bottomless bucket on a patch (uses-as-compost path).
        for bid in self._bottomless_ids:
            bus.subscribe_if_absent("loc_u_obj", bid, self._on_item_on_patch)
        bus.subscribe_unbound("player_tick", self._tick)
        reg = getattr(server, "persistence_registry", None)
        if reg is not None:
            reg.register(FarmingPersistence(self))
        big = len(self._big_bins)
        logger.info(f"farming: {len(self._patch_by_base)} patch(es), "
                    f"{len(self._crop_by_seed)} crop(s), "
                    f"{len(self._bin_by_base)} compost bin(s) "
                    f"({big} big)")

    # ── per-session state ───────────────────────────────────────
    def _st(self, session):
        st = getattr(session, "_farming", None)
        if st is None:
            st = {"spots": {}, "bins": {}, "inrange": set()}
            session._farming = st
        return st

    def _spot(self, session, patch):
        spots = self._st(session)["spots"]
        s = spots.get(patch.key)
        if s is None:
            s = FarmSpot(patch)                     # fresh = full weeds
            spots[patch.key] = s
        return s

    def _bin(self, session, patch):
        bins = self._st(session)["bins"]
        b = bins.get(patch.key)
        if b is None:
            vals = (fd.BIG_BIN_VALUES if patch.key in self._big_bins
                    else fd.BIN_VALUES)
            b = BinSpot(patch, vals=vals)
            bins[patch.key] = b
        return b

    def _bin_capacity(self, b):
        return fd.BIG_BIN_CAPACITY if b.patch.key in self._big_bins \
            else fd.BIN_CAPACITY

    def _bin_vals(self, b):
        return (fd.BIG_BIN_VALUES if b.patch.key in self._big_bins
                else fd.BIN_VALUES)

    def _bin_ash_qty(self, b):
        return fd.BIG_BIN_ASH_QTY if b.patch.key in self._big_bins \
            else fd.BIN_ASH_QTY

    def _bush_max(self, spot):
        return 4 + fd.COMPOST_LIVES.get(spot.compost, 0)

    def _refresh(self, session, spot):
        if spot.patch.key in self._st(session)["inrange"]:
            session.varps.set_varbit(self._varbit_of[spot.patch.key],
                                     spot.v)

    # ── the tick: growth + transmit refresh ─────────────────────
    def _tick(self, session=None, tick=None, **_):
        st = self._st(session)
        now = time.time()
        for s in st["spots"].values():
            if s.process(now, self.rng, self._bush_max(s)):
                self._refresh(session, s)
        for b in st["bins"].values():
            if b.rot(now):
                self._refresh(session, b)
        px, pz = session.cur_x, session.cur_z
        inrange = st["inrange"]
        for p in self._patch_by_key.values():
            inside = (abs(px - p.x) <= fd.PATCH_RECT
                      and abs(pz - p.z) <= fd.PATCH_RECT)
            if inside and p.key not in inrange:
                inrange.add(p.key)
                held = (st["bins"] if p.type == fd.COMPOST_BIN
                        else st["spots"]).get(p.key)
                session.varps.set_varbit(self._varbit_of[p.key],
                                         held.v if held else 0)
            elif not inside:
                inrange.discard(p.key)

    # ── op dispatch ─────────────────────────────────────────────
    def dispatch(self, session=None, type_id=None, node=None, info=None,
                 interaction=None, dispatcher=None, **_):
        patch = self._patch_by_base.get((info or {}).get("base_id"))
        if patch is None:
            # a farming visual clicked outside any known patch (should
            # not happen — every base is registered)
            mes(session, "Nothing interesting happens.")
            return
        spot = self._spot(session, patch)
        spot.process(time.time(), self.rng, self._bush_max(spot))
        op = getattr(interaction, "op", 1)
        if op == 2:
            return self._inspect(session, spot)
        if op == 4:
            mes(session, "Talk to a gardener or check the Farming "
                         "skill guide for growing advice.")
            return
        st = spot.state()
        if st == WEEDS:
            return self._rake(session, spot, interaction)
        if st in (GROWN, REGAIN):
            if spot.patch.type in (fd.TREE, fd.HARDWOOD):
                return self._chop(session, spot, interaction)
            return self._harvest(session, spot, interaction)
        if st == HEALTH:
            return self._check_health(session, spot, interaction)
        if st == DISEASED:
            if spot.patch.type in TREE_TYPES or spot.patch.type == fd.BUSH:
                return self._prune(session, spot, interaction)
            return self._cure(session, spot, interaction)
        if st in (DEAD, STUMP):
            return self._clear(session, spot, interaction)
        mes(session, "The patch has something growing in it.")

    # ── shared cycle helpers (gathering_loc's action_delay shape) ──
    def _begin(self, session, interaction, anim=-1, snd=None, gfx=None,
               msg=None, ticks=None):
        """True while the action is still counting down. First call
        plays the fx and arms the timer; the payload runs on the call
        where this returns False."""
        cst = session.combat
        tick = self.server.tick
        if cst.action_delay < tick:
            cst.action_delay = tick + (ticks or self.ACT_TICKS)
            if anim != -1:
                _play_player_anim(session, cst, anim, prio=0)
            if gfx is not None:
                _send_player_spotanim(session, gfx[0], height=gfx[1])
            if snd is not None:
                _synth_sound(session, snd)
            if msg:
                mes(session, msg)
            if interaction is not None:
                interaction.keep_alive()
            return True
        if cst.action_delay != tick:
            if interaction is not None:
                interaction.keep_alive()
            return True
        return False

    def _again(self, session, interaction, anim=-1, snd=None,
               ticks=None):
        """Re-arm a looping action for another cycle."""
        cst = session.combat
        cst.action_delay = self.server.tick + (ticks or self.ACT_TICKS)
        if anim != -1:
            _play_player_anim(session, cst, anim, prio=0)
        if snd is not None:
            _synth_sound(session, snd)
        if interaction is not None:
            interaction.keep_alive()

    # ── actions ─────────────────────────────────────────────────
    def _rake(self, session, spot, interaction):
        inv = _get_inv(session)
        if not inv_has(inv, self._obj["RAKE"]):
            mes(session, "You need a rake to get rid of the weeds.")
            return
        if self._begin(session, interaction, fd.ANIM_RAKE, fd.SND_RAKE):
            return
        if self.rng.randint(0, 4) < 4:              # Zenyte 4-in-5
            spot.v += 1
            spot.t = time.time() + fd.WEEDS_CYCLE_MIN * _SEC \
                * fd.GROWTH_MULTIPLIER
            self._refresh(session, spot)
            inv_add(inv, self.server, self._obj["WEEDS_ITEM"], 1)
            inv_send(session, inv)
            stat_advance(session, self.STAT, 4.0)
            if spot.is_clear():
                mes(session, "You have successfully cleared this patch "
                             "for new crops.")
                _play_player_anim(session, session.combat, -1, prio=0)
                return
        self._again(session, interaction, fd.ANIM_RAKE, fd.SND_RAKE)

    def _harvest(self, session, spot, interaction):
        crop, patch = spot.crop, spot.patch
        inv = _get_inv(session)
        if inv.free_space() <= 0:
            mes(session, "You need some free inventory space to harvest "
                         "the produce.")
            return
        anim, snd, pick_snd = fd.HARVEST_FX[patch.type]
        if self._begin(session, interaction, anim, snd):
            return
        # regrow-ladder crops (fruit trees, cactus, calquat, mushroom)
        if crop.regrow:
            if spot.state() == REGAIN and spot.v == crop.regrow[0] \
                    and crop.regrow[0] != 0:
                mes(session, "There isn't anything to pick right now — "
                             "give it time to regrow.")
                if spot.t < 0:
                    spot.t = time.time() + fd.FRUIT_REGROW_MIN * _SEC \
                        * fd.GROWTH_MULTIPLIER
                return
            self._give_product(session, inv, crop, pick_snd)
            if spot.state() == GROWN:
                spot.v = crop.regrow[-1]
            else:
                i = crop.regrow.index(spot.v)
                spot.v = crop.regrow[i - 1]
            if spot.v == 0 and patch.type == fd.MUSHROOM:
                self._clear_to_weeded(session, spot)    # last bittercap
                return
            if spot.t < 0 or spot.t > time.time() + fd.FRUIT_REGROW_MIN \
                    * _SEC * fd.GROWTH_MULTIPLIER:
                spot.t = time.time() + fd.FRUIT_REGROW_MIN * _SEC \
                    * fd.GROWTH_MULTIPLIER
            self._refresh(session, spot)
            self._again(session, interaction, anim, snd)
            return
        # lives crops (allotment / herb / hops / flower / seaweed /
        # belladonna / bush)
        self._give_product(session, inv, crop, pick_snd)
        # lives==1 crops (flowers, belladonna) are single-pick in the
        # live game — no keep-roll, or one lucky roll farms forever.
        if crop.lives == 1 or self._lose_life(session, crop):
            spot.lives -= 1
            if patch.type == fd.BUSH:
                if spot.t < 0:
                    spot.t = time.time() + fd.FRUIT_REGROW_MIN * _SEC \
                        * fd.GROWTH_MULTIPLIER
                if spot.lives <= 0:
                    spot.v = crop.clear             # empty bush, regrows
                    self._refresh(session, spot)
                    mes(session, "You have picked the bush clean.")
                    return
            elif spot.lives <= 0:
                mes(session, f"The {patch.type.replace('_', ' ')} patch "
                             f"is now empty.")
                self._clear_to_weeded(session, spot)
                return
        if inv.free_space() <= 0:
            mes(session, "You need some free inventory space to harvest "
                         "the produce.")
            return
        self._again(session, interaction, anim, snd)

    def _give_product(self, session, inv, crop, pick_snd):
        inv_add(inv, self.server, self._products[crop.name], 1)
        inv_send(session, inv)
        stat_advance(session, self.STAT, crop.harvest_xp)
        if crop.pet_key:
            from content.pets.pet import try_skilling_pet
            try_skilling_pet(session, self.server,
                             self.STAT, crop.pet_key)
        if pick_snd is not None:
            _synth_sound(session, pick_snd)

    def _lose_life(self, session, crop):
        """Zenyte successProbability: keep-life chance interpolates
        low..high over levels 1..99, x1.1 with magic secateurs worn,
        (+1)/256, capped so a life is always eventually lost."""
        level = session.stats[self.STAT][0]
        bonus = 1.0
        worn = getattr(session, "worn", None) or []
        if len(worn) > 3 and worn[3] is not None \
                and worn[3][0] == self._obj["MAGIC_SECATEURS"]:
            bonus = 1.1
        keep = ((((99.0 - level) * crop.low) / 98.0
                 + ((level - 1.0) * crop.high) / 98.0) * bonus + 1) / 256.0
        keep = min(keep, 0.98)
        return self.rng.random() >= keep

    def _clear_to_weeded(self, session, spot):
        spot.crop = None
        spot.v = 3
        spot.lives = 0
        spot.compost = 0
        spot.t = time.time() + fd.WEEDS_CYCLE_MIN * _SEC \
            * fd.GROWTH_MULTIPLIER
        self._refresh(session, spot)
        _play_player_anim(session, session.combat, -1, prio=0)

    def _cure(self, session, spot, interaction):
        inv = _get_inv(session)
        if not inv_has(inv, self._obj["PLANT_CURE"]):
            mes(session, "You need a plant cure to cure the disease on "
                         "this patch.")
            return
        if self._begin(session, interaction, fd.ANIM_CURE, fd.SND_CURE,
                       msg="You treat the patch with the plant cure.",
                       ticks=2):
            return
        inv_remove(inv, self._obj["PLANT_CURE"], 1)
        if self._obj.get("vial_empty"):
            inv_add(inv, self.server, self._obj["vial_empty"], 1)
        inv_send(session, inv)
        spot.v = spot.transform(DISEASED, GROWING)
        self._refresh(session, spot)
        mes(session, "It is restored to health.")

    def _prune(self, session, spot, interaction):
        inv = _get_inv(session)
        magic = self._obj["MAGIC_SECATEURS"]
        worn = getattr(session, "worn", None) or []
        has_magic = (inv_has(inv, magic)
                     or (len(worn) > 3 and worn[3] is not None
                         and worn[3][0] == magic))
        if not has_magic and not inv_has(inv, self._obj["SECATEURS"]):
            mes(session, "To cure this you need to prune the diseased "
                         "leaves away with a pair of secateurs.")
            return
        anim = fd.ANIM_PRUNE_MAGIC if has_magic else fd.ANIM_PRUNE
        if self._begin(session, interaction, anim, fd.SND_PRUNE,
                       msg="You start pruning away the diseased "
                           "leaves...", ticks=4):
            return
        spot.v = spot.transform(DISEASED, GROWING)
        self._refresh(session, spot)
        mes(session, "You have successfully removed all the diseased "
                     "leaves.")
        _play_player_anim(session, session.combat, -1, prio=0)

    def _clear(self, session, spot, interaction):
        inv = _get_inv(session)
        if not inv_has(inv, self._obj["SPADE"]):
            mes(session, "You need a spade to clear this patch.")
            return
        if self._begin(session, interaction, fd.ANIM_SPADE, fd.SND_SPADE,
                       msg="You start digging the farming patch..."):
            return
        if spot.state() == STUMP and spot.patch.type in TREE_TYPES:
            roots = self._products.get(spot.crop.name)
            if roots and spot.patch.type in (fd.TREE, fd.HARDWOOD):
                inv_add(inv, self.server, roots, 1)
                inv_send(session, inv)
        mes(session, "You have successfully cleared this patch for new "
                     "crops.")
        self._clear_to_weeded(session, spot)

    def _check_health(self, session, spot, interaction):
        if self._begin(session, interaction, ticks=1):
            return
        crop = spot.crop
        thing = {fd.BUSH: "bush", fd.CACTUS: "cactus"}.get(
            spot.patch.type, "tree")
        mes(session, f"You examine the {thing} for signs of disease and "
                     f"find that it is in perfect health.")
        stat_advance(session, self.STAT, crop.check_xp)
        if crop.pet_key:
            from content.pets.pet import try_skilling_pet
            try_skilling_pet(session, self.server,
                             self.STAT, crop.pet_key)
        spot.v = spot.transform(HEALTH, GROWN)
        if spot.compost:
            spot.lives += fd.COMPOST_LIVES[spot.compost]
        self._refresh(session, spot)

    def _chop(self, session, spot, interaction):
        # TODO(farming-woodcutting): route through the WC gather loop
        # for per-log yields; v1 is one swing -> one log -> stump.
        axe = None
        held = {s[0] for s in _get_inv(session) if s is not None}
        for entry in (getattr(session, "worn", None) or []):
            if entry is not None:
                held.add(entry[0])
        wc_level = session.stats[STAT_WOODCUTTING][0]
        for oid, req, anim in self._axes:
            if oid in held and wc_level >= req:
                axe = (oid, req, anim)
                break
        if axe is None:
            mes(session, "You need an axe to chop this tree down.")
            return
        if self._begin(session, interaction, axe[2],
                       msg="You swing your axe at the tree..."):
            return
        inv = _get_inv(session)
        log = self._logs.get(spot.crop.name)
        if log and inv.free_space() > 0:
            inv_add(inv, self.server, log, 1)
            inv_send(session, inv)
        spot.v = spot.transform(GROWN, STUMP)
        spot.t = time.time() + fd.TREE_REGROW_S * fd.GROWTH_MULTIPLIER
        self._refresh(session, spot)
        mes(session, "You chop the tree down.")
        _play_player_anim(session, session.combat, -1, prio=0)

    def _inspect(self, session, spot):
        p = spot.patch.type.replace("_", " ")
        # "an allotment patch", not "a allotment patch" (Zenyte runs the
        # name through Articles.prepend; the port dropped it). British
        # English keeps "a herb patch", so a plain vowel test is right
        # for every type in the table.
        bits = [f"This is {'an' if p[0] in 'aeiou' else 'a'} {p} patch."]
        bits.append(f"The soil has been treated with "
                    f"{('compost', 'supercompost', 'ultracompost')[spot.compost - 1]}."
                    if spot.compost else "The soil has not been treated.")
        st = spot.state()
        if spot.crop is None:
            bits.append("The patch is empty and weeded."
                        if spot.is_clear() else "The patch needs weeding.")
        elif st in (GROWN, REGAIN, HEALTH):
            bits.append("The patch is fully grown.")
        elif st == DISEASED:
            bits.append("The patch is diseased and needs attending to "
                        "before it dies.")
        elif st == DEAD:
            bits.append("The patch has become infected by disease and "
                        "has died.")
        elif st == STUMP:
            bits.append("The patch has the remains of a tree stump in "
                        "it.")
        else:
            stage = self._growth_stage(spot)
            bits.append("The patch has something growing in it."
                        + (f" (State: {stage[0]} / {stage[1]})"
                           if stage else ""))
        mes(session, " ".join(bits))

    @staticmethod
    def _growth_stage(spot):
        """(stage, total) 1-based for a growing or watered crop, else
        None. Live lists this on Inspect (16 May 2019 "Farming
        Improvements"; the Amulet of Nature got the same "1/5" readout).
        Zenyte's Inspecting.java is dated 07/02/2019 — three months
        BEFORE that update — which is why the port had no stage line.

        Wording follows the client's own farming_view (Geomancy) panel,
        which renders "(State: <n> / <m>)" from the same numbers; the
        verbatim live Inspect string is unverified.

        watered[] is index-aligned with grow[], so a watered crop
        reports the dry stage it will grow into next, which is what the
        player sees on the patch."""
        c = spot.crop
        for arr in (c.grow, c.watered):
            if arr and spot.v in arr:
                return arr.index(spot.v) + 1, len(c.grow)
        return None

    # ── item-on-patch (OPLOCT -> "loc_u_obj") ────────────────────
    def _on_item_on_patch(self, session=None, info=None, interaction=None,
                          dispatcher=None, **_):
        base = info.get("base_id", info.get("id"))
        if base in self._bin_by_base:
            # The dispatcher tries loc_u_obj (keyed on the USED item)
            # before loc_u (keyed on the target loc), so every item
            # farming claims for patches — seeds, cans, compost
            # buckets, rake, spade, secateurs, plant cure — arrives
            # here even when the player aimed it at a compost bin.
            return self._on_item_on_bin(session=session, info=info,
                                        interaction=interaction)
        patch = self._patch_by_base.get(base)
        if patch is None:
            # Item used on a non-farming loc (e.g. using a rake on a
            # tree stump). The handler was registered for the item, not
            # the loc; walk away cleanly so the dispatcher's lazy
            # "Nothing interesting happens." default fires.
            return
        spot = self._spot(session, patch)
        spot.process(time.time(), self.rng, self._bush_max(spot))
        obj = info.get("obj", -1)
        inv = _get_inv(session)
        if not inv_has(inv, obj):
            return                                   # stale client state
        crop = self._crop_by_seed.get(obj)
        if crop is not None:
            return self._plant(session, spot, crop, interaction)
        if obj in self._cans:
            return self._water(session, spot, obj, interaction)
        if obj in self._composts:
            return self._compost(session, spot, obj, interaction)
        if obj in self._bottomless_ids:
            return self._compost(session, spot, obj, interaction)
        if obj in self._potion_ids:
            # Compost potion used on a patch: "Nothing interesting
            # happens." (it only works on bins and item-on-item).
            mes(session, "Nothing interesting happens.")
            return
        if obj == self._obj["PLANT_CURE"]:
            if spot.state() == DISEASED and not (
                    spot.patch.type in TREE_TYPES
                    or spot.patch.type == fd.BUSH):
                return self._cure(session, spot, interaction)
            mes(session, "This patch doesn't need curing.")
            return
        if obj == self._obj["RAKE"]:
            if spot.full_of_weeds():
                return self._rake(session, spot, interaction)
            mes(session, "This patch doesn't need weeding right now.")
            return
        if obj == self._obj["SPADE"]:
            st = spot.state()
            if st in (DEAD, STUMP) or (
                    spot.patch.type in TREE_TYPES
                    and st in (GROWN, REGAIN, HEALTH, GROWING, WATERED,
                               DISEASED)):
                # v1: digging a living/grown tree clears it directly (no
                # confirm dialogue; Zenyte asks first). This is also the
                # only fruit-tree replant path until TODO(farming-wc).
                return self._clear(session, spot, interaction)
            mes(session, "There's nothing here a spade would help with.")
            return
        mes(session, "Nothing interesting happens.")

    def _plant(self, session, spot, crop, interaction):
        patch = spot.patch
        if crop.type != patch.type:
            mes(session, f"You can only plant that in a "
                         f"{crop.type.replace('_', ' ')} patch.")
            return
        if not spot.is_clear():
            mes(session, "You can only plant seeds in an empty patch.")
            return
        level = session.stats[self.STAT][0]
        if level < crop.level:
            mes(session, f"You need a Farming level of at least "
                         f"{crop.level} to plant this.")
            return
        inv = _get_inv(session)
        seed_id = self._seed_of[crop.name]
        if not inv_has(inv, seed_id, crop.seed_qty):
            mes(session, f"You need {crop.seed_qty} of those seeds to "
                         f"plant this." if crop.seed_qty > 1 else
                         "You need a seed to plant this.")
            return
        tree = patch.type in TREE_TYPES
        tool = self._obj["SPADE"] if tree else self._obj["DIBBER"]
        if not inv_has(inv, tool):
            mes(session, "You need a spade to plant this."
                         if tree else
                         "You need a seed dibber to plant this.")
            return
        anim = fd.ANIM_SPADE if tree else fd.ANIM_DIBBER
        snd = fd.SND_SPADE if tree else fd.SND_DIBBER
        if patch.type == fd.SEAWEED:
            anim = -1                                # underwater: no anim
        if self._begin(session, interaction, anim, snd,
                       ticks=2 if tree else 3):
            return
        inv_remove(inv, seed_id, crop.seed_qty)
        if tree and self._obj.get("plantpot"):
            inv_add(inv, self.server, self._obj["plantpot"], 1)
        inv_send(session, inv)
        stat_advance(session, self.STAT, crop.plant_xp)
        spot.crop = crop
        spot.v = crop.grow[0]
        spot.lives = crop.lives
        spot.t = time.time() + _cycle_s(crop)
        self._refresh(session, spot)
        mes(session, f"You plant the {crop.name.replace('_', ' ')} "
                     f"{'sapling' if tree else 'seed'} in the "
                     f"{patch.type.replace('_', ' ')} patch.")

    def _water(self, session, spot, can_id, interaction):
        crop = spot.crop
        if (crop is None or crop.watered is None
                or spot.state() != GROWING):
            mes(session, "This patch doesn't need watering.")
            return
        if self._begin(session, interaction, fd.ANIM_WATER, fd.SND_WATER,
                       gfx=fd.GFX_WATER, ticks=2):
            return
        inv = _get_inv(session)
        if self._cans.get(can_id, 0) < 999:          # zeah can is infinite
            inv_remove(inv, can_id, 1)
            inv_add(inv, self.server, self._can_down[can_id], 1)
            inv_send(session, inv)
        spot.v = spot.transform(GROWING, WATERED)
        self._refresh(session, spot)

    def _compost(self, session, spot, obj, interaction):
        if obj in self._bottomless_ids:
            bl = getattr(self.server, "bottomless_bucket", None)
            tier = bl.get_tier(session) if bl is not None else None
            if tier is None:
                mes(session, "Your bottomless compost bucket hasn't "
                             "got any compost in it!")
                return
        else:
            bl = None
            tier = self._composts.get(obj)
            if tier is None:
                return
        if spot.state() not in (WEEDS, GROWING, WATERED, DISEASED):
            mes(session, "Composting isn't going to make it get any "
                         "bigger.")
            return
        if spot.compost >= tier:
            mes(session, "This patch has already been treated with "
                         "that.")
            return
        if self._begin(session, interaction, fd.ANIM_COMPOST,
                       fd.SND_COMPOST):
            return
        if bl is not None:
            bl.use_one(session)      # spends a use + swaps/sends its own inv
        else:
            inv = _get_inv(session)
            inv_remove(inv, obj, 1)
            inv_add(inv, self.server, self._obj["BUCKET"], 1)
            inv_send(session, inv)
        stat_advance(session, self.STAT, fd.COMPOST_XP[tier])
        spot.compost = tier
        name = ("compost", "supercompost", "ultracompost")[tier - 1]
        mes(session, f"You treat the patch with {name}.")

    # ── compost bins ────────────────────────────────────────────
    # Zenyte BinFilling / BinInteraction / BinClearing, folded into
    # the plugin: the bin is one varbit value plus a count and a
    # kind, so there is no second state machine to keep in step.

    def _on_bin_op(self, session=None, info=None, interaction=None,
                   dispatcher=None, **_):
        """op1 (Close / Open / Take) and op5 (Dump) on a bin variant.

        The op TEXT is not consulted: the variant the client drew and
        the value the server stored are the same thing, so stored
        state decides which op1 this is. A client that is a tick
        behind cannot make the server act on a state it left."""
        patch = self._bin_by_base.get(info.get("base_id", info.get("id")))
        if patch is None:
            return
        b = self._bin(session, patch)
        if b.rot(time.time()):
            self._refresh(session, b)
        if getattr(interaction, "op", 1) == 5:
            return self._bin_dump(session, b, interaction)
        st = b.state()
        if st == BIN_FILLING:
            if b.items >= self._bin_capacity(b):
                return self._bin_close(session, b, interaction)
            return
        if st in (BIN_ROTTING, BIN_READY):
            return self._bin_open(session, b, interaction)
        if st == BIN_OPEN:
            return self._bin_take(session, b, interaction)

    def _on_item_on_bin(self, session=None, info=None, interaction=None,
                        dispatcher=None, **_):
        patch = self._bin_by_base.get(info.get("base_id", info.get("id")))
        if patch is None:
            return
        b = self._bin(session, patch)
        if b.rot(time.time()):
            self._refresh(session, b)
        obj = info.get("obj", -1)
        if not inv_has(_get_inv(session), obj):
            return                                   # stale client state
        if obj == self._obj["VOLCANIC_ASH"]:
            return self._bin_ash(session, b, interaction)
        if obj in self._potion_ids:
            return self._bin_potion(session, b, obj, interaction)
        if obj in self._bin_super or obj in self._bin_plain:
            return self._bin_add(session, b, obj, interaction)
        mes(session, "You can't put that in a compost bin.")

    def _bin_kind(self, cur, obj):
        """CompostBin.getType() as a running fold: the first item sets
        the kind, and anything that disagrees drops it to compost for
        good (a bin is tomatoes/supercompost only if EVERY item is)."""
        if obj == self._obj["TOMATO"]:
            new = "tomatoes"
        elif obj in self._bin_super:
            new = "supercompost"
        else:
            new = "compost"
        return new if cur is None or cur == new else "compost"

    def _bin_add(self, session, b, obj, interaction):
        cap = self._bin_capacity(b)
        if b.state() not in (BIN_EMPTY, BIN_FILLING) \
                or b.items >= cap:
            mes(session, "The compost bin must be emptied before you "
                         "can put new items in it.")
            return
        if self._begin(session, interaction, fd.ANIM_BIN_FILL,
                       fd.SND_BIN_FILL, ticks=2):
            return
        inv = _get_inv(session)
        # Weeds go in by the armful (Zenyte BinFilling), everything
        # else one at a time.
        qty = 1
        if obj == self._obj["WEEDS_ITEM"]:
            qty = min(inv_count(inv, obj), cap - b.items)
        if qty <= 0 or inv_remove(inv, obj, qty) != qty:
            return
        inv_send(session, inv)
        b.items += qty
        b.kind = self._bin_kind(b.kind, obj)
        b.v = self._bin_vals(b)[b.kind]["filling"][b.items - 1]
        self._refresh(session, b)
        if b.items >= cap or not inv_has(inv, obj):
            _play_player_anim(session, session.combat, -1, prio=0)
            return
        self._again(session, interaction, fd.ANIM_BIN_FILL,
                    fd.SND_BIN_FILL, ticks=1)

    def _bin_close(self, session, b, interaction):
        if b.items < self._bin_capacity(b) or b.kind is None:
            return
        if self._begin(session, interaction, fd.ANIM_BIN_LID,
                       fd.SND_BIN_CLOSE, msg="You close the compost bin.",
                       ticks=1):
            return
        b.v = self._bin_vals(b)[b.kind]["rotting"]
        b.t = time.time() + fd.BIN_CYCLE_MIN * _SEC * fd.GROWTH_MULTIPLIER
        self._refresh(session, b)
        mes(session, "The contents have begun to rot.")
        _play_player_anim(session, session.combat, -1, prio=0)

    def _bin_open(self, session, b, interaction):
        if b.state() == BIN_ROTTING:
            # No animation and no delay — the lid never moves.
            mes(session, "The vegetation hasn't finished rotting yet.")
            return
        if self._begin(session, interaction, fd.ANIM_BIN_LID,
                       fd.SND_BIN_OPEN, ticks=1):
            return
        b.v = self._bin_vals(b)[b.kind]["opened"][b.items - 1]
        b.t = -1.0
        self._refresh(session, b)
        _play_player_anim(session, session.combat, -1, prio=0)

    def _bin_take(self, session, b, interaction):
        inv = _get_inv(session)
        # Rotten tomatoes are handed over loose; the other three are
        # bucketed, so they need (and consume) an empty bucket. Zenyte
        # asks for a bucket in the tomato case too and then never uses
        # it — a bug, not the live behaviour.
        loose = b.kind == "tomatoes"
        bucket = self._obj["BUCKET"]
        if not self._bin_take_ready(session, inv, loose, bucket):
            return
        if self._begin(session, interaction, fd.ANIM_BIN_FILL,
                       fd.SND_BIN_TAKE, ticks=3):
            return
        opened = self._bin_vals(b)[b.kind]["opened"]
        product = self._bin_product[b.kind]
        xp = fd.BIN_TAKE_XP.get(b.kind, 0.0)
        if not loose:
            inv_remove(inv, bucket, 1)
        inv_add(inv, self.server, product, 1)
        inv_send(session, inv)
        if xp:
            stat_advance(session, self.STAT, xp)
        b.items -= 1
        if b.items <= 0:
            b.reset()
            self._refresh(session, b)
            mes(session, "The compost bin is now empty.")
            _play_player_anim(session, session.combat, -1, prio=0)
            return
        b.v = opened[b.items - 1]
        self._refresh(session, b)
        if not self._bin_take_ready(session, inv, loose, bucket):
            _play_player_anim(session, session.combat, -1, prio=0)
            return
        self._again(session, interaction, fd.ANIM_BIN_FILL,
                    fd.SND_BIN_TAKE, ticks=2)

    def _bin_take_ready(self, session, inv, loose, bucket):
        if loose:
            if inv.free_space() <= 0:
                mes(session, "You need some free inventory space to do "
                             "that.")
                return False
            return True
        if not inv_has(inv, bucket):
            mes(session, "You need a suitable bucket to do that.")
            return False
        return True

    def _bin_ash(self, session, b, interaction):
        """25 volcanic ash on an OPENED, still-full supercompost bin
        turns the lot into ultracompost (Zenyte BinFilling's ash path:
        the value has to be the opened one, so the bin must have been
        rotted AND opened first)."""
        if b.kind != "supercompost":
            mes(session, "You can only apply volcanic ash to a bin "
                         "containing supercompost.")
            return
        if b.state() != BIN_OPEN or b.items < self._bin_capacity(b):
            mes(session, "You can only add the volcanic ash when the "
                         "vegetation has finished rotting.")
            return
        ash = self._obj["VOLCANIC_ASH"]
        ash_qty = self._bin_ash_qty(b)
        inv = _get_inv(session)
        if not inv_has(inv, ash, ash_qty):
            mes(session, f"You need at least {ash_qty} volcanic "
                         f"ash to fill the compost bin.")
            return
        if self._begin(session, interaction, fd.ANIM_BIN_FILL, ticks=2):
            return
        if inv_remove(inv, ash, ash_qty) != ash_qty:
            return
        inv_send(session, inv)
        b.kind = "ultracompost"
        b.v = self._bin_vals(b)["ultracompost"]["opened"][b.items - 1]
        self._refresh(session, b)
        mes(session, "You treat the supercompost with volcanic ash.")
        _play_player_anim(session, session.combat, -1, prio=0)

    def _bin_potion(self, session, b, obj, interaction):
        """Compost potion on a CLOSED bin upgrades compost → super
        (Zenyte BinSaturating). The bin must be closed (rotting or
        ready) and currently be plain compost."""
        if b.kind != "compost":
            mes(session, "You can only apply compost potion to a bin "
                         "containing normal compost.")
            return
        st = b.state()
        if st not in (BIN_ROTTING, BIN_READY):
            mes(session, "You need to close the bin before applying "
                         "the compost potion.")
            return
        if self._begin(session, interaction, fd.ANIM_BIN_SATURATE,
                       fd.SND_BIN_SATURATE, ticks=2):
            return
        inv = _get_inv(session)
        nxt = self._potion_ids[obj]
        inv_remove(inv, obj, 1)
        if nxt is not None:
            inv_add(inv, self.server, nxt, 1)
        else:
            vial = self._obj.get("vial_empty")
            if vial:
                inv_add(inv, self.server, vial, 1)
        inv_send(session, inv)
        b.kind = "supercompost"
        vals = self._bin_vals(b)
        if st == BIN_ROTTING:
            b.v = vals["supercompost"]["rotting"]
        else:
            b.v = vals["supercompost"]["ready"][b.items - 1]
        self._refresh(session, b)
        mes(session, "You pour the compost potion into the bin.")
        _play_player_anim(session, session.combat, -1, prio=0)

    def _bin_dump(self, session, b, interaction):
        if b.state() == BIN_EMPTY:
            return
        if self._begin(session, interaction, fd.ANIM_BIN_FILL,
                       fd.SND_BIN_FILL, ticks=1):
            return
        b.reset()
        self._refresh(session, b)
        mes(session, "You empty the compost bin.")
        _play_player_anim(session, session.combat, -1, prio=0)
