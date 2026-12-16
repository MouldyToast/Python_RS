"""
content/skills/agility/agility.py — Agility.

One plugin:
  AgilityPlugin   loc ops per obstacle table (op1 across the Gnome
                  course: Walk-across / Climb-over / Climb / Walk-on /
                  Climb-down / Squeeze-through)

Ported from Zenyte (Near Reality) com.zenyte.game.content.skills.agility
(agility.zip, 9 Aug 2026): Obstacle/AgilityCourse* framework collapsed
into one runner + a script registry; gnomecourse/ as the first course.
Mechanics kept verbatim where the source is internally consistent;
divergences are marked DELIBERATE at the site.  Systemic divergences:

  DELIBERATE(route-latency)  Zenyte RouteEvents fire inside movement
      processing; our arrival wait is a per-tick queue check, so
      exact-tile obstacles start one tick after physical arrival
      (queues run before movement in the tick — see
      player_main_process).  rsmod's waitRoute coroutines are the
      same shape.
  DELIBERATE(level-gate-early)  Zenyte walks the player to the
      obstacle before the level check; we check at click time and
      save the walk.
  DELIBERATE(useStairs-unlock)  Zenyte useStairs(anim, dest, 1, 2)
      locks to t2 while Obstacle.finish unlocks at duration t1 — an
      upstream inconsistency.  We delay exactly `duration` ticks and
      finish/unlock together at t1, which the delay/queue engine
      guarantees (see player_queue tests in the A1 patch header).
  DELIBERATE(no-marks)  MarkOfGrace is not ported in A2: no active
      course spawns marks (rooftops are excluded), so the roll would
      be dead code.  Ports with the first rooftop course.
  Stripped entirely (systems don't exist / out of scope): achievement
  diary updates, member/donator branches, attached-object pipe
  visuals (deferred — locked decision A1 review Q4).

Engine prerequisites: Sitting A1 patch (exact_move, force_walk,
delay/is_delayed, BAS override, EXACT_MOVE block).

Per-course scripts live in sibling modules (gnome_course,
alkharid_rooftop); this file holds the plugin runner and all generic
scripts shared by multiple courses and shortcuts.
"""

__all__ = ["AgilityPlugin"]

import logging

from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_AGILITY
from engine.game.entity.util.pathing_entity_common import exact_move, telejump
from api.player.protect.forced_walk import force_walk, start_forced_walk
from engine.interact.interaction_state import request_route
from engine.game.movement.route_request import RouteRequestCoord
from engine.game.entity.pathing_entity import delay
from engine.game.player_queue import queue_action
from functools import partial
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc.loc_info import LocInfo
from engine.map.coord_grid import CoordGrid

from content.skills.agility.agility_defs import (
    ANIM_CLIMB, ANIM_CLIMB_ROCKS, ANIM_CLIMB_LOW,
    ANIM_CRACK_ENTER, ANIM_CRACK_LEAVE,
    ANIM_DUCK, ANIM_EMERGE,
    ANIM_HOLD_INVISIBLE, ANIM_JUMP, ANIM_JUMP_DOWN, ANIM_JUMP_UP, ANIM_JUMP_UP2,
    ANIM_LAND, ANIM_LEAP,
    ANIM_PIPE_SQUEEZE, ANIM_ROPESWING, ANIM_ROPESWING_OBJ,
    ANIM_RUNNING, ANIM_SQUEEZE_RAIL,
    ANIM_HANDHOLDS_MID_REV, ANIM_HANDHOLDS_LAST_REV,
    ANIM_SIDESTEP_IN_L, ANIM_SIDESTEP_IN_R,
    ANIM_SIDESTEP_OUT_L, ANIM_SIDESTEP_OUT_R,
    ANIM_MONKEYBARS_ON, ANIM_MONKEYBARS_OFF,
    ANIM_FALL_CLIMB,
    ANIM_WALL_SQUEEZE_N, ANIM_WALL_SQUEEZE_S,
    BAS_CLIMBING, BAS_CLIMBING_READY,
    BAS_LOG_BALANCE, BAS_LOG_BALANCE_READY,
    BAS_MONKEYBARS_WALK, BAS_MONKEYBARS_READY,
    BAS_SIDESTEP_WALK, BAS_SIDESTEP_READY,
    BAS_SIDESTEP_L_WALK, BAS_SIDESTEP_L_READY,
    DIR_E, DIR_N, DIR_S, DIR_W, SHORTCUTS,
    SUCCESS_BASE, SUCCESS_FLOOR, SUCCESS_LEVEL_DIVISOR, MARK_OF_GRACE,
    VERB_OVERRIDES,
)
from content.skills.agility.gnome_course import (
    GNOME_COURSE, GNOME_OBSTACLES,
)
from content.skills.agility.draynor_rooftop import (
    DRAYNOR_COURSE, DRAYNOR_OBSTACLES,
)
from content.skills.agility.alkharid_rooftop import (
    ALKHARID_COURSE, ALKHARID_OBSTACLES,
)

ALL_OBSTACLES = GNOME_OBSTACLES + DRAYNOR_OBSTACLES + ALKHARID_OBSTACLES + SHORTCUTS
COURSES = {
    GNOME_COURSE.key: GNOME_COURSE,
    DRAYNOR_COURSE.key: DRAYNOR_COURSE,
    ALKHARID_COURSE.key: ALKHARID_COURSE,
}

logger = logging.getLogger("rsprox.agility")


