"""
content/skills/firemaking/campfire.py — Forester's Campfire plugin.

Standalone PluginScript. Zero coupling to FiremakingPlugin — reads
log level/xp from firemaking_defs.LOGS, campfire-specific data from
campfire_defs.CAMPFIRE_LOGS.

Ported from OpenRune-Server:
    content/skills/firemaking/CampfireEvents.kt

Mechanic flow:
    1.  loc_u_obj: player uses logs on a fire → convert to campfire
    2.  loc_u_obj: player uses logs on a campfire → start tend loop
    3.  op_loc1 (Tend-to): pick best log in inv → start tend loop
    4.  op_loc2 (Check): show remaining-time status message
    5.  op_loc3 (Rest): play cosmetic sit animation
    6.  player_tick: 9-tick tend loop removes a log, grants XP,
        extends campfire duration each cycle

Integration points:
    loc_u_obj dispatch  — item-on-loc (avoids hijacking cooking's loc_u)
    loc_op1/2/3 dispatch — campfire right-click ops
    LocWorld            — place/remove campfire locs, schedule reverts
    GroundObjRegistry   — ashes spawn on campfire expiry
    stat_advance        — FM XP grant
    production_task     — cross-skill cancellation mutex
"""

__all__ = ["CampfirePlugin"]

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import (
    resolve_sym, on_op_loc_u_obj, on_op_loc,
)

logger = logging.getLogger("rsprox.campfire")


