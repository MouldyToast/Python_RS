"""Player logout — OpenRune PlayerLogoutProcess.kt.

Phase 3 of the game_server.py decomposition (decomposition_plan_v3.md).
Consolidates the disconnect handling that was inlined in three places:
the read loop's ``finally`` block (pop + unregister + close), the
tick-encode error paths (bare ``logged_in = False``), and add_player's
duplicate-username soft-kill (``logged_in = False`` + pop, with NO
registry unregister — observers kept a stale registry entry until the
slot was reused).

Model: ``queue_logout(session)`` is the single entry point. It marks
the session not-logged-in immediately (the tick loop's active filter
skips it from that moment, and its read loop exits naturally), then
the queue drains after player main and before observer updates. This
ensures each observer encodes against a consistent player registry.

Cleanup per session: players-dict removal (identity-guarded, in case
the index was reused by a new login), registry unregister (observers'
``_p_high_to_low`` then fires naturally on their next encode), and a
best-effort writer close. All steps are idempotent — a soft-killed
session whose read loop later exits will queue itself a second time
via the finally block, harmlessly.
"""
import logging

logger = logging.getLogger("rsprox.logout")


class PlayerLogoutProcess:
    def __init__(self, players, player_registry, saving_service=None,
                 bus=None):
        self._players = players           # live dict, owned by GameServer
        self.player_registry = player_registry
        self.bus = bus                    # EventBus | None (session_logout)
        self.saving_service = saving_service  # AccountSavingService | None
                                              # (persistence arc, S-B)
        self._queue = []

    def queue_logout(self, session, reason="queued"):
        """Mark a session for removal. Safe to call from any path
        (read-loop finally, encode error, soft-kill, content code) and
        safe to call more than once for the same session."""
        if getattr(session, "_logout_processed", False) is True:
            return
        session.logged_in = False
        pending = getattr(session, "incoming_packets", None)
        if pending is not None:
            pending.clear()
        if session not in self._queue:
            self._queue.append(session)
            session._logout_reason = reason

    def process(self):
        """Drain pending logouts after player main and before observer updates."""
        if not self._queue:
            return
        for session in self._queue:
            session._logout_processed = True
            # Logout subscribers establish the coordinates to persist.
            current = self._players.get(session.player_index)
            if current is None or current is session:
                if self.bus is not None:
                    self.bus.publish_unbound("session_logout", session=session,
                                             players=self._players)
                if self.saving_service is not None and session.fully_ready:
                    self.saving_service.save(session)
            current = self._players.get(session.player_index)
            if current is session:
                self._players.pop(session.player_index, None)
                self.player_registry.unregister(session.player_index)
            elif current is None:
                self.player_registry.unregister(session.player_index)
            # else: slot reused by a live session — leave it alone
            try:
                session.writer.close()
            except Exception:
                pass
            logger.info(
                f"Player '{session.username}' removed (index="
                f"{session.player_index}, reason="
                f"{getattr(session, '_logout_reason', '?')}, "
                f"ticks_sent={getattr(session, 'ticks_sent', '?')})"
            )
        self._queue.clear()