def _start_tile(ob, over, session, lx, lz):
    """Exact start tile for an obstacle, or None (standard approach).
    Zenyte getRouteEvent: place override > route_abs > route_rel >
    route_side (player side of the loc picks tile A or B)."""
    tile = over.get("route_abs") or None
    if tile is not None:
        return tile
    if ob.route_abs:
        return ob.route_abs
    if ob.route_rel:
        return (lx + ob.route_rel[0], lz + ob.route_rel[1])
    route_side = over.get("route_side", ob.route_side)
    if route_side:
        axis, a, b = route_side
        if axis == "z":
            return a if session.cur_z < lz else b
        return a if session.cur_x < lx else b
    return None

# Ticks an exact-tile arrival wait may pend before aborting (blocked
# path / player walked away).  20 ticks = 12 s — longer than any legal
# approach in the active set.
_ARRIVAL_TRIES = 20

_STAGE_ATTR = "agility_stage"


class AgilityPlugin(SkillPlugin):
    STAT = STAT_AGILITY
    TABLE_KIND = "loc"
    NODES = ALL_OBSTACLES

    LEVEL_MSG = ("You need an Agility level of at least {level} to use "
                 "this obstacle.")

    # ── startup ─────────────────────────────────────────────────

    def __init__(self, updates: ZoneUpdateMap):
        super().__init__()
        self.updates = updates

    def _resolve_nodes(self, server):
        nodes = {}
        for ob in self.NODES:
            for loc in ob.locs:
                loc_id = self.resolve(server, loc, "loc")
                if loc_id in nodes:
                    raise ValueError(
                        f"agility: duplicate loc {loc} "
                        f"({nodes[loc_id].key} vs {ob.key})")
                nodes[loc_id] = ob
        return nodes

    def _register_hooks(self, bus, server):
        seen = set()
        verbs = [(ob.op, ob.verb) for ob in self.NODES]
        verbs += [(1, v) for v in VERB_OVERRIDES.values()]
        for op, verb in verbs:
            hook = (op, verb.lower())
            if hook in seen:
                continue
            seen.add(hook)
            self.registry.bind_verb(bus, self.TABLE_KIND, op,
                                    verb, self)
        self._scripts = _build_script_registry(self.updates)
        missing = [ob.key for ob in self.NODES
                   if ob.script and ob.script not in self._scripts]
        if missing:
            raise ValueError(f"agility: unregistered scripts {missing}")

        # ── Custom approach goals (Zenyte getRouteEvent) ──
        # Obstacles with a route spec register a goal with the
        # interaction layer: the click routes the player straight to
        # the start tile and fires on arrival, replacing the standard
        # ReachStrategy approach — which cannot reach water-locked
        # locs like stepping stones at all.
        from engine.interact.loc_route_goals import \
            register_loc_route_goal
        for ob in self.NODES:
            if not (ob.route_abs or ob.route_rel or ob.route_side):
                continue
            for loc in ob.locs:
                loc_id = self.resolve(server, loc, "loc")
                register_loc_route_goal(bus, loc_id, self._make_goal(ob))

    @staticmethod
    def _make_goal(ob):
        def _goal(session, lx, lz, loc_id, _ob=ob):
            over = _ob.place.get((lx, lz), {})
            return _start_tile(_ob, over, session, lx, lz)
        return _goal

    # ── click entry (SkillRegistry router) ──────────────────────

    def dispatch(self, session=None, type_id=None, node=None, **kw):
        ob = node
        info = kw.get("info") or {}
        if session.is_delayed:
            # Belt + braces — the input gate should have dropped the
            # click before it ever became an interaction.
            return
        # Refusal rules (Zenyte preconditions) — before any walk.
        lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
        for rule in ob.deny:
            kind, arg, msg = rule
            if ((kind == "id" and info.get("id") == arg)
                    or (kind == "at" and (lx, lz) == tuple(arg))
                    or (kind == "xge" and session.cur_x >= arg)):
                mes(session, msg)
                return

        # Per-placement overrides (Zenyte object.matches patterns).
        over = ob.place.get((lx, lz), {})

        req = over.get("level", ob.level)
        xge = ob.p.get("level_xge")
        if xge and lx >= xge[0]:
            req = xge[1]
        level = session.stats[self.STAT][0]
        if level < req:
            mes(session, self.LEVEL_MSG.format(level=req))
            return

        # Exact start tile (Zenyte getRouteEvent overrides) — shared
        # with the loc route-goal registration so the interaction
        # layer's approach and the dispatch fallback cannot drift.
        tile = _start_tile(ob, over, session, lx, lz)

        if tile is None or (session.cur_x == tile[0]
                            and session.cur_z == tile[1]):
            self._run(session, ob, info)
        else:
            self._walk_then(session, tile[0], tile[1],
                            lambda s: self._run(s, ob, info))

    # ── arrival wait (DELIBERATE(route-latency)) ────────────────

    def _walk_then(self, session, tx, tz, run_fn):
        request_route(session, RouteRequestCoord(CoordGrid.from_coords(tx, tz, session.cur_level)))
        state = [_ARRIVAL_TRIES]

        def _check(s):
            if s.cur_x == tx and s.cur_z == tz:
                run_fn(s)
                return
            state[0] -= 1
            if state[0] <= 0:
                return
            if s.route_request is None and s.route_destination.is_empty():
                # Route ended somewhere else — blocked path or the
                # player clicked away (walk click replaces the route).
                return
            queue_action(s, 1, _check)

        queue_action(session, 1, _check)

    # ── the obstacle runner (Zenyte Obstacle.handle/finish) ─────

    def _run(self, session, ob, info):
        if session.is_delayed:
            return
        # Stage capture — Zenyte updateStage + the starter reset in
        # AgilityCourseObstacle.handleObjectAction.
        if ob.index == 1:
            setattr(session, _STAGE_ATTR, 0)
        captured = getattr(session, _STAGE_ATTR, 0)

        success = True
        if ob.failable:
            level = session.stats[self.STAT][0]
            scale = (SUCCESS_BASE
                     + (level - ob.level) / SUCCESS_LEVEL_DIVISOR
                     + ob.modifier)
            scale = max(SUCCESS_FLOOR, scale)
            success = self.rng.random() < scale

        lx = info.get("x", session.cur_x)
        lz = info.get("z", session.cur_z)
        over = ob.place.get((lx, lz), {})
        duration = over.get("duration", ob.duration)

        delay(session, duration)
        msg = ob.start_msg
        if msg:
            mes(session, msg)
        if ob.bas_full:
            session.player_info_state.set_bas_override(
                dict(enumerate(ob.bas_full)))
        elif ob.bas_walk:
            session.player_info_state.set_bas_override(
                {2: ob.bas_walk, 3: ob.bas_walk,
                 4: ob.bas_walk, 5: ob.bas_walk})

        script_key = ob.script if success else (ob.fail_script
                                                or ob.script)
        try:
            self._scripts[script_key](session, ob, info)
        except Exception:
            logger.exception(f"agility script {script_key} raised")
            # Fail open: clear the lock so the player isn't stuck.
            delay(session, 0)
            if ob.bas_walk:
                session.player_info_state.set_bas_override(None)
            return

        queue_action(session, duration,
                     lambda s: self._finish(s, ob, captured, success,
                                            over))

    def _finish(self, session, ob, captured, success, over=None):
        over = over or {}
        if ob.end_script:
            self._scripts[ob.end_script](session, ob, {})
        if ob.bas_walk or ob.bas_full:
            session.player_info_state.set_bas_override(None)
        if ob.end_msg:
            mes(session, ob.end_msg)

        xp = over.get("xp", ob.xp) if success else ob.fail_xp
        lap = False
        course = COURSES.get(ob.course)
        if course is not None and success:
            lap = (ob.index == course.count
                   and captured == ob.index - 1)
            if lap:
                xp += course.lap_xp
            setattr(session, _STAGE_ATTR, captured + 1)
        if xp > 0:
            stat_advance(session, self.STAT, xp)
        logger.debug(
            f"[{getattr(session, 'username', '?')}] agility {ob.key} "
            f"{'ok' if success else 'FAIL'} +{xp}xp"
            + (" (lap)" if lap else ""))
        # Mark of Grace — rooftop courses only
        if course is not None and success and course.mark_rarity > 0:
            self._roll_mark(session, course)

    def _roll_mark(self, session, course):
        """Zenyte MarkOfGrace.spawn — roll for a floor-item mark.

        Roll: random(rarity) < threshold, where threshold starts at 6
        and drops to int(6 × 0.8) = 4 when the player's Agility level
        exceeds course.mark_threshold + 20.
        Zenyte member-rank rarity modifier: NOT ported (server-specific).
        Zenyte inventory-add shortcut: NOT ported (real OSRS always spawns
        the mark as a floor item).
        """
        threshold = 6
        level = session.stats[self.STAT][0]
        if level > course.mark_threshold + 20:
            threshold = int(threshold * 0.8)
        if self.rng.randint(0, course.mark_rarity - 1) < threshold:
            loc = course.mark_locations[
                self.rng.randint(0, len(course.mark_locations) - 1)]
            from engine.game.ground_obj import get_ground_objs
            reg = get_ground_objs()
            if reg is not None:
                reg.spawn_and_send(
                    session, MARK_OF_GRACE, 1,
                    loc[0], loc[1], level=loc[2],
                    receiver=getattr(session, "username", ""),
                    despawn_ticks=10000,
                )


