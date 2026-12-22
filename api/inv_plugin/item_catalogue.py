from dataclasses import dataclass
from functools import partial

from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import count_dialog, if_open_main_modal, if_set_events, mes
from api.script.script_dsl import on_configured_button
from engine.game.inv import MAX_STACK_SIZE, _get_inv, _stackable_ids, inv_add, inv_send


CUSTOM_AMOUNT = 4
EXAMINE = 10


@dataclass
class CatalogueView:
    items: tuple[int, ...]
    selected: int | None = None


def examine_item(session, server, item_id):
    definition = server.entity_defs.objs.get(item_id)
    description = definition.raw.get("desc") if definition else None
    mes(session, description or "It's an item.")


@dataclass(frozen=True, kw_only=True)
class ItemCatalogue:
    component: tuple[int, int]
    quantities: dict[int, int]
    allow_bulk_stacks: bool = True
    warn_on_partial: bool = False

    def register(self, bus, server):
        on_configured_button(bus, self.component, partial(self._select, server=server), dynamic=True)

    def open(self, session, items, *, configure):
        view = CatalogueView(tuple(items))

        def setup(player):
            configure(player, view.items)
            if view.items:
                mask = 0
                for op in (*self.quantities, CUSTOM_AMOUNT, EXAMINE):
                    mask |= IfEvent.Op1 << (op - 1)
                if_set_events(player, self.component, 0, len(view.items) - 1, mask)
            return view

        if_open_main_modal(session, self.component[0], configure=setup)

    def _select(self, session, view, op, sub, obj, *, server):
        if not 0 <= sub < len(view.items) or obj != view.items[sub]:
            return False
        if op == EXAMINE:
            examine_item(session, server, obj)
        elif op == CUSTOM_AMOUNT:
            count_dialog(session, "Enter amount:", partial(self._give, session, server, obj))
        else:
            quantity = self.quantities.get(op)
            if quantity is None:
                return False
            if not self.allow_bulk_stacks and quantity > 1 and obj in _stackable_ids(server):
                return False
            self._give(session, server, obj, quantity)
        return True

    def _give(self, session, server, item_id, amount):
        amount = min(amount, MAX_STACK_SIZE)
        if amount < 1:
            return
        backpack = _get_inv(session)
        moved = inv_add(backpack, server, item_id, amount)
        if not moved:
            mes(session, "You don't have enough inventory space.")
            return
        inv_send(session, backpack)
        if self.warn_on_partial and moved < amount:
            mes(session, "You don't have enough inventory space to take that many.")
