"""
api/instances/instance_settings.py — per-boss instance configuration.

Ports OpenRune's InstanceTypes.kt constants + InstanceSettings/InstanceSpec
data classes + the InstanceSettingsTable.kt dbrow table.  OpenRune stores
rows in a server-side dbtable; we use a plain dict keyed by string —
same data, no cache round-trip (per handoff Layer 4).

Coordinate convention: enter_coord / npc_spawns hold STATIC map coords
inside the source region block.  The manager translates them to instance
coords via InstanceRegion.to_instance().  exit_coord is a real-world
static coord (players are ejected to the actual map).

The OpenRune InstanceSettings→InstanceSpec split exists because their
area (region template) is resolved separately from the row; ours folds
region_ids/src_level straight into the settings row — one class.
"""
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
    """One row of the instance settings table (Layer 4)."""
    key: str                        # "kbd", "scurrius", ...
    region_ids: list                # mapsquare IDs to copy (Wave 1 allocate)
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
    # Entrance/exit loc IDs — consumed by Wave 3 hook wiring
    enter_objects: tuple = ()
    exit_objects: tuple = ()
    record_kill_time: bool = True

    def counts_as_boss(self, npc):
        return bool(self.boss_npcs) and npc.type_id in self.boss_npcs


# --- Settings table (OpenRune InstanceSettingsTable.kt rows) -----------
#
# kbd row notes:
#   enter/exit coords use OUR live-verified tiles from content/bosses/kbd/instance.py
#   ((2271,4680) in, (3067,10253) out) rather than OpenRune's RegionLocal
#   values, which land one tile off against the rev-239 map.
#   Boss spawn RegionLocal(0, 35, 73, 31, 22) → static (2271, 4694).
#   npc 239 = King Black Dragon (dump.npc).
SETTINGS = {
    "kbd": InstanceSettings(
        key="kbd",
        region_ids=[9033],          # mapsquare (35, 73)
        src_level=0,
        enter_coord=(2271, 4680),
        exit_coord=(3067, 10253, 0),
        fee=50000,
        max_players=5,
        grace_ticks=10 * INSTANCE_TICKS_PER_MINUTE,
        boss_npcs=[239],
        respawn_npcs=True,          # lair behavior: the KBD comes back
        boss_name="King Black Dragon",
        recommended_combat=(80, 90),
        team_size=1,
        description="King of the dragons.",
        npc_spawns=[(239, 2271, 4694)],
        enter_objects=(1816,),      # dragonkinginlever
        exit_objects=(1817,),       # dragonkingoutlever
    ),
}


def get_settings(key):
    return SETTINGS.get(key)


def register_settings(settings):
    """Content plugins can register additional rows at startup."""
    SETTINGS[settings.key] = settings
