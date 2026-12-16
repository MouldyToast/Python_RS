from collections import Counter
from dataclasses import dataclass
from functools import cached_property

from engine.game.inv import Inv


@dataclass(frozen=True)
class InvDelta:
    inv: Inv
    obj: int
    delta: int


@dataclass(frozen=True)
class PlayerInvChangedEvent:
    player: object
    deltas: tuple[InvDelta, ...]

    @cached_property
    def acquired(self):
        totals = Counter()
        for entry in self.deltas:
            totals[entry.obj] += entry.delta
        return {obj: min(count, 2_147_483_647) for obj, count in totals.items() if count > 0}


def inv_deltas(before, after):
    totals = Counter()
    for old, new in zip(before, after, strict=True):
        if old == new:
            continue
        if old is not None:
            totals[old[0]] -= old[1]
        if new is not None:
            totals[new[0]] += new[1]
    return {obj: count for obj, count in totals.items() if count}


class InvChangeInterceptor:
    """Keep the event bus and recursion guard local to a world."""

    def __init__(self):
        self.event_bus = None
        self.publishing = False

    def intercept(self, player, inventories, commit):
        if self.publishing or self.event_bus is None:
            commit()
            return
        deltas = tuple(
            InvDelta(tx.inventory, obj, count)
            for tx in inventories
            if player.invs.get(tx.inventory.inv_id) is tx.inventory
            for obj, count in inv_deltas(tx.inventory, tx.staged).items()
        )
        commit()
        if deltas:
            self.publishing = True
            try:
                self.event_bus.publish_unbound(
                    "player_inv_changed", event=PlayerInvChangedEvent(player, deltas))
            finally:
                self.publishing = False
