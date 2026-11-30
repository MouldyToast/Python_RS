"""
content/skills/farming/bottomless_bucket.py - Bottomless compost bucket.

Standalone PluginScript (same shape as tumekens_charging.py). It owns the
bucket ITEM - Fill / Check / Empty ops plus use-compost-on-bucket - and
exposes get_tier / use_one so farming.py can treat it as an inexhaustible
compost source when it is used on a patch.

STATE lives in session.obj_charges["bottomless_charges"] as one packed int
        (tier << 16) | uses
tier is 1/2/3 (compost / supercompost / ultracompost - the SAME numbering
farming_defs.COMPOSTS uses, so get_tier feeds fd.COMPOST_XP directly with
no remap), uses is 0..10000.

WHY NO obj_charges MANAGER. That dict persists verbatim (character_data.py
serialises session.obj_charges with no varobj registration), so this file
writes the packed value straight to the session dict and never calls
ObjChargeManager. Routing a tier-packed value through add_charges would be
wrong twice over: its `min(max_charges, curr + add)` clamp corrupts any
value whose tier bits are set (super = 0x10001 -> clamps to 0xFFFF), and
`curr + add` adds the two packed ints field-to-field. The manager models a
plain scalar charge count; a packed tier+uses value is not one. Hence no
register_varobj / register_variants and no game_server.py change.

GROUNDED IDS (osrs-dumps dump.obj, rev 239 - verified):
  22994 bottomless_compost_bucket        (empty)   iop1=Fill iop2=Check
  22997 bottomless_compost_bucket_filled (filled)  iop3=Fill iop4=Check
                                                    iop5=Empty
   1925 bucket_empty   6032 bucket_compost   6034 bucket_supercompost
  21483 bucket_ultracompost

MECHANICS (OSRS Wiki transcript): one compost type at a time; each bucket
poured in is worth TWO uses (the "doubling"); capacity 10,000 uses; empty
buckets are returned 1:1 as the compost buckets are consumed (a same-slot
swap, so no free space is needed). Filling with a second type is refused
while any uses remain. Both Fill and use-compost-on-bucket open a count
dialog - "How many <type> would you like to fill with? (1 - <max>)" - and
consume the entered number (revalidated on resume, like Tumeken's charging).

V1 DIVERGENCES (flagged): no noted-bucket fill (noted empties back); no
fill straight from a compost bin (that path belongs to the bin flow, not
here); no tool-leprechaun storage. When the EMPTY bucket is Filled with
several compost types in the pack, the first type found scanning the
inventory wins (the native Fill op carries no type).

EMPTY (op5, filled bucket) is gated behind a confirm overlay so a misclick
can't discard the compost. The overlay mounts at the toplevel FLOATER, so
its full-screen fader (289:2) is hidden to leave only the small confirm box.
The confirmation is confirmed real; its exact button/message wording is NOT
in any transcript, so the strings here (and the post-empty message) are a
best guess - easy to retune once seen live.
"""

__all__ = ["BottomlessBucketPlugin"]

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_held, on_op_held_u
from api.player_output.ui_api import (FLOATER, _send_now, confirm_overlay,
                                     count_dialog, mes)
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_remove,
                             inv_send)

logger = logging.getLogger("rsprox.skills")

VAROBJ = "bottomless_charges"
EMPTY_ID = 22994
FILLED_ID = 22997
EMPTY_BUCKET = 1925

MAX_USES = 10_000
USES_PER_BUCKET = 2

# popupoverlay:fader (component.sym 289:2) - the full-screen black dim the
# confirm overlay draws behind itself. Fine in the bank (mounts into a small
# slot); at the toplevel FLOATER it covers the whole screen, so we hide it.
POPUP_FADER = (289, 2)

# tier (1/2/3) <-> the compost bucket that fills it
BUCKET_FOR_TIER = {1: 6032, 2: 6034, 3: 21483}
TIER_FOR_BUCKET = {v: k for k, v in BUCKET_FOR_TIER.items()}
TIER_NAME = {1: "compost", 2: "supercompost", 3: "ultracompost"}


