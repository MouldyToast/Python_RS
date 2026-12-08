"""Shard charging shared by crystal equipment, from TSPS CrystalShards.js."""

from api.player_output.ui_api import count_dialog
from engine.game.inv import _get_inv, inv_count, inv_remove

CRYSTAL_SHARD = 23962
MAX_CHARGES = 20_000
CHARGES_PER_SHARD = 100


def shard_room(charges):
    return max(0, (MAX_CHARGES - charges + CHARGES_PER_SHARD - 1) // CHARGES_PER_SHARD)


def prompt_shards(session, item, charges_of, apply):
    def submit(wanted):
        inv = _get_inv(session)
        slot = next((slot for slot, entry in enumerate(inv) if entry is item), None)
        count = min(wanted, shard_room(charges_of(item)), inv_count(inv, CRYSTAL_SHARD))
        if slot is None or count < 1:
            return
        inv_remove(inv, CRYSTAL_SHARD, count)
        apply(inv, slot, min(MAX_CHARGES, charges_of(item) + count * CHARGES_PER_SHARD))

    count_dialog(session, f"How many shards do you wish to add? (0 - {shard_room(charges_of(item))})", submit)