# ════════════════════════════════════════════════════════════════════
# Visual scripts — Zenyte startSuccess bodies.  Each receives
# (session, obstacle, info) at tick 0 of the obstacle; the runner has
# already delayed the player, sent the start message, and applied the
# BAS override.  Tick offsets via queue_action.
#
# Only GENERIC / SHORTCUT scripts live here.  Course-specific scripts
# live in their course modules (gnome_course.py, alkharid_rooftop.py).
# ════════════════════════════════════════════════════════════════════

from content.skills.agility.agility_helpers import (
    _anim, _climb_to, _face_dir, _face_square,
)


# ════════════════════════════════════════════════════════════════════
# A3 generic scripts.  Each obstacle's p-dict supplies the data; the
# five generics cover ~20 shortcuts.  Direction values are the 2047-
# space exact-move facings.
# ════════════════════════════════════════════════════════════════════


def _hop_dest(rule, session, info):
    """Destination rules for the hop family (Zenyte destination
    expressions).  All return (x, z) or (x, z, level)."""
    kind = rule[0]
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    if kind == "cross_z":
        back, fwd = rule[1], rule[2]
        return (lx, lz + (back if session.cur_z > lz else fwd))
    if kind == "cross_x":
        back, fwd = rule[1], rule[2]
        return (lx + (back if session.cur_x > lx else fwd), lz)
    if kind == "sides_x":
        thresh, a, b = rule[1], rule[2], rule[3]
        return a if session.cur_x >= thresh else b
    if kind == "loc_dx":
        return (lx + rule[1], lz)
    if kind == "keepx_z_by_id":
        return (session.cur_x, rule[1][info.get("id")])
    if kind == "on_loc_else":
        # Standing ON the loc tile → the far tile; else onto the loc
        # tile (Zenyte positionHash == object pattern).
        far = rule[1]
        if (session.cur_x, session.cur_z) == (lx, lz):
            return far
        return (lx, lz)
    if kind == "fixed":
        return rule[1]
    if kind == "loc_dz":
        # object tile ± dz based on player side
        return (lx, lz + (rule[1] if session.cur_z > lz else rule[2]))
    if kind == "loc_dx_side":
        # object tile ± dx based on player side
        return (lx + (rule[1] if session.cur_x > lx else rule[2]), lz)
    if kind == "plane_change":
        # same x,z, change plane; rule[1] = {position_hash: dest_plane}
        return (session.cur_x, session.cur_z, rule[1])
    if kind == "cross_rel":
        # Cross the loc on whichever axis the player is offset from.
        # North-south stiles: player approaches on z → cross z.
        # East-west stiles: player approaches on x → cross x.
        back, fwd = rule[1], rule[2]
        if abs(session.cur_x - lx) > abs(session.cur_z - lz):
            return (lx + (back if session.cur_x > lx else fwd), lz)
        return (lx, lz + (back if session.cur_z > lz else fwd))
    if kind == "match_sides":
        # rule[1] = list of (obj_tile, dest_tile) pairs
        # match the clicked loc tile to find the dest
        for obj_t, dest_t in rule[1]:
            if (lx, lz) == obj_t:
                return dest_t
        # fallback: reverse match (dest→obj) for bidirectional
        for obj_t, dest_t in rule[1]:
            if (lx, lz) == dest_t[:2]:
                return obj_t
        return (lx, lz)  # shouldn't happen
    if kind == "relative_dx":
        # dest = player ± rule[1] tiles on x, based on loc id mapping
        # rule[1] = {loc_id: signed_dx}
        dx = rule[1].get(info.get("id"), 0)
        if dx == 0:
            return (lx, lz)
        # direction depends on player position relative to 2862
        if session.cur_x >= rule[2]:
            return (session.cur_x + dx, session.cur_z)
        return (session.cur_x + dx, session.cur_z)
    raise ValueError(f"unknown hop dest rule {kind}")


