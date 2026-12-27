"""
api/instances/instance_session.py — instance lifecycle state machine.

Faithful port of OpenRune's InstanceSession.kt (Layer 2).

States:
    Created → Active → Reclaim(deadline) → Destroyed
                     ↘ Grace(deadline)   → Destroyed (or reset if
                                           server-owned)

  ACTIVE:  players inside; boss alive or being fought.
  RECLAIM: all players left a player-owned instance — the owner can
           rejoin until deadline_tick (default 20 min).  Rejoining an
           empty instance resets NPCs and restarts the session clock.
  GRACE:   the boss is dead (or a timed arena expired) — occupants get
           a loot-collection window until deadline_tick, then are
           ejected and the instance is destroyed (server-owned rooms
           reset instead).

Adaptations from the Kotlin:
  - state is a plain string in {ACTIVE, RECLAIM, GRACE} plus a single
    state_deadline field (their SessionState sealed hierarchy carries
    one deadline int either way).
  - owner / occupants are lowercase-username strings; SERVER_OWNER_ID
    ("@server") marks server-owned public rooms.
  - `spec` is an InstanceSettings row; `region` is the Wave 1
    InstanceRegion handle (their placement + Region collapsed — our
    region already knows its coords).
"""
from api.instances.damage_contributions import DamageContributions

ACTIVE = "active"
RECLAIM = "reclaim"
GRACE = "grace"


class InstanceSession:
    def __init__(self, inst_id, owner, key, spec, region, access="private",
                 access_code=None, is_server_owned=False):
        self.id = inst_id
        self.owner = owner                  # lowercase username or "@server"
        self.key = key                      # settings key ("kbd", ...)
        self.spec = spec                    # InstanceSettings
        self.region = region                # InstanceRegion (Wave 1)
        self.access = access                # "private" | "friends" | "code"
        self.access_code = access_code      # str when access == "code"
        self.is_server_owned = is_server_owned

        self.death_override = None
        self.players = {}
        self.on_attack = None
        self.end_special = None
        self.loc_world = None
        self.destroyed = False
        self.identity_regions = ()
        self.scene_version = 0
        self.pinned_base = None
        self.damage_contributions = DamageContributions()
        self.occupants = set()              # lowercase usernames

        self.time_warnings_sent = set()
        self.grace_warnings_sent = set()
        self.grace_pending = False
        self.arena_expired = False
        self.boss_fight_start_tick = None

        self.state = ACTIVE
        self.state_deadline = None          # tick, for RECLAIM / GRACE
        self.started_at_tick = 0

    # --- Timing -------------------------------------------------------
    def mark_started(self, current_tick):
        self.started_at_tick = current_tick
        self.time_warnings_sent.clear()
        self.grace_warnings_sent.clear()
        self.grace_pending = False

    def elapsed_ticks(self, current_tick):
        return current_tick - self.started_at_tick

    def remaining_ticks(self, current_tick):
        if self.spec.time_limit_ticks is None:
            return None
        return self.spec.time_limit_ticks - self.elapsed_ticks(current_tick)

    def grace_remaining_ticks(self, current_tick):
        if self.state != GRACE:
            return None
        return self.state_deadline - current_tick

    # --- Occupancy / transitions --------------------------------------
    def add_occupant(self, username):
        self.occupants.add(username.lower())
        if self.state == RECLAIM:
            self.state = ACTIVE
            self.state_deadline = None

    def remove_occupant(self, username, current_tick):
        self.occupants.discard(username.lower())
        if (not self.is_server_owned and
                not self.occupants and
                self.state != GRACE and
                not self.spec.destroy_when_empty):
            self.state = RECLAIM
            self.state_deadline = current_tick + self.spec.reclaim_ticks

    def enter_grace(self, current_tick):
        self.state = GRACE
        self.state_deadline = current_tick + self.spec.grace_ticks
        self.grace_warnings_sent.clear()
        self.grace_pending = False

    def mark_grace_pending(self):
        if self.grace_pending:
            return False
        self.grace_pending = True
        return True

    def mark_arena_expired(self):
        if self.arena_expired:
            return False
        self.arena_expired = True
        return True

    def reset_state(self):
        """Server-owned room reset after grace expiry."""
        self.state = ACTIVE
        self.state_deadline = None
        self.arena_expired = False
        self.grace_pending = False
        self.boss_fight_start_tick = None
        self.time_warnings_sent.clear()
        self.grace_warnings_sent.clear()
        self.damage_contributions.clear()

    # --- Queries ------------------------------------------------------
    def is_expired(self, current_tick):
        return (not self.is_server_owned and
                self.state == RECLAIM and
                not self.occupants and
                current_tick >= self.state_deadline)

    def is_full(self):
        return len(self.occupants) >= self.spec.max_players
