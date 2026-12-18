"""OpenRune SpecialAttackEnergy. Energy is in tenths of a percent."""

from dataclasses import dataclass, field

from api.config import refs

MAX_ENERGY = 1000
SPECIALIZED_REQUIREMENT_THRESHOLD = 10


@dataclass
class AdjustCost:
    player: object
    base_cost: int
    cost: int = field(init=False)
    divisor: int = 1

    def __post_init__(self):
        self.cost = self.base_cost


def adjusted_cost(server, player, base_cost):
    bus = getattr(server, "bus", None)
    if bus is None:
        return base_cost
    event = AdjustCost(player, base_cost)
    bus.publish_unbound("special_attack_adjust_cost", event=event)
    if not isinstance(event.cost, int) or event.cost < 0:
        raise ValueError(f"Invalid special attack cost: {event.cost!r}")
    if not isinstance(event.divisor, int) or event.divisor < 1:
        raise ValueError(f"Invalid special attack cost divisor: {event.divisor!r}")
    if event.cost < SPECIALIZED_REQUIREMENT_THRESHOLD:
        return event.cost
    return (event.cost + event.divisor - 1) // event.divisor


def special_energy(player):
    return player.varps.get_varp(refs.varps.sa_energy)


def add_special_energy(player, amount):
    current = special_energy(player)
    updated = min(MAX_ENERGY, current + amount)
    if updated != current:
        player.varps.set_varp(refs.varps.sa_energy, updated)


def take_special_energy(player, amount):
    current = special_energy(player)
    if not 0 <= amount <= current:
        raise ValueError("Invalid special energy deduction")
    player.varps.set_varp(refs.varps.sa_energy, current - amount)
