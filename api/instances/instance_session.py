"""Live membership and timing for private areas on ordinary terrain."""
from api.instances.damage_contributions import DamageContributions

ACTIVE = "active"
RECLAIM = "reclaim"
GRACE = "grace"


class InstanceSession:
    def __init__(self, inst_id, owner, key, spec, access="private",
                 access_code=None):
        self.id = inst_id
        self.owner = owner                  # lowercase username
        self.key = key                      # settings key ("kbd", ...)
        self.spec = spec                    # InstanceSettings
        self.access = access                # "private" | "friends" | "code"
        self.access_code = access_code      # str when access == "code"

        self.death_override = None
        self.allow_logout = None
        # Shared name-based queries read the live roster without a second set.
        self.players = {}
        self.occupants = self.players.keys()
        self.on_attack = None
        self.end_special = None
        self.loc_world = None
        self.destroyed = False
        self.identity_regions = ()
        self.scene_version = 0
        self.pinned_base = spec.pinned_base
        self.damage_contributions = DamageContributions()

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
        # A restart listener must not be able to reopen the same reservation.
        self.state = ACTIVE
        self.state_deadline = None
        self.started_at_tick = current_tick
        self.time_warnings_sent.clear()
        self.grace_warnings_sent.clear()
        self.grace_pending = False

    def elapsed_ticks(self, current_tick):
        return current_tick - self.started_at_tick

    # --- Occupancy / transitions --------------------------------------
    def add_occupant(self, player):
        username = player.username.lower()
        self.players[username] = player
        if self.state == RECLAIM:
            self.state = ACTIVE
            self.state_deadline = None

    def remove_occupant(self, username, current_tick):
        self.players.pop(username.lower(), None)
        if not self.occupants and self.state != GRACE and not self.spec.destroy_when_empty:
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

    def is_expired(self, current_tick):
        return (self.state == RECLAIM and
                not self.occupants and
                current_tick >= self.state_deadline)

    def is_full(self):
        return len(self.occupants) >= self.spec.max_players
