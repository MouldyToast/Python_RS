"""Shared instance settings. Content registers static source tiles and world exits."""
from collections.abc import Callable
from dataclasses import dataclass, field

# --- Timing constants (OpenRune InstanceTypes.kt) ----------------------
INSTANCE_TICKS_PER_MINUTE = 100
EMPTY_INSTANCE_RECLAIM_MINUTES = 20
DEFAULT_EMPTY_INSTANCE_RECLAIM_TICKS = EMPTY_INSTANCE_RECLAIM_MINUTES * INSTANCE_TICKS_PER_MINUTE
INSTANCE_GRACE_MINUTES = 10
DEFAULT_INSTANCE_GRACE_TICKS = INSTANCE_GRACE_MINUTES * INSTANCE_TICKS_PER_MINUTE
INSTANCE_KILL_TIMER_MAX_PLAYERS = 5
INSTANCE_KILL_TIMER_MAX_TICKS = 60 * INSTANCE_TICKS_PER_MINUTE
INSTANCE_ARENA_EXPIRED_MESSAGE = \
    "This arena has now expired and no further bosses will spawn."

SERVER_OWNER_ID = "@server"         # OpenRune SERVER_OWNER_ID = 0L


@dataclass(frozen=True, slots=True)
class InstanceRoom:
    region_ids: tuple[int, ...]
    enter_coord: tuple[int, int, int]
    boss_npcs: tuple[int, ...] = ()


@dataclass
class InstanceSettings:
    """One row of the instance settings table."""
    key: str                        # "kbd", "scurrius", ...
    region_ids: list                # mapsquare IDs to copy
    src_level: int = 0              # source level of the copy
    enter_coord: tuple = (0, 0)     # STATIC (x, z) inside the source block
    exit_coord: tuple = (0, 0, 0)   # real-world (x, z, level) eject point
    fee: int = 0
    max_players: int = 1
    reclaim_ticks: int = DEFAULT_EMPTY_INSTANCE_RECLAIM_TICKS
    grace_ticks: int = DEFAULT_INSTANCE_GRACE_TICKS
    destroy_when_empty: bool = False
    boss_npcs: list = None          # npc type_ids that count as "the boss"
    multiway: bool = True           # multiway combat area (rsmod
                                    # inMultiCombat): no single-combat
                                    # gates inside the instance. Both
                                    # KBD lair and Fight Caves are
                                    # multiway on live.
    respawn_npcs: bool = False      # False: instance NPC deaths purge the
                                    # respawn queue (wave content — Jad).
                                    # True: natural npc_death respawn
                                    # (persistent lairs — KBD).
    boss_name: str = "Boss"
    recommended_combat: tuple = None
    team_size: int = 1
    loot_multiplier: str = "x1.0"
    description: str = ""
    time_limit_ticks: int = None    # None = unlimited
    spawn_on_first_join: bool = False
    # [(npc_type_id, static_x, static_z), ...] — translated at spawn time
    npc_spawns: list = field(default_factory=list)
    # Entrance/exit loc IDs — consumed by InstanceScript
    enter_objects: tuple = ()
    exit_objects: tuple = ()
    record_kill_time: bool = True
    # Ordinary terrain. A boundary replaces allocation, never implies a palette.
    boundary: Callable[[int, int, int], bool] | None = None
    leave_on_teleport: bool = False
    ground_lifetime: int = -1
    loot_tile: Callable | None = None
    can_attack: Callable | None = None
    attack_distance: int | None = None

    def counts_as_boss(self, npc):
        return bool(self.boss_npcs) and npc.type_id in self.boss_npcs


SETTINGS: dict[str, InstanceSettings] = {}


def get_settings(key):
    return SETTINGS.get(key)


def register_settings(settings):
    """Content plugins can register additional rows at startup."""
    SETTINGS[settings.key] = settings
