from dataclasses import dataclass, field
from typing import Callable

DEFAULT_AP_RANGE = 10


class NpcTarget:
    def __init__(self, npc):
        self.npc = npc
        self.index = npc.index
        self.type_id = npc.type_id
        self.generation = npc.spawn_generation

    def resolve(self, world):
        npc = world.get(self.index)
        if (npc is self.npc and npc.spawn_generation == self.generation
                and npc.type_id == self.type_id and not npc.dead):
            return npc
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
    route_generation: int | None = None
    # A delayed operation can still approach. Only action_state aborts on loss of reach.
    skill_delay: InteractionDelay | None = field(default=None, repr=False, compare=False)
    action_state: object = field(default=None, repr=False, compare=False)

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


def clear_interaction(session):
    session.interaction = None
    session.follow_target = None


def cancel_interaction_action(session):
    """Discard the queued interaction if its interruptible action has begun."""
    interaction = getattr(session, "interaction", None)
    if getattr(interaction, "action_state", None) is not None:
        session.interaction = None
