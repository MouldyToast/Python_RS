"""Metadata carried by an individual inventory item."""


class ItemStack(tuple):
    """A slot's unchanged (obj_id, count) payload with optional server metadata."""

    def __new__(cls, obj_id, count, meta):
        item = super().__new__(cls, (obj_id, count))
        item.meta = meta
        return item

    def __getnewargs__(self):
        return (*self, self.meta)


def item_meta(item):
    return getattr(item, "meta", None)


def item_stack(obj_id, count, meta=None):
    return ItemStack(obj_id, count, meta) if meta else (obj_id, count)


def save_item(slot, item):
    row = {"slot": slot, "obj": item[0], "count": item[1]}
    if meta := item_meta(item):
        row["meta"] = meta
    return row