def _s_hop(session, ob, info):
    """face + anim + one arc to the rule destination.  Zenyte's
    anim/FM-then-STOP+setLocation collapses into a single exact_move
    (the settle telejump happens up front; the mask covers the
    visual — see the A1 patch).  The STOP anim is omitted: without a
    pending move the climb anim simply ends (DELIBERATE-minor)."""
    p = ob.p
    dest = _hop_dest(p["dest"], session, info)
    x, z = dest[0], dest[1]
    lvl = dest[2] if len(dest) > 2 else None
    sx, sz = session.cur_x, session.cur_z
    _face_square(session, info.get("x", sx), info.get("z", sz))
    _anim(session, p["anim"])
    direction = p.get("dir", _face_dir(x - sx, z - sz))
    exact_move(session, sx, sz, x, z, 0, p["cc"], direction, lvl)


def _s_auto_hop(session, ob, info):
    """Jutting walls — side-dependent squeeze anim + self-settling
    arc (Zenyte autoForceMovement)."""
    p = ob.p
    lz = info.get("z", session.cur_z)
    if "z_split" in p:
        hi = session.cur_z >= p["z_split"]
        dest = p["dest_hi"] if hi else p["dest_lo"]
    else:
        hi = session.cur_z > lz
        dest = _hop_dest(p["dest"], session, info)
    x, z = dest[0], dest[1]
    lvl = dest[2] if len(dest) > 2 else None
    sx, sz = session.cur_x, session.cur_z
    _anim(session, ANIM_WALL_SQUEEZE_S if hi else ANIM_WALL_SQUEEZE_N)
    exact_move(session, sx, sz, x, z, 0, p["cc"],
               _face_dir(x - sx, z - sz), lvl)


def _s_stone_single(session, ob, info):
    """Castle Wars stones — one jump onto the clicked stone."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    sx, sz = session.cur_x, session.cur_z
    _face_square(session, lx, lz)
    _anim(session, ANIM_JUMP)
    exact_move(session, sx, sz, lx, lz, p.get("cc1", 15),
               p.get("cc2", 35), _face_dir(lx - sx, lz - sz))


def _s_stone_hops(session, ob, info):
    """Two-jump stepping stones: near side → stone (loc tile) →
    far side, jumps holding 15cc / arriving 35cc (Zenyte pattern)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    a, b = p["sides"]
    if p["axis"] == "x":
        far = b if session.cur_x < lx else a
    else:
        far = b if session.cur_z < lz else a

    sx, sz = session.cur_x, session.cur_z
    direction = _face_dir(lx - sx, lz - sz)
    _anim(session, ANIM_JUMP)
    exact_move(session, sx, sz, lx, lz, 15, 35, direction)

    def _second(s):
        _anim(s, ANIM_JUMP)
        exact_move(s, s.cur_x, s.cur_z, far[0], far[1], 15, 35,
                   _face_dir(far[0] - s.cur_x, far[1] - s.cur_z))

    queue_action(session, 2, _second)


def _s_underwall(session, ob, info):
    """Yanille underwall: duck in, invisible crawl, emerge (Zenyte
    YanilleUnderwallTunnel).  Direction by clicked loc id."""
    p = ob.p
    north = info.get("id") == p["north_id"]
    dest = p["north"] if north else p["south"]
    sx, sz = session.cur_x, session.cur_z
    _anim(session, ANIM_DUCK)
    exact_move(session, sx, sz, dest[0], dest[1], 0, p["cc"],
               DIR_N if north else DIR_S)
    queue_action(session, 1, lambda s: _anim(s, ANIM_HOLD_INVISIBLE))
    queue_action(session, 4, lambda s: _anim(s, ANIM_EMERGE))