class BottomlessBucketPlugin(PluginScript):
    def __init__(self):
        self.server = None

    def startup(self, bus, server):
        self.server = server
        server.bottomless_bucket = self         # farming.py looks this up

        # Fill / Check / Empty. Op numbers are the dump.obj iops mapped
        # through BUTTON_OP_TO_HELD_OP (empty iop1/2, filled iop3/4/5).
        on_op_held(bus, 1, EMPTY_ID, self._op_fill)     # empty  Fill
        on_op_held(bus, 2, EMPTY_ID, self._op_check)    # empty  Check
        on_op_held(bus, 3, FILLED_ID, self._op_fill)    # filled Fill
        on_op_held(bus, 4, FILLED_ID, self._op_check)   # filled Check
        on_op_held(bus, 5, FILLED_ID, self._op_empty)   # filled Empty

        # Use a compost bucket ON the bottomless bucket (either state).
        # The held_u dispatcher tries both orientations, so registering
        # (bottomless, bucket) also catches (bucket, bottomless); either
        # way first_slot is the bottomless bucket and second_slot the
        # compost bucket used on it.
        for bottom in (EMPTY_ID, FILLED_ID):
            for bucket in BUCKET_FOR_TIER.values():
                on_op_held_u(bus, bottom, bucket, self._op_fill_u)

        logger.info("bottomless_bucket: fill/check/empty + held-u ready")

    # ── packed-value storage (session dict, no manager) ──────────────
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

    # ── farming.py hooks ─────────────────────────────────────────────
    def get_tier(self, session):
        """Compost tier (1/2/3) currently loaded, or None if empty."""
        packed = self._read(session)
        if (packed & 0xFFFF) <= 0:
            return None
        tier = (packed >> 16) & 0xFFFF
        return tier if tier in TIER_NAME else None

    def use_one(self, session):
        """Spend one use fertilising a patch. Returns True if a use was
        available (farming calls this only after get_tier said so)."""
        packed = self._read(session)
        uses = packed & 0xFFFF
        if uses <= 0:
            return False
        tier = (packed >> 16) & 0xFFFF
        uses -= 1
        if uses > 0:
            self._write(session, tier, uses)
        else:
            self._write(session, 0, 0)          # clear tier too when spent
            inv = _get_inv(session)
            if self._swap_slot(inv, FILLED_ID, EMPTY_ID):
                inv_send(session, inv)
        return True

    # ── tool-leprechaun storage hooks ────────────────────────────────
    def leprechaun_unload(self, session):
        """The tool leprechaun is taking this bucket into storage. Return
        (tier, uses) and clear the carried charge state — the bucket is
        leaving the inventory, so its contents move into the leprechaun's
        own varbits. tier is None / uses 0 when the bucket is empty."""
        packed = self._read(session)
        uses = packed & 0xFFFF
        tier = (packed >> 16) & 0xFFFF
        self._write(session, 0, 0)
        if uses > 0 and tier in TIER_NAME:
            return tier, uses
        return None, 0

    def leprechaun_load(self, session, tier, uses):
        """The tool leprechaun is returning this bucket from storage.
        Restore the carried charge state; a None / invalid tier or zero
        uses loads an empty bucket."""
        if tier in TIER_NAME and uses > 0:
            self._write(session, tier, uses)
        else:
            self._write(session, 0, 0)

    # ── op handlers ──────────────────────────────────────────────────
    def _op_fill(self, session, **_):
        self._begin_fill(session, None)         # type unknown → infer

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

    def _op_empty(self, session, **_):
        # Discarding can throw away thousands of gp of compost, so a
        # misclick must not wipe it - gate behind a confirm overlay
        # (mounted at the toplevel FLOATER, the generic non-bank target).
        tier = self.get_tier(session)
        if tier is None:
            return                              # nothing to discard
        uses = self._read(session) & 0xFFFF
        confirm_overlay(
            session, FLOATER,
            "Empty your bottomless compost bucket?",
            f"This will discard all <col=ffb83f>{uses:,} uses</col> of "
            f"<col=ffb83f>{TIER_NAME[tier]}</col> - the compost cannot "
            f"be recovered.<br><br>Are you sure?",
            "<col=ff0000>No, keep it.</col>",
            "<col=0dc10d>Yes, empty it.</col>",
            lambda ok, _s=session: self._do_empty(_s) if ok else None)
        # confirm_overlay mounts popupoverlay at the full-screen FLOATER,
        # whose fader would black out the whole screen. The confirm box
        # (window, 289:3) is a sibling of the fader (289:2) under clamp,
        # so hiding the fader leaves the box intact. Queued after the open
        # + init CS2 above, so it lands last and wins.
        self._hide_popup_fader(session)

    @staticmethod
    def _hide_popup_fader(session):
        from api.player_output.interfaces import build_if_set_hide
        from net.protocol_defs_r243 import ServerProt
        _send_now(session, ServerProt.IF_SETHIDE,
                  build_if_set_hide(POPUP_FADER[0], POPUP_FADER[1], True),
                  "IF_SETHIDE(popupoverlay:fader)")

    def _do_empty(self, session):
        if self.get_tier(session) is None:      # revalidate on confirm
            return
        self._write(session, 0, 0)
        inv = _get_inv(session)
        if self._swap_slot(inv, FILLED_ID, EMPTY_ID):
            inv_send(session, inv)
        mes(session, "You empty the compost out of your bottomless "
                     "bucket.")

    # ── fill core ────────────────────────────────────────────────────
    def _begin_fill(self, session, tier):
        """Validate, then open the count dialog (both the native Fill op
        and use-compost-on-bucket land here). The actual consumption is
        _apply_fill, run when the player enters a number."""
        packed = self._read(session)
        cur_uses = packed & 0xFFFF
        cur_tier = (packed >> 16) & 0xFFFF
        inv = _get_inv(session)

        # From the native Fill op the type is unknown: keep the loaded
        # type, else adopt the first compost type in the pack.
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
        if room <= 0:                              # 9,999 uses: no room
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
        """Count-dialog resume. Re-reads everything - the pack and the
        charges may have moved while the dialog was open (mirrors
        tumekens_charging._apply_charges)."""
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
        # Each consumed compost bucket returns an empty bucket (1:1, same
        # slots the compost just vacated - slot-neutral, no space check).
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
