"""Live membership and timing for private areas on ordinary terrain."""
from api.instances.damage_contributions import DamageContributions

ACTIVE = "active"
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
        self.state_deadline = None          # grace deadline
        self.started_at_tick = 0

    def elapsed_ticks(self, current_tick):
        return current_tick - self.started_at_tick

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

    def is_full(self):
        return len(self.occupants) >= self.spec.max_players