def _s_pipe_x(session, ob, info):
    """East-west pipe/tunnel crawl through a middle tile (Taverley
    pipe, Yanille pipe, Stronghold Slayer tunnel).  keep_z crawls at
    the player's own z (Zenyte StrongholdSlayerDungeonTunnel);
    invis substitutes anim 2590 for Zenyte setInvisible
    (DELIBERATE — no appearance-invisibility support)."""
    p = ob.p
    sx, sz = session.cur_x, session.cur_z
    z = sz if p["keep_z"] else p["mid"][1]
    mid = (p["mid"][0], z)
    is_west = sx <= p["west_x"]
    far_x = p["east_x"] if is_west else p["west_x"]
    direction = DIR_E if is_west else DIR_W
    cc = p["cc"]

    _anim(session, ANIM_PIPE_SQUEEZE)
    queue_action(session, 1, lambda s: exact_move(
        s, s.cur_x, s.cur_z, mid[0], mid[1], 0, cc, direction))

    def _second(s):
        _anim(s, ANIM_PIPE_SQUEEZE)
        exact_move(s, s.cur_x, s.cur_z, far_x, z, 0, cc, direction)

    queue_action(session, 5, _second)


def _s_taverley_jumprock(session, ob, info):
    """Taverley dungeon jump rock (KBD route) — bidirectional by
    plane (Zenyte TaverleyDungeonJumpRock)."""
    p = ob.p
    top, rock, bottom = p["top"], p["rock"], p["bottom"]
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    going_up = session.cur_level == 0
    _face_square(session, lx, lz)
    if going_up:
        sx, sz = session.cur_x, session.cur_z
        _anim(session, ANIM_JUMP)
        exact_move(session, sx, sz, rock[0], rock[1], 15, 35, DIR_E)
        queue_action(session, 1, lambda s: _anim(s, ANIM_JUMP_UP))

        def _land_top(s):
            _anim(s, ANIM_LAND)
            telejump(s, top[0], top[1], top[2])

        queue_action(session, 2, _land_top)
    else:
        _anim(session, ANIM_JUMP_DOWN)

        def _land_rock(s):
            telejump(s, rock[0], rock[1], rock[2])
            _anim(s, ANIM_LAND)

        def _jump_off(s):
            _anim(s, ANIM_JUMP)
            exact_move(s, s.cur_x, s.cur_z, bottom[0], bottom[1],
                       15, 35, DIR_W)

        queue_action(session, 1, _land_rock)
        queue_action(session, 2, _jump_off)


# ════════════════════════════════════════════════════════════════════
# A4 scripts — new patterns for the 20 unported shortcuts.
# ════════════════════════════════════════════════════════════════════

def _s_rope_swing(updates, session, ob, info):
    """Moss Giant rope swing — player swings (751) + rope obj anim (497).
    ForceMovement from start → dest over cc=30/60 (Zenyte MossGiantRopeSwing)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    dest = p["dest"]
    sx, sz = session.cur_x, session.cur_z
    direction = p.get("dir", _face_dir(dest[0] - sx, dest[1] - sz))
    _face_square(session, dest[0], dest[1])
    _anim(session, ANIM_ROPESWING)
    loc = LocInfo.from_parts(CoordGrid.from_coords(lx, lz, 0), info["id"],
                             info.get("loc_shape", 10), info.get("loc_angle", 0))
    updates.loc_anim(loc, ANIM_ROPESWING_OBJ)
    exact_move(session, sx, sz, dest[0], dest[1],
               p.get("cc1", 30), p.get("cc2", 60), direction)


def _s_run_leap(session, ob, info):
    """Run + leap obstacles — Varrock fence, Taverley strange floor.
    Tick 0: run anim (1995) + FM to fence edge (cc=60).
    Tick 1: leap anim (1603).
    Tick 2: FM over the fence (cc=15/20).
    Tick 3: arrive at landing (Zenyte VarrockJumpFence / TaverleyDungeonStrangeFloor)."""
    p = ob.p
    sx, sz = session.cur_x, session.cur_z
    # Determine direction from player position
    if p["axis"] == "z":
        forward = sz >= p["split"]
        near = p["near_fwd"] if forward else p["near_back"]
        land = p["land_fwd"] if forward else p["land_back"]
        direction = DIR_S if forward else DIR_N
    else:
        forward = sx >= p["split"]
        near = p["near_fwd"] if forward else p["near_back"]
        land = p["land_fwd"] if forward else p["land_back"]
        direction = DIR_W if forward else DIR_E
    _face_square(session, near[0], near[1])
    _anim(session, ANIM_RUNNING)
    exact_move(session, sx, sz, near[0], near[1], 0, 60, direction)

    def _leap(s):
        _anim(s, ANIM_LEAP)

    def _jump_fm(s):
        exact_move(s, s.cur_x, s.cur_z, land[0], land[1],
                   0, p.get("jump_cc", 15), direction)

    queue_action(session, 1, _leap)
    queue_action(session, 2, _jump_fm)


def _s_crevice(session, ob, info):
    """Crevice crawl — Wilderness deep dungeon.
    enter (2594) → invisible (2590) → exit (2595).
    (Zenyte WildernessDeepDungeonCrevice)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    north = (lx, lz) == tuple(p["north_crevice"])
    enter_to = p["north_crevice"] if north else p["south_crevice"]
    exit_to = p["south_exit"] if north else p["north_exit"]
    direction = DIR_S if north else DIR_N
    sx, sz = session.cur_x, session.cur_z
    _anim(session, ANIM_CRACK_ENTER)
    exact_move(session, sx, sz, enter_to[0], enter_to[1], 0, 150,
               direction)

    def _invisible(s):
        _anim(s, ANIM_HOLD_INVISIBLE)

    def _emerge(s):
        _anim(s, ANIM_CRACK_LEAVE)
        exact_move(s, s.cur_x, s.cur_z, exit_to[0], exit_to[1],
                   0, 60, direction)

    queue_action(session, 2, _invisible)
    queue_action(session, 7, _emerge)


