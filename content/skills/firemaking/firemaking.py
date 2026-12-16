"""
content/skills/firemaking/firemaking.py — Firemaking skill plugin.

Standalone PluginScript (NOT a GatheringLocPlugin/SkillPlugin, because
firemaking is item-on-item, not verb-on-loc). Closest architectural
sibling is cooking_combo.py.

Ported from OpenRune-Server:
    content/skills/firemaking/FiremakingAction.java  (action loop)
    content/skills/firemaking/FiremakingTool.java    (tool search)
    content/skills/firemaking/Firemaking.java        (data table)
    _shared/plugins/itemonitem/FiremakingItemAction.java  (held_u)

Mechanic flow:
    1.  held_u: player uses tinderbox/bow on logs (or vice versa)
    2.  Pre-check: level, tile free, not in bank
    3.  Remove logs from inv, spawn as floor item at player pos
    4.  Play tool animation, send "You attempt to light the logs."
    5.  Delay: quick-fire (1), success roll (2), or slow (4/8/12) ticks
    6.  On success: remove floor item, place fire LOC (shape 10, rot 1),
        schedule revert (200 ticks → ashes ground item),
        walk player 1 tile, award XP

Integration points:
    held_u dispatch       — player_input_process._handle_held_u
    GroundObjRegistry     — floor item spawn/remove for logs + ashes
    LocWorld.place_loc    — fire LOC placement
    LocWorld.schedule_revert — fire → ashes after 200 ticks
    stat_advance          — XP grant (STAT_FIREMAKING = 11)
    can_travel            — collision check for walk-away
"""

__all__ = ["FiremakingPlugin"]

import logging
import random

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_op_held_u, resolve_sym

logger = logging.getLogger("rsprox.firemaking")


class FiremakingPlugin(PluginScript):

    def __init__(self):
        self.server = None
        self.rng = random.Random()

        # ── resolved at startup ──────────────────────────────────
        # {obj_id: _ResolvedLog}
        self._logs = {}
        # [(obj_id, tool_ref), ...] — search order matches TOOLS
        self._tool_items = []
        self._ashes_id = None

    # ── data import (deferred to avoid top-level circular) ────────

    @staticmethod
    def _defs():
        from content.skills.firemaking.firemaking_defs import (
            LOGS, TOOLS, ASHES_SYM,
            FIRE_DURATION_TICKS, FIRE_LOC_TYPE, FIRE_LOC_ROTATION,
            QUICK_FIRE_WINDOW_TICKS, LEVEL_DIFF_MULTIPLIER,
            FAST_DELAY, SLOW_DELAY_OPTIONS,
            MSG_ATTEMPT, MSG_LIT, MSG_LIT_KINDLING,
            MSG_NO_TOOL, MSG_LEVEL_FMT, MSG_CANT_HERE, MSG_BANK,
        )
        return locals()

    # ── startup ──────────────────────────────────────────────────

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server

        # ── resolve syms ────────────────────────────────────────
        from content.skills.firemaking.firemaking_defs import (
            LOGS, TOOLS, ASHES_SYM,
        )
        errors = 0
        resolved_logs = {}
        for log in LOGS:
            try:
                obj_id = resolve_sym("obj", log.sym)
                fire_id = resolve_sym("loc", log.fire_sym)
                # Grab the obj name from entity_defs for messages
                name = self._obj_name(server, log.sym)
                resolved_logs[obj_id] = _ResolvedLog(
                    obj_id=obj_id, level=log.level, xp=log.xp,
                    fire_loc_id=fire_id, name=name,
                    is_kindling=(log.sym == "raids_wood"),
                )
            except KeyError as e:
                logger.error(f"FiremakingPlugin: sym miss {e}")
                errors += 1
        self._logs = resolved_logs

        resolved_tools = []
        for tool in TOOLS:
            for item_sym in tool.items:
                try:
                    obj_id = resolve_sym("obj", item_sym)
                    resolved_tools.append((obj_id, tool))
                except KeyError as e:
                    logger.error(f"FiremakingPlugin: tool sym miss {e}")
                    errors += 1
        self._tool_items = resolved_tools

        try:
            self._ashes_id = resolve_sym("obj", ASHES_SYM)
        except KeyError as e:
            logger.error(f"FiremakingPlugin: ashes sym miss {e}")
            errors += 1

        if errors:
            logger.warning(
                f"FiremakingPlugin: {errors} sym error(s) — "
                f"partial functionality")

        # ── register held_u: every (log, tool_item) pair ────────
        # The dispatcher tries both orientations, so one registration
        # per unordered pair suffices (cooking_combo / essence_pouch
        # precedent).
        registrations = 0
        for log_id in self._logs:
            for tool_id, _tool in self._tool_items:
                on_op_held_u(bus, log_id, tool_id, self._on_use)
                registrations += 1

        # ── subscribe to player_tick for the action loop ────────
        bus.subscribe_unbound("player_tick", self._action_tick)

        # ── register with production-task mutex ─────────────────
        from api.skills.production_task import register
        register("_fm_task")

        logger.info(
            f"FiremakingPlugin: {len(self._logs)} log(s), "
            f"{len(self._tool_items)} tool item(s), "
            f"{registrations} held_u pair(s)")

    # ── helpers ──────────────────────────────────────────────────

    @staticmethod
    def _obj_name(server, sym):
        """Get an item's display name from entity_defs, falling back
        to the sym name prettified."""
        defs = getattr(server, "entity_defs", None)
        if defs is not None:
            by_sym = getattr(defs, "objs_by_sym", {})
            entry = by_sym.get(sym)
            if entry is not None and entry.name != "null":
                return entry.name
        # Fallback: sym with underscores → spaces
        return sym.replace("_", " ").capitalize()

    def _find_tool(self, session):
        """Scan inventory for the first firemaking tool, in TOOLS
        order (tinderbox checked first). Returns (tool_obj_id, tool)
        or (None, None)."""
        from engine.game.inv import _get_inv
        inv = _get_inv(session)
        inv_ids = set()
        for slot in inv:
            if slot is not None:
                inv_ids.add(slot[0])
        for tool_id, tool in self._tool_items:
            if tool_id in inv_ids:
                return tool_id, tool
        return None, None

    def _tile_has_loc_type(self, x, z, level, shape):
        """Check if any loc with the given shape exists on a tile.
        Mirrors OpenRune World.getObjectWithType(location, type).
        Checks dynamic changes first, then static placements."""
        lworld = self.server.loc_world
        layer = lworld._shape_to_layer(shape)
        # Dynamic change on this layer?
        entry = lworld._changes.get((x, z, level, layer))
        if entry is not None:
            if entry.get("deleted"):
                return False
            return True
        # Static loc on this layer? Check loc_angles (covers all shapes).
        loc_angles = getattr(lworld, "loc_angles", None)
        if loc_angles:
            # loc_angles is keyed by (x, z, level, loc_id) — scan is
            # impractical.  For layer 2 (shapes 10, 11) the static map
            # will almost never have a fire.  Accept the false-negative
            # for static ground-decor.  Dynamic fires (the only thing we
            # place) are always in _changes.
            pass
        return False

    def _can_light_here(self, session, x, z, level):
        """True if a fire can be placed at (x, z, level)."""
        # No loc of type 10 or 11 already on the tile
        if self._tile_has_loc_type(x, z, level, 10):
            return False
        if self._tile_has_loc_type(x, z, level, 11):
            return False
        # Tile must not be fully blocked for walk
        collision = self.server.loc_world.collision
        flag = collision.get(x, z, level)
        # Full block = 0x200000 (BLOCK_WALK in collision_flags).
        # But fires have blockwalk=no, so we just need the tile itself
        # to be reachable.  If the tile has a full-walk block the player
        # can't even be standing on it, so this is a sanity guard.
        from engine.routefinder.collision_flags import BLOCK_WALK
        if flag & BLOCK_WALK:
            return False
        return True

    def _walk_away(self, session, x, z, level):
        """Try to walk the player 1 tile from (x, z). OpenRune order:
        west, east, north, south. Uses set_route for a 1-tile walk."""
        from engine.game.step_validator import can_travel
        from engine.game.movement import set_route
        collision = self.server.loc_world.collision
        for dx, dz in ((-1, 0), (1, 0), (0, 1), (0, -1)):
            if can_travel(collision, level, x, z, dx, dz):
                set_route(session, x + dx, z + dz)
                return True
        return False

    # ── held_u callback ──────────────────────────────────────────

    def _on_use(self, session=None, first_obj=None, first_slot=None,
                second_obj=None, second_slot=None, **_):
        """Item-on-item: logs + tinderbox/bow. Identify which is the
        log and which is the tool, then start the firemaking action."""
        log = self._logs.get(first_obj)
        log_slot = first_slot
        if log is None:
            log = self._logs.get(second_obj)
            log_slot = second_slot
        if log is None:
            return  # neither item is a log we know

        # Find the best tool in inventory (not just the one used —
        # OpenRune FiremakingTool.getAvailableTool scans the whole inv)
        _tool_id, tool = self._find_tool(session)
        if tool is None:
            from content.skills.firemaking.firemaking_defs import MSG_NO_TOOL
            _mes(session, MSG_NO_TOOL)
            return

        # Level check
        from api.stats.stats import STAT_FIREMAKING
        fm_level = session.stats[STAT_FIREMAKING][0]
        if fm_level < log.level:
            from content.skills.firemaking.firemaking_defs import (
                MSG_LEVEL_FMT,
            )
            _mes(session, MSG_LEVEL_FMT.format(
                level=log.level, name=log.name.lower()))
            return

        # Tile check
        x, z, level = session.cur_x, session.cur_z, session.cur_level
        if not self._can_light_here(session, x, z, level):
            from content.skills.firemaking.firemaking_defs import MSG_CANT_HERE
            _mes(session, MSG_CANT_HERE)
            return

        # ── start the action ─────────────────────────────────────
        # Cancel any active production run (cooking, smithing, etc.)
        from api.skills.production_task import cancel_others
        cancel_others(session, keep="_fm_task")

        # 1. Remove logs from inventory, spawn as floor item
        from engine.game.inv import _get_inv, inv_send
        inv = _get_inv(session)
        if log_slot < 0 or log_slot >= len(inv):
            return
        slot_entry = inv[log_slot]
        if slot_entry is None or slot_entry[0] != log.obj_id:
            return
        # Direct slot clear — __setitem__ auto-marks modified.
        # Slot-targeted (unlike inv_remove which scans from slot 0).
        # Matches OpenRune: player.getInventory().deleteItem(slot, logs).
        inv[log_slot] = None
        inv_send(session, inv)

        from engine.game.ground_obj import get_ground_objs
        gobj = get_ground_objs().spawn_and_send(
            session, log.obj_id, 1, x, z, level=level,
            receiver=getattr(session, "username", ""),
            despawn_ticks=200,
            tick=self.server.tick,
        )

        # 2. Animation + message
        from api.player_output.output import _play_player_anim
        _play_player_anim(session, session.combat,
                          tool.anim, prio=0)
        from content.skills.firemaking.firemaking_defs import MSG_ATTEMPT
        _mes_filtered(session, MSG_ATTEMPT)

        # 3. Calculate delay
        from content.skills.firemaking.firemaking_defs import (
            QUICK_FIRE_WINDOW_TICKS, LEVEL_DIFF_MULTIPLIER,
            FAST_DELAY, SLOW_DELAY_OPTIONS,
        )
        current_tick = self.server.tick
        last_light = getattr(session, "_fm_last_light_tick", -999)
        quick_fire = (current_tick - last_light) <= QUICK_FIRE_WINDOW_TICKS

        if quick_fire:
            delay = 1
        else:
            level_diff = fm_level - log.level
            success_pct = level_diff * LEVEL_DIFF_MULTIPLIER
            if success_pct > self.rng.randint(0, 99):
                delay = FAST_DELAY
            else:
                delay = self.rng.choice(SLOW_DELAY_OPTIONS)

        # 4. Store the pending action on the session
        session._fm_task = _FmTask(
            log=log,
            tool=tool,
            gobj=gobj,
            fire_x=x, fire_z=z, fire_level=level,
            target_tick=current_tick + delay,
        )

    # ── tick loop ────────────────────────────────────────────────

    def _action_tick(self, session=None, tick=None, **_):
        """player_tick: check if a pending firemaking action is ready."""
        task = getattr(session, "_fm_task", None)
        if task is None:
            return

        # Movement cancels the action (same as cooking)
        if (session.cur_x, session.cur_z) != (task.fire_x, task.fire_z):
            session._fm_task = None
            return

        if tick < task.target_tick:
            return  # not ready yet

        # ── light the fire ───────────────────────────────────────
        session._fm_task = None
        self._light(session, task, tick)

    def _light(self, session, task, tick):
        """Success: remove floor logs, place fire, walk away, XP."""
        from engine.game.ground_obj import get_ground_objs
        from content.skills.firemaking.firemaking_defs import (
            FIRE_LOC_TYPE, FIRE_LOC_ROTATION, FIRE_DURATION_TICKS,
            MSG_LIT, MSG_LIT_KINDLING,
        )

        x, z, level = task.fire_x, task.fire_z, task.fire_level

        # Verify the floor item is still there (someone may have
        # picked it up)
        registry = get_ground_objs()
        gobj = registry.find(task.log.obj_id, x, z, level=level,
                             receiver=getattr(session, "username", ""))
        if gobj is None:
            # Also try the original gobj ref in case find doesn't match
            gobj = task.gobj
            if gobj is None or gobj.uid not in registry._by_uid:
                return

        # Remove the floor logs
        if not registry.remove_and_send(session, gobj):
            return

        # Place fire LOC
        lworld = self.server.loc_world
        fire_loc_id = task.log.fire_loc_id
        shape = FIRE_LOC_TYPE       # 10
        angle = FIRE_LOC_ROTATION   # 1
        lworld.place_loc(x, z, level, fire_loc_id, shape, angle)

        # Schedule fire → ashes revert
        revert_key = f"fire_{x}_{z}_{level}"

        ashes_id = self._ashes_id
        server = self.server

        def _fire_expire(all_sessions):
            # Remove the fire LOC
            lworld.remove_loc(x, z, level, fire_loc_id, shape, angle)
            # Spawn ashes ground item (public, standard despawn)
            registry.spawn_and_send(
                list(all_sessions.values()) if all_sessions else None,
                ashes_id, 1, x, z, level=level,
                despawn_ticks=200,
                tick=server.tick,
            )

        lworld.schedule_revert(revert_key, _fire_expire,
                               ticks=FIRE_DURATION_TICKS)

        # Walk away (try west → east → north → south)
        self._walk_away(session, x, z, level)

        # Face the fire after walking
        session.player_info_state.set_face_square(x, z)

        # Award XP
        from api.stats.stats import STAT_FIREMAKING
        from api.skills.skill_xp import stat_advance
        stat_advance(session, STAT_FIREMAKING, task.log.xp)

        # Message
        msg = MSG_LIT_KINDLING if task.log.is_kindling else MSG_LIT
        _mes_filtered(session, msg)

        # Record last-light tick for quick-fire window
        session._fm_last_light_tick = tick


# ── internal types ───────────────────────────────────────────────

class _ResolvedLog:
    """A log type with all syms resolved to numeric ids."""
    __slots__ = ("obj_id", "level", "xp", "fire_loc_id",
                 "name", "is_kindling")

    def __init__(self, obj_id, level, xp, fire_loc_id,
                 name, is_kindling=False):
        self.obj_id = obj_id
        self.level = level
        self.xp = xp
        self.fire_loc_id = fire_loc_id
        self.name = name
        self.is_kindling = is_kindling


class _FmTask:
    """Pending firemaking action on a session."""
    __slots__ = ("log", "tool", "gobj",
                 "fire_x", "fire_z", "fire_level",
                 "target_tick")

    def __init__(self, log, tool, gobj,
                 fire_x, fire_z, fire_level, target_tick):
        self.log = log
        self.tool = tool
        self.gobj = gobj
        self.fire_x = fire_x
        self.fire_z = fire_z
        self.fire_level = fire_level
        self.target_tick = target_tick


# ── message helpers ──────────────────────────────────────────────

def _mes(session, text):
    from api.player_output.ui_api import mes
    mes(session, text)


def _mes_filtered(session, text):
    """Filtered game message — uses message type 105 (OpenRune
    Player.sendFilteredMessage). Falls back to regular mes if the
    filtered channel isn't wired yet."""
    # For now, route through standard mes. The filtered message
    # channel (message type 105) can be wired when the message
    # type system is implemented.
    from api.player_output.ui_api import mes
    mes(session, text)