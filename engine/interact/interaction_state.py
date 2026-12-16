"""Stored interaction intent — OpenRune Interaction.kt.

Created by the packet dispatcher (interaction_dispatcher.py) when an
OPNPC/OPLOC/OPOBJ is received.  Consumed each tick by the interaction
processor (interaction_processor.py) which interleaves range-checking
and handler dispatch with movement.

The handler can call ``set_ap_range(distance)`` to control the approach
distance (ranged/magic combat) and keep the interaction alive across
ticks (ongoing combat loop).  ``completed`` returns True only when
``interacted`` is set AND ``ap_range_called`` is not — matching
OpenRune's ``interacted && !apRangeCalled`` semantics.
"""

from dataclasses import dataclass, field
from typing import Callable

from engine.game.entity.pathing_entity import PathingEntity
from engine.game.movement.route_request import RouteRequest


@dataclass
class InteractionState:
    kind: str               # "npc" | "loc" | "obj"
    op: int                 # 1–5

    # ── Bus dispatch info ──
    bus_event: str           # e.g. "npc_op2_text", "loc_op1"
    bus_key: object          # type_id or hash(op_text)
    bus_kwargs: dict = field(default_factory=dict)

    # ── Target geometry ──
    is_pathing: bool = False # True for NPCs (target moves each tick)
    target_npc: object = None  # live NPC ref (kind=="npc" only)
    target_x: int = 0
    target_z: int = 0
    target_w: int = 1       # footprint width
    target_l: int = 1       # footprint length

    # ── Loc reach parameters (for ReachStrategy) ──
    loc_shape: int = -1          # placed loc shape (-1 = none, -2 = NPC exclusive rect)
    loc_angle: int = 0           # placed loc angle
    block_access_flags: int = 0  # type's forceApproachFlags

    # ── Custom approach goal (engine/interact/loc_route_goals) ──
    # When set, the route was aimed at this exact tile instead of the
    # loc footprint, and op-range is tile equality (Zenyte RouteEvent).
    exact_goal: object = None

    # ── Trigger flags ──
    has_op_trigger: bool = True    # handler fires at op range (adjacent)
    has_ap_trigger: bool = False   # handler fires at ap range (distance)

    # ── Ap range (mutable — set by handler via set_ap_range) ──
    ap_range: int = PathingEntity.DEFAULT_AP_RANGE
    ap_range_called: bool = False

    # ── Per-tick state (reset by the processor each tick) ──
    interacted: bool = False
    persist: bool = False

    target_is_present: Callable[[], bool] | None = field(
        default=None, repr=False, compare=False)
    # Once started, an interruptible action ends if its trigger loses reach.
    action_state: object = field(default=None, repr=False, compare=False)
    approach_event: str | None = None

    @property
    def completed(self):
        """rsmod Interaction.isCompleted: interacted && !apRangeCalled.

        `persist` is the port's stand-in for rsmod's
        PlayerAttackManager.continueCombat — rsmod keeps a combat
        interaction alive by RE-ISSUING opnpc2 after every swing, which
        replaces player.interaction with a fresh (uncompleted) one.
        rsprox-py has no re-issue step, so an acting handler flags the
        existing interaction instead.
        """
        return (self.interacted
                and not self.ap_range_called
                and not self.persist)

    def set_ap_range(self, distance):
        """rsmod apRange(): the handler DECLINED to act and wants to
        keep approaching.

        -1  → "not an ap handler, fall through to op range (adjacent)".
        >0  → fire when chebyshev distance to target ≤ distance.

        Sets ap_range_called, which both keeps the interaction alive and
        tells the processor to un-set `interacted` — so re-routing and
        the post-movement step still run this cycle (rsmod
        TriggerScriptAp: `routeDestination.addAll(cached); interacted =
        false`). Do NOT call this after acting: it would re-route the
        player toward the target between swings and drag a ranged
        attacker into melee distance.
        """
        self.ap_range = distance
        self.ap_range_called = True

    def keep_alive(self, distance=None):
        """rsmod PlayerAttackManager.continueCombat(): the handler ACTED
        (swung, or is holding at the attack-delay gate) and the
        interaction must survive into the next cycle.

        Unlike set_ap_range this does NOT request further approach, so
        the processor leaves `interacted` set and skips re-routing — the
        player holds position between swings.
        """
        if distance is not None:
            self.ap_range = distance
        self.persist = True


def cancel_interaction_action(session):
    """Discard the queued interaction if its interruptible action has begun."""
    interaction = getattr(session, "interaction", None)
    if getattr(interaction, "action_state", None) is not None:
        session.interaction = None


def request_route(player: PathingEntity, request: RouteRequest) -> None:
    """Replace movement for an interrupting legacy action."""
    cancel_interaction_action(player)
    player.abort_route()
    player.route_request = request
