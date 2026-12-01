"""
api/instances/instance_manager.py - central instance coordinator.

Port of OpenRune's InstanceManager.kt (Layer 3) + the internal
InstanceTiming.kt / InstanceKillTimer.kt helpers (Layer 7), adapted to
rsprox-py:

  - Region backend is the Wave 1 InstanceRegionManager (their
    RegionRepository).  create() allocates a copy; destroy() frees it.
  - Player identity is the lowercase username; the "player list" is
    server._players.values().
  - NPC spawn/despawn are INJECTABLE hooks (npc_spawner /
    npc_despawner), left as no-ops until Wave 4 wires NpcWorld in.  All
    the indexes and boss-kill plumbing are live now so Wave 4 is wiring
    only.
  - Eviction teleports use engine.game.movement.telejump; chat lines
    use MESSAGE_GAME.  Both are injectable for unit tests.
  - Kill-time personal bests live in an in-memory dict keyed
    (username, instance_key); persistence joins the player-save work.
  - Creation fees are checked but not charged (coin removal is Wave 5).

Events published on server.bus (unbound):
  instance_started / instance_ended / instance_player_join /
  instance_player_leave / instance_time_tick
  (OpenRune InstanceEvents.kt - kwargs mirror their fields.)
"""
import logging

from api.instances.instance_session import InstanceSession, ACTIVE, RECLAIM, GRACE
from api.instances.instance_settings import (
    get_settings, SERVER_OWNER_ID,
    INSTANCE_TICKS_PER_MINUTE, INSTANCE_KILL_TIMER_MAX_PLAYERS,
    INSTANCE_KILL_TIMER_MAX_TICKS, INSTANCE_ARENA_EXPIRED_MESSAGE,
)

logger = logging.getLogger("rsprox.instances.manager")

REGION_RADIUS = 64                  # occupant reconciliation chebyshev


# ======================================================================
# Timing helpers (OpenRune InstanceTiming.kt)
# ======================================================================