def _s_plane_climb(session, ob, info):
    """Plane-change climb — Slayer Tower spikey chains.
    Anim 828, then teleport to same x/z on a different plane.
    (Zenyte SlayerTowerSpikeyChain)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    pos_hash = lx | (lz << 14) | (session.cur_level << 28)
    dest_plane = p["chains"].get(pos_hash)
    if dest_plane is None:
        return
    _face_square(session, lx, lz)
    _anim(session, ANIM_CLIMB)
    queue_action(session, 1,
                 lambda s: telejump(s, s.cur_x, s.cur_z, dest_plane))


def _s_bas_walk(session, ob, info):
    """BAS-override walk — Sinclair log, Yanille ledge, Yanille monkey bars.
    Sets a BAS render override and walks the player to a destination tile.
    The runner already applies bas_walk/bas_full from the obstacle def.
    (Zenyte SinclairMansionLog / YanilleDungeonBalancingLedge).

    Optional ``waypoints_fwd`` / ``waypoints_back``: explicit tile list
    [(x,z), ...] overriding force_walk's naive diagonal-first line.  Use
    when the correct path puts the diagonal step somewhere other than the
    start (e.g. Draynor narrow wall: 3 south then 1 SW)."""
    p = ob.p
    sx, sz = session.cur_x, session.cur_z
    if p["axis"] == "z":
        forward = sz <= p["split"]
        dest = p["dest_fwd"] if forward else p["dest_back"]
    else:
        forward = sx <= p["split"]
        dest = p["dest_fwd"] if forward else p["dest_back"]
    # Optional start anim (e.g. sidestep_in_L/R)
    start_anim = p.get("start_anim_fwd") if forward else p.get("start_anim_back")
    if start_anim:
        _anim(session, start_anim)
    # Explicit waypoints bypass force_walk's diagonal-first naive line.
    waypoints = p.get("waypoints_fwd") if forward else p.get("waypoints_back")
    if waypoints:
        def _walk_waypoints(s):
            points = [CoordGrid.from_coords(x, z, s.cur_level) for x, z in waypoints]
            start_forced_walk(s, points)
        queue_action(session, 1 if start_anim else 0, _walk_waypoints)
    else:
        # Walk to destination (BAS override makes it look right)
        queue_action(session, 1 if start_anim else 0,
                     lambda s: force_walk(s, dest[0], dest[1]))


def _s_bas_walk_end(session, ob, info):
    """End hook for BAS walk — plays the exit anim (monkey bars off, etc.)."""
    p = ob.p
    end_anim = p.get("end_anim")
    if end_anim:
        _anim(session, end_anim)


def _s_monkey_bars(session, ob, info):
    """Monkey bars — mount anim + BAS walk + dismount anim.
    (Zenyte YanilleDungeonMonkeyBars)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    # Dest: same x, toggle between two z values
    z_a, z_b = p["z_pair"]
    dest_z = z_b if lz == z_a else z_a
    dest_x = lx + p.get("dx", 1)
    _face_square(session, dest_x, dest_z)
    _anim(session, ANIM_MONKEYBARS_ON)
    force_walk(session, dest_x, dest_z)


def _s_gnome_stronghold_rocks(session, ob, info):
    """Tree Gnome Stronghold rocks — two-phase FM climb.
    (Zenyte TreeGnomeStrongholdShortcut)."""
    p = ob.p
    loc_id = info.get("id")
    mid = p["mid"]
    # Phase 1 timings depend on which end was clicked
    if loc_id == p["top_id"]:
        cc1, dest_final = p["cc_from_top"], p["bottom"]
    else:
        cc1, dest_final = p["cc_from_bottom"], p["top"]

    _anim(session, ANIM_CLIMB_ROCKS)
    sx, sz = session.cur_x, session.cur_z
    exact_move(session, sx, sz, mid[0], mid[1], 0, cc1, DIR_S)

    def _phase2(s):
        cc2 = p["cc_from_bottom"] if loc_id == p["top_id"] else p["cc_from_top"]
        _anim(s, ANIM_CLIMB_ROCKS)
        exact_move(s, s.cur_x, s.cur_z, dest_final[0], dest_final[1],
                   0, cc2, DIR_S)

    t1 = cc1 // 30  # ticks to arrive at mid
    queue_action(session, t1, _phase2)


def _s_troll_rock_climb(session, ob, info):
    """Troll Stronghold rock climb — BAS climb up / FM crawl down.
    (Zenyte TrollStrongholdRockClimb, loc 16464)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    going_up = (lx, lz) == tuple(p["bottom_obj"])
    _face_square(session, p["face"][0], p["face"][1])

    if going_up:
        # BAS climbing render + walk through waypoints
        session.player_info_state.set_bas_override(
            {0: BAS_CLIMBING_READY, 1: BAS_CLIMBING_READY,
             2: BAS_CLIMBING, 3: BAS_CLIMBING, 4: BAS_CLIMBING,
             5: BAS_CLIMBING, 6: -1})
        force_walk(session, p["bottom_obj"][0], p["bottom_obj"][1])

        def _wp1(s):
            force_walk(s, p["top_rock"][0], p["top_rock"][1])

        def _wp2(s):
            force_walk(s, p["top"][0], p["top"][1])

        def _finish_bas(s):
            s.player_info_state.set_bas_override(None)

        queue_action(session, 1, _wp1)
        queue_action(session, 2, _wp2)
        queue_action(session, 4, _finish_bas)
    else:
        # Crawl down with FM
        _anim(session, ANIM_FALL_CLIMB)
        exact_move(session, session.cur_x, session.cur_z,
                   p["bottom"][0], p["bottom"][1], 0, 120, DIR_W)


def _s_troll_rocks_small(session, ob, info):
    """Generic Troll Stronghold small rock climbs — bidirectional FM.
    Handles TrollStrongholdSmallRocksClimb (16521/16522/16524) and
    TrollStrongholdWildyRocks (16545) via the match_sides dest system.
    (Zenyte TrollStrongholdSmallRocksClimb / TrollStrongholdWildyRocks)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    dest = _hop_dest(p["dest"], session, info)
    x, z = dest[0], dest[1]
    sx, sz = session.cur_x, session.cur_z
    _face_square(session, lx, lz)
    _anim(session, p.get("anim", ANIM_CLIMB_ROCKS))
    direction = p.get("dir", _face_dir(x - sx, z - sz))
    exact_move(session, sx, sz, x, z, 0, p.get("cc", 60), direction)


