"""Hunter trap mechanics adapted from Zenyte Hunter by Kris (2020)."""

__all__ = ["HunterPlugin"]

import logging
import random

from api.inv_plugin.inventory_api import inv_add_or_drop
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_remove, inv_send, inv_slots_missing
from api.script.script_dsl import (on_op_held, on_op_obj, on_op_loc,
                                   on_op_loc_u, on_op_npc,
                                   on_player_logout, resolve_sym)

logger = logging.getLogger("rsprox.hunter")


# ── runtime records ──────────────────────────────────────────────

class _Trap:
    """One laid trap. States mirror Zenyte TrapState (lowercase):
    active → processing → collapsed → removed, with a transient
    dismantling window. INACTIVE has no runtime form here — the
    lay/build tasks own the pre-placement phase."""
    __slots__ = ("owner", "style", "kind", "x", "z", "level",
                 "shape", "angle", "net_tile", "placed", "tiles",
                 "state", "ticks", "prey", "engagement")

    def __init__(self, owner, style, kind, x, z, level, shape,
                 angle, placed, tiles, net_tile=None):
        self.owner = owner          # username
        self.style = style          # "portable" | "deadfall" | "net"
        self.kind = kind            # _RKind | _RDeadfall | _RNet
        self.x = x                  # anchor (portable/deadfall trap
        self.z = z                  #   tile; net: the TREE tile)
        self.level = level
        self.shape = shape
        self.angle = angle
        self.net_tile = net_tile    # (x, z) — net style only
        self.placed = list(placed)  # [(x, z, loc_id)] live locs
        self.tiles = tuple(tiles)   # registry keys
        self.state = "active"
        self.ticks = 0              # Zenyte HunterTrap.ticks
        self.prey = None            # _RPrey / _RNet once caught
        self.engagement = None      # dict while a prey is inbound

    @property
    def scan_tile(self):
        return self.net_tile if self.style == "net" else (self.x,
                                                          self.z)

    @property
    def collapse_anchor(self):
        """SW-most tile of a net pair — where the length-2
        catching/full/failing/failed locs anchor (Zenyte's
        offsetLocation: angle 0/1 → tree, else net)."""
        if self.style != "net" or self.angle in (0, 1):
            return (self.x, self.z)
        return self.net_tile


class _RKind:
    """A portable TrapKind with syms resolved."""
    __slots__ = ("d", "item_id", "active_id", "broken_id", "name")

    def __init__(self, d, item_id, active_id, broken_id, name):
        self.d = d                  # defs.TrapKind
        self.item_id = item_id
        self.active_id = active_id
        self.broken_id = broken_id
        self.name = name            # "bird snare" / "box trap"


class _RPrey:
    """A PreyKind with syms resolved (birds, box prey, kebbits)."""
    __slots__ = ("d", "npc_id", "trapping_ids", "full_id", "loot",
                 "name")

    def __init__(self, d, npc_id, trapping_ids, full_id, loot, name):
        self.d = d                  # defs.PreyKind
        self.npc_id = npc_id
        self.trapping_ids = trapping_ids
        self.full_id = full_id
        self.loot = loot            # ((obj_id, min, max), ...)
        self.name = name


class _RDeadfall:
    """The deadfall kind with syms resolved."""
    __slots__ = ("boulder_id", "built_id", "name")

    def __init__(self, boulder_id, built_id):
        self.boulder_id = boulder_id
        self.built_id = built_id
        self.name = "deadfall trap"


class _RNet:
    """A NetSpecies with syms resolved — tree family + prey in one."""
    __slots__ = ("d", "npc_id", "young_id", "bent_id", "net_id",
                 "catching_id", "full_id", "item_id", "name")

    def __init__(self, d, npc_id, young_id, bent_id, net_id,
                 catching_id, full_id, item_id, name):
        self.d = d                  # defs.NetSpecies
        self.npc_id = npc_id
        self.young_id = young_id
        self.bent_id = bent_id
        self.net_id = net_id
        self.catching_id = catching_id
        self.full_id = full_id
        self.item_id = item_id
        self.name = name


class _RPit:
    """One of the 16 map pits with syms resolved."""
    __slots__ = ("base_id", "varbit_id", "prey")

    def __init__(self, base_id, varbit_id, prey):
        self.base_id = base_id      # the map multiloc id
        self.varbit_id = varbit_id  # its own hunt_pitfall_state{n}
        self.prey = prey            # _RPitPrey


class _RPitPrey:
    """A PitPrey with syms resolved."""
    __slots__ = ("d", "npc_id", "shabby_id", "perfect_id", "name")

    def __init__(self, d, npc_id, shabby_id, perfect_id, name):
        self.d = d                  # defs.PitPrey
        self.npc_id = npc_id
        self.shabby_id = shabby_id
        self.perfect_id = perfect_id
        self.name = name


class _LayTask:
    """Pending PORTABLE trap set-up (ItemTrapSetupAction)."""
    __slots__ = ("kind", "x", "z", "level", "gobj", "done_tick",
                 "stand")

    def __init__(self, kind, x, z, level, gobj, done_tick, stand):
        self.kind = kind
        self.x = x
        self.z = z
        self.level = level
        self.gobj = gobj
        self.done_tick = done_tick
        self.stand = stand          # (x, z) the player must hold


class _BuildTask:
    """Pending ANCHORED build (deadfall / net). Not movement-
    cancellable — Zenyte locks the player for the same window —
    but the map loc is re-verified at completion and the consumed
    materials refunded if it was raced away."""
    __slots__ = ("style", "kind", "x", "z", "level", "shape",
                 "angle", "done_tick", "refund")

    def __init__(self, style, kind, x, z, level, shape, angle,
                 done_tick, refund):
        self.style = style          # "deadfall" | "net"
        self.kind = kind            # _RDeadfall | _RNet
        self.x = x
        self.z = z
        self.level = level
        self.shape = shape
        self.angle = angle
        self.done_tick = done_tick
        self.refund = refund        # ((obj_id, count), ...)


# ── plugin ───────────────────────────────────────────────────────

