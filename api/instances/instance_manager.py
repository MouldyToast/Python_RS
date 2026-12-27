import logging
from collections.abc import Callable
from dataclasses import dataclass, replace

from engine.game.inv import _get_inv, inv_has
from engine.world import current_world, same_area
from net.session_output import send as send_packet
from api.mechanics.service_payment import COINS, pay_service_fee

from api.instances import instance_kill_timer, instance_timing
from api.instances.instance_npcs import InstanceNpcs
from api.instances.instance_region import InstanceRegion, InstanceSpaceExhausted
from api.instances.instance_session import InstanceSession, ACTIVE, GRACE
from api.instances.instance_settings import (
    InstanceRoom, get_settings, SERVER_OWNER_ID,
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
    region: InstanceRegion | None = None

    def current(self, sessions):
        if self.session is None:
            return True
        return (sessions.get(self.session.id) is self.session
                and (self.region is None or self.session.region is self.region))


class InstanceManager:
    def __init__(self, region_manager, server,
                 mes=_default_mes, do_telejump=_default_telejump):
        self._regions_backend = region_manager
        self._server = server
        self._mes = mes
        self._telejump = do_telejump

        self.boundaries = {}
        self._next_id = 1
        self.sessions = {}              # inst_id -> InstanceSession
        self.owner_index = {}           # username -> inst_id
        self.player_index = {}          # copied rooms only, username -> inst_id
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
            self.leave(player, area, self._tick())
        for spec, process in self.boundaries.values():
            if spec.boundary(player.cur_x, player.cur_z, player.cur_level):
                process(player)
                return

    def _new_area(self, owner, spec, access="private", code=None):
        area = InstanceSession(self._next_id, owner, spec.key, replace(spec), None,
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
        from engine.game.movement import _reset_route, occupy_player_tile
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

    def _allocate_session(self, owner_id, spec, access, code=None, *, server_owned=False):
        if spec.boundary is not None:
            # A walk-in area (Vorkath) has no menu destination. Public visits
            # to ordinary terrain use the existing world, never a new session.
            if server_owned or not spec.boundary(*spec.enter_coord, spec.src_level):
                return None
            session = self._new_area(owner_id, spec, access, code)
            self.owner_index[owner_id] = session.id
            return session
        try:
            region = self._regions_backend.allocate(spec.region_ids, src_level=spec.src_level)
        except (ValueError, RuntimeError, OSError) as error:
            logger.warning("Instance allocation failed (%s): %s", spec.key, error)
            return None

        inst_id = self._next_id
        self._next_id += 1
        session = InstanceSession(
            inst_id, owner_id, spec.key, replace(spec), region,
            access=access, access_code=code, is_server_owned=server_owned)
        self.sessions[inst_id] = session
        if not session.is_server_owned:
            self.owner_index[owner_id] = inst_id
        return session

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

        session = self._allocate_session(owner_id, spec, access, code)
        if session is None:
            return ("failed", "No instance space available, try again shortly.")
        origin = (owner.cur_x, owner.cur_z, owner.cur_level) if session.region is None else None
        try:
            self._start_session(session, current_tick)
            if self.sessions.get(session.id) is not session:
                return ("failed", "That instance no longer exists.")
            if not spec.spawn_on_first_join and not self.npcs.spawn_configured(session, current_tick):
                self.destroy(session)
                return ("failed", "No NPC space available, try again shortly.")
            if origin is not None and not self._attach_visitor(owner, session, origin):
                self.destroy(session)
                return ("failed", "Instance entry cancelled.")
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
        logger.info("Instance created: id=%s key=%s owner=%s region_uid=%s",
                    session.id, key, owner_id, session.region.uid if session.region else None)
        return ("created", session, self._enter_coord(session))

    def create_server_owned(self, key, access="friends"):
        spec = get_settings(key)
        if spec is None:
            return None
        return self._allocate_session(SERVER_OWNER_ID, spec, access, server_owned=True)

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
        if area is not None:
            return area if self.sessions.get(area.id) is area else None
        return self.sessions.get(self.player_index.get(self._pid(player)))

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
    def entry_failure(self, player, session):
        """Check mutable room conditions both before joining and after a transition."""
        player_id = self._pid(player)
        if session.state == GRACE:
            return "That instance is ending and no longer accepts players."
        if player_id not in session.occupants and session.is_full():
            return "That instance is full."
        if self.sessions.get(session.id) is not session:
            return "That instance no longer exists."
        if session.region is None:
            if self.session_for_owner(session.owner) is not session:
                return "This area cannot be joined through the instance menu."
            return None
        if not self._regions_backend.is_active(session.region):
            self.destroy(session)
            return "That instance is no longer available. Please create a new instance."
        return None

    def join(self, player, session, current_tick, code=None, force_access=False):
        """Validate access and return ("joined", session, enter_coord)
        or ("failed", reason). Private areas attach before the jump.
        Copied rooms finalize after the transition."""
        player_id = self._pid(player)
        if not force_access and not self._can_join(player_id, session, code):
            return ("failed", "You do not have access to that instance.")
        failure = self.entry_failure(player, session)
        if failure:
            return ("failed", failure)
        if not session.occupants and not session.arena_expired:
            if not self.npcs.spawn_configured(session, current_tick, replace=True):
                return ("failed", "No NPC space available, try again shortly.")
            self._start_session(session, current_tick)
        if session.region is None:
            origin = player.cur_x, player.cur_z, player.cur_level
            if not self._attach_visitor(player, session, origin):
                return ("failed", "Instance entry cancelled.")
        self._abandon_owned_session_if_empty(player, session, current_tick)
        return ("joined", session, self._enter_coord(session))

    def _attach_visitor(self, player, session, origin):
        # Start and join listeners can move a visitor or retire the session.
        def present():
            return (player.logged_in and player.hp > 0 and player.combat.dying_ticks < 0
                    and (player.cur_x, player.cur_z, player.cur_level) == origin
                    and self.sessions.get(session.id) is session)

        if not present() or self.session_for_player(player) is not None:
            return False
        attached = False
        try:
            self.finalize_entry(player, session)
            attached = present() and player.private_area is session
            return attached
        finally:
            if not attached and player.private_area is session:
                self.leave(player, session, self._tick())

    def finalize_entry(self, player, session):
        """Commit membership after reaching the boundary or copied destination."""
        player_id = self._pid(player)
        if self.sessions.get(session.id) is not session or player_id in session.occupants:
            return
        previous = self.session_for_player(player)
        if previous is not None and previous is not session:
            self.leave(player, previous, self._tick())
        if session.region is None:
            self._set_area(player, session)
        else:
            self.player_index[player_id] = session.id
        session.add_occupant(player)
        self._publish("instance_player_join", player=player,
                      key=session.key, instance_id=session.id,
                      owner_id=session.owner)

    def cancel_pending_entry(self, player):
        session = self.session_for_owner(self._pid(player))
        if session is not None and not session.occupants:
            self.destroy(session)

    def leave(self, player, session, current_tick):
        """Remove the player; returns the (x, z, level) exit coord."""
        self._remove_occupant(session, self._pid(player), current_tick, player)
        return session.spec.exit_coord

    def handle_logout(self, player, current_tick):
        session = self.session_for_player(player)
        if session is not None:
            exit_coord = session.spec.exit_coord
            self._remove_occupant(session, self._pid(player), current_tick, player, logout=True)
            player.cur_x, player.cur_z, player.cur_level = exit_coord
            return
        self.cancel_pending_entry(player)

    # ------------------------------------------------------------------
    # Room swap (multi-room raids)
    # ------------------------------------------------------------------
    def swap_region(self, session, room: InstanceRoom, *, src_levels=(0,)) -> bool:
        x, z, level = room.enter_coord
        if level not in src_levels:
            raise ValueError("Room entry level must be included in the copied levels")
        old_region = session.region
        if (self.sessions.get(session.id) is not session or session.state != ACTIVE
                or not self._regions_backend.is_active(old_region)):
            return False

        try:
            region = self._regions_backend.allocate(room.region_ids, src_levels=src_levels)
        except (InstanceSpaceExhausted, OSError) as error:
            logger.warning("Cannot allocate %s for instance %s: %s", room.region_ids, session.id, error)
            return False

        # Deleting even one NPC makes restoring the encounter unsafe. Keep
        # both slots reserved until everyone has moved or been evacuated.
        try:
            self.npcs.clear(session)
            destination = (*region.to_instance(x, z), level)
            for player in self._players_in(session):
                self._telejump(player, *destination)
            self._regions_backend.free(old_region)
        except Exception:
            logger.exception("Room change failed for instance %s", session.id)
            self.destroy(session, replacement=region)
            return False

        session.region = region
        self._discard_stale_actions()
        session.spec.enter_coord = (x, z)
        session.spec.region_ids = list(room.region_ids)
        session.spec.src_level = level
        session.spec.boss_npcs = list(room.boss_npcs)
        session.spec.npc_spawns = []

        return True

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
    def tick_reclaim(self, current_tick):
        """Run due callbacks before occupancy, timers, and instance expiry."""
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
        for phase in (self._reconcile_occupants, self._tick_timer, self._reclaim_expired):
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
        if session.region is None:
            for username, player in tuple(session.players.items()):
                if (not player.logged_in or self._server._players.get(player.player_index) is not player
                        or player.private_area is not session
                        or not session.spec.boundary(player.cur_x, player.cur_z, player.cur_level)):
                    self._remove_occupant(session, username, current_tick, player)
            return
        for username in tuple(session.occupants):
            player = self._resolve(username)
            if player is None or not session.region.contains(player.cur_x, player.cur_z):
                self._remove_occupant(session, username, current_tick, player)

    def _tick_timer(self, session, current_tick):
        if session.state == ACTIVE:
            self._tick_active_timer(session, current_tick)
        elif session.state == GRACE:
            self._tick_grace_timer(session, current_tick)

    def _reclaim_expired(self, session, current_tick):
        if session.is_expired(current_tick):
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
            self._expire_grace(session, current_tick)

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

    def _expire_grace(self, session, current_tick):
        ex, ez, elevel = session.spec.exit_coord
        for username in list(session.occupants):
            player = self._resolve(username)
            # Keep membership until the exit succeeds. If movement raises
            # after updating coordinates, reconciliation handles the leave.
            if player is not None:
                self._telejump(player, ex, ez, elevel)
            self._remove_occupant(session, username, current_tick, player)
        if session.is_server_owned:
            if session.state == GRACE:
                self._reset_server_owned(session, current_tick)
        else:
            self.destroy(session)

    def destroy(self, session, *, replacement=None):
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
        if session.region is None:
            session.players.clear()
        else:
            for username in session.occupants:
                if self.player_index.get(username) == session.id:
                    del self.player_index[username]
            session.occupants.clear()
        for player in players:
            self._notify_leave(player, session)
        if session.region is None:
            self.npcs.clear(session)
            self._server.ground_objs.clear_private(session)
            session.loc_world.close_private_view()
            return
        regions = [session.region]
        if replacement is not None:
            regions.append(replacement)
        self._finish_destroy(session, players, regions)

    def _finish_destroy(self, session, players, regions):
        """Only unfinished cleanup may outlive the retired session."""
        pending = []
        for player in players:
            try:
                self._telejump(player, *session.spec.exit_coord)
            except Exception:
                logger.exception("Instance %s exit failed for %s", session.id, player.username)
                if any(r.contains(player.cur_x, player.cur_z) for r in regions):
                    pending.append(player)

        try:
            self.npcs.clear(session)
            if not pending:
                while regions:
                    self._regions_backend.free(regions[-1])
                    regions.pop()
        except Exception:
            logger.exception("Instance %s cleanup failed", session.id)

        if regions:
            def retry():
                remaining = [p for p in pending
                             if self._resolve(self._pid(p)) is p
                             and self.session_for_player(p) is None
                             and any(r.contains(p.cur_x, p.cur_z) for r in regions)]
                self._finish_destroy(session, remaining, regions)

            self.schedule(1, retry)
        else:
            logger.info("Instance destroyed: id=%s key=%s", session.id, session.key)

    def _reset_server_owned(self, session, current_tick):
        session.reset_state()
        if self.sessions.get(session.id) is not session:
            return
        self.npcs.spawn_configured(session, current_tick, replace=True)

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

    def _remove_occupant(self, session, player_id, current_tick, player, *, logout=False):
        if self.sessions.get(session.id) is not session or player_id not in session.occupants:
            return
        if session.region is None and session.players.get(player_id) is not player:
            return
        session.remove_occupant(player_id, current_tick)
        if session.region is not None and self.player_index.get(player_id) == session.id:
            del self.player_index[player_id]
        if player is not None:
            self._notify_leave(player, session, logout=logout)
        if (session.spec.destroy_when_empty and not session.is_server_owned
                and not session.occupants and session.state != GRACE):
            self.destroy(session)
            return
        if (session.is_server_owned and not session.occupants
                and session.state == GRACE):
            self._reset_server_owned(session, current_tick)

    def _abandon_owned_session_if_empty(self, player, target, current_tick):
        player_id = self._pid(player)
        owned = self.session_for_owner(player_id)
        if owned is None or owned is target:
            return
        if player_id in owned.occupants:
            self._remove_occupant(owned, player_id, current_tick, player)
        elif not owned.occupants:
            self.destroy(owned)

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
        if session.region is None:
            return (*session.spec.enter_coord, session.spec.src_level)
        x, z = session.region.to_instance(*session.spec.enter_coord)
        return x, z, session.spec.src_level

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
        if session.region is None:
            return list(session.players.values())
        return [p for p in (self._resolve(u) for u in session.occupants)
                if p is not None]

    def _resolve(self, username):
        for player in self._server._players.values():
            if player.username.lower() == username:
                return player
        return None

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
        """OpenRune InstanceNpcDamageContributor: log player→NPC damage
        against the NPC's instance session for kill-time (and future
        loot) attribution.  No-op for non-instance NPCs - a single dict
        miss per hit."""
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
                self.schedule_in_region(session, 2, attempt)

        attempt(replace)

    def schedule_in_region(self, session, delay_ticks, fn):
        """Cancel on room replacement as well as instance teardown."""
        self.schedule(delay_ticks, fn, session=session, region=session.region)

    def schedule(self, delay_ticks, fn, *, session=None, region=None):
        """Session work survives room changes. Unowned cleanup can outlive teardown."""
        if region is not None and session is None:
            raise ValueError("A room callback requires its instance")
        action = _ScheduledAction(self._tick() + delay_ticks, fn, session, region)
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
