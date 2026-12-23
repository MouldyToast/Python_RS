"""Checks for authored recipes and dump-backed item labels."""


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
