__all__ = ["BottomlessBucketPlugin"]

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_held, on_op_held_u
from api.player_output.ui_api import FLOATER, confirm_overlay, count_dialog, mes
from engine.game.inv import _get_inv, inv_add, inv_count, inv_remove, inv_send

logger = logging.getLogger("rsprox.skills")

VAROBJ = "bottomless_charges"
EMPTY_ID = 22994
FILLED_ID = 22997
EMPTY_BUCKET = 1925

MAX_USES = 10_000
USES_PER_BUCKET = 2

BUCKET_FOR_TIER = {1: 6032, 2: 6034, 3: 21483}
TIER_FOR_BUCKET = {v: k for k, v in BUCKET_FOR_TIER.items()}
TIER_NAME = {1: "compost", 2: "supercompost", 3: "ultracompost"}


class BottomlessBucketPlugin(PluginScript):
    def __init__(self):
        self.server = None

    def startup(self, bus, server):
        self.server = server
        server.bottomless_bucket = self

        on_op_held(bus, 1, EMPTY_ID, self._op_fill)
        on_op_held(bus, 2, EMPTY_ID, self._op_check)
        on_op_held(bus, 3, FILLED_ID, self._op_fill)
        on_op_held(bus, 4, FILLED_ID, self._op_check)
        on_op_held(bus, 5, FILLED_ID, self._op_empty)

        for bottom in (EMPTY_ID, FILLED_ID):
            for bucket in BUCKET_FOR_TIER.values():
                on_op_held_u(bus, bottom, bucket, self._op_fill_u)

        logger.info("bottomless_bucket: fill/check/empty + held-u ready")

    @staticmethod
    def _store(session):
        store = getattr(session, "obj_charges", None)
        if store is None:
            store = session.obj_charges = {}
        return store

    def _read(self, session):
        return self._store(session).get(VAROBJ, 0)

    def _write(self, session, tier, uses):
        self._store(session)[VAROBJ] = (
            ((tier & 0xFFFF) << 16) | (uses & 0xFFFF))

    @staticmethod
    def _swap_slot(inv, from_id, to_id):
        for i, slot in enumerate(inv):
            if slot is not None and slot[0] == from_id:
                inv[i] = (to_id, slot[1])
                return True
        return False

    def get_tier(self, session):
        packed = self._read(session)
        if (packed & 0xFFFF) <= 0:
            return None
        tier = (packed >> 16) & 0xFFFF
        return tier if tier in TIER_NAME else None

    def use_one(self, session):
        packed = self._read(session)
        uses = packed & 0xFFFF
        if uses <= 0:
            return False
        tier = (packed >> 16) & 0xFFFF
        uses -= 1
        if uses > 0:
            self._write(session, tier, uses)
        else:
            self._write(session, 0, 0)
            inv = _get_inv(session)
            if self._swap_slot(inv, FILLED_ID, EMPTY_ID):
                inv_send(session, inv)
        return True

    def leprechaun_unload(self, session):
        packed = self._read(session)
        uses = packed & 0xFFFF
        tier = (packed >> 16) & 0xFFFF
        self._write(session, 0, 0)
        if uses > 0 and tier in TIER_NAME:
            return tier, uses
        return None, 0

    def leprechaun_load(self, session, tier, uses):
        if tier in TIER_NAME and uses > 0:
            self._write(session, tier, uses)
        else:
            self._write(session, 0, 0)

    def _op_fill(self, session, **_):
        self._begin_fill(session, None)

    def _op_fill_u(self, session, second_slot=-1, **_):
        inv = _get_inv(session)
        bucket = inv[second_slot] if 0 <= second_slot < len(inv) else None
        tier = TIER_FOR_BUCKET.get(bucket[0]) if bucket else None
        self._begin_fill(session, tier)

    def _op_check(self, session, **_):
        tier = self.get_tier(session)
        if tier is None:
            mes(session, "Your compost bucket is currently empty.")
            return
        uses = self._read(session) & 0xFFFF
        mes(session, f"Your bottomless compost bucket is currently "
                     f"holding {uses:,} uses of {TIER_NAME[tier]}.")

    def _op_empty(self, session, slot, **_):
        tier = self.get_tier(session)
        inv = _get_inv(session)
        if tier is None or not inv.matches(slot, FILLED_ID):
            return
        item = inv[slot]
        packed = self._read(session)
        uses = packed & 0xFFFF

        def empty():
            if _get_inv(session) is not inv or inv[slot] is not item or self._read(session) != packed:
                return
            self._write(session, 0, 0)
            inv[slot] = (EMPTY_ID, item[1])
            inv_send(session, inv)
            mes(session, "You empty the compost out of your bottomless bucket.")

        confirm_overlay(
            session, FLOATER,
            "Empty your bottomless compost bucket?",
            f"This will discard all <col=ffb83f>{uses:,} uses</col> of "
            f"<col=ffb83f>{TIER_NAME[tier]}</col> - the compost cannot "
            f"be recovered.<br><br>Are you sure?",
            "<col=ff0000>No, keep it.</col>",
            "<col=0dc10d>Yes, empty it.</col>",
            empty)

    def _begin_fill(self, session, tier):
        packed = self._read(session)
        cur_uses = packed & 0xFFFF
        cur_tier = (packed >> 16) & 0xFFFF
        inv = _get_inv(session)

        if tier is None:
            tier = cur_tier if cur_uses > 0 else self._first_compost(inv)
        if tier is None:
            mes(session, "You don't have any compost to fill your "
                         "bottomless compost bucket with.")
            return
        if cur_uses > 0 and tier != cur_tier:
            mes(session, f"Your bottomless compost bucket already "
                         f"contains {TIER_NAME[cur_tier]}. You cannot "
                         f"fill it with {TIER_NAME[tier]}.")
            return

        have = inv_count(inv, BUCKET_FOR_TIER[tier])
        if have <= 0:
            if cur_uses > 0:
                mes(session, f"Your bottomless compost bucket contains "
                             f"{TIER_NAME[tier]}. Sadly you don't have "
                             f"any more to fill it with any further.")
            else:
                mes(session, "You don't have any compost to fill your "
                             "bottomless compost bucket with.")
            return
        if cur_uses >= MAX_USES:
            mes(session, "Your bottomless compost bucket is full. You "
                         "won't be able to squeeze any more compost in "
                         "there.")
            return
        room = (MAX_USES - cur_uses) // USES_PER_BUCKET
        if room <= 0:
            mes(session, "Your bottomless compost bucket is just about "
                         "full. You won't be able to squeeze any more "
                         "compost in there.")
            return

        max_buckets = min(have, room)
        question = (f"How many {TIER_NAME[tier]} would you like to fill "
                    f"with? (1 - {max_buckets})")

        def on_count(count, _tier=tier):
            self._apply_fill(session, _tier, count)

        count_dialog(session, question, on_count)

    def _apply_fill(self, session, tier, count):
        packed = self._read(session)
        cur_uses = packed & 0xFFFF
        cur_tier = (packed >> 16) & 0xFFFF
        if cur_uses > 0 and cur_tier != tier:
            return
        inv = _get_inv(session)
        have = inv_count(inv, BUCKET_FOR_TIER[tier])
        room = (MAX_USES - cur_uses) // USES_PER_BUCKET
        n = min(count, have, room)
        if n <= 0:
            return

        removed = inv_remove(inv, BUCKET_FOR_TIER[tier], n)
        if removed <= 0:
            return
        inv_add(inv, self.server, EMPTY_BUCKET, removed)
        new_uses = cur_uses + removed * USES_PER_BUCKET
        self._write(session, tier, new_uses)
        if cur_uses == 0:
            self._swap_slot(inv, EMPTY_ID, FILLED_ID)
        inv_send(session, inv)

        if removed == 1:
            mes(session, f"You fill your bottomless compost bucket with "
                         f"a single bucket of {TIER_NAME[tier]}. Your "
                         f"bottomless compost bucket now contains a "
                         f"total of {new_uses:,} uses.")
        else:
            mes(session, f"You fill your bottomless compost bucket with "
                         f"{removed} buckets of {TIER_NAME[tier]}. Your "
                         f"bottomless compost bucket now contains a "
                         f"total of {new_uses:,} uses.")
        if new_uses >= MAX_USES:
            mes(session, "Your bottomless compost bucket is now full!")

    @staticmethod
    def _first_compost(inv):
        for slot in inv:
            if slot is not None and slot[0] in TIER_FOR_BUCKET:
                return TIER_FOR_BUCKET[slot[0]]
        return None