def _s_railing_squeeze(session, ob, info):
    """Simple railing squeeze — TreeGnomeVillageLooseRailing.
    Squeeze through with anim 1237, FM cc=60.
    (Zenyte TreeGnomeVillageLooseRailing)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    on_loc = (session.cur_x, session.cur_z) == (lx, lz)
    dest = p["far"] if on_loc else (lx, lz)
    sx, sz = session.cur_x, session.cur_z
    _face_square(session, lx, lz)
    _anim(session, ANIM_SQUEEZE_RAIL)
    direction = _face_dir(dest[0] - sx, dest[1] - sz)
    exact_move(session, sx, sz, dest[0], dest[1], 0, 60, direction)


def _s_pillar_hop(session, ob, info):
    """Revenant cave pillar — rotation-aware bidirectional double jump.
    Two hops of ±2 tiles each, direction based on player position
    relative to the object. Uses Animation.JUMP (741).
    (Zenyte RevenantCavePillar)."""
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    sx, sz = session.cur_x, session.cur_z
    # Determine direction from player to object
    dx, dz = lx - sx, lz - sz
    if abs(dx) > abs(dz):
        step_dx, step_dz = (2 if dx > 0 else -2), 0
    else:
        step_dx, step_dz = 0, (2 if dz > 0 else -2)
    direction = _face_dir(step_dx, step_dz)

    # Hop 1: player → object tile
    _anim(session, ANIM_JUMP)
    mid_x, mid_z = sx + step_dx, sz + step_dz
    exact_move(session, sx, sz, mid_x, mid_z, 15, 35, direction)

    # Hop 2: object tile → far side
    def _hop2(s):
        _anim(s, ANIM_JUMP)
        far_x, far_z = s.cur_x + step_dx, s.cur_z + step_dz
        exact_move(s, s.cur_x, s.cur_z, far_x, far_z, 15, 35, direction)

    queue_action(session, 2, _hop2)


def _s_simple_teleport(session, ob, info):
    """Simple climb teleport — Salarin rubble.
    Anim + teleport to fixed destination.
    (Zenyte SalarinPileOfRubble/Down)."""
    p = ob.p
    anim = p.get("anim", ANIM_CLIMB)
    if anim:
        _anim(session, anim)
    dest = p["dest"]
    queue_action(session, 1,
                 lambda s: telejump(s, dest[0], dest[1],
                                     dest[2] if len(dest) > 2 else None))


def _s_bridge_walk(session, ob, info):
    """Rellekka broken bridge — BAS sidestep walk across.
    Direction-dependent BAS + enter/exit anims.
    (Zenyte RellekkaBridge)."""
    p = ob.p
    sx, sz = session.cur_x, session.cur_z
    is_east = (sx, sz) == tuple(p["east_start"])
    direction_obj = -1 if is_east else 1  # west vs east
    # Optional start anim (from west side only)
    if not is_east:
        _anim(session, ANIM_SIDESTEP_IN_L)

    def _start_walk(s):
        # Set BAS and walk 2 tiles
        if is_east:
            s.player_info_state.set_bas_override(
                {0: BAS_SIDESTEP_READY, 1: BAS_SIDESTEP_READY,
                 2: BAS_SIDESTEP_WALK, 3: BAS_SIDESTEP_WALK,
                 4: BAS_SIDESTEP_WALK, 5: BAS_SIDESTEP_WALK, 6: -1})
        else:
            s.player_info_state.set_bas_override(
                {0: BAS_SIDESTEP_L_READY, 1: BAS_SIDESTEP_L_READY,
                 2: BAS_SIDESTEP_L_WALK, 3: BAS_SIDESTEP_L_WALK,
                 4: BAS_SIDESTEP_L_WALK, 5: BAS_SIDESTEP_L_WALK, 6: -1})
        dest_x = sx + (direction_obj * 2)
        force_walk(s, dest_x, sz)

    def _end_walk(s):
        if is_east:
            _anim(s, ANIM_SIDESTEP_OUT_R)
        s.player_info_state.set_bas_override(None)

    def _final_step(s):
        dest_x = sx + (direction_obj * 3)
        force_walk(s, dest_x, sz)

    queue_action(session, 1, _start_walk)
    queue_action(session, 4, _end_walk)
    queue_action(session, 5, _final_step)


def _s_troll_path_rocks(session, ob, info):
    """Troll Stronghold path rocky climb — directional ±3x climb.
    (Zenyte TrollStrongholdPathRockyClimb, locs 3790/3791)."""
    p = ob.p
    loc_id = info.get("id")
    sx, sz = session.cur_x, session.cur_z
    if sx >= p["x_split"]:
        dx = 3 if loc_id == p["fwd_id"] else -3
        direction = DIR_E
    else:
        dx = 3 if loc_id == p["fwd_id_alt"] else -3
        direction = DIR_W
    dest_x = sx + dx
    _anim(session, ANIM_CLIMB_ROCKS)
    exact_move(session, sx, sz, dest_x, sz, 0, 60, direction)


def _s_small_rock_step(session, ob, info):
    """Troll Stronghold small rock step — single step ±1 tile.
    Handles multiple loc IDs with position-dependent directions.
    (Zenyte TrollStrongholdSmallRockStep)."""
    p = ob.p
    lx, lz = info.get("x", session.cur_x), info.get("z", session.cur_z)
    loc_id = info.get("id")
    sx, sz = session.cur_x, session.cur_z
    _face_square(session, lx, lz)

    # Special cases for specific object positions
    special = p.get("specials", {})
    key = (lx, lz)
    if key in special:
        dest = special[key](sx, sz, lx, lz)
    elif p.get("axis") == "z" or (lx == sx):
        # Y-axis step
        dest = (lx, lz + (-1 if sz > lz else 1))
    else:
        # X-axis step
        dest = (lx + (-1 if sx > lx else 1), lz)

    _anim(session, ANIM_CLIMB_LOW)
    direction = _face_dir(dest[0] - sx, dest[1] - sz)
    exact_move(session, sx, sz, dest[0], dest[1], 0, 60, direction)


# ════════════════════════════════════════════════════════════════════
# R1 scripts — rooftop course patterns (reusable across all courses).
# ════════════════════════════════════════════════════════════════════

def _s_rooftop_wall(session, ob, info):
    """Wall scramble — jump-up anim + short FM arc + climb anim + drop.
    Handles Draynor wall (2583/2585 south), Falador handholds, and
    similar rooftop wall-scramble obstacles.
    p-dict: mid, end, dir (default S), cc1/cc2 (default 30/35),
            anim1 (default JUMP_UP), anim2 (default JUMP_UP2).
    (Zenyte Wall.java — ForceMovement + setLocation sequence.)"""
    p = ob.p
    sx, sz = session.cur_x, session.cur_z
    mid, end = p["mid"], p["end"]
    _anim(session, p.get("anim1", ANIM_JUMP_UP))
    exact_move(session, sx, sz, mid[0], mid[1],
               p.get("cc1", 30), p.get("cc2", 35),
               p.get("dir", DIR_S))
    queue_action(session, 1,
                 lambda s: _anim(s, p.get("anim2", ANIM_JUMP_UP2)))
    queue_action(session, 2,
                 lambda s: telejump(s, end[0], end[1]))


def _s_rooftop_leap(session, ob, info):
    """Jump across a gap — jump-down anim, then tele + land.
    Handles all rooftop gap/leap obstacles where the player jumps
    off one building and lands on another.
    p-dict: end = (x, z [, level]).
    (Zenyte Gap.java — setAnimation(2586) + setLocation + setAnimation(2588).)"""
    end = ob.p["end"]
    _anim(session, ANIM_JUMP_DOWN)

    def _land(s):
        telejump(s, end[0], end[1], end[2] if len(end) > 2 else None)
        _anim(s, ANIM_LAND)

    queue_action(session, 1, _land)


def _s_rooftop_descent(session, ob, info):
    """Multi-phase jump-down through intermediate planes.
    Handles Draynor crate (plane 3 → 1 → 0), Varrock finish, and
    similar multi-storey descent obstacles.
    p-dict: phases = [(x, z [, level]), ...] — landing tiles in order.
    Tick sequence per phase: jump_down → land+tele → stop → (next phase).
    (Zenyte Crate.java / FinishCourse.java — chained setAnimation +
    setLocation in a WorldTask loop.)"""
    phases = ob.p["phases"]
    _anim(session, ANIM_JUMP_DOWN)
    t = 0
    for i, ph in enumerate(phases):
        t += 1
        px, pz = ph[0], ph[1]
        pl = ph[2] if len(ph) > 2 else None

        def _land(s, _x=px, _z=pz, _l=pl):
            telejump(s, _x, _z, _l)
            _anim(s, ANIM_LAND)

        queue_action(session, t, _land)
        t += 1
        if i < len(phases) - 1:
            queue_action(session, t, lambda s: _anim(s, -1))
            t += 1
            queue_action(session, t, lambda s: _anim(s, ANIM_JUMP_DOWN))


# ════════════════════════════════════════════════════════════════════
# Script registry — base dict of generic/shortcut scripts, merged
# with per-course SCRIPTS dicts from course modules.
# ════════════════════════════════════════════════════════════════════

def _build_script_registry(updates):
    reg = {
        "hop": _s_hop,
        "auto_hop": _s_auto_hop,
        "stone_single": _s_stone_single,
        "stone_hops": _s_stone_hops,
        "underwall": _s_underwall,
        "pipe_x": _s_pipe_x,
        "taverley_jumprock": _s_taverley_jumprock,
        # ── A4 scripts ──
        "rope_swing": partial(_s_rope_swing, updates),
        "run_leap": _s_run_leap,
        "crevice": _s_crevice,
        "plane_climb": _s_plane_climb,
        "bas_walk": _s_bas_walk,
        "bas_walk_end": _s_bas_walk_end,
        "monkey_bars": _s_monkey_bars,
        "gnome_stronghold_rocks": _s_gnome_stronghold_rocks,
        "troll_rock_climb": _s_troll_rock_climb,
        "troll_rocks_small": _s_troll_rocks_small,
        "railing_squeeze": _s_railing_squeeze,
        "pillar_hop": _s_pillar_hop,
        "simple_teleport": _s_simple_teleport,
        "bridge_walk": _s_bridge_walk,
        "troll_path_rocks": _s_troll_path_rocks,
        "small_rock_step": _s_small_rock_step,
        # ── R1 rooftop scripts ──
        "rooftop_wall": _s_rooftop_wall,
        "rooftop_leap": _s_rooftop_leap,
        "rooftop_descent": _s_rooftop_descent,
    }
    # Merge course-specific scripts (modules imported at top of file)
    from content.skills.agility.gnome_course import SCRIPTS as _gnome_scripts
    from content.skills.agility.alkharid_rooftop import SCRIPTS as _alkharid_scripts
    reg.update(_gnome_scripts)
    reg.update(_alkharid_scripts)
    return reg