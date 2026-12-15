"""Shared, fixed-rate specialist shop stock and atomic inventory edits.

Uses the normal Inv operations; prices use decoded ObjType costs. Stock
belongs to the world, never to a player's saved inventory.
"""

from engine.game.inv import Inv, inv_add, inv_count, inv_remove
from engine.game.item import item_meta

MAX_COUNT = 0x7fffffff
COINS = 995


class ShopStock:
    def __init__(self, inv_id, capacity, entries, obj_types, *, sells_at, buys_at):
        self.inv_id = inv_id
        self.original = dict(entries)
        if not 0 < len(self.original) == len(entries) <= capacity:
            raise ValueError("Shop stock does not fit its packed InvType")
        if any(obj not in obj_types or obj_types[obj].cost <= 0 or count <= 0
               for obj, count in entries):
            raise ValueError("Invalid shop stock item or quantity")
        self.counts = self.original.copy()
        self.capacity = capacity
        self.sells_at = sells_at
        self.buys_at = buys_at
        self.last_tick = None

    def restock(self, tick):
        # This shop's source gives every entry a one-tick replenish/decay
        # interval. Elapsed ticks also account for periods without viewers.
        elapsed = 0 if self.last_tick is None else max(0, tick - self.last_tick)
        self.last_tick = tick
        if elapsed:
            for obj, target in self.original.items():
                current = self.counts[obj]
                self.counts[obj] = (min(target, current + elapsed) if current < target
                                    else max(target, current - elapsed))

    def display(self):
        inv = Inv(self.inv_id, self.capacity, stack="always", scope="shared")
        for slot, (obj, count) in enumerate(self.counts.items()):
            inv[slot] = (obj, count)  # preserve identity at zero stock
        return inv

    def price(self, obj_types, obj, *, buying):
        if obj not in self.original:
            return None
        value = obj_types[obj].cost
        return max(1, value * self.sells_at // 1000) if buying else value * self.buys_at // 1000

    def sale_stock_id(self, obj_types, obj):
        typ = obj_types.get(obj)
        if typ is None:
            return None
        base = typ.certlink if typ.certtemplate > 0 else obj
        target = obj_types.get(base)
        if (base not in self.original or target is None or not target.tradeable
                or base == COINS):
            return None
        return base

    @staticmethod
    def _copy(inv):
        work = Inv(inv.inv_id, inv.size, stack=inv.stack, scope="temp")
        work[:] = inv[:]
        return work

    def buy(self, inv, server, obj, amount):
        price = self.price(server.obj_types, obj, buying=True)
        if price is None or not 0 < amount <= 50:
            return 0
        if any(item[0] == COINS and item_meta(item) for item in inv if item):
            return 0  # do not strip item metadata in the generic remover
        amount = min(amount, self.counts[obj], inv_count(inv, COINS) // price)
        amount = min(amount, MAX_COUNT - inv_count(inv, obj))
        if amount <= 0:
            return 0
        work = self._copy(inv)
        moved = inv_add(work, server, obj, amount)
        if moved <= 0 or inv_remove(work, COINS, moved * price) != moved * price:
            return 0
        inv[:] = work[:]
        self.counts[obj] -= moved
        return moved

    def sell(self, inv, server, slot, obj, amount):
        if not 0 <= slot < len(inv) or not 0 < amount <= 50:
            return 0
        clicked = inv[slot]
        if clicked is None or clicked[0] != obj or item_meta(clicked):
            return 0
        base = self.sale_stock_id(server.obj_types, obj)
        if base is None:
            return 0
        typ = server.obj_types[obj]
        candidates = [slot]
        if not (typ.stackable or typ.certtemplate > 0 or inv.stack == "always"):
            candidates.extend(i for i in range(len(inv)) if i != slot)
        work = self._copy(inv)
        capacity = min(amount, MAX_COUNT - self.counts[base])
        left = capacity
        for i in candidates:
            held = work[i]
            if left <= 0:
                break
            if held is None or held[0] != obj or item_meta(held):
                continue
            take = min(left, held[1])
            work[i] = (obj, held[1] - take) if held[1] > take else None
            left -= take
        sold = capacity - left
        payment = sold * self.price(server.obj_types, base, buying=False)
        if sold <= 0 or inv_count(work, COINS) + payment > MAX_COUNT:
            return 0
        if payment and inv_add(work, server, COINS, payment) != payment:
            return 0
        inv[:] = work[:]
        self.counts[base] += sold
        return sold