def warning_thresholds(total_ticks):
    """Countdown warning points: 50%, 25%, 12.5%, 1 min, 30 s."""
    if total_ticks <= 0:
        return []
    raw = [total_ticks // 2, total_ticks // 4, total_ticks // 8,
           INSTANCE_TICKS_PER_MINUTE, INSTANCE_TICKS_PER_MINUTE // 2]
    return sorted({t for t in raw if 1 <= t <= total_ticks}, reverse=True)


def format_remaining(ticks):
    if ticks >= INSTANCE_TICKS_PER_MINUTE:
        minutes = ticks // INSTANCE_TICKS_PER_MINUTE
        return f"{minutes} minute{'' if minutes == 1 else 's'}"
    seconds = ticks * 60 // INSTANCE_TICKS_PER_MINUTE
    return f"{seconds} second{'' if seconds == 1 else 's'}"


def format_duration(ticks):
    total_seconds = ticks * 60 // INSTANCE_TICKS_PER_MINUTE
    minutes, seconds = divmod(total_seconds, 60)
    if minutes > 0:
        return (f"{minutes} minute{'' if minutes == 1 else 's'} and "
                f"{seconds} second{'' if seconds == 1 else 's'}")
    return f"{seconds} second{'' if seconds == 1 else 's'}"


# ======================================================================
# Default side-effect implementations (injectable for tests)
# ======================================================================

def _default_mes(session, text):
    from api.player_output.output import _build_message_game
    from net.protocol_defs_r243 import ServerProt
    payload = _build_message_game(text)
    packet = session.packet_writer.send_raw(
        ServerProt.MESSAGE_GAME, payload, context="INSTANCE_MES")
    session.writer.write(packet)


def _default_telejump(session, x, z, level):
    from engine.game.movement import telejump
    telejump(session, x, z, level)


COINS_OBJ = 995


def _default_take_fee(player, amount):
    """Remove `amount` coins (obj 995) from the inventory.  Returns
    False (inventory untouched) on shortfall.  OpenRune invTakeFee."""
    from engine.game.inv import _get_inv, INV_INVENTORY
    from api.player_output.output import _send_inv
    inv = _get_inv(player)
    total = sum(e[1] for e in inv if e and e[0] == COINS_OBJ)
    if total < amount:
        return False
    remaining = amount
    for i, e in enumerate(inv):
        if remaining <= 0:
            break
        if e and e[0] == COINS_OBJ:
            take = min(e[1], remaining)
            left = e[1] - take
            inv[i] = (COINS_OBJ, left) if left > 0 else None
            remaining -= take
    _send_inv(player, INV_INVENTORY, inv)
    return True


def _default_give_coins(player, amount):
    """Refund coins to an existing stack or the first empty slot.
    OpenRune invAdd("obj.coins")."""
    from engine.game.inv import _get_inv, INV_INVENTORY
    from api.player_output.output import _send_inv
    inv = _get_inv(player)
    for i, e in enumerate(inv):
        if e and e[0] == COINS_OBJ:
            inv[i] = (COINS_OBJ, e[1] + amount)
            break
    else:
        for i, e in enumerate(inv):
            if e is None:
                inv[i] = (COINS_OBJ, amount)
                break
        else:
            logger.warning(f"coin refund lost - {player.username} "
                           f"inventory full ({amount} coins)")
            return False
    _send_inv(player, INV_INVENTORY, inv)
    return True


# ======================================================================
# Manager
# ======================================================================

class InstanceManager:
    def __init__(self, region_manager, server,
                 mes=_default_mes, do_telejump=_default_telejump,
                 npc_spawner=None, npc_despawner=None,
                 take_fee=_default_take_fee,
                 give_coins=_default_give_coins):
        self._take_fee = take_fee
        self._give_coins = give_coins
        self._regions_backend = region_manager
        self._server = server
        self._mes = mes
        self._telejump = do_telejump
        # Wave 4 hooks: npc_spawner(session, region, current_tick) ->
        # list of spawned Npc; npc_despawner(npc) -> None
        self.npc_spawner = npc_spawner
        self.npc_despawner = npc_despawner
        # Single-spawn primitive for wave controllers (Jad):
        # npc_spawn_one(type_id, ix, iz) -> Npc | None
        self.npc_spawn_one = None
        # Proactive aggression: npc_force_aggro(player_session, npc)
        # engages a spawned NPC on the player immediately (Fight
        # Caves behavior - the engine has no ambient aggro scan)
        self.npc_force_aggro = None

        self._next_id = 1
        self.sessions = {}              # inst_id -> InstanceSession
        self.regions = {}               # inst_id -> InstanceRegion
        self.region_to_instance = {}    # region.uid -> inst_id
        self.owner_index = {}           # username -> inst_id
        self.player_index = {}          # username -> inst_id
        self.spawned_npcs = {}          # inst_id -> [Npc]
        self.npc_instance_index = {}    # npc.index -> inst_id
        self.kill_bests = {}            # (username, key) -> ticks
        self._scheduled = []            # [(due_tick, fn)] - schedule()

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------
    def create(self, owner, key, current_tick, access="private", code=None):
        """Create a player-owned instance.  Returns
        ("created", session, (x, z, level)) or ("failed", reason)."""
        owner_id = self._pid(owner)
        if owner_id in self.owner_index:
            return ("failed", "You already have an active instance.")

        _template = get_settings(key)
        if _template is None:
            return ("failed", f"Unknown instance type '{key}'.")
        # Shallow-copy: each session gets its own mutable spec so
        # room swaps (enter_coord, region_ids, boss_npcs) don't
        # corrupt the shared template for future create() calls.
        import copy
        spec = copy.copy(_template)
        # Fee (Wave 5) - OpenRune order: charge, then resolve/allocate,
        # refund if the region can't be created.
        if spec.fee > 0 and not self._take_fee(owner, spec.fee):
            return ("failed", f"You need {spec.fee:,} coins to create "
                              f"this instance.")

        try:
            region = self._regions_backend.allocate(
                spec.region_ids, src_level=spec.src_level)
        except (ValueError, RuntimeError) as e:
            logger.warning(f"instance allocate failed ({key}): {e}")
            if spec.fee > 0:
                self._give_coins(owner, spec.fee)
            return ("failed", "No instance space available, try again shortly.")

        inst_id = self._next_id
        self._next_id += 1
        session = InstanceSession(
            inst_id=inst_id, owner=owner_id, key=key, spec=spec,
            region=region, access=access, access_code=code)
        self.sessions[inst_id] = session
        self.regions[inst_id] = region
        self.region_to_instance[region.uid] = inst_id
        self.owner_index[owner_id] = inst_id

        self._start_session(session, current_tick)

        spawned = []
        if not spec.spawn_on_first_join:
            self._spawn_session_npcs(session, region, spawned, current_tick)
        self.spawned_npcs[inst_id] = spawned

        logger.info(f"instance created: id={inst_id} key={key} "
                    f"owner={owner_id} region_uid={region.uid}")
        return ("created", session, self._enter_coord(session))

    def create_server_owned(self, key, access="friends"):
        """Create a persistent public room (never reclaimed/destroyed
        when empty; resets after grace instead)."""
        spec = get_settings(key)
        if spec is None:
            return None
        try:
            region = self._regions_backend.allocate(
                spec.region_ids, src_level=spec.src_level)
        except (ValueError, RuntimeError):
            return None
        inst_id = self._next_id
        self._next_id += 1
        session = InstanceSession(
            inst_id=inst_id, owner=SERVER_OWNER_ID, key=key, spec=spec,
            region=region, access=access, is_server_owned=True)
        self.sessions[inst_id] = session
        self.regions[inst_id] = region
        self.region_to_instance[region.uid] = inst_id
        self.spawned_npcs[inst_id] = []
        logger.info(f"server-owned instance created: id={inst_id} key={key}")
        return session

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------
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
        inst_id = self.player_index.get(self._pid(player))
        return self.sessions.get(inst_id) if inst_id is not None else None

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

    def instance_for_npc(self, npc):
        return self.npc_instance_index.get(npc.index)

    def npcs_for_instance(self, inst_id):
        return self.spawned_npcs.get(inst_id, [])

    def contributions_for(self, inst_id):
        session = self.sessions.get(inst_id)
        return session.damage_contributions if session else None

    def attach_npc(self, inst_id, npc):
        """Register an externally-spawned NPC (e.g. boss adds) as
        belonging to an instance."""
        self.spawned_npcs.setdefault(inst_id, []).append(npc)
        self.npc_instance_index[npc.index] = inst_id

    def remove_instance_npc(self, session, npc):
        """Permanently remove a tracked NPC from its instance."""
        if self.instance_for_npc(npc) != session.id:
            return
        self.spawned_npcs[session.id].remove(npc)
        self.npc_instance_index.pop(npc.index)
        if self.npc_despawner is not None:
            self.npc_despawner(npc)

    def register_session_npc(self, player, npc):
        """Attach an NPC spawned on a player's behalf to their instance;
        starts the boss kill timer if it qualifies."""
        inst_id = self.player_index.get(self._pid(player))
        if inst_id is None:
            return False
        self.attach_npc(inst_id, npc)
        session = self.sessions.get(inst_id)
        if session is not None:
            self._start_boss_kill_timer(session, npc, self._tick())
        return True

    def can_spawn_bosses(self, player):
        session = self.session_for_player(player)
        return True if session is None else not session.arena_expired

    # ------------------------------------------------------------------
    # Join / enter / leave
    # ------------------------------------------------------------------
    def join(self, player, session, current_tick, code=None, force_access=False):
        """Validate access and return ("joined", session, enter_coord)
        or ("failed", reason).  Caller telejumps then calls
        finalize_entry() - supporting enter cinematics."""
        player_id = self._pid(player)
        if not force_access and not self._can_join(player_id, session, code):
            return ("failed", "You do not have access to that instance.")
        if session.state == GRACE:
            return ("failed", "That instance is ending and no longer accepts players.")
        if player_id not in session.occupants and session.is_full():
            return ("failed", "That instance is full.")
        region = self.regions.get(session.id)
        if region is None:
            return ("failed", "That instance no longer exists.")
        if not session.is_server_owned and not self._regions_backend.is_active(region):
            self.destroy(session)
            return ("failed", "That instance is no longer available. "
                              "Please create a new instance.")
        self._abandon_owned_session_if_empty(player, session, current_tick)
        if not session.occupants and not session.arena_expired:
            self._reset_npcs(session, region, current_tick)
            self._start_session(session, current_tick)
        return ("joined", session, self._enter_coord(session))

    def finalize_entry(self, player, session):
        """Call AFTER the player has telejumped into the instance."""
        player_id = self._pid(player)
        if player_id in session.occupants:
            return
        session.add_occupant(player_id)
        self.player_index[player_id] = session.id
        self._publish("instance_player_join", player=player,
                      key=session.key, instance_id=session.id,
                      owner_id=session.owner)

    def cancel_pending_entry(self, player):
        """Destroy an owned instance created but never entered
        (e.g. logout during an enter fade)."""
        player_id = self._pid(player)
        inst_id = self.owner_index.get(player_id)
        if inst_id is None:
            return
        session = self.sessions.get(inst_id)
        if session is None:
            self.owner_index.pop(player_id, None)
            return
        if player_id in session.occupants:
            return
        self.destroy(session)

    def leave(self, player, session, current_tick):
        """Remove the player; returns the (x, z, level) exit coord."""
        self._remove_occupant(player, session, current_tick)
        return session.spec.exit_coord

    def handle_logout(self, player, current_tick):
        session = self.session_for_player(player)
        if session is not None:
            exit_coord = session.spec.exit_coord
            self._remove_occupant(player, session, current_tick)
            # Persist "log back in at the exit": the character save runs
            # after logout processing, so moving the session coords now
            # stores the exit tile (OpenRune LOGIN_EXIT_COORD attr).
            player.cur_x, player.cur_z = exit_coord[0], exit_coord[1]
            player.cur_level = exit_coord[2]
            return
        self.cancel_pending_entry(player)

    def handle_death(self, player, current_tick):
        session = self.session_for_player(player)
        if session is not None:
            self._remove_occupant(player, session, current_tick)

    # ------------------------------------------------------------------
    # Room swap (multi-room raids)
    # ------------------------------------------------------------------
    def swap_region(self, session, new_region_ids, new_enter_coord,
                    src_level=0, src_levels=None):
        """Swap a live session to a different region copy.

        Used by multi-room controllers (ToA, CoX, ToB): the controller
        patches session.spec.boss_npcs / npc_spawns itself before or
        after calling this.  Session state (occupants, damage, timers,
        controller raid state) persists untouched.
        """
        # 1 - allocate the new region (raises on failure)
        new_region = self._regions_backend.allocate(
            new_region_ids, src_level=src_level, src_levels=src_levels)

        # 2 - despawn old NPCs
        self._despawn_session_npcs(session)

        # 3 - free old region + clean up indexes
        old_region = self.regions.pop(session.id, None)
        if old_region is not None:
            self.region_to_instance.pop(old_region.uid, None)
            self._regions_backend.free(old_region)

        # 4 - store new region
        self.regions[session.id] = new_region
        self.region_to_instance[new_region.uid] = session.id

        # 5 - patch session handle + spec
        session.region = new_region
        session.spec.enter_coord = new_enter_coord
        session.spec.region_ids = list(new_region_ids)
        session.spec.src_level = src_level

        # 6 - telejump all occupants to the new enter coord
        ix, iz = new_region.to_instance(*new_enter_coord)
        for player in self._players_in(session):
            self._telejump(player, ix, iz, 0)

        logger.info(
            f"swap_region: session={session.id} key={session.key} "
            f"regions={new_region_ids} enter={new_enter_coord}")

    # ------------------------------------------------------------------
    # Boss kill → grace
    # ------------------------------------------------------------------
    def handle_boss_kill(self, npc, current_tick):
        inst_id = self.instance_for_npc(npc)
        if inst_id is None:
            return
        session = self.sessions.get(inst_id)
        if session is None or not self._counts_as_boss(session, npc):
            return

        self._complete_boss_kill_timer(session, current_tick)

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
            due = [fn for (t, fn) in self._scheduled if t <= current_tick]
            self._scheduled = [(t, fn) for (t, fn) in self._scheduled
                               if t > current_tick]
            for fn in due:
                try:
                    fn()
                except Exception:
                    logger.exception("scheduled instance action failed")
        self._reconcile_occupants(current_tick)
        self._tick_timed(current_tick)
        for session in [s for s in self.sessions.values()
                        if s.is_expired(current_tick)]:
            self.destroy(session)

    def _reconcile_occupants(self, current_tick):
        """Auto-remove occupants who left the region (teleported out,
        disconnected without logout processing, etc.)."""
        for session in list(self.sessions.values()):
            ex, ez, _ = self._enter_coord(session)
            for username in list(session.occupants):
                player = self._resolve(username)
                if player is None or \
                        max(abs(player.cur_x - ex), abs(player.cur_z - ez)) > REGION_RADIUS:
                    if player is not None:
                        self._remove_occupant(player, session, current_tick)
                    else:
                        session.remove_occupant(username, current_tick)
                        self.player_index.pop(username, None)

    def _tick_timed(self, current_tick):
        for session in list(self.sessions.values()):
            if session.state == ACTIVE:
                self._tick_active_timer(session, current_tick)
            elif session.state == GRACE:
                self._tick_grace_timer(session, current_tick)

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

        self._notify_thresholds(
            session, remaining, limit, session.time_warnings_sent,
            lambda d: f"Your instance will end in {d}.")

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
            self._notify_thresholds(
                session, remaining, session.spec.grace_ticks,
                session.grace_warnings_sent,
                lambda d: f"You will be removed from the instance in {d}.")
        if remaining <= 0:
            self._expire_grace(session, current_tick)

    # ------------------------------------------------------------------
    # Grace / destroy
    # ------------------------------------------------------------------
    def _begin_grace(self, session, current_tick):
        if session.state == GRACE:
            return
        self._despawn_session_npcs(session)
        session.enter_grace(current_tick)
        label = format_remaining(session.spec.grace_ticks)
        self._message_occupants(
            session, f"The instance timer has ended. You have {label} "
                     f"to collect loot before being removed.")

    def _expire_grace(self, session, current_tick):
        ex, ez, elevel = session.spec.exit_coord
        for username in list(session.occupants):
            player = self._resolve(username)
            if player is None:
                session.remove_occupant(username, current_tick)
                self.player_index.pop(username, None)
                continue
            self._remove_occupant(player, session, current_tick)
            self._telejump(player, ex, ez, elevel)
        if session.is_server_owned:
            if session.state == GRACE:
                self._reset_server_owned(session, current_tick)
        else:
            self.destroy(session)

    def destroy(self, session):
        if self.sessions.pop(session.id, None) is None:
            return
        try:
            self._publish("instance_ended", key=session.key,
                          instance_id=session.id, owner_id=session.owner)
        except Exception:
            logger.exception(f"instance_ended handler failed "
                             f"for {session.key} id={session.id}")
        self._despawn_session_npcs(session)
        region = self.regions.pop(session.id, None)
        if region is not None:
            self.region_to_instance.pop(region.uid, None)
            self._regions_backend.free(region)
        self.owner_index.pop(session.owner, None)
        for username in [u for u, i in self.player_index.items()
                         if i == session.id]:
            self.player_index.pop(username, None)
        # Eject any stragglers to the exit
        ex, ez, elevel = session.spec.exit_coord
        for username in list(session.occupants):
            player = self._resolve(username)
            if player is not None:
                self._telejump(player, ex, ez, elevel)
        session.occupants.clear()
        logger.info(f"instance destroyed: id={session.id} key={session.key}")

    def _reset_server_owned(self, session, current_tick):
        session.reset_state()
        region = self.regions.get(session.id)
        if region is None:
            return
        self._despawn_session_npcs(session)
        spawned = []
        self._spawn_session_npcs(session, region, spawned, current_tick)
        self.spawned_npcs[session.id] = spawned

    # ------------------------------------------------------------------
    # Occupancy internals
    # ------------------------------------------------------------------
    def _remove_occupant(self, player, session, current_tick):
        player_id = self._pid(player)
        session.remove_occupant(player_id, current_tick)
        self.player_index.pop(player_id, None)
        try:
            self._publish("instance_player_leave", player=player,
                          key=session.key, instance_id=session.id,
                          owner_id=session.owner)
        except Exception:
            logger.exception(f"instance_player_leave handler failed "
                             f"for {player_id} in {session.key}")
        if (session.spec.destroy_when_empty and not session.is_server_owned
                and not session.occupants and session.state != GRACE):
            self.destroy(session)
            return
        if (session.is_server_owned and not session.occupants
                and session.state == GRACE):
            self._reset_server_owned(session, current_tick)

    def _abandon_owned_session_if_empty(self, player, target, current_tick):
        """One instance per owner: joining a different instance drops
        the player's own (leave it if inside, destroy it if empty)."""
        player_id = self._pid(player)
        owned_id = self.owner_index.get(player_id)
        if owned_id is None or owned_id == target.id:
            return
        owned = self.sessions.get(owned_id)
        if owned is None:
            return
        if player_id in owned.occupants:
            self._remove_occupant(player, owned, current_tick)
        elif owned.owner == player_id:
            self.destroy(owned)

    def _can_join(self, player_id, session, code):
        if session.access == "private":
            return player_id == session.owner
        if session.access == "friends":
            # No friends-list system yet - treat as open (Wave 5).
            return True
        if session.access == "code":
            return code is not None and code == session.access_code
        return False

    # ------------------------------------------------------------------
    # NPC hooks (filled by Wave 4)
    # ------------------------------------------------------------------
    def _spawn_session_npcs(self, session, region, out, current_tick):
        if session.arena_expired or self.npc_spawner is None:
            return
        for npc in self.npc_spawner(session, region, current_tick):
            npc.wander_radius = 0       # leash-free (see spawn_npc_raw)
            self.npc_instance_index[npc.index] = session.id
            out.append(npc)
            self._start_boss_kill_timer(session, npc, current_tick)

    def _reset_npcs(self, session, region, current_tick):
        self._despawn_session_npcs(session)
        spawned = []
        self._spawn_session_npcs(session, region, spawned, current_tick)
        self.spawned_npcs[session.id] = spawned

    def _despawn_session_npcs(self, session):
        for npc in self.spawned_npcs.pop(session.id, []):
            self.npc_instance_index.pop(npc.index, None)
            if self.npc_despawner is not None:
                self.npc_despawner(npc)

    def _counts_as_boss(self, session, npc):
        boss_types = session.spec.boss_npcs
        return bool(boss_types) and npc.type_id in boss_types

    def _is_boss_alive(self, session):
        boss_types = session.spec.boss_npcs or []
        spawn_types = {t for (t, _x, _z) in session.spec.npc_spawns}
        if not boss_types and not spawn_types:
            return False
        for npc in self.spawned_npcs.get(session.id, []):
            if getattr(npc, "hp", 0) > 0 and \
                    (npc.type_id in boss_types or npc.type_id in spawn_types):
                return True
        return False

    # ------------------------------------------------------------------
    # Kill timer (OpenRune InstanceKillTimer.kt)
    # ------------------------------------------------------------------
    def _tracks_kill_time(self, session):
        return session.spec.max_players <= INSTANCE_KILL_TIMER_MAX_PLAYERS

    def _start_boss_kill_timer(self, session, npc, current_tick):
        if not self._counts_as_boss(session, npc) or \
                not self._tracks_kill_time(session):
            return
        session.boss_fight_start_tick = current_tick

    def _complete_boss_kill_timer(self, session, current_tick):
        if session.is_server_owned:
            return
        start = session.boss_fight_start_tick
        if start is None:
            return
        session.boss_fight_start_tick = None
        if not self._tracks_kill_time(session):
            return
        elapsed = current_tick - start
        for player in self._players_in(session):
            if session.damage_contributions.damage_by_player(
                    self._pid(player)) <= 0:
                continue
            self._report_kill_time(player, session.key, elapsed)

    def _report_kill_time(self, player, key, elapsed_ticks):
        duration = format_duration(elapsed_ticks)
        if elapsed_ticks > INSTANCE_KILL_TIMER_MAX_TICKS:
            self._mes(player, f"<col=ff0000>Your kill time of {duration} was "
                              f"too long to record a personal best.</col>")
            return
        pid = self._pid(player)
        best = self.kill_bests.get((pid, key))
        improved = best is None or elapsed_ticks < best
        if improved:
            self.kill_bests[(pid, key)] = elapsed_ticks
            self._mes(player, f"<col=008000>Kill time: {duration} - a new "
                              f"personal best!</col>")
        else:
            self._mes(player, f"Kill time: {duration}. Your personal best "
                              f"remains {format_duration(best)}.")

    # ------------------------------------------------------------------
    # Plumbing
    # ------------------------------------------------------------------
    def _enter_coord(self, session):
        x, z = session.region.to_instance(*session.spec.enter_coord)
        return (x, z, 0)                 # instances live at level 0

    def _start_session(self, session, current_tick):
        session.damage_contributions.clear()
        session.mark_started(current_tick)
        self._publish("instance_started", key=session.key,
                      instance_id=session.id, owner_id=session.owner,
                      started_at_tick=session.started_at_tick)

    def _notify_thresholds(self, session, remaining, total, sent, message):
        for threshold in warning_thresholds(total):
            if remaining <= threshold and threshold not in sent:
                sent.add(threshold)
                self._message_occupants(
                    session, message(format_remaining(threshold)))

    def _message_occupants(self, session, text):
        for player in self._players_in(session):
            self._mes(player, text)

    def _players_in(self, session):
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
        inst_id = self.npc_instance_index.get(npc.index)
        if inst_id is None:
            return
        session = self.sessions.get(inst_id)
        if session is not None:
            session.damage_contributions.record_player(
                player.username, damage)

    def schedule(self, delay_ticks, fn):
        """One-shot tick-delayed action, drained in tick_reclaim.
        Stand-in for rsmod's coroutine delay() - used by the fade
        transitions (minimap reset, overlay close)."""
        self._scheduled.append((self._tick() + delay_ticks, fn))

    def spawn_in_instance(self, session, type_id, static_x, static_z):
        """Spawn one NPC into a session's region copy at a STATIC-map
        coord (translated via the region).  Attaches it to the session
        (despawned on teardown, counted by _is_boss_alive, indexed for
        instance_for_npc).  Returns the Npc or None."""
        region = self.regions.get(session.id)
        if region is None:
            return None
        ix, iz = region.to_instance(static_x, static_z)
        return self.spawn_npc_raw(session, type_id, ix, iz)

    def spawn_npc_raw(self, session, type_id, ix, iz):
        """Spawn one NPC at coords already in INSTANCE space (e.g. a
        death tile).  Same attach semantics as spawn_in_instance."""
        if self.npc_spawn_one is None:
            logger.warning("spawn_npc_raw: no npc_spawn_one wired")
            return None
        npc = self.npc_spawn_one(type_id, ix, iz)
        if npc is not None:
            # Leash-free: wander_radius=0 disables both the combat
            # leash-escape (combat_nvp: engaged NPC beyond
            # NPC_MAX_RANGE+attack_range of its SPAWN tile retreats
            # and drops target) and random wandering. Instance
            # monsters chase across the whole arena.
            npc.wander_radius = 0
            self.attach_npc(session.id, npc)
            self._start_boss_kill_timer(session, npc, self._tick())
        return npc


# ----------------------------------------------------------------------
# Module-level singleton - created by GameServer.__init__, read by
# InstanceScript content and the GameCycle tick hook (same pattern as
# instance_region.init_region_manager).
# ----------------------------------------------------------------------
_manager = None


def init_instance_manager(region_manager, server, **kwargs):
    global _manager
    _manager = InstanceManager(region_manager, server, **kwargs)
    return _manager


def get_instance_manager():
    return _manager


def in_multiway(session):
    """True when the player stands in a multiway instance (rsmod
    inMultiCombat).  Consulted by the combat single-combat gates -
    non-instance areas remain single-combat."""
    mgr = _manager
    if mgr is None:
        return False
    inst = mgr.session_for_player(session)
    return bool(inst is not None and inst.spec.multiway)
