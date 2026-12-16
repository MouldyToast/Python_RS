"""Build the dispatcher multiloc index from the existing packed loc reader.

TSPS LocType.ts (543549ac2efd) resolves the selected variant, then the
default if the index is out of range or the selected variant is absent.
The dispatcher retains that same lookup contract; no dump-derived table.
"""

import logging

logger = logging.getLogger("rsprox.multiloc")


def build_multiloc_table(loc_types):
    """Return base loc -> (selector kind, id, indexed variants, fallback)."""
    table = {}
    for loc_id, definition in loc_types.items():
        transforms = definition.transforms
        if transforms is None:
            continue
        if definition.multi_var_bit != -1:
            kind, var_id = "varbit", definition.multi_var_bit
        elif definition.multi_varp != -1:
            kind, var_id = "varp", definition.multi_varp
        else:
            raise ValueError(f"Packed multiloc {loc_id} has no selector")
        variants = {index: target for index, target in enumerate(transforms)
                    if target != -1}
        fallback = None if definition.multi_default == -1 else definition.multi_default
        table[loc_id] = (kind, var_id, variants, fallback)
    logger.info(f"MultilocTable: {len(table)} packed loc transforms")
    return table