class CampfirePlugin(PluginScript):

    def __init__(self):
        self.server = None

        # ── resolved at startup ──────────────────────────────────
        # {obj_id: _CampfireLog} — logs that can participate
        self._logs = {}
        self._convertible_fire_ids = set()
        self._campfire_loc_ids = set()
        self._campfire_sym_to_id = {}
        self._fire_to_campfire_id = {}   # fire_loc_id → campfire_loc_id
        self._rest_anim_id = None
        self._tinderbox_id = None
        self._ashes_id = None

        # ── campfire world state ─────────────────────────────────
        # {(x, z, level): expiry_tick} — tracked per tile
        self._campfire_expiry = {}

    # ── startup ──────────────────────────────────────────────────

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server

        from content.skills.firemaking.campfire_defs import (
            CAMPFIRE_LOGS, CAMPFIRE_LOCS, CONVERTIBLE_FIRES,
            FIRE_TO_CAMPFIRE, CAMPFIRE_DEFAULT, REST_ANIM_SYM,
        )
        from content.skills.firemaking.firemaking_defs import LOGS
        from api.parsers.sym_resolve import _load_seq_ids

        errors = 0

        # ── load seq.sym for animation resolution ────────────────
        # resolve_sym only handles obj/loc/npc/component/interface.
        # Seq syms use _load_seq_ids (same as emotes.py).
        seq_ids = _load_seq_ids(server.dumps_loader)

        # ── build log level/xp lookup from firemaking_defs ───────
        # {obj.sym: (level, xp)}
        fm_data = {}
        for log in LOGS:
            try:
                obj_id = resolve_sym("obj", log.sym)
                fm_data[log.sym] = (obj_id, log.level, log.xp)
            except KeyError:
                pass

        # ── resolve campfire log data ────────────────────────────
        for clog in CAMPFIRE_LOGS:
            entry = fm_data.get(clog.sym)
            if entry is None:
                logger.warning(
                    f"CampfirePlugin: {clog.sym} not in LOGS, skipping")
                continue
            obj_id, level, xp = entry
            anim_id = None
            if clog.anim_sym:
                anim_id = seq_ids.get(clog.anim_sym)
                if anim_id is None:
                    logger.error(
                        f"CampfirePlugin: seq miss {clog.anim_sym!r}")
                    errors += 1
            name = self._obj_name(server, clog.sym)
            self._logs[obj_id] = _CampfireLog(
                obj_id=obj_id, level=level, xp=xp, name=name,
                initial_ticks=clog.initial_ticks,
                log_ticks=clog.log_ticks, anim_id=anim_id,
            )

        # ── resolve campfire loc ids ─────────────────────────────
        for sym in CAMPFIRE_LOCS:
            try:
                loc_id = resolve_sym("loc", sym)
                self._campfire_loc_ids.add(loc_id)
                self._campfire_sym_to_id[sym] = loc_id
            except KeyError as e:
                logger.error(f"CampfirePlugin: campfire loc miss {e}")
                errors += 1

        # ── resolve convertible fire ids ─────────────────────────
        for sym in CONVERTIBLE_FIRES:
            try:
                self._convertible_fire_ids.add(resolve_sym("loc", sym))
            except KeyError as e:
                logger.error(f"CampfirePlugin: fire loc miss {e}")
                errors += 1

        # ── fire → campfire id mapping ───────────────────────────
        default_id = self._campfire_sym_to_id.get(CAMPFIRE_DEFAULT)
        for fire_sym in CONVERTIBLE_FIRES:
            try:
                fire_id = resolve_sym("loc", fire_sym)
            except KeyError:
                continue
            campfire_sym = FIRE_TO_CAMPFIRE.get(
                fire_sym, CAMPFIRE_DEFAULT)
            campfire_id = self._campfire_sym_to_id.get(
                campfire_sym, default_id)
            if campfire_id is not None:
                self._fire_to_campfire_id[fire_id] = campfire_id

        # ── misc syms ────────────────────────────────────────────
        self._rest_anim_id = seq_ids.get(REST_ANIM_SYM)
        if self._rest_anim_id is None:
            logger.error(
                f"CampfirePlugin: rest anim miss {REST_ANIM_SYM!r}")
            errors += 1
        try:
            self._tinderbox_id = resolve_sym("obj", "tinderbox")
        except KeyError:
            pass
        try:
            self._ashes_id = resolve_sym("obj", "ashes")
        except KeyError as e:
            logger.error(f"CampfirePlugin: ashes miss {e}")
            errors += 1

        if errors:
            logger.warning(
                f"CampfirePlugin: {errors} sym error(s) — "
                f"partial functionality")

        # ── register loc_u_obj: each campfire-eligible log ───────
        # Uses "loc_u_obj" (item-centric) — probed AFTER loc_u, so
        # no conflict with cooking (which also uses loc_u_obj for
        # raw food, keyed on different obj ids).
        regs = 0
        for log_id in self._logs:
            on_op_loc_u_obj(bus, log_id, self._on_loc_use)
            regs += 1

        # ── register campfire ops 1/2/3 ──────────────────────────
        for cf_id in self._campfire_loc_ids:
            on_op_loc(bus, 1, cf_id, self._on_tend_menu)
            on_op_loc(bus, 2, cf_id, self._on_check)
            on_op_loc(bus, 3, cf_id, self._on_rest)
            regs += 3

        # ── player_tick for tend loop ────────────────────────────
        bus.subscribe_unbound("player_tick", self._tend_tick)

        # ── production-task mutex ────────────────────────────────
        from api.skills.production_task import register
        register("_campfire_tend_task")

        logger.info(
            f"CampfirePlugin: {len(self._logs)} log(s), "
            f"{len(self._campfire_loc_ids)} campfire loc(s), "
            f"{regs} handler(s)")

    # ── helpers ──────────────────────────────────────────────────

    @staticmethod
    def _obj_name(server, sym):
        defs = getattr(server, "entity_defs", None)
        if defs is not None:
            entry = getattr(defs, "objs_by_sym", {}).get(sym)
            if entry is not None and entry.name != "null":
                return entry.name
        return sym.replace("_", " ").capitalize()

    def _has_tinderbox(self, session):
        if self._tinderbox_id is None:
            return False
        from engine.game.inv import _get_inv
        for slot in _get_inv(session):
            if slot is not None and slot[0] == self._tinderbox_id:
                return True
        return False

    def _best_log(self, session):
        """Highest-level campfire log the player can burn and has."""
        from api.stats.stats import STAT_FIREMAKING
        from engine.game.inv import _get_inv
        fm_level = session.stats[STAT_FIREMAKING][0]
        best = None
        for slot in _get_inv(session):
            if slot is None:
                continue
            clog = self._logs.get(slot[0])
            if clog is None or fm_level < clog.level:
                continue
            if best is None or clog.level > best.level:
                best = clog
        return best

    def _campfire_remaining(self, x, z, level):
        from content.skills.firemaking.campfire_defs import (
            CAMPFIRE_MAX_TICKS,
        )
        expiry = self._campfire_expiry.get((x, z, level))
        if expiry is None:
            return CAMPFIRE_MAX_TICKS
        return max(0, expiry - self.server.tick)

    def _campfire_nearby(self, x, z, level, min_dist):
        """True if any campfire loc exists within min_dist tiles."""
        lworld = self.server.loc_world
        layer = lworld._shape_to_layer(10)
        for dx in range(-min_dist, min_dist + 1):
            for dz in range(-min_dist, min_dist + 1):
                entry = lworld._changes.get(
                    (x + dx, z + dz, level, layer))
                if (entry is not None
                        and not entry.get("deleted")
                        and entry.get("id") in
                        self._campfire_loc_ids):
                    return True
        return False

    # ── loc_u_obj handler ────────────────────────────────────────

    def _on_loc_use(self, session=None, dispatcher=None,
                    info=None, **_):
        """Player used a log on a loc. Route to convert or tend."""
        if info is None:
            return
        loc_id = info.get("id")
        clog = self._logs.get(info.get("obj"))
        if clog is None:
            return

        if loc_id in self._convertible_fire_ids:
            self._light_campfire(session, info, clog)
        elif loc_id in self._campfire_loc_ids:
            self._start_tend(session, info, clog)

    # ── fire → campfire conversion ───────────────────────────────

    def _light_campfire(self, session, info, clog):
        from content.skills.firemaking.campfire_defs import (
            CAMPFIRE_MIN_DISTANCE, CAMPFIRE_LOC_SHAPE,
            CAMPFIRE_LOC_ROTATION, MSG_NEARBY, MSG_NEED_TINDERBOX,
        )
        from content.skills.firemaking.firemaking_defs import (
            MSG_LEVEL_FMT,
        )
        from api.stats.stats import STAT_FIREMAKING

        if not self._has_tinderbox(session):
            _mes(session, MSG_NEED_TINDERBOX)
            return

        fm_level = session.stats[STAT_FIREMAKING][0]
        if fm_level < clog.level:
            _mes(session, MSG_LEVEL_FMT.format(
                level=clog.level, name=clog.name.lower()))
            return

        fire_x, fire_z = info["x"], info["z"]
        fire_level = session.cur_level

        if self._campfire_nearby(fire_x, fire_z, fire_level,
                                 CAMPFIRE_MIN_DISTANCE):
            _mes(session, MSG_NEARBY)
            return

        campfire_loc_id = self._fire_to_campfire_id.get(info["id"])
        if campfire_loc_id is None:
            return

        # Remove the existing fire
        lworld = self.server.loc_world
        shape = CAMPFIRE_LOC_SHAPE
        angle = CAMPFIRE_LOC_ROTATION
        lworld.remove_loc(fire_x, fire_z, fire_level,
                          info["id"], shape, angle)

        # Cancel any pending fire revert
        revert_key = f"fire_{fire_x}_{fire_z}_{fire_level}"
        lworld._revert_queue = [
            (t, k, f) for (t, k, f) in lworld._revert_queue
            if k != revert_key
        ]

        # Remove one log from inventory
        from engine.game.inv import _get_inv, inv_send, inv_remove
        inv = _get_inv(session)
        inv_remove(inv, clog.obj_id, 1)
        inv_send(session, inv)

        # Place the campfire
        self._spawn_campfire(fire_x, fire_z, fire_level,
                             campfire_loc_id, shape, angle,
                             max(clog.initial_ticks, 1))

    # ── campfire spawn / extend / expire ─────────────────────────

    def _spawn_campfire(self, x, z, level, loc_id, shape, angle,
                        duration):
        from content.skills.firemaking.campfire_defs import (
            CAMPFIRE_MAX_TICKS,
        )
        duration = max(1, min(duration, CAMPFIRE_MAX_TICKS))
        lworld = self.server.loc_world
        lworld.place_loc(x, z, level, loc_id, shape, angle)

        self._campfire_expiry[(x, z, level)] = (
            self.server.tick + duration)

        revert_key = f"campfire_{x}_{z}_{level}"
        ashes_id = self._ashes_id
        server = self.server
        cf_expiry = self._campfire_expiry

        def _expire(all_sessions):
            lworld.remove_loc(x, z, level, loc_id, shape, angle)
            cf_expiry.pop((x, z, level), None)
            from engine.game.ground_obj import get_ground_objs
            get_ground_objs().spawn_and_send(
                list(all_sessions.values()) if all_sessions
                else None,
                ashes_id, 1, x, z, level=level,
                despawn_ticks=200, tick=server.tick,
            )

        lworld.schedule_revert(revert_key, _expire, ticks=duration)

    def _extend_campfire(self, x, z, level, loc_id, shape, angle,
                         add_ticks):
        from content.skills.firemaking.campfire_defs import (
            CAMPFIRE_MAX_TICKS,
        )
        remaining = self._campfire_remaining(x, z, level)
        new_duration = max(1, min(remaining + add_ticks,
                                  CAMPFIRE_MAX_TICKS))
        lworld = self.server.loc_world
        lworld.remove_loc(x, z, level, loc_id, shape, angle)

        revert_key = f"campfire_{x}_{z}_{level}"
        lworld._revert_queue = [
            (t, k, f) for (t, k, f) in lworld._revert_queue
            if k != revert_key
        ]
        self._spawn_campfire(x, z, level, loc_id, shape, angle,
                             new_duration)

    # ── tend-to ──────────────────────────────────────────────────

    def _on_tend_menu(self, session=None, info=None, **_):
        """Op1 (Tend-to): pick best log, start tending."""
        if info is None:
            return
        from content.skills.firemaking.campfire_defs import (
            MSG_NEED_TINDERBOX, MSG_NO_LOGS,
        )
        if not self._has_tinderbox(session):
            _mes(session, MSG_NEED_TINDERBOX)
            return
        clog = self._best_log(session)
        if clog is None:
            _mes(session, MSG_NO_LOGS)
            return
        self._start_tend(session, info, clog)

    def _start_tend(self, session, info, clog):
        from content.skills.firemaking.campfire_defs import (
            MSG_NEED_TINDERBOX,
        )
        from content.skills.firemaking.firemaking_defs import (
            MSG_LEVEL_FMT,
        )
        from api.stats.stats import STAT_FIREMAKING
        from engine.game.inv import _get_inv

        if not self._has_tinderbox(session):
            _mes(session, MSG_NEED_TINDERBOX)
            return

        fm_level = session.stats[STAT_FIREMAKING][0]
        if fm_level < clog.level:
            _mes(session, MSG_LEVEL_FMT.format(
                level=clog.level, name=clog.name.lower()))
            return

        # Verify log in inventory
        if not any(s is not None and s[0] == clog.obj_id
                   for s in _get_inv(session)):
            return

        loc_id = info.get("id") if isinstance(info, dict) else info
        if loc_id not in self._campfire_loc_ids:
            return

        camp_x = info["x"] if isinstance(info, dict) else session.cur_x
        camp_z = info["z"] if isinstance(info, dict) else session.cur_z

        from api.skills.production_task import cancel_others
        cancel_others(session, keep="_campfire_tend_task")

        session._campfire_tend_task = _TendTask(
            clog=clog, loc_id=loc_id,
            camp_x=camp_x, camp_z=camp_z,
            camp_level=session.cur_level,
            next_tick=self.server.tick,
        )

    # ── tend tick loop ───────────────────────────────────────────

    def _tend_tick(self, session=None, tick=None, **_):
        tend = getattr(session, "_campfire_tend_task", None)
        if tend is None or tick < tend.next_tick:
            return
        self._process_tend(session, tend, tick)

    def _process_tend(self, session, tend, tick):
        from content.skills.firemaking.campfire_defs import (
            CAMPFIRE_TEND_INTERVAL, CAMPFIRE_LOC_SHAPE,
            CAMPFIRE_LOC_ROTATION, MSG_NEED_TINDERBOX,
        )
        from api.stats.stats import STAT_FIREMAKING
        from engine.game.inv import _get_inv, inv_send, inv_remove

        clog = tend.clog

        # ── validation (OpenRune canTend) ────────────────────────
        if not self._has_tinderbox(session):
            _mes(session, MSG_NEED_TINDERBOX)
            session._campfire_tend_task = None
            return

        inv = _get_inv(session)
        if not any(s is not None and s[0] == clog.obj_id
                   for s in inv):
            session._campfire_tend_task = None
            return

        if session.stats[STAT_FIREMAKING][0] < clog.level:
            session._campfire_tend_task = None
            return

        # Verify campfire still exists
        x, z, level = tend.camp_x, tend.camp_z, tend.camp_level
        lworld = self.server.loc_world
        layer = lworld._shape_to_layer(CAMPFIRE_LOC_SHAPE)
        entry = lworld._changes.get((x, z, level, layer))
        if (entry is None or entry.get("deleted")
                or entry.get("id") not in self._campfire_loc_ids):
            session._campfire_tend_task = None
            return

        current_loc_id = entry["id"]

        # ── tend action ──────────────────────────────────────────
        if clog.anim_id is not None:
            from api.player_output.output import _play_player_anim
            _play_player_anim(session, session.combat,
                              clog.anim_id, prio=0)

        self._extend_campfire(x, z, level, current_loc_id,
                              CAMPFIRE_LOC_SHAPE,
                              CAMPFIRE_LOC_ROTATION,
                              clog.log_ticks)

        from api.skills.skill_xp import stat_advance
        stat_advance(session, STAT_FIREMAKING, clog.xp)

        inv_remove(inv, clog.obj_id, 1)
        inv_send(session, inv)

        tend.next_tick = tick + CAMPFIRE_TEND_INTERVAL

    # ── Check (op2) ──────────────────────────────────────────────

    def _on_check(self, session=None, info=None, **_):
        if info is None:
            return
        from content.skills.firemaking.campfire_defs import (
            STATUS_MESSAGES,
        )
        remaining = self._campfire_remaining(
            info["x"], info["z"], session.cur_level)
        for threshold, message in STATUS_MESSAGES:
            if remaining <= threshold:
                _mes_filtered(session, message)
                return
        _mes_filtered(session, STATUS_MESSAGES[-1][1])

    # ── Rest (op3) ───────────────────────────────────────────────

    def _on_rest(self, session=None, **_):
        if self._rest_anim_id is not None:
            from api.player_output.output import _play_player_anim
            _play_player_anim(session, session.combat,
                              self._rest_anim_id, prio=0)


# ── internal types ───────────────────────────────────────────────

class _CampfireLog:
    """A campfire-eligible log with all data resolved."""
    __slots__ = ("obj_id", "level", "xp", "name",
                 "initial_ticks", "log_ticks", "anim_id")

    def __init__(self, obj_id, level, xp, name,
                 initial_ticks, log_ticks, anim_id):
        self.obj_id = obj_id
        self.level = level
        self.xp = xp
        self.name = name
        self.initial_ticks = initial_ticks
        self.log_ticks = log_ticks
        self.anim_id = anim_id


class _TendTask:
    """Active campfire tending action on a session."""
    __slots__ = ("clog", "loc_id",
                 "camp_x", "camp_z", "camp_level",
                 "next_tick")

    def __init__(self, clog, loc_id,
                 camp_x, camp_z, camp_level, next_tick):
        self.clog = clog
        self.loc_id = loc_id
        self.camp_x = camp_x
        self.camp_z = camp_z
        self.camp_level = camp_level
        self.next_tick = next_tick


# ── message helpers ──────────────────────────────────────────────

def _mes(session, text):
    from api.player_output.ui_api import mes
    mes(session, text)


def _mes_filtered(session, text):
    from api.player_output.ui_api import mes
    mes(session, text)