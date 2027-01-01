import logging
from collections.abc import Callable
from dataclasses import dataclass, replace

from engine.game.inv import _get_inv, inv_has
from engine.world import current_world, same_area
from net.session_output import send as send_packet
from api.mechanics.service_payment import COINS, pay_service_fee

from api.instances import instance_kill_timer, instance_timing
from api.instances.instance_npcs import InstanceNpcs
from api.instances.instance_session import InstanceSession, ACTIVE, GRACE, RECLAIM
from api.instances.instance_settings import (
    get_settings,
    INSTANCE_ARENA_EXPIRED_MESSAGE,
)

logger = logging.getLogger("rsprox.instances.manager")


# ======================================================================
# Default side-effect implementations (injectable for tests)
# ======================================================================

def _default_mes(session, text):
    from net.social_codecs import game_message
    send_packet(session, *game_message(text), "INSTANCE_MES")


def _default_telejump(session, x, z, level):
    from engine.game.movement import telejump
    telejump(session, x, z, level)


# ======================================================================
# Manager
# ======================================================================

@dataclass(slots=True)
class _ScheduledAction:
    due: int
    callback: Callable[[], None]
    session: InstanceSession | None = None

    def current(self, sessions):
        return self.session is None or sessions.get(self.session.id) is self.session


