"""Stage 7C offline experiments. Only the coordinator consumes staged maps."""
from array import array

from engine.routefinder.collision_map import CollisionFlagMap


def stage7b(live, staged):
    """Consume a completed square, preserving existing flags and actor occupancy.

    Most zones are new and can transfer directly, including walkable zero
    zones. A shared zone may already contain a neighbouring wall or loc.
    Build its combined masks privately before updating the live map.
    """
    for index, incoming in staged._zones.items():
        existing = live._zones.get(index)
        if existing is not None:
            if isinstance(existing, list) and not isinstance(incoming, list):
                staged._zones[index] = incoming = list(incoming)
            for i, mask in enumerate(existing):
                incoming[i] |= mask
    live._zones.update(staged._zones)
    staged._zones.clear()


def skip_zero(live, staged):
    """Incoming owns the result, so only nonzero *existing* masks need writes."""
    zones, batch = live._zones, staged._zones
    for index, incoming in batch.items():
        existing = zones.get(index)
        if existing is None:
            continue
        if isinstance(existing, list) and not isinstance(incoming, list):
            batch[index] = incoming = list(incoming)
        for i, mask in enumerate(existing):
            if mask:
                incoming[i] |= mask
    zones.update(batch)
    batch.clear()


def packed(live, staged):
    """OR equal-length unsigned buffers. Bitwise OR cannot carry between tiles."""
    zones, batch = live._zones, staged._zones
    for index, incoming in batch.items():
        existing = zones.get(index)
        if existing is None:
            continue
        if isinstance(existing, array) and isinstance(incoming, array):
            # The same byte order on both conversions preserves native layout
            # on either endian. Write through a view to keep the staged buffer.
            previous = int.from_bytes(existing, 'little')
            merged = previous | int.from_bytes(incoming, 'little')
            view = memoryview(incoming).cast('B')
            view[:] = merged.to_bytes(view.nbytes, 'little')
        else:
            # Signed or wider masks must keep Python's unbounded integer OR.
            if not isinstance(incoming, list):
                batch[index] = incoming = list(incoming)
            for i, mask in enumerate(existing):
                incoming[i] |= mask
    zones.update(batch)
    batch.clear()


def disjoint_batches(merge):
    """Check the entire batch before transfer. Mixed batches use the normal merge."""
    def consume(live, staged):
        zones, batch = live._zones, staged._zones
        if zones.keys().isdisjoint(batch):
            zones.update(batch)
            batch.clear()
        else:
            merge(live, staged)

    return consume


CANDIDATES = {
    'skip_zero': skip_zero,
    'packed': packed,
    'stage7b': stage7b,
    'disjoint': disjoint_batches(stage7b),
    'merge_all': disjoint_batches(CollisionFlagMap.merge_static),
}


def count_merge(counts, live, staged):
    """Inspect Stage 7B inputs before consumption in a separate, unranked child."""
    counts['batches'] += 1
    disjoint = True
    for index, incoming in staged._zones.items():
        existing = live._zones.get(index)
        if existing is None:
            counts['transferred'] += 1
            counts['transferred_nonzero'] += sum(map(bool, incoming))
            continue
        disjoint = False
        counts['overlapping'] += 1
        old = new = both_zero = changed = 0
        for a, b in zip(existing, incoming, strict=True):
            old += a != 0
            new += b != 0
            both_zero += not (a or b)
            changed += (a | b) != a
        counts['slots'] += len(incoming)
        counts['existing_nonzero'] += old
        counts['incoming_nonzero'] += new
        counts['both_zero'] += both_zero
        counts['changed'] += changed
        counts['empty_existing_zones'] += old == 0
        counts['incoming_at_most_8'] += new <= 8
    counts['disjoint_batches'] += disjoint


def structure_lines(profile):
    for phase in ('terrain', 'scenery'):
        c = profile[phase]
        slots = c['slots']
        yield (f'{phase} batches={c["batches"]} disjoint_batches={c["disjoint_batches"]} '
               f'transferred={c["transferred"]} transferred_nonzero={c["transferred_nonzero"]} '
               f'overlapping={c["overlapping"]} empty_existing_zones={c["empty_existing_zones"]} '
               f'incoming_at_most_8={c["incoming_at_most_8"]}')
        if not slots:
            continue
        yield f'{phase} overlap slots={slots} both_zero={c["both_zero"]}'
        for side in ('existing', 'incoming'):
            nonzero = c[side + '_nonzero']
            yield (f'{phase} {side}_nonzero={nonzero} {side}_zero={slots - nonzero} '
                   f'{side}_density={nonzero / slots:.2%}')
        yield (f'{phase} changed={c["changed"]} redundant={slots - c["changed"]} '
               f'redundant_nonzero={c["incoming_nonzero"] - c["changed"]}')
