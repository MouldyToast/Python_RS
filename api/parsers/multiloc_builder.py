"""Build the dispatcher multiloc index from the existing packed loc reader.

TSPS LocType.ts (62775a1694d0) resolves the selected variant, then the
default if the index is out of range or the selected variant is absent.
The dispatcher retains that same lookup contract; no dump-derived table.
"""

import logging

logger = logging.getLogger("rsprox.multiloc")


def build_multiloc_table(loc_types):
    """Return base loc -> (selector kind, id, indexed variants, fallback)."""
    table = {}
    for loc_id, definition in loc_types.items():
        transforms = definition["multiloc"]
        if transforms is None:
            continue
        if transforms["varbit"] is not None:
            kind, var_id = "varbit", transforms["varbit"]
        elif transforms["varp"] is not None:
            kind, var_id = "varp", transforms["varp"]
        else:
            raise ValueError(f"Packed multiloc {loc_id} has no selector")
        variants = {index: target for index, target in enumerate(transforms["variants"])
                    if target is not None}
        table[loc_id] = (kind, var_id, variants, transforms["fallback"])
    logger.info(f"MultilocTable: {len(table)} packed loc transforms")
    return table