class HunterPlugin(PluginScript):

    def __init__(self):
        self.server = None
        self.rng = random.Random()
        self._kinds = {}            # {key: _RKind} (portable)
        self._kind_by_item = {}     # {item_id: _RKind}
        self._prey_by_npc = {}      # {npc_id: _RPrey} (birds, box,
                                    #   kebbits)
        self._net_by_npc = {}       # {npc_id: _RNet}
        self._net_by_young = {}     # {young_loc_id: _RNet}
        self._deadfall = None       # _RDeadfall
        self._net_failed_id = None  # shared failed sapling loc
        self._net_failing_id = None  # shared failing sapling loc
        self._log_ids = set()
        self._knife_id = None
        self._rope_id = None
        self._netitem_id = None
        self._investigate_two = set()   # loc ids with the bait line
        self._pit_by_base = {}      # {base loc id: _RPit}
        self._pitprey_by_npc = {}   # {npc_id: _RPitPrey}
        self._pit_empty_id = None   # multiloc child: op3=Trap
        self._pit_set_id = None     # multiloc child: Jump/Dismantle
        self._big_bones_id = None
        self._stick_id = None
        self._pits = {}             # {(x, z, level, owner): _Trap}
        self._beast_last_pit = {}   # {npc_index: (x, z)} — no
                                    #   back-to-back same-pit jumps
        self._by_owner = {}         # {username: [_Trap, ...]}
        self._at = {}               # {(x, z, level): _Trap}
        self._engaged = {}          # {npc_index: _Trap}

    # ── startup ──────────────────────────────────────────────────

    def startup(self, bus, server):
        self.server = server
        from content.skills.hunter import hunter_defs as hd

        errors = 0

        # ── portable trap kinds ──────────────────────────────────
        for kd in hd.TRAPS:
            try:
                rk = _RKind(
                    kd,
                    item_id=resolve_sym("obj", kd.item_sym),
                    active_id=resolve_sym("loc", kd.active_sym),
                    broken_id=resolve_sym("loc", kd.broken_sym),
                    name=kd.key.replace("_", " "),
                )
            except KeyError as e:
                logger.error(f"HunterPlugin: trap sym miss {e}")
                errors += 1
                continue
            self._kinds[kd.key] = rk
            self._kind_by_item[rk.item_id] = rk
            on_op_held(bus, 1, rk.item_id, self._op_lay_held)
            on_op_obj(bus, 4, rk.item_id, self._op_lay_ground)
            on_op_loc(bus, 1, rk.active_id, self._op_dismantle)
            on_op_loc(bus, 2, rk.active_id, self._op_investigate)
            on_op_loc(bus, 1, rk.broken_id, self._op_dismantle)
            if kd.box_style:
                on_op_loc(bus, 2, rk.broken_id, self._op_reset)
                self._investigate_two.add(rk.active_id)

        # ── deadfall ─────────────────────────────────────────────
        try:
            self._deadfall = _RDeadfall(
                boulder_id=resolve_sym("loc", hd.DEADFALL_BOULDER_SYM),
                built_id=resolve_sym("loc", hd.DEADFALL_BUILT_SYM),
            )
            df = self._deadfall
            on_op_loc(bus, 1, df.boulder_id, self._op_deadfall_set)
            on_op_loc_u(bus, df.boulder_id, self._op_deadfall_set_u)
            on_op_loc(bus, 1, df.built_id, self._op_dismantle)
            on_op_loc(bus, 2, df.built_id, self._op_investigate)
            self._investigate_two.add(df.built_id)
        except KeyError as e:
            logger.error(f"HunterPlugin: deadfall sym miss {e}")
            errors += 1

        # ── net trap species ─────────────────────────────────────
        try:
            self._net_failed_id = resolve_sym("loc", hd.NET_FAILED_SYM)
            self._net_failing_id = resolve_sym("loc",
                                               hd.NET_FAILING_SYM)
            on_op_loc(bus, 1, self._net_failed_id, self._op_dismantle)
            on_op_loc(bus, 2, self._net_failed_id, self._op_reset)
        except KeyError as e:
            logger.error(f"HunterPlugin: net shared sym miss {e}")
            errors += 1

        for nd in hd.NET_SPECIES:
            try:
                nk = _RNet(
                    nd,
                    npc_id=resolve_sym("npc", nd.npc_sym),
                    young_id=resolve_sym("loc", nd.young_sym),
                    bent_id=resolve_sym("loc", nd.bent_sym),
                    net_id=resolve_sym("loc", nd.net_sym),
                    catching_id=resolve_sym("loc", nd.catching_sym),
                    full_id=resolve_sym("loc", nd.full_sym),
                    item_id=resolve_sym("obj", nd.item_sym),
                    name=nd.key.replace("_", " "),
                )
            except KeyError as e:
                logger.error(f"HunterPlugin: net sym miss {e}")
                errors += 1
                continue
            self._net_by_npc[nk.npc_id] = nk
            self._net_by_young[nk.young_id] = nk
            on_op_loc(bus, 1, nk.young_id, self._op_net_set)
            on_op_loc_u(bus, nk.young_id, self._op_net_set_u)
            for lid in (nk.bent_id, nk.net_id):
                on_op_loc(bus, 1, lid, self._op_dismantle)
                on_op_loc(bus, 2, lid, self._op_investigate)
                self._investigate_two.add(lid)
            on_op_loc(bus, 1, nk.full_id, self._op_check)
            on_op_loc(bus, 2, nk.full_id, self._op_reset)

        # ── prey (birds, box prey, kebbits) ──────────────────────
        for pd in hd.PREY:
            portable = self._kinds.get(pd.trap)
            if pd.trap != "deadfall" and portable is None:
                continue            # its trap kind failed to resolve
            if pd.trap == "deadfall" and self._deadfall is None:
                continue
            try:
                rp = _RPrey(
                    pd,
                    npc_id=resolve_sym("npc", pd.npc_sym),
                    trapping_ids=tuple(resolve_sym("loc", s)
                                       for s in pd.trapping_syms),
                    full_id=resolve_sym("loc", pd.full_sym),
                    loot=tuple((resolve_sym("obj", s), mn, mx)
                               for (s, mn, mx) in pd.loot),
                    name=pd.key.replace("_", " "),
                )
            except KeyError as e:
                logger.error(f"HunterPlugin: prey sym miss {e}")
                errors += 1
                continue
            self._prey_by_npc[rp.npc_id] = rp
            on_op_loc(bus, 1, rp.full_id, self._op_check)
            if pd.trap != "deadfall" and portable.d.box_style:
                on_op_loc(bus, 2, rp.full_id, self._op_reset)

        # ── materials ────────────────────────────────────────────
        for sym in hd.LOG_SYMS:
            try:
                self._log_ids.add(resolve_sym("obj", sym))
            except KeyError:
                logger.warning(f"HunterPlugin: log sym miss {sym}")
        try:
            self._knife_id = resolve_sym("obj", hd.KNIFE_SYM)
            self._rope_id = resolve_sym("obj", hd.NET_ROPE_SYM)
            self._netitem_id = resolve_sym("obj", hd.NET_NET_SYM)
        except KeyError as e:
            logger.error(f"HunterPlugin: material sym miss {e}")
            errors += 1

        # ── pitfalls ─────────────────────────────────────────────
        # Ops register on the SHARED multiloc children — the
        # dispatcher resolves the per-player varbit and hands us the
        # child id with the base pit's tile in info x/z.
        varbit_by_name = {v: k for k, v in getattr(
            server.varbit_store, "varbit_names", {}).items()}
        try:
            for pd in hd.PIT_PREY:
                rp = _RPitPrey(
                    pd,
                    npc_id=resolve_sym("npc", pd.npc_sym),
                    shabby_id=resolve_sym("obj", pd.shabby_sym),
                    perfect_id=resolve_sym("obj", pd.perfect_sym),
                    name=pd.key.replace("_", " "),
                )
                self._pitprey_by_npc[rp.npc_id] = rp
                on_op_npc(bus, 1, rp.npc_id, self._op_tease)
            prey_by_key = {rp.d.key: rp
                           for rp in self._pitprey_by_npc.values()}
            for loc_sym, vb_sym, species in hd.PITS:
                vb_id = varbit_by_name.get(vb_sym)
                if vb_id is None:
                    logger.warning(f"HunterPlugin: varbit miss "
                                   f"{vb_sym}")
                    errors += 1
                    continue
                pit = _RPit(resolve_sym("loc", loc_sym), vb_id,
                            prey_by_key[species])
                self._pit_by_base[pit.base_id] = pit
            self._pit_empty_id = resolve_sym("loc", hd.PIT_EMPTY_SYM)
            self._pit_set_id = resolve_sym("loc", hd.PIT_SET_SYM)
            self._big_bones_id = resolve_sym("obj", hd.BIG_BONES_SYM)
            self._stick_id = resolve_sym("obj", hd.TEASING_STICK_SYM)
            on_op_loc(bus, 3, self._pit_empty_id, self._op_pit_trap)
            on_op_loc_u(bus, self._pit_empty_id, self._op_pit_trap_u)
            on_op_loc(bus, 1, self._pit_set_id, self._op_pit_jump)
            on_op_loc(bus, 2, self._pit_set_id,
                      self._op_pit_dismantle)
            for sym in hd.PIT_FULL_SYMS:
                on_op_loc(bus, 2, resolve_sym("loc", sym),
                          self._op_pit_dismantle)
        except KeyError as e:
            logger.error(f"HunterPlugin: pitfall sym miss {e}")
            errors += 1

        if errors:
            logger.warning(f"HunterPlugin: {errors} sym error(s) — "
                           f"partial functionality")

        bus.subscribe_unbound("player_tick", self._tick)
        on_player_logout(bus, self._on_logout)

        from api.skills.production_task import register
        register("_hunter_lay")

        logger.info(f"HunterPlugin: {len(self._kinds)} portable "
                    f"kind(s), deadfall "
                    f"{'ok' if self._deadfall else 'MISSING'}, "
                    f"{len(self._net_by_npc)} net species, "
                    f"{len(self._pit_by_base)} pits, "
                    f"{len(self._prey_by_npc)} prey")

    # ── portable laying (Phase 1) ────────────────────────────────

    def _op_lay_held(self, session=None, slot=None, obj_id=None, **_):
        rk = self._kind_by_item.get(obj_id)
        if rk is None:
            return
        self._begin_lay(session, rk, slot=slot)

    def _op_lay_ground(self, session=None, info=None, **_):
        """op4 Lay on the dropped trap item. The interaction walked
        the player onto the item's tile; consume THAT floor item."""
        if info is None:
            return
        rk = self._kind_by_item.get(info.get("id"))
        if rk is None:
            return
        from engine.game.ground_obj import get_ground_objs
        registry = get_ground_objs()
        x, z = info["x"], info["z"]
        gobj = info.get("ground_obj")
        if gobj is None or not registry.is_visible(gobj, session.cur_level, session.username):
            return
        # Lay on the ITEM's tile (Zenyte uses the floor item's
        # location) — the player may have resolved adjacent.
        self._begin_lay(session, rk, ground_gobj=gobj, target=(x, z))

    def _begin_lay(self, session, rk, slot=None, ground_gobj=None,
                   target=None):
        """ItemTrapSetupAction.start(): guards, consume the item,
        show it as a private floor item, anim, 3-tick task."""
        from content.skills.hunter import hunter_defs as hd
        from api.stats.stats import STAT_HUNTER

        if getattr(session, "_hunter_build", None) is not None:
            return              # an anchored build is mid-flight
        level = session.stats[STAT_HUNTER][0]
        if level < rk.d.level:
            _mes(session, hd.MSG_LEVEL_FMT.format(level=rk.d.level))
            return
        if self._has_max_traps(session, level):
            return
        x, z = ((target[0], target[1]) if target is not None
                else (session.cur_x, session.cur_z))
        lvl = session.cur_level
        if not self._tile_free(x, z, lvl):
            _mes(session, hd.MSG_CANT_HERE)
            return

        # ── consume the item ─────────────────────────────────────
        inv = _get_inv(session)
        if ground_gobj is not None:
            from engine.game.ground_obj import get_ground_objs
            if not get_ground_objs().remove_and_send(session,
                                                     ground_gobj):
                return
        elif slot is not None:
            if not (0 <= slot < len(inv)):
                return
            entry = inv[slot]
            if entry is None or entry[0] != rk.item_id:
                return
            # Slot-targeted, stack-aware (both trap items are
            # stackable in rev-239): decrement, clear on zero.
            inv[slot] = ((rk.item_id, entry[1] - 1)
                         if entry[1] > 1 else None)
            inv_send(session, inv)
        else:
            # Reset relay path: take one from anywhere in the inv.
            if inv_remove(inv, rk.item_id, 1) != 1:
                return
            inv_send(session, inv)

        from api.skills.production_task import cancel_others
        cancel_others(session, keep="_hunter_lay")

        # ── private floor item on the target tile ────────────────
        from engine.game.ground_obj import get_ground_objs
        gobj = get_ground_objs().spawn_and_send(
            session, rk.item_id, 1, x, z, level=lvl,
            receiver=getattr(session, "username", ""),
            despawn_ticks=hd.FLOOR_ITEM_TICKS, tick=self.server.tick)

        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        _play_player_anim(session, session.combat, hd.ANIM_LAY,
                          prio=0)
        _synth_sound(session, rk.d.setup_synth)
        _mes(session, hd.MSG_BEGIN_LAY)

        session._hunter_lay = _LayTask(
            kind=rk, x=x, z=z, level=lvl, gobj=gobj,
            done_tick=self.server.tick + hd.SETUP_TICKS,
            stand=(session.cur_x, session.cur_z))

    def _finish_lay(self, session, task):
        """ItemTrapSetupAction.processWithDelay: the tile survived
        the delay — consume the floor item, place the trap."""
        from content.skills.hunter.hunter_defs import (
            TRAP_LOC_SHAPE, TRAP_LOC_ANGLE)
        from engine.game.ground_obj import get_ground_objs

        if not self._tile_free(task.x, task.z, task.level):
            return
        registry = get_ground_objs()
        gobj = registry.find(task.kind.item_id, task.x, task.z,
                             level=task.level,
                             receiver=getattr(session, "username", ""))
        if gobj is None:
            return                  # picked back up mid-setup
        if not registry.remove_and_send(session, gobj):
            return

        rk = task.kind
        self.server.loc_world.place_loc(
            task.x, task.z, task.level, rk.active_id,
            TRAP_LOC_SHAPE, TRAP_LOC_ANGLE)

        trap = _Trap(getattr(session, "username", ""), "portable",
                     rk, task.x, task.z, task.level,
                     TRAP_LOC_SHAPE, TRAP_LOC_ANGLE,
                     placed=[(task.x, task.z, rk.active_id)],
                     tiles=((task.x, task.z),))
        self._index_trap(trap)

        # Step off the trap (Zenyte HunterUtils.walkAway: W,E,S,N),
        # only if we are actually standing on it (a Reset relay lays
        # the trap on a tile we are merely adjacent to).
        if (session.cur_x, session.cur_z) == (task.x, task.z):
            self._walk_away(session, task.x, task.z, task.level)

    # ── anchored building (Phase 2) ──────────────────────────────

    def _op_deadfall_set(self, session=None, info=None, tick=None,
                         **_):
        if info is None or self._deadfall is None:
            return
        self._begin_deadfall(session, info["x"], info["z"],
                             session.cur_level, tick)

    def _op_deadfall_set_u(self, session=None, info=None, tick=None,
                           **_):
        """Knife or any logs used on the boulder. Any other item:
        the claimed loc suppresses the engine default, so send it
        ourselves."""
        from content.skills.hunter.hunter_defs import (
            MSG_NOTHING_INTERESTING)
        if info is None or self._deadfall is None:
            return
        used = info.get("obj")
        if inv_count(_get_inv(session), used) < 1:
            return
        if used != self._knife_id and used not in self._log_ids:
            _mes(session, MSG_NOTHING_INTERESTING)
            return
        slot = None
        if used in self._log_ids:
            inv = _get_inv(session)
            for i, entry in enumerate(inv):
                if entry is not None and entry[0] == used:
                    slot = i
                    break
        self._begin_deadfall(session, info["x"], info["z"],
                             session.cur_level, tick, logs_slot=slot)

    def _begin_deadfall(self, session, x, z, lvl, tick,
                        logs_slot=None):
        """CreateDeadfallAction.start + startLogsTrap. Gate is the
        deadfall's own level 23 (Zenyte's shared helper wrongly
        checks PITFALL's 31)."""
        from content.skills.hunter import hunter_defs as hd
        from api.stats.stats import STAT_HUNTER
        df = self._deadfall
        if getattr(session, "_hunter_build", None) is not None:
            return              # a build is already mid-flight
        if (x, z, lvl) in self._at:
            return
        level = session.stats[STAT_HUNTER][0]
        if level < hd.DEADFALL_LEVEL:
            _mes(session, hd.MSG_LEVEL_FMT.format(
                level=hd.DEADFALL_LEVEL))
            return
        if self._has_max_traps(session, level):
            return
        if self._has_deadfall(session):
            _mes(session, hd.MSG_ONE_DEADFALL)
            return

        inv = _get_inv(session)
        if inv_count(inv, self._knife_id) < 1:
            _mes(session, hd.MSG_NEED_LOGS)
            return
        if logs_slot is None or not (0 <= logs_slot < len(inv)) \
                or inv[logs_slot] is None \
                or inv[logs_slot][0] not in self._log_ids:
            logs_slot = None
            for i, entry in enumerate(inv):
                if entry is not None and entry[0] in self._log_ids:
                    logs_slot = i
                    break
        if logs_slot is None:
            _mes(session, hd.MSG_NEED_LOGS)
            return

        lw = self.server.loc_world
        shape, angle = lw.live_loc_is(x, z, lvl, df.boulder_id)
        if shape is None:
            return                  # raced by another builder

        log_id, count = inv[logs_slot]
        inv[logs_slot] = ((log_id, count - 1) if count > 1 else None)
        inv_send(session, inv)

        self._clear_tasks(session)
        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        _play_player_anim(session, session.combat, 5212, prio=0)
        _synth_sound(session, hd.DEADFALL_SETUP_SYNTH)
        _mes(session, hd.MSG_BEGIN_BUILD)
        session.player_info_state.set_face_square(x, z)

        session._hunter_build = _BuildTask(
            "deadfall", df, x, z, lvl, shape, angle,
            done_tick=tick + hd.DEADFALL_SETUP_TICKS,
            refund=((log_id, 1),))

    def _finish_deadfall(self, session, bt):
        df = bt.kind
        lw = self.server.loc_world
        shape, angle = lw.live_loc_is(bt.x, bt.z, bt.level,
                                      df.boulder_id)
        if shape is None or (bt.x, bt.z, bt.level) in self._at:
            inv_add_or_drop(session, self.server, bt.refund)
            return
        lw.swap_loc(bt.x, bt.z, bt.level, df.boulder_id, shape,
                    angle, df.built_id)
        trap = _Trap(getattr(session, "username", ""), "deadfall",
                     df, bt.x, bt.z, bt.level, shape, angle,
                     placed=[(bt.x, bt.z, df.built_id)],
                     tiles=((bt.x, bt.z),))
        self._index_trap(trap)

    def _op_net_set(self, session=None, info=None, tick=None, **_):
        if info is None:
            return
        nk = self._net_by_young.get(info.get("id"))
        if nk is None:
            return
        self._begin_net(session, nk, info["x"], info["z"],
                        session.cur_level, tick, quiet=True)

    def _op_net_set_u(self, session=None, info=None, tick=None, **_):
        """Rope or small fishing net used on a young sapling."""
        from content.skills.hunter.hunter_defs import (
            MSG_NOTHING_INTERESTING)
        if info is None:
            return
        nk = self._net_by_young.get(info.get("id"))
        if nk is None:
            return
        used = info.get("obj")
        if inv_count(_get_inv(session), used) < 1:
            return
        if used not in (self._rope_id, self._netitem_id):
            _mes(session, MSG_NOTHING_INTERESTING)
            return
        self._begin_net(session, nk, info["x"], info["z"],
                        session.cur_level, tick, quiet=False)

    def _begin_net(self, session, nk, x, z, lvl, tick, quiet):
        """CreateNetTrapAction.start: rope + net consumed, sapling
        bends (loc anim 5266), 1-tick build."""
        from content.skills.hunter import hunter_defs as hd
        from api.stats.stats import STAT_HUNTER
        if getattr(session, "_hunter_build", None) is not None:
            return              # a build is already mid-flight
        if (x, z, lvl) in self._at:
            return
        inv = _get_inv(session)
        if (inv_count(inv, self._rope_id) < 1
                or inv_count(inv, self._netitem_id) < 1):
            _mes(session, hd.MSG_NEED_NET)
            return
        level = session.stats[STAT_HUNTER][0]
        if level < nk.d.level:
            _mes(session, hd.MSG_LEVEL_FMT.format(level=nk.d.level))
            return
        if self._has_max_traps(session, level):
            return

        lw = self.server.loc_world
        shape, angle = lw.live_loc_is(x, z, lvl, nk.young_id)
        if shape is None:
            if not quiet:
                _mes(session, hd.MSG_TREE_USED)
            return

        inv_remove(inv, self._rope_id, 1)
        inv_remove(inv, self._netitem_id, 1)
        inv_send(session, inv)

        self._clear_tasks(session)
        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        from engine.game.loc_world import _send_loc_anim_to
        _play_player_anim(session, session.combat, hd.ANIM_NET_LAY,
                          prio=0)
        _send_loc_anim_to(session, x, z, lvl, shape, angle,
                          hd.LOC_ANIM_SAPLING_BEND)
        _synth_sound(session, hd.NET_SETUP_SYNTH)
        session.player_info_state.set_face_square(x, z)

        session._hunter_build = _BuildTask(
            "net", nk, x, z, lvl, shape, angle,
            done_tick=tick + hd.NET_SETUP_TICKS,
            refund=((self._rope_id, 1), (self._netitem_id, 1)))

    def _finish_net(self, session, bt, tick):
        from content.skills.hunter.hunter_defs import NET_TILE_OFFSET
        nk = bt.kind
        lw = self.server.loc_world
        shape, angle = lw.live_loc_is(bt.x, bt.z, bt.level,
                                      nk.young_id)
        if shape is None or (bt.x, bt.z, bt.level) in self._at:
            inv_add_or_drop(session, self.server, bt.refund)
            return
        dx, dz = NET_TILE_OFFSET.get(angle, (0, 1))
        nx, nz = bt.x + dx, bt.z + dz

        # Zenyte removes a portable trap already sitting on the net
        # tile (CreateNetTrapAction existingPossibleTrap) via its
        # fall-over runnable.
        existing = self._at.get((nx, nz, bt.level))
        if existing is not None:
            if existing.style == "portable":
                owner_session = (session if existing.owner ==
                                 getattr(session, "username", "")
                                 else None)
                self._fall_over(owner_session, existing)
                self._prune_owner(existing.owner)
            else:
                inv_add_or_drop(session, self.server, bt.refund)
                return

        lw.remove_loc(bt.x, bt.z, bt.level, nk.young_id, shape,
                      angle)
        lw.place_loc(bt.x, bt.z, bt.level, nk.bent_id, shape, angle)
        lw.place_loc(nx, nz, bt.level, nk.net_id, shape, angle)

        trap = _Trap(getattr(session, "username", ""), "net", nk,
                     bt.x, bt.z, bt.level, shape, angle,
                     placed=[(bt.x, bt.z, nk.bent_id),
                             (nx, nz, nk.net_id)],
                     tiles=((bt.x, bt.z), (nx, nz)),
                     net_tile=(nx, nz))
        self._index_trap(trap)

        # Moving off of the net tile is done a tick later (Zenyte
        # schedules the same check).
        if (session.cur_x, session.cur_z) == (nx, nz):
            self._walk_away(session, nx, nz, bt.level)

    # ── the owner tick ───────────────────────────────────────────

    def _tick(self, session=None, tick=None, **_):
        # 1. pending portable lay
        task = getattr(session, "_hunter_lay", None)
        if task is not None:
            if (session.cur_x, session.cur_z) != task.stand:
                session._hunter_lay = None      # moved — abandon;
                                                # the floor item stays
            elif tick >= task.done_tick:
                session._hunter_lay = None
                self._finish_lay(session, task)

        # 2. pending anchored build (not movement-cancellable)
        bt = getattr(session, "_hunter_build", None)
        if bt is not None and tick >= bt.done_tick:
            session._hunter_build = None
            if bt.style == "deadfall":
                self._finish_deadfall(session, bt)
            elif bt.style == "pitfall":
                self._finish_pitfall(session, bt)
            else:
                self._finish_net(session, bt, tick)

        # 2b. teased-beast pit pursuit
        if getattr(session, "_hunter_pursuit", None) is not None:
            self._process_pursuit(session, tick)

        # 3. pending Reset relay
        relay = getattr(session, "_hunter_relay", None)
        if relay is not None:
            style, kref, x, z, lvl, due, stand = relay
            if (session.cur_x, session.cur_z) != stand:
                session._hunter_relay = None
            elif tick >= due:
                session._hunter_relay = None
                if style == "portable":
                    self._begin_lay(session, kref, target=(x, z))
                else:
                    self._begin_net(session, kref, x, z, lvl, tick,
                                    quiet=True)

        # 4. this player's traps
        traps = self._by_owner.get(getattr(session, "username", ""))
        if not traps:
            return
        removed = False
        for trap in list(traps):
            if trap.state == "removed":
                removed = True
                continue
            self._process_trap(session, trap, tick)
            removed = removed or trap.state == "removed"
        if removed:
            traps[:] = [t for t in traps if t.state != "removed"]

    def _process_trap(self, session, trap, tick):
        """Hunter.process() + HunterTrap.process(): run this tick's
        consumers, then advance the counter (getAndIncrement)."""
        from content.skills.hunter import hunter_defs as hd
        t = trap.ticks
        trap.ticks += 1

        # Consumers run in EVERY state (Zenyte lets them race a
        # pending dismantle payout; the payout's removed-guard keeps
        # the race dupe-free). Skipping them while "dismantling"
        # would make an abandoned dismantle immortal.
        if trap.style == "pitfall":
            # Single Zenyte consumer at 3 minutes; a catch resets
            # the counter. Fires regardless of state (the 5-tick
            # PROCESSING race is Zenyte's own — the pursuit guards
            # on a removed trap). Pits never ambient-engage, so the
            # engagement branches below are skipped entirely.
            if t == hd.PIT_LIFETIME_TICKS:
                self._pit_collapse(session, trap)
            return
        if trap.style == "net":
            if t in (hd.LIFETIME_TICKS, hd.DECAY_TICKS,
                     hd.NET_DECAY_TICKS):
                self._fall_over(session, trap)
                return
            if (t == hd.NET_FINALIZE_TICKS
                    and trap.state == "collapsed"
                    and trap.placed
                    and trap.placed[0][2] == self._net_failing_id):
                # finalizeNetTrapFailure: failing → failed loc.
                ax, az = trap.placed[0][0], trap.placed[0][1]
                self._swap_placed(trap,
                                  [(ax, az, self._net_failed_id)])
        else:
            if t in (hd.LIFETIME_TICKS, hd.DECAY_TICKS):
                self._fall_over(session, trap)
                return

        if trap.state == "active":
            if t > hd.FRESH_TICKS:
                self._try_engage(session, trap, tick)
        elif trap.state == "processing":
            self._process_engagement(session, trap, tick)

    def _fall_over(self, session, trap):
        """The timeout/decay consumer, style-switched. `session` may
        be None (another player's trap torn down in passing) — the
        message and packet sends are skipped, the registry drop
        still happens."""
        from content.skills.hunter import hunter_defs as hd
        from engine.game.ground_obj import get_ground_objs
        style = trap.style
        kind = trap.kind
        tx, tz, lvl = trap.x, trap.z, trap.level
        net_tile = trap.net_tile
        self._remove_trap(trap)
        registry = get_ground_objs()
        if style == "portable":
            registry.spawn_and_send(
                session, kind.item_id, 1, tx, tz, level=lvl,
                receiver=trap.owner,
                despawn_ticks=hd.FLOOR_ITEM_TICKS,
                tick=self.server.tick)
            if session is not None:
                _mes(session, hd.MSG_FALLEN_FMT.format(
                    name=kind.name))
        elif style == "deadfall":
            if session is not None:
                _mes(session, hd.MSG_DEADFALL_COLLAPSED)
        else:                       # net — rope + net at the net tile
            nx, nz = net_tile
            for obj_id in (self._rope_id, self._netitem_id):
                registry.spawn_and_send(
                    session, obj_id, 1, nx, nz, level=lvl,
                    receiver=trap.owner,
                    despawn_ticks=hd.FLOOR_ITEM_TICKS,
                    tick=self.server.tick)
            if session is not None:
                _mes(session, hd.MSG_NET_COLLAPSED)

    # ── prey AI (trap-side inversion of HunterNPC.checkTraps) ────

    def _try_engage(self, session, trap, tick):
        from content.skills.hunter.hunter_defs import (
            SEEK_DISTANCE, ENGAGE_DENOM)
        from api.stats.stats import STAT_HUNTER
        nw = self.server.npc_world
        level = session.stats[STAT_HUNTER][0]
        sx, sz = trap.scan_tile
        for npc in nw.npcs_in_range(sx, sz, trap.level,
                                    SEEK_DISTANCE):
            prey = self._candidate(trap, npc)
            if prey is None:
                continue
            if npc.dead or npc.index in self._engaged:
                continue
            if npc.target_index is not None:
                continue            # busy fighting someone
            if level < prey.d.level:
                continue            # isPotentialTarget level gate
            if self.rng.randrange(ENGAGE_DENOM) != 0:
                continue            # Utils.random(6) != 0
            success = (self.rng.random()
                       < self._success_p(level, prey.d.level,
                                         prey.d.never_fail,
                                         prey.d.rate))
            trap.state = "processing"
            trap.engagement = {"npc": npc.index, "prey": prey,
                               "success": success, "phase": "walk",
                               "start": tick, "blocked": 0,
                               "despawned": False}
            self._engaged[npc.index] = trap
            return                  # one prey per trap

    def _candidate(self, trap, npc):
        """The prey record if this NPC can respond to this trap."""
        if trap.style == "net":
            return trap.kind if npc.type_id == trap.kind.npc_id \
                else None
        rp = self._prey_by_npc.get(npc.type_id)
        if rp is None:
            return None
        if trap.style == "deadfall":
            return rp if rp.d.trap == "deadfall" else None
        return rp if rp.d.trap == trap.kind.d.key else None

    @staticmethod
    def _success_p(level, req, never_fail, rate):
        """HunterNPC.successProbability — linear from rate/255 at
        the requirement to 1.0 at the never-fail level. Below the
        requirement the roll ALWAYS fails (Zenyte's success()
        returns false outright) — portable/deadfall/net prey are
        level-gated at engagement so never hit this, but pitfall
        beasts roll without an approach gate."""
        if level < req:
            return 0.0
        base = rate / 255.0
        span = never_fail - req
        if span <= 0:
            return 1.0
        per = (1.0 - base) / span
        return min(1.0, base + max(0, level - req) * per)

    def _process_engagement(self, session, trap, tick):
        from content.skills.hunter import hunter_defs as hd
        eng = trap.engagement
        nw = self.server.npc_world
        npc = nw.get(eng["npc"]) if eng else None
        if (npc is None or npc.dead) and not eng.get("despawned"):
            self._clear_engagement(trap)
            trap.state = "active"
            return
        if npc is not None and not eng.get("despawned"):
            npc.last_targeted_tick = tick   # hold the wander loop off

        if eng["phase"] == "walk":
            if tick - eng["start"] > hd.ENGAGE_TIMEOUT_TICKS:
                self._clear_engagement(trap)
                trap.state = "active"
                return
            if self._at_target(npc, trap):
                self._dive(trap, npc, eng)
                return
            if not self._step_toward(npc, trap):
                eng["blocked"] += 1
                if eng["blocked"] >= hd.ENGAGE_BLOCK_LIMIT:
                    self._clear_engagement(trap)
                    trap.state = "active"
            else:
                eng["blocked"] = 0
            return

        if eng["phase"] == "animated":
            self._resolve_dive(session, trap, npc, eng)
            return

        if eng["phase"] == "interacted":
            # setTrapCheckable → postCollapse: trapping → full.
            prey = eng["prey"]
            full_id = prey.full_id
            ax, az = (trap.collapse_anchor if trap.style == "net"
                      else (trap.x, trap.z))
            self._swap_placed(trap, [(ax, az, full_id)])
            trap.ticks = hd.EVENT_TICKS
            trap.engagement = None

    def _at_target(self, npc, trap):
        tx, tz = trap.scan_tile
        dx = npc.cur_x - tx
        dz = npc.cur_z - tz
        if trap.style == "deadfall" or (trap.style == "portable"
                                        and trap.kind.d.box_style):
            return max(abs(dx), abs(dz)) <= 1
        return dx == 0 and dz == 0

    def _dive(self, trap, npc, eng):
        """Arrival tick: the species' dive/land behaviour."""
        from content.skills.hunter import hunter_defs as hd
        prey = eng["prey"]
        if trap.style == "net":
            # NetTrapHunterNPC.walkOnNet: no animation; on success
            # the salamander vanishes as it touches the net.
            if eng["success"]:
                trap.prey = prey
                self._engaged.pop(npc.index, None)
                self.server.npc_world.despawn(
                    npc, hd.PREY_RESPAWN_TICKS)
                eng["despawned"] = True
        elif trap.style == "deadfall":
            npc.anim_id = (hd.ANIM_KEBBIT_DIVE if eng["success"]
                           else hd.ANIM_KEBBIT_RETREAT)
            npc.anim_delay = 0
        else:                       # portable
            if trap.kind.d.box_style:
                anim = (prey.d.success_anim if eng["success"]
                        else prey.d.fail_anim)
            else:
                anim = hd.ANIM_BIRD_LAND
            npc.anim_id = anim
            npc.anim_delay = 0
        eng["phase"] = "animated"

    def _resolve_dive(self, session, trap, npc, eng):
        """One tick after the dive: collapseOrDie — swap the trap
        loc, kill or free the prey. The trap-snap sound plays on
        both outcomes (Zenyte plays it outside the success branch);
        the creature sound on success only."""
        from content.skills.hunter import hunter_defs as hd
        from api.player_output.output import _synth_sound
        nw = self.server.npc_world
        prey = eng["prey"]
        success = eng["success"]
        style = trap.style
        catch, death = self._style_sounds(trap)
        _synth_sound(session, catch)

        if success:
            if style == "portable":
                trapping = self._trapping_id(npc, trap, prey)
                self._swap_placed(trap,
                                  [(trap.x, trap.z, trapping)])
                nw.despawn(npc, hd.PREY_RESPAWN_TICKS)
                self._engaged.pop(npc.index, None)
                trap.prey = prey
            elif style == "deadfall":
                falling = self._falling_id(npc, trap, prey)
                self._swap_placed(trap,
                                  [(trap.x, trap.z, falling)])
                nw.despawn(npc, hd.PREY_RESPAWN_TICKS)
                self._engaged.pop(npc.index, None)
                trap.prey = prey
            else:                   # net — prey vanished at the dive
                ax, az = trap.collapse_anchor
                self._swap_placed(trap,
                                  [(ax, az, prey.catching_id)])
            _synth_sound(session, death)
            trap.state = "collapsed"
            trap.ticks = hd.EVENT_TICKS
            eng["phase"] = "interacted"
            return

        # ── failure ──────────────────────────────────────────────
        if style == "portable":
            self._swap_placed(trap, [(trap.x, trap.z,
                                      trap.kind.broken_id)])
            trap.state = "collapsed"
            trap.ticks = hd.EVENT_TICKS
            self._clear_engagement(trap, flee=True)
        elif style == "deadfall":
            # The collapsed id IS the map boulder — remove outright
            # (visually identical to Zenyte's 60s empty-collapsed
            # lingering, without the re-set collision it invites).
            self._clear_engagement(trap)
            self._remove_trap(trap)
        else:                       # net — failNetTrap chain
            ax, az = trap.collapse_anchor
            self._swap_placed(trap, [(ax, az, self._net_failing_id)])
            trap.state = "collapsed"
            trap.ticks = hd.NET_FAIL_TICKS
            self._clear_engagement(trap)

    def _trapping_id(self, npc, trap, rp):
        """BoxTrapHunterNPC.collapseOrFallIn's directional pick over
        the (n, e, s, w) array; birds have a single variant."""
        ids = rp.trapping_ids
        if len(ids) == 1:
            return ids[0]
        if npc.cur_z < trap.z:
            return ids[0]           # approaching from the south → _n
        if npc.cur_z > trap.z:
            return ids[2]           # from the north → _s
        if npc.cur_x > trap.x:
            return ids[3]           # from the east → _w
        return ids[1]               # from the west (or on top) → _e

    def _falling_id(self, npc, trap, rp):
        """DeadfallHunterNPC.calculateFallingTrapId: the boulder
        falls with the kebbit sticking out of whichever side it
        approached from — (plain, mirrored) picked by the boulder's
        rotation + the prey's side of the anchor."""
        ids = rp.trapping_ids       # (plain, _m)
        rot = trap.angle
        if rot == 0:
            return ids[0] if npc.cur_z > trap.z else ids[1]
        if rot == 2:
            return ids[0] if npc.cur_z < trap.z else ids[1]
        if rot == 1:
            return ids[0] if npc.cur_x > trap.x else ids[1]
        return ids[0] if npc.cur_x < trap.x else ids[1]

    def _step_toward(self, npc, trap):
        """One greedy validated step toward the scan tile."""
        from engine.game.step_validator import can_travel
        collision = self.server.loc_world.collision
        nw = self.server.npc_world
        tx, tz = trap.scan_tile
        dx = (tx > npc.cur_x) - (tx < npc.cur_x)
        dz = (tz > npc.cur_z) - (tz < npc.cur_z)
        for sx, sz in ((dx, dz), (dx, 0), (0, dz)):
            if sx == 0 and sz == 0:
                continue
            if can_travel(collision, npc.level, npc.cur_x, npc.cur_z,
                          sx, sz, size=npc.size):
                nw.step_npc(npc, sx, sz)
                return True
        return False

    def _clear_engagement(self, trap, flee=False):
        from content.skills.hunter.hunter_defs import ANIM_BIRD_RISE
        eng = trap.engagement
        if eng is None:
            return
        self._engaged.pop(eng["npc"], None)
        if (flee and trap.style == "portable"
                and not trap.kind.d.box_style):
            npc = self.server.npc_world.get(eng["npc"])
            if npc is not None and not npc.dead:
                npc.anim_id = ANIM_BIRD_RISE
                npc.anim_delay = 0
        trap.engagement = None

    # ── pitfalls (Phase 3) ───────────────────────────────────────

    def _find_pit(self, session, info):
        """The clicking player's OWN trap on this pit — ownership is
        implicit (per-player varbits; you cannot see anyone
        else's covered pit)."""
        if info is None:
            return None
        return self._pits.get((info["x"], info["z"],
                               session.cur_level,
                               getattr(session, "username", "")))

    def _send_pit_varbit(self, session, trap, value):
        session.varps.set_varbit(trap.kind.varbit_id, value)

    def _op_pit_trap(self, session=None, info=None, tick=None, **_):
        if info is None:
            return
        pit = self._pit_by_base.get(info.get("base_id",
                                             info.get("id")))
        if pit is None:
            return
        self._begin_pitfall(session, pit, info["x"], info["z"],
                            session.cur_level, tick)

    def _op_pit_trap_u(self, session=None, info=None, tick=None,
                       **_):
        """Knife or any logs on an uncovered pit. Any other item:
        the claimed loc suppresses the engine default."""
        from content.skills.hunter.hunter_defs import (
            MSG_NOTHING_INTERESTING)
        if info is None:
            return
        pit = self._pit_by_base.get(info.get("base_id",
                                             info.get("id")))
        if pit is None:
            return
        used = info.get("obj")
        if inv_count(_get_inv(session), used) < 1:
            return
        if used != self._knife_id and used not in self._log_ids:
            _mes(session, MSG_NOTHING_INTERESTING)
            return
        slot = None
        if used in self._log_ids:
            inv = _get_inv(session)
            for i, entry in enumerate(inv):
                if entry is not None and entry[0] == used:
                    slot = i
                    break
        self._begin_pitfall(session, pit, info["x"], info["z"],
                            session.cur_level, tick, logs_slot=slot)

    def _begin_pitfall(self, session, pit, x, z, lvl, tick,
                       logs_slot=None):
        """CreatePitfallAction.start + startLogsTrap: level 31,
        knife + any logs, the global trap cap. The per-player varbit
        already guarantees THIS player has no trap on THIS pit (op3
        only resolves at value 0)."""
        from content.skills.hunter import hunter_defs as hd
        from api.stats.stats import STAT_HUNTER
        if getattr(session, "_hunter_build", None) is not None:
            return
        if ((x, z, lvl, getattr(session, "username", ""))
                in self._pits):
            return
        level = session.stats[STAT_HUNTER][0]
        if level < hd.PITFALL_LEVEL:
            _mes(session, hd.MSG_LEVEL_FMT.format(
                level=hd.PITFALL_LEVEL))
            return
        if self._has_max_traps(session, level):
            return
        inv = _get_inv(session)
        if inv_count(inv, self._knife_id) < 1:
            _mes(session, hd.MSG_NEED_LOGS)
            return
        if logs_slot is None or not (0 <= logs_slot < len(inv)) \
                or inv[logs_slot] is None \
                or inv[logs_slot][0] not in self._log_ids:
            logs_slot = None
            for i, entry in enumerate(inv):
                if entry is not None and entry[0] in self._log_ids:
                    logs_slot = i
                    break
        if logs_slot is None:
            _mes(session, hd.MSG_NEED_LOGS)
            return

        shape, angle = self.server.loc_world.live_loc_is(
            x, z, lvl, pit.base_id)
        if shape is None:
            return                  # not the live map loc (odd)

        log_id, count = inv[logs_slot]
        inv[logs_slot] = ((log_id, count - 1) if count > 1 else None)
        inv_send(session, inv)

        self._clear_tasks(session)
        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        _play_player_anim(session, session.combat, 5212, prio=0)
        _synth_sound(session, hd.PIT_SETUP_SYNTH)
        _mes(session, hd.MSG_BEGIN_BUILD)
        session.player_info_state.set_face_square(x, z)

        session._hunter_build = _BuildTask(
            "pitfall", pit, x, z, lvl, shape, angle,
            done_tick=tick + hd.PIT_SETUP_TICKS,
            refund=((log_id, 1),))

    def _finish_pitfall(self, session, bt):
        from content.skills.hunter.hunter_defs import VB_PIT_SET
        owner = getattr(session, "username", "")
        if (bt.x, bt.z, bt.level, owner) in self._pits:
            inv_add_or_drop(session, self.server, bt.refund)
            return
        trap = _Trap(owner, "pitfall", bt.kind, bt.x, bt.z,
                     bt.level, bt.shape, bt.angle, placed=[],
                     tiles=())
        self._by_owner.setdefault(owner, []).append(trap)
        self._pits[(bt.x, bt.z, bt.level, owner)] = trap
        self._send_pit_varbit(session, trap, VB_PIT_SET)

    @staticmethod
    def _travel_dir(angle, ax, az, px, pz):
        """The perpendicular travel direction across the pit from
        position (px, pz) — Zenyte's shared (rot & 1) expression."""
        if (angle & 1) == 0:
            return "S" if pz > az else "N"
        return "W" if px > ax else "E"

    def _op_pit_jump(self, session=None, info=None, tick=None, **_):
        """PitfallObject.jump: anim 3067, sound, ±3 tiles across via
        the queued telejump, then the teased beast follows one tick
        later."""
        from content.skills.hunter import hunter_defs as hd
        trap = self._find_pit(session, info)
        if trap is None or trap.state == "removed":
            return
        d = self._travel_dir(trap.angle, trap.x, trap.z,
                             session.cur_x, session.cur_z)
        n = hd.PLAYER_JUMP_TILES
        dx, dz = {"N": (0, n), "S": (0, -n),
                  "E": (n, 0), "W": (-n, 0)}[d]
        dest = (session.cur_x + dx, session.cur_z + dz)
        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        _play_player_anim(session, session.combat,
                          hd.ANIM_PLAYER_JUMP, prio=0)
        _synth_sound(session, hd.PIT_JUMP_SYNTH)
        session.player_info_state.set_face_square(dest[0], dest[1])
        session.combat.action_delay = tick + 3

        from engine.game.player_queue import queue_action
        from engine.game.movement import telejump

        def _land(s):
            telejump(s, dest[0], dest[1], trap.level)

        def _chase(s):
            self._beast_follow(s, trap)

        queue_action(session, delay=1, callback=_land)
        queue_action(session, delay=1, callback=_chase)

    def _op_tease(self, session=None, info=None, tick=None, **_):
        """PitfallNPC.tease: teasing stick required; the beast
        force-targets the player in real combat until a pit is
        jumped."""
        from content.skills.hunter import hunter_defs as hd
        if info is None:
            return
        nw = self.server.npc_world
        npc = info.get("npc")
        if npc is None or npc.dead:
            return
        rp = self._pitprey_by_npc.get(npc.type_id)
        if rp is None:
            return
        if inv_count(_get_inv(session), self._stick_id) < 1:
            _mes(session, hd.MSG_NEED_TEASING_FMT.format(
                name=rp.name))
            return
        # Re-teasing: release the previous beast.
        old = getattr(session, "_hunter_teased", None)
        if old is not None and old != npc.index:
            prev = nw.get(old)
            if prev is not None and prev.target_index == \
                    session.player_index:
                prev.target_index = None
        from api.player_output.output import (_play_player_anim,
                                              _synth_sound)
        _play_player_anim(session, session.combat,
                          hd.ANIM_PLAYER_TEASE, prio=0)
        npc.anim_id = hd.ANIM_BEAST_TEASE
        npc.anim_delay = 0
        _synth_sound(session, hd.PIT_TEASE_SYNTH)
        session._hunter_teased = npc.index
        npc.target_index = session.player_index
        session.combat.action_delay = tick + hd.PIT_TEASE_DELAY_TICKS

    def _beast_follow(self, session, trap):
        """PitfallHunterNPC.follow: route the teased beast to the
        pit edge on ITS side; the catch rolls on arrival."""
        from content.skills.hunter import hunter_defs as hd
        if trap.state == "removed":
            return
        if getattr(session, "_hunter_pursuit", None) is not None:
            return
        idx = getattr(session, "_hunter_teased", None)
        if idx is None:
            return
        npc = self.server.npc_world.get(idx)
        if npc is None or npc.dead:
            session._hunter_teased = None
            return
        ax, az = trap.x, trap.z
        if (trap.angle & 1) == 1:               # E/W axis
            if npc.cur_x + 1 < ax:
                edge = (ax - 2, az)
            elif npc.cur_x > ax + 1:
                edge = (ax + 2, az)
            else:
                return
        else:                                   # N/S axis
            if npc.cur_z - 1 < az:
                edge = (ax, az - 2)
            elif npc.cur_z + 1 > az:
                edge = (ax, az + 2)
            else:
                return
        if max(abs(npc.cur_x - edge[0]),
               abs(npc.cur_z - edge[1])) > hd.MAX_FOLLOW_DISTANCE:
            return
        if self._beast_last_pit.get(npc.index) == (ax, az):
            _mes(session, hd.MSG_SAME_PIT_FMT.format(
                name=self._pitprey_by_npc[npc.type_id].name
                .split()[-1]))
            return
        npc.target_index = None                 # combat.reset()
        session._hunter_pursuit = {
            "npc": npc.index, "trap": trap, "phase": "approach",
            "edge": edge, "t0": self.server.tick, "dir": None}

    def _process_pursuit(self, session, tick):
        from content.skills.hunter import hunter_defs as hd
        from api.player_output.output import _synth_sound
        pur = session._hunter_pursuit
        trap = pur["trap"]
        nw = self.server.npc_world
        npc = nw.get(pur["npc"])
        rp = trap.kind.prey

        def _abort(retarget=True):
            session._hunter_pursuit = None
            if retarget and npc is not None and not npc.dead:
                npc.target_index = session.player_index

        if npc is None or npc.dead:
            _abort(retarget=False)
            return
        if trap.state == "removed" and pur["phase"] in ("approach",):
            _abort()
            return
        npc.last_targeted_tick = tick

        phase = pur["phase"]
        if phase == "approach":
            if tick - pur["t0"] > hd.ENGAGE_TIMEOUT_TICKS:
                _abort()
                return
            ex, ez = pur["edge"]
            if (npc.cur_x, npc.cur_z) == (ex, ez):
                from api.stats.stats import STAT_HUNTER
                level = session.stats[STAT_HUNTER][0]
                p = self._success_p(level, rp.d.level,
                                    rp.d.never_fail, rp.d.rate)
                d = self._travel_dir(trap.angle, trap.x, trap.z,
                                     ex, ez)
                pur["dir"] = d
                pur["t0"] = tick
                if trap.state != "removed" \
                        and self.rng.random() < p:
                    pur["phase"] = "falling"
                    trap.state = "processing"
                else:
                    pur["phase"] = "leaping"
                    self._beast_leap_start(session, npc, rp, d)
                return
            # greedy validated walk toward the edge
            dx = (ex > npc.cur_x) - (ex < npc.cur_x)
            dz = (ez > npc.cur_z) - (ez < npc.cur_z)
            from engine.game.step_validator import can_travel
            collision = self.server.loc_world.collision
            for sx, sz in ((dx, dz), (dx, 0), (0, dz)):
                if sx == 0 and sz == 0:
                    continue
                if can_travel(collision, npc.level, npc.cur_x,
                              npc.cur_z, sx, sz, size=npc.size):
                    nw.step_npc(npc, sx, sz)
                    return
            return

        if phase == "falling":
            dt = tick - pur["t0"]
            if dt <= 1:
                # forced step(s) onto the pit (clip bypassed).
                dx = (trap.x > npc.cur_x) - (trap.x < npc.cur_x)
                dz = (trap.z > npc.cur_z) - (trap.z < npc.cur_z)
                if dx or dz:
                    nw.step_npc(npc, dx, dz)
                return
            if dt == 2:
                _synth_sound(session, hd.PIT_CATCH_SYNTH)
                npc.anim_id = hd.ANIM_BEAST_DIE
                npc.anim_delay = 0
                return
            if dt >= 4:
                _synth_sound(session, hd.PIT_GROWL_SYNTH)
                nw.despawn(npc, hd.BEAST_RESPAWN_TICKS)
                self._beast_last_pit.pop(npc.index, None)
                session._hunter_teased = None
                session._hunter_pursuit = None
                if trap.state != "removed":
                    d = pur["dir"]
                    nw_val = 3 if trap.angle in (1, 2) else 4
                    se_val = 7 - nw_val
                    self._send_pit_varbit(
                        session, trap,
                        nw_val if d in ("N", "W") else se_val)
                    trap.prey = rp
                    trap.state = "active"
                    trap.ticks = 0
            return

        if phase == "leaping":
            dt = tick - pur["t0"]
            if dt <= 1:
                # two forced tiles per tick for two ticks — the
                # 4-tile crossing under the projectiles.
                d = pur["dir"]
                sx, sz = {"N": (0, 1), "S": (0, -1),
                          "E": (1, 0), "W": (-1, 0)}[d]
                for _step in range(2):
                    nw.step_npc(npc, sx, sz)
                return
            if dt >= 3:
                self._beast_last_pit[npc.index] = (trap.x, trap.z)
                session._hunter_pursuit = None
                if trap.state == "processing":
                    trap.state = "active"
                npc.target_index = session.player_index
            return

    def _beast_leap_start(self, session, npc, rp, d):
        """PitfallHunterNPC.jumpOver visuals: leap anim + the paired
        species projectiles arcing across (the real NPC is stepped
        underneath — NPCs cannot exactmove)."""
        from content.skills.hunter import hunter_defs as hd
        from api.player_output.output import _send_proj_anim
        n = hd.BEAST_LEAP_TILES
        dx, dz = {"N": (0, n), "S": (0, -n),
                  "E": (n, 0), "W": (-n, 0)}[d]
        sx, sz = npc.cur_x, npc.cur_z
        ex, ez = sx + dx, sz + dz
        npc.anim_id = hd.ANIM_BEAST_LEAP
        npc.anim_delay = 0
        first = rp.d.proj_right if d in ("E", "N") else rp.d.proj_left
        second = rp.d.proj_left if d in ("E", "N") else rp.d.proj_right
        y1 = 1 if d in ("E", "W") else 0    # main offset (Zenyte)
        y2 = 1 if d in ("N", "S") else 0    # second offset
        cfg = (0, 0, 0, 16, 0, 128, 0)
        end_time = 75
        _send_proj_anim(session, first, cfg, end_time, 0,
                        sx, sz + y1, 0, ex, ez + y1, npc.level)
        _send_proj_anim(session, second, cfg, end_time, 0,
                        sx + 1, sz + y2, 0, ex + 1, ez + y2,
                        npc.level)

    def _op_pit_dismantle(self, session=None, info=None, tick=None,
                          interaction=None, **_):
        """DismantlePitfallAction: anim, 2-tick delay, then big
        bones + exactly ONE fur (50/50 perfect/shabby) if caught.
        Doubles as the pit's Check."""
        from content.skills.hunter import hunter_defs as hd
        trap = self._find_pit(session, info)
        if trap is None or trap.state == "removed":
            return
        st = session.combat
        if st.action_delay < tick:
            if trap.prey is not None:
                # bones + one fur — both non-stackable.
                if _get_inv(session).free_space() < 2:
                    _mes(session, hd.MSG_NO_SPACE_FMT.format(
                        count=2, s="s"))
                    return
            from api.player_output.output import _play_player_anim
            _play_player_anim(session, session.combat, 5212, prio=0)
            session.player_info_state.set_face_square(trap.x, trap.z)
            st.action_delay = tick + hd.CHECK_DELAY_TICKS
            if interaction is not None:
                interaction.keep_alive()
            return
        if st.action_delay > tick:
            if interaction is not None:
                interaction.keep_alive()
            return
        if trap.state in ("processing", "removed"):
            return                  # Zenyte aborts mid-fall
        from api.player_output.output import _synth_sound
        from api.stats.stats import STAT_HUNTER
        from api.skills.skill_xp import stat_advance
        rp = trap.prey
        _mes(session, hd.MSG_DISMANTLE)
        _synth_sound(session, hd.PIT_TAKE_SYNTH)
        if rp is not None:
            fur = self.rng.choice((rp.shabby_id, rp.perfect_id))
            inv_add_or_drop(session, self.server, [(self._big_bones_id, 1), (fur, 1)])
            stat_advance(session, STAT_HUNTER, rp.d.xp)
            try:
                from content.pets.pet import try_skilling_pet
                try_skilling_pet(session, self.server, STAT_HUNTER,
                                 rp.d.key)
            except Exception as e:
                logger.debug(f"hunter pet roll skipped: {e}")
            _mes(session, hd.MSG_CAUGHT_PIT_FMT.format(
                article=_article(rp.name), name=rp.name))
        self._remove_pit(session, trap)

    def _pit_collapse(self, session, trap):
        from content.skills.hunter.hunter_defs import (
            MSG_PIT_COLLAPSED)
        self._remove_pit(session, trap)
        _mes(session, MSG_PIT_COLLAPSED)

    def _remove_pit(self, session, trap):
        from content.skills.hunter.hunter_defs import VB_PIT_EMPTY
        if trap.state == "removed":
            return
        self._send_pit_varbit(session, trap, VB_PIT_EMPTY)
        self._pits.pop((trap.x, trap.z, trap.level, trap.owner),
                       None)
        trap.state = "removed"

    # ── loc ops ──────────────────────────────────────────────────

    def _find_trap(self, session, info):
        if info is None:
            return None
        return self._at.get((info["x"], info["z"],
                             session.cur_level))

    def _op_investigate(self, session=None, info=None, **_):
        from content.skills.hunter.hunter_defs import (
            MSG_INVESTIGATE_SMOKE, MSG_INVESTIGATE_BAIT)
        if info is not None and info.get("id") in \
                self._investigate_two:
            _mes(session, MSG_INVESTIGATE_BAIT)
        _mes(session, MSG_INVESTIGATE_SMOKE)

    def _op_dismantle(self, session=None, info=None, tick=None,
                      interaction=None, **_):
        """DismantlePlacedTrap: anim + message now, style returns 1
        tick later, on armed or broken traps."""
        from content.skills.hunter import hunter_defs as hd
        trap = self._find_trap(session, info)
        if trap is None or trap.state == "removed":
            return
        if trap.owner != getattr(session, "username", ""):
            _mes(session, hd.MSG_NOT_YOURS)
            return
        st = session.combat
        if st.action_delay < tick:
            if trap.state == "processing":
                self._clear_engagement(trap, flee=True)
            trap.state = "dismantling"
            self._player_trap_anim(session, trap)
            session.player_info_state.set_face_square(trap.x, trap.z)
            _mes(session, hd.MSG_DISMANTLE)
            st.action_delay = tick + hd.DISMANTLE_DELAY_TICKS
            if interaction is not None:
                interaction.keep_alive()
            return
        if st.action_delay > tick:
            if interaction is not None:
                interaction.keep_alive()
            return
        from api.player_output.output import _synth_sound
        inv_add_or_drop(session, self.server, self._style_returns(trap))
        _synth_sound(session, self._style_take(trap))
        self._remove_trap(trap)

    def _op_check(self, session=None, info=None, tick=None,
                  interaction=None, **_):
        self._check_impl(session, info, tick, interaction,
                         reset=False)

    def _op_reset(self, session=None, info=None, tick=None,
                  interaction=None, **_):
        self._check_impl(session, info, tick, interaction,
                         reset=True)

    def _check_impl(self, session, info, tick, interaction, reset):
        """CheckPlacedTrap: two-phase (thieving stall shape). Works
        on full traps and — via Reset — the failed box / failed
        net."""
        from content.skills.hunter import hunter_defs as hd
        trap = self._find_trap(session, info)
        if trap is None or trap.state != "collapsed":
            return
        if trap.owner != getattr(session, "username", ""):
            _mes(session, hd.MSG_NOT_YOURS)
            return
        st = session.combat
        if st.action_delay < tick:
            missing = self._slots_missing(session, trap)
            if missing > 0:
                _mes(session, hd.MSG_NO_SPACE_FMT.format(
                    count=missing, s="" if missing == 1 else "s"))
                return
            self._player_trap_anim(session, trap)
            session.player_info_state.set_face_square(trap.x, trap.z)
            st.action_delay = tick + hd.CHECK_DELAY_TICKS
            if interaction is not None:
                interaction.keep_alive()
            return
        if st.action_delay > tick:
            if interaction is not None:
                interaction.keep_alive()
            return

        from api.player_output.output import _synth_sound
        from api.stats.stats import STAT_HUNTER
        from api.skills.skill_xp import stat_advance
        prey = trap.prey
        style = trap.style
        kind = trap.kind
        take = self._style_take(trap)
        tree_x, tree_z, lvl = trap.x, trap.z, trap.level
        self._remove_trap(trap)
        inv_add_or_drop(session, self.server, self._rewards(trap))
        _synth_sound(session, take)
        _mes(session, hd.MSG_DISMANTLE)
        if prey is not None:
            xp, pet_key, name = prey.d.xp, prey.d.key, prey.name
            stat_advance(session, STAT_HUNTER, xp)
            try:
                from content.pets.pet import try_skilling_pet
                try_skilling_pet(session, self.server, STAT_HUNTER,
                                 pet_key)
            except Exception as e:
                logger.debug(f"hunter pet roll skipped: {e}")
            _mes(session, hd.MSG_CAUGHT_FMT.format(
                article=_article(name), name=name))
        if reset:
            if style == "net":
                session._hunter_relay = (
                    "net", kind, tree_x, tree_z, lvl,
                    tick + hd.RESET_RELAY_TICKS,
                    (session.cur_x, session.cur_z))
            elif style == "portable":
                session._hunter_relay = (
                    "portable", kind, tree_x, tree_z, lvl,
                    tick + hd.RESET_RELAY_TICKS,
                    (session.cur_x, session.cur_z))

    def _player_trap_anim(self, session, trap):
        """CheckPlacedTrap/DismantlePlacedTrap: snare + nets use the
        net anim 5207, box + deadfall the small-trap anim 5212."""
        from api.player_output.output import _play_player_anim
        if trap.style == "portable":
            anim = trap.kind.d.player_anim
        elif trap.style == "net":
            anim = 5207
        else:
            anim = 5212
        _play_player_anim(session, session.combat, anim, prio=0)

    # ── style tables ─────────────────────────────────────────────

    def _style_returns(self, trap):
        """Items handed back on check/dismantle: the portable trap
        item; nothing for deadfalls (the logs are spent); rope + net
        for net traps."""
        if trap.style == "portable":
            return ((trap.kind.item_id, 1),)
        if trap.style == "net":
            return ((self._rope_id, 1), (self._netitem_id, 1))
        return ()

    def _style_take(self, trap):
        from content.skills.hunter import hunter_defs as hd
        if trap.style == "portable":
            return trap.kind.d.take_synth
        if trap.style == "net":
            return hd.NET_TAKE_SYNTH
        if trap.style == "pitfall":
            return hd.PIT_TAKE_SYNTH
        return hd.DEADFALL_TAKE_SYNTH

    def _style_sounds(self, trap):
        """(catch, death) synth pair for the dive resolution."""
        from content.skills.hunter import hunter_defs as hd
        if trap.style == "portable":
            return (trap.kind.d.catch_synth, trap.kind.d.death_synth)
        if trap.style == "net":
            return (hd.NET_CATCH_SYNTH, hd.NET_DEATH_SYNTH)
        return (hd.DEADFALL_CATCH_SYNTH, hd.DEADFALL_DEATH_SYNTH)

    # ── teardown ─────────────────────────────────────────────────

    def _swap_placed(self, trap, new_entries):
        """Replace every live loc of this trap with `new_entries`,
        all at the trap's shape/angle. Zone events queue in order,
        preserving del-before-add."""
        lw = self.server.loc_world
        for (px, pz, lid) in trap.placed:
            lw.remove_loc(px, pz, trap.level, lid, trap.shape,
                          trap.angle)
        for (px, pz, lid) in new_entries:
            lw.place_loc(px, pz, trap.level, lid, trap.shape,
                         trap.angle)
        trap.placed = list(new_entries)

    def _remove_trap(self, trap):
        """HunterTrap.remove(): pull the live locs, restore the map
        defaults (boulder / young sapling), unindex, mark removed.
        Owner-list pruning happens in _tick / logout / _prune."""
        if trap.state == "removed":
            return
        if trap.engagement is not None:
            self._clear_engagement(trap)
        lw = self.server.loc_world
        for (px, pz, lid) in trap.placed:
            lw.remove_loc(px, pz, trap.level, lid, trap.shape,
                          trap.angle)
        trap.placed = []
        if trap.style == "deadfall":
            lw.place_loc(trap.x, trap.z, trap.level,
                         trap.kind.boulder_id, trap.shape,
                         trap.angle)
        elif trap.style == "net":
            lw.place_loc(trap.x, trap.z, trap.level,
                         trap.kind.young_id, trap.shape, trap.angle)
        for tile in trap.tiles:
            self._at.pop((tile[0], tile[1], trap.level), None)
        trap.state = "removed"

    def _index_trap(self, trap):
        self._by_owner.setdefault(trap.owner, []).append(trap)
        for tile in trap.tiles:
            self._at[(tile[0], tile[1], trap.level)] = trap

    def _prune_owner(self, owner):
        traps = self._by_owner.get(owner)
        if traps:
            traps[:] = [t for t in traps if t.state != "removed"]

    def _on_logout(self, session=None, **_):
        """Hunter.onLogout: every trap runs its removal runnable —
        teardown, plus the style returns dropped at the trap tiles
        for the owner."""
        from content.skills.hunter.hunter_defs import FLOOR_ITEM_TICKS
        from engine.game.ground_obj import get_ground_objs
        username = getattr(session, "username", "")
        traps = self._by_owner.pop(username, None)
        session._hunter_lay = None
        session._hunter_build = None
        session._hunter_relay = None
        session._hunter_pursuit = None
        session._hunter_teased = None
        if not traps:
            return
        registry = get_ground_objs()
        for trap in traps:
            if trap.state == "removed":
                continue
            if trap.style == "pitfall":
                # No locs, no drops (the logs are spent); the
                # per-player varbit resets itself at next login.
                self._pits.pop((trap.x, trap.z, trap.level,
                                username), None)
                trap.state = "removed"
                continue
            style = trap.style
            drop_tile = (trap.net_tile if style == "net"
                         else (trap.x, trap.z))
            returns = self._style_returns(trap)
            self._remove_trap(trap)
            for obj_id, amount in returns:
                registry.spawn_and_send(
                    None, obj_id, amount, drop_tile[0], drop_tile[1],
                    level=trap.level, receiver=username,
                    despawn_ticks=FLOOR_ITEM_TICKS,
                    tick=self.server.tick)

    # ── shared helpers ───────────────────────────────────────────

    def _clear_tasks(self, session):
        from api.skills.production_task import cancel_others
        cancel_others(session)
        session._hunter_lay = None
        session._hunter_relay = None

    def _has_max_traps(self, session, level):
        """HunterUtils.hasMaxTrapsLaid — 1 + level//20. The +1
        wilderness bonus lands with the W1-W5 sittings."""
        from content.skills.hunter.hunter_defs import (
            MAX_TRAPS_LEVEL_DIV, MSG_MAX_TRAPS_FMT)
        cap = 1 + level // MAX_TRAPS_LEVEL_DIV
        traps = self._by_owner.get(getattr(session, "username", ""),
                                   ())
        count = sum(1 for t in traps
                    if t.state not in ("dismantling", "removed"))
        if count >= cap:
            _mes(session, MSG_MAX_TRAPS_FMT.format(
                count=cap, s="" if cap == 1 else "s"))
            return True
        return False

    def _has_deadfall(self, session):
        """Hunter.hasDeadfallLaid: one live deadfall at a time."""
        traps = self._by_owner.get(getattr(session, "username", ""),
                                   ())
        return any(t.style == "deadfall"
                   and t.state in ("active", "processing")
                   for t in traps)

    def _tile_free(self, x, z, level):
        """ItemTrapSetupAction.isTileOccupied: no shape-10 loc on
        the tile (firemaking's dynamic-layer check) and the tile is
        walkable. A registered trap on the tile also blocks."""
        if (x, z, level) in self._at:
            return False
        lworld = self.server.loc_world
        layer = lworld._shape_to_layer(10)
        entry = lworld._changes.get((x, z, level, layer))
        if entry is not None and not entry.get("deleted"):
            return False
        from engine.routefinder.collision_flags import BLOCK_WALK
        if lworld.collision.get(x, z, level) & BLOCK_WALK:
            return False
        return True

    def _walk_away(self, session, x, z, level):
        """HunterUtils.walkAway order: west, east, south, north."""
        from engine.game.step_validator import can_travel
        from engine.game.movement import set_route
        collision = self.server.loc_world.collision
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if can_travel(collision, level, x, z, dx, dz):
                set_route(session, x + dx, z + dz)
                return

    def _rewards(self, trap, *, maximum=False):
        yield from self._style_returns(trap)
        if trap.prey is None:
            return
        if trap.style == "net":
            yield trap.prey.item_id, 1
        else:
            for obj_id, low, high in trap.prey.loot:
                yield obj_id, high if maximum else self.rng.randint(low, high)

    def _slots_missing(self, session, trap):
        return inv_slots_missing(_get_inv(session), self.server, self._rewards(trap, maximum=True))


def _article(name):
    return "an" if name[:1] in "aeiou" else "a"


def _mes(session, text):
    from api.player_output.ui_api import mes
    mes(session, text)