class InstanceManager:
    def __init__(self, server,
                 mes=_default_mes, do_telejump=_default_telejump):
        self._server = server
        self._mes = mes
        self._telejump = do_telejump

        self.boundaries = {}
        self._next_id = 1
        self.sessions = {}              # inst_id -> InstanceSession
        self.owner_index = {}           # username -> inst_id
        self.npcs = InstanceNpcs(server.npc_world, self.sessions, self._tick)
        self.kill_bests = {}            # (username, key) -> ticks
        self._scheduled: list[_ScheduledAction] = []

    def register_boundary(self, key, process):
        """A script owns admission on every approach, including stationary retries."""
        self.boundaries[key] = (get_settings(key), process)

    def login_position(self, x, z, level):
        for spec, _ in self.boundaries.values():
            if spec.boundary(x, z, level):
                return spec.exit_coord
        return x, z, level

    def sync_area(self, player):
        area = getattr(player, "private_area", None)
        if area is not None and not area.spec.boundary(player.cur_x, player.cur_z, player.cur_level):
            self.leave(player, area)
        for spec, process in self.boundaries.values():
            if spec.boundary(player.cur_x, player.cur_z, player.cur_level):
                process(player)
                return

    def _new_area(self, owner, spec, access="private", code=None):
        area = InstanceSession(self._next_id, owner, spec.key, replace(spec),
                               access=access, access_code=code)
        self._next_id += 1
        area.loc_world = self._server.loc_world.private_view(area)
        self.sessions[area.id] = area
        return area

    def open_area(self, player, key):
        """Create a private area on the real map without reserving a copy slot."""
        spec = get_settings(key)
        if spec.boundary is None or not spec.boundary(player.cur_x, player.cur_z, player.cur_level):
            return None
        area = self._new_area(self._pid(player), spec)
        try:
            self._start_session(area, self._tick())
            self.finalize_entry(player, area)
        except Exception:
            self.destroy(area)
            raise
        return area

    def _set_area(self, player, area):
        from api.combat.npc_targeting import disengage_on_logout
        from engine.game.movement import _reset_route, occupy_player_tile, reset_trail
        from engine.interact.interaction_state import clear_interaction

        old = getattr(player, "private_area", None)
        if old is area:
            return
        if getattr(player, "combat", None) is not None:
            disengage_on_logout(self._server.npc_world, player)
            combat = player.combat
            combat.target_index = combat.aggressive_npc_life = None
            combat.incoming_hits.clear()
            combat.pending_hits.clear()
            combat.player_retaliate_queue.clear()
        clear_interaction(player)
        if getattr(player, "target_x", -1) >= 0 or getattr(player, "_route", None):
            _reset_route(player)
        reset_trail(player, relocated=True)
        player.private_area = area
        target = getattr(getattr(player, "_pet", None), "target", None)
        if target is not None:
            world = self._server.npc_world
            pet = target.resolve(world)
            if pet is not None:
                world.transfer_area(pet, area)
        player.last_processed_area_coord = None
        player._collision_ref = (area.loc_world.collision if area else old.loc_world.collision.base)
        if getattr(player, "_occupied_tile", None) is not None:
            occupy_player_tile(player)

    def create(self, owner, key, current_tick, access="private", code=None):
        owner_id = self._pid(owner)
        if owner_id in self.owner_index:
            return ("failed", "You already have an active instance.")
        spec = get_settings(key)
        if spec is None:
            return ("failed", f"Unknown instance type '{key}'.")
        fee = spec.fee
        shortfall = ("failed", f"You need {fee:,} coins to create this instance.")
        if fee > 0 and not inv_has(_get_inv(owner), COINS, fee):
            return shortfall

        # Walk-in areas have no menu destination.
        if spec.enter_coord is None or not spec.boundary(*spec.enter_coord, spec.src_level):
            return ("failed", "This area must be entered on foot.")
        origin = owner.cur_x, owner.cur_z, owner.cur_level
        session = self._new_area(owner_id, spec, access, code)
        self.owner_index[owner_id] = session.id
        try:
            self._start_session(session, current_tick)
            if self.sessions.get(session.id) is not session:
                return ("failed", "That instance no longer exists.")
            deferred = session.spec.spawn_on_first_join
            if session.spec.npc_spawns and not deferred and not self.npcs.spawn_configured(session, current_tick):
                self.destroy(session)
                return ("failed", "No NPC space available, try again shortly.")
            if not self._attach_visitor(owner, session, origin):
                self.destroy(session)
                return ("failed", "Instance entry cancelled.")
            # Creation includes the owner's first join. Deferred spawns still precede payment.
            if deferred and not self.npcs.spawn_configured(session, current_tick):
                self.destroy(session)
                return ("failed", "No NPC space available, try again shortly.")
        except Exception:
            self.destroy(session)
            raise

        # Start listeners may have changed the backpack. Charge its live contents once.
        if fee > 0:
            from api.player_output.output import _send_inv
            funds = pay_service_fee(owner, fee, allow_bank=False)
            if funds is None:
                self.destroy(session)
                return shortfall
            _send_inv(owner, funds.inv_id, funds)
        logger.info("Instance created: id=%s key=%s owner=%s", session.id, key, owner_id)
        return ("created", session, self._enter_coord(session))

    def session_for_owner(self, owner_id):
        inst_id = self.owner_index.get(owner_id.lower())
        if inst_id is None:
            return None
        session = self.sessions.get(inst_id)
        if session is None:
            self.owner_index.pop(owner_id.lower(), None)
        return session

    def session_owned_by(self, key, owner_id):
        session = self.session_for_owner(owner_id)
        if session is None or (key is not None and session.key != key):
            return None
        return session

    def session_for_player(self, player):
        area = getattr(player, "private_area", None)
        if area is not None and self.sessions.get(area.id) is area and area.players.get(self._pid(player)) is player:
            return area
        return None

    def session_for_id(self, inst_id):
        return self.sessions.get(inst_id)

    def sessions_for_key(self, key):
        return [s for s in self.sessions.values() if s.key == key]

    def session_for_member_name(self, name, key=None):
        """Find a session by owner/occupant username (join-by-name)."""
        name = name.strip().lower()
        for session in self.sessions.values():
            if key is not None and session.key != key:
                continue
            if session.owner == name or name in session.occupants:
                return session
        return None

    # ------------------------------------------------------------------
    # Join / enter / leave
    # ------------------------------------------------------------------
    def entry_failure(self, player, session, current_tick=None):
        """Recheck the live roster after any menu or movement delay."""
        player_id = self._pid(player)
        if session.state == GRACE:
            return "That instance is ending and no longer accepts players."
        if player_id not in session.occupants and session.is_full():
            return "That instance is full."
        if self.sessions.get(session.id) is not session:
            return "That instance no longer exists."
        if not session.players:
            # An empty ACTIVE room is still being created or torn down.
            if session.state != RECLAIM:
                return "That instance no longer exists."
            if session.is_expired(current_tick if current_tick is not None else self._tick()):
                return "That instance no longer exists."
        if self.session_for_owner(session.owner) is not session:
            return "This area cannot be joined through the instance menu."
        return None

    def join(self, player, session, current_tick=None, code=None, force_access=False):
        """Validate access and attach before the ordinary jump."""
        player_id = self._pid(player)
        if not force_access and not self._can_join(player_id, session, code):
            return ("failed", "You do not have access to that instance.")
        if session.state == RECLAIM and current_tick is None:
            current_tick = self._tick()
        failure = self.entry_failure(player, session, current_tick)
        if failure:
            return ("failed", failure)
        origin = player.cur_x, player.cur_z, player.cur_level
        if session.state == RECLAIM and not session.arena_expired:
            if not self._can_attach(player):
                return ("failed", "Instance entry cancelled.")
            if not self.npcs.spawn_configured(session, current_tick, replace=True):
                return ("failed", "No NPC space available, try again shortly.")
            try:
                self._start_session(session, current_tick)
            except Exception:
                self.destroy(session)
                raise
        if not self._attach_visitor(player, session, origin):
            if session.state == ACTIVE and not session.players:
                self.destroy(session)
            return ("failed", "Instance entry cancelled.")
        self.cancel_pending_entry(player)
        return ("joined", session, self._enter_coord(session))

    @staticmethod
    def _can_attach(player, area=None):
        return (player.logged_in and player.hp > 0 and player.combat.dying_ticks < 0
                and player.private_area is area)

    def _attach_visitor(self, player, session, origin):
        # Start and join listeners can move a visitor or retire the session.
        def present(area):
            return (self._can_attach(player, area)
                    and (player.cur_x, player.cur_z, player.cur_level) == origin
                    and self.sessions.get(session.id) is session)

        if not present(None):
            return False
        attached = False
        try:
            self.finalize_entry(player, session)
            attached = present(session)
            return attached
        finally:
            if not attached and player.private_area is session:
                self.leave(player, session)

    def finalize_entry(self, player, session):
        """Commit live membership before a jump or at a walk-in boundary."""
        player_id = self._pid(player)
        if self.sessions.get(session.id) is not session or player_id in session.occupants:
            return
        previous = self.session_for_player(player)
        if previous is not None and previous is not session:
            self.leave(player, previous)
        self._set_area(player, session)
        session.add_occupant(player)
        self._publish("instance_player_join", player=player,
                      key=session.key, instance_id=session.id,
                      owner_id=session.owner)

    def cancel_pending_entry(self, player):
        """Abandon only an empty reservation, never a guest's live room or loot grace."""
        owned = self.session_for_owner(self._pid(player))
        if owned is not None and owned.state == RECLAIM and not owned.players:
            self.destroy(owned)

    def handle_logout(self, player, current_tick=None):
        session = self.session_for_player(player)
        if session is not None:
            exit_coord = self.leave(player, session, current_tick, logout=True)
            player.cur_x, player.cur_z, player.cur_level = exit_coord
        elif self._server._players.get(player.player_index) is player:
            self.cancel_pending_entry(player)

    # ------------------------------------------------------------------
    # Boss kill → grace
    # ------------------------------------------------------------------
    def handle_boss_kill(self, session, npc, current_tick):
        if not session.spec.counts_as_boss(npc):
            return
        instance_kill_timer.complete(session, npc, current_tick, self._players_in(session),
                                     self.kill_bests, self._mes)

        if session.state != ACTIVE or not session.grace_pending:
            return
        if self._is_boss_alive(session):
            return
        self._begin_grace(session, current_tick)

    # ------------------------------------------------------------------
    # Controller phase
    # ------------------------------------------------------------------
    def process_tick(self, current_tick):
        """Run due callbacks before reconciling membership and advancing timers."""
        if self._scheduled:
            # Freeze this turn before dispatch. A callback can retire another
            # due action's room or enqueue new work for the next turn.
            due = []
            pending = []
            for action in self._scheduled:
                if action.due <= current_tick:
                    due.append(action)
                else:
                    pending.append(action)
            self._scheduled = pending
            for action in due:
                try:
                    if action.current(self.sessions):
                        action.callback()
                except Exception:
                    logger.exception("scheduled instance action failed")

        # Keep the phase barriers. A failed reconciliation leaves occupancy
        # uncertain, so skip that instance's remaining work until next tick.
        failed = set()
        for phase in (self._reconcile_occupants, self._tick_timer):
            for inst_id, session in tuple(self.sessions.items()):
                if inst_id in failed or self.sessions.get(inst_id) is not session:
                    continue
                try:
                    phase(session, current_tick)
                except Exception:
                    failed.add(inst_id)
                    logger.exception("Instance %s id=%s failed in %s at tick %s",
                                     session.key, inst_id, phase.__name__, current_tick)

    def _reconcile_occupants(self, session, current_tick):
        for player in self._players_in(session):
            if (not player.logged_in or self._server._players.get(player.player_index) is not player
                    or player.private_area is not session
                    or not session.spec.boundary(player.cur_x, player.cur_z, player.cur_level)):
                self.leave(player, session, current_tick, logout=not player.logged_in)

    def _tick_timer(self, session, current_tick):
        if session.state == ACTIVE:
            self._tick_active_timer(session, current_tick)
        elif session.state == GRACE:
            self._tick_grace_timer(session, current_tick)
        elif session.is_expired(current_tick):
            self.destroy(session)

    def _tick_active_timer(self, session, current_tick):
        limit = session.spec.time_limit_ticks
        if limit is None or not session.occupants:
            return
        elapsed = session.elapsed_ticks(current_tick)
        remaining = limit - elapsed

        self._publish("instance_time_tick", key=session.key,
                      instance_id=session.id, owner_id=session.owner,
                      current_tick=current_tick, elapsed_ticks=elapsed,
                      remaining_ticks=remaining)

        for label in instance_timing.warnings(remaining, limit, session.time_warnings_sent):
            self._message_occupants(session, f"Your instance will end in {label}.")

        if remaining <= 0:
            if session.mark_arena_expired():
                self._message_occupants(
                    session, f"<col=ff0000>{INSTANCE_ARENA_EXPIRED_MESSAGE}</col>")
            if self._is_boss_alive(session):
                session.mark_grace_pending()
                return
            self._begin_grace(session, current_tick)

    def _tick_grace_timer(self, session, current_tick):
        remaining = session.state_deadline - current_tick
        if session.occupants:
            for label in instance_timing.warnings(remaining, session.spec.grace_ticks,
                                                  session.grace_warnings_sent):
                self._message_occupants(session, f"You will be removed from the instance in {label}.")
        if remaining <= 0:
            self._expire_grace(session)

    # ------------------------------------------------------------------
    # Grace / destroy
    # ------------------------------------------------------------------
    def _begin_grace(self, session, current_tick):
        if session.state == GRACE:
            return
        self.npcs.clear(session)
        session.enter_grace(current_tick)
        label = instance_timing.format_remaining(session.spec.grace_ticks)
        self._message_occupants(
            session, f"The instance timer has ended. You have {label} "
                     f"to collect loot before being removed.")

    def _expire_grace(self, session):
        ex, ez, elevel = session.spec.exit_coord
        for player in self._players_in(session):
            self._telejump(player, ex, ez, elevel)
            self.leave(player, session)
        self.destroy(session)

    def destroy(self, session):
        if self.sessions.get(session.id) is not session:
            return
        session.destroyed = True
        del self.sessions[session.id]
        self._discard_stale_actions()
        try:
            self._publish("instance_ended", key=session.key, instance=session,
                          instance_id=session.id, owner_id=session.owner)
        except Exception:
            logger.exception(f"instance_ended handler failed "
                             f"for {session.key} id={session.id}")
        players = self._players_in(session)
        if self.owner_index.get(session.owner) == session.id:
            del self.owner_index[session.owner]
        session.players.clear()
        for player in players:
            self._notify_leave(player, session)
        for player in players:
            self._retry_exit(player, session)
        self._finish_destroy(session)

    def exit(self, player, session):
        self.leave(player, session)
        self._jump_exit(player, session)

    def _retry_exit(self, player, session):
        # An already departed player or replacement login no longer belongs to this exit.
        if (self._server._players.get(player.player_index) is not player or not player.logged_in
                or player.private_area is not None
                or not session.spec.boundary(player.cur_x, player.cur_z, player.cur_level)):
            return
        self._jump_exit(player, session)

    def _jump_exit(self, player, session):
        try:
            self._telejump(player, *session.spec.exit_coord)
        except Exception:
            logger.exception("Instance %s exit failed for %s", session.id, player.username)
            self.schedule(1, lambda: self._retry_exit(player, session))

    def _finish_destroy(self, session):
        try:
            self.npcs.clear(session)
            self._server.ground_objs.clear_private(session)
            session.loc_world.close_private_view()
        except Exception:
            logger.exception("Instance %s cleanup failed", session.id)
            self.schedule(1, lambda: self._finish_destroy(session))

    def _notify_leave(self, player, session, *, logout=False):
        if getattr(player, "private_area", None) is session:
            self._set_area(player, None)
        try:
            self._publish("instance_player_leave", player=player, logout=logout,
                          _error_logger=logger if logout else None,
                          instance=session, key=session.key, instance_id=session.id,
                          owner_id=session.owner)
        except Exception:
            logger.exception(f"instance_player_leave handler failed "
                             f"for {player.username} in {session.key}")

    def leave(self, player, session, current_tick=None, *, logout=False):
        player_id = self._pid(player)
        if self.sessions.get(session.id) is not session or session.players.get(player_id) is not player:
            return session.spec.exit_coord
        if not session.spec.destroy_when_empty and current_tick is None:
            current_tick = self._tick()
        session.remove_occupant(player_id, current_tick)
        self._notify_leave(player, session, logout=logout)
        if not session.players and session.state == ACTIVE:
            self.destroy(session)
        return session.spec.exit_coord

    def _can_join(self, player_id, session, code):
        if session.access == "private":
            return player_id == session.owner
        if session.access == "friends":
            # The friends option currently permits anyone.
            return True
        if session.access == "code":
            return code is not None and code == session.access_code
        return False

    # ------------------------------------------------------------------
    def _is_boss_alive(self, session):
        spawn_types = {type_id for type_id, _, _ in session.spec.npc_spawns}
        return any(
            npc.hp > 0 and self.npcs.is_live(session, npc)
            and (session.spec.counts_as_boss(npc) or npc.type_id in spawn_types)
            for npc in self.npcs.members(session.id)
        )

    # ------------------------------------------------------------------
    # Plumbing
    # ------------------------------------------------------------------
    def _enter_coord(self, session):
        return (*session.spec.enter_coord, session.spec.src_level)

    def _start_session(self, session, current_tick):
        session.damage_contributions.clear()
        session.mark_started(current_tick)
        self._publish("instance_started", key=session.key,
                      instance_id=session.id, owner_id=session.owner,
                      started_at_tick=session.started_at_tick)

    def _message_occupants(self, session, text):
        for player in self._players_in(session):
            self._mes(player, text)

    def _players_in(self, session):
        return list(session.players.values())

    def _publish(self, event_type, **kwargs):
        bus = getattr(self._server, "bus", None)
        if bus is not None:
            bus.publish_unbound(event_type, **kwargs)

    def _tick(self):
        return getattr(self._server, "tick", 0)

    @staticmethod
    def _pid(player):
        return player.username.lower()

    def record_damage(self, npc, player, damage):
        """Credit damage for kill timing only within the same live area."""
        inst_id = self.npcs.instance_id(npc)
        if inst_id is None:
            return
        session = self.sessions.get(inst_id)
        if session is not None and same_area(npc, player):
            session.damage_contributions.record_player(
                player.username, damage)

    def spawn_room_npcs(self, session, spawns, ready, *, valid, replace=False):
        spawns = tuple(spawns)

        def attempt(replace=False):
            if not session.occupants or session.state != ACTIVE or not valid():
                return
            if self.npcs.ensure_group(session, spawns, ready=ready, replace=replace) is None:
                self.schedule(2, attempt, session=session)

        attempt(replace)

    def schedule(self, delay_ticks, fn, *, session=None):
        """Session work survives room changes. Unowned cleanup can outlive teardown."""
        action = _ScheduledAction(self._tick() + delay_ticks, fn, session)
        if action.current(self.sessions):
            self._scheduled.append(action)

    def _discard_stale_actions(self):
        self._scheduled = [action for action in self._scheduled if action.current(self.sessions)]



def get_instance_manager():
    return current_world().instance_manager


def in_multiway(session):
    """True when the player stands in a multiway instance (rsmod
    inMultiCombat).  Consulted by the combat single-combat gates -
    non-instance areas remain single-combat."""
    mgr = get_instance_manager()
    if mgr is None:
        return False
    inst = mgr.session_for_player(session)
    return bool(inst is not None and inst.spec.multiway)
