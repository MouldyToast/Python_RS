"""Immutable optimistic guard for queued edits to an instance's placement.

An edit belongs to a specific region allocation, selected model and slot, and
original placement value. A matching numerical coordinate is not enough after
an instance is replaced or its contents change.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlacementEdit:
    region: object
    model: object
    slot: int
    index: int
    original_value: int

    def matches_context(self, region, model, slot):
        return self.region is region and self.model is model and self.slot == slot

    def matches(self, region, model, slot, value):
        return self.matches_context(region, model, slot) and self.original_value == value
