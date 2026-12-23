"""Recipe quantities, material requirements and dump-backed item labels."""

from engine.game.inv import inv_count


def item_name(server, obj_id):
    definition = server.entity_defs.objs.get(obj_id)
    name = definition.name if definition is not None else None
    # EntityDef uses "null" when dump.obj has no name field.
    if not name or name.strip() in ("", "null"):
        raise ValueError(f"Recipe item {obj_id} has no definition/name")
    return name


def positive_quantity(value, source):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{source} requires a positive integer quantity, got {value!r}")
    return value


def material_totals(materials, *, allow_zero=False):
    """Combine costs before dividing stock, preserving first-use order."""
    totals = {}
    for item, count in materials:
        if allow_zero and type(count) is int and count == 0:
            continue
        if type(count) is int and count < 0:
            raise ValueError(f"Negative material count for item {item}")
        positive_quantity(count, f"Material {item}")
        totals[item] = totals.get(item, 0) + count
    return tuple(totals.items())


def batches_for(units, size):
    """Count a final partial ammunition set as one make."""
    return (units + size - 1) // size


def units_available(inv, materials, *, count=inv_count):
    """Complete input units, independent of output space, tools and set size."""
    costs = material_totals(materials)
    return min((count(inv, item) // cost for item, cost in costs), default=0)
