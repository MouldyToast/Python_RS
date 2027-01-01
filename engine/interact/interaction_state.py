from dataclasses import dataclass, field
from typing import Callable

from engine.game.player_queue import clear_weak_actions

DEFAULT_AP_RANGE = 10


class NpcTarget:
    def __init__(self, npc):
        self.npc = npc
        self.index = npc.index
        self.type_id = npc.type_id
        self.generation = npc.spawn_generation

    def same_life(self, world):
        return world.get(self.index) is self.npc and self.npc.spawn_generation == self.generation

    def resolve(self, world):
        if self.same_life(world) and self.npc.type_id == self.type_id and not self.npc.dead:
            return self.npc
        return None

    def is_present(self, world, level):
        npc = self.resolve(world)
        return npc is not None and npc.level == level


@dataclass
class LocRoute:
    shape: int
    angle: int
    block_access_flags: int
    destination: tuple[int, int] | None = None


@dataclass
class InteractionDelay:
    target: object
    due_tick: int | None = None


@dataclass
class InteractionState:
    kind: str
    op: int | str
    bus_event: str
    bus_key: object
    bus_kwargs: dict = field(default_factory=dict)

    pathing_target: object = None
    target_x: int = 0
    target_z: int = 0
    target_w: int = 1
    target_l: int = 1

    loc_shape: int = -1
    loc_angle: int = 0
    block_access_flags: int = 0

    exact_goal: tuple[int, int] | None = None

    has_op_trigger: bool = True
    has_ap_trigger: bool = False

    ap_range: int = DEFAULT_AP_RANGE
    ap_range_called: bool = False

    interacted: bool = False
    persist: bool = False

    target_is_present: Callable[[], bool] | None = field(
        default=None, repr=False, compare=False)
    # Crossings may change floors before checking the source obstacle again.
    loc_is_present: Callable[[], bool] | None = field(default=None, repr=False, compare=False)
    route_generation: int | None = None
    skill_delay: InteractionDelay | None = field(default=None, repr=False, compare=False)
    swing_started: bool = False

    @property
    def completed(self):
        return self.interacted and not self.ap_range_called and not self.persist

    def set_ap_range(self, distance):
        """Keep approaching until in range. Use -1 to wait for an adjacent operation."""
        self.ap_range = distance
        self.ap_range_called = True

    def keep_alive(self, distance=None):
        """Keep the interaction active without moving after acting."""
        if distance is not None:
            self.ap_range = distance
        self.persist = True


def clear_follow(session):
    if getattr(session, "follow_target", None) is not None:
        session.player_info_state.clear_face_player()
        session.followed_teleport_serial = None
        # Inventory actions can release the target but keep the walk in progress.
        if getattr(session, "target_x", -1) < 0:
            session.ctrl_run = None
    session.follow_target = None


def clear_interaction(session):
    clear_weak_actions(session)
    session.interaction = None
    clear_follow(session)
