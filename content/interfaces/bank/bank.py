"""
content/interfaces/bank/bank.py — opening the bank.

[rsmod: content/interfaces/bank/scripts/BankOpenScript.kt +
 content/generic/locs/banks/BankBooth.kt +
 content/generic/npcs/banker/Banker.kt]

This module coordinates opening/closing interfaces 12 (bankmain) and
15 (bankside), capacity text, and registration of each bank feature.
Item operations and feedback live in bank_item_ops, shared controls
in bank_controls, and item mutation in api.bank.

TRIGGER
    rsmod hooks the `bank_booth` content group (onOpLoc2) and a
    separate Banker NPC script.  This codebase resolves generic ops by
    op TEXT (doors.py / prayer_plugin.py precedent), which covers the
    same set without an id table:

      locs  op2=Bank  — 63 of them, all in cache category_684:
                        bankbooth 10355, fai_varrock_bankbooth 10583,
                        newbiebankbooth 10083, ...
      npcs  op3=Bank  — banker1 1613, banker2 1618, banker1_west 1633,
                        ...

    The op slot differs between them, so both register across slots
    1-5 and the text match decides.  "Collect" is NOT registered —
    that is the Grand Exchange collection box.

DIVERGENCES FROM RSMOD
    - No onIfOpen event exists here, so the handler opens the pair and
      then transmits rather than transmitting from a side-open hook.
      Same wire order, different mechanism.
    - inv_send uses tracked container transmissions; the close handler
      stops inv 95 and the next open sends a full snapshot.
    - colour/transparency is (-1, -2), matching rsmod's openBank() in
      content/interfaces/bank/PlayerExtensions.kt.  NOT (-1, -1): the
      transparency argument is not cosmetic, it SIZES the modal slot.
      CS2 917 stores it in %toplevel_mainmodal_bg_trans, and
      [proc,toplevel_resize] branches on it:

          -2  if_setsize(512, 0, ^setsize_abs, ^setsize_minus)  full height
          -3  if_setsize(0, 0, ^setsize_minus, ^setsize_minus)  full viewport
          else if_setsize(512, 334, ^setsize_abs, ^setsize_abs) locked

      bankmain:infinite (12:0) is widthmode/heightmode=minus so it
      inherits that slot, and [proc,bankmain_size_check] then does
      if_setsize(488, ~min(800, height - 3)) on bankmain:universe.  With
      -1 the bank is pinned to 331px tall on every frame — correct-looking
      in fixed (the viewport IS 512x334) and a small panel adrift in a
      large resizable window.

      rsmod is internally inconsistent here: BankBooth.kt calls
      ifOpenMainSidePair(main, side) and takes the (-1, -1) defaults,
      while PlayerExtensions.openBank() passes (-1, -2).  The CS2 says
      -2 is what produces live behaviour, so -2 is what we send.

      WHATS LEFT
      Deliverable 10 - what's actually left

The handover's 10A-10D labels no longer describe the work, since 10B turned out to be two unrelated things:

Piece	Blocked on
Rune pouch panel 15:16-56, view 3 or 4	Nothing. Write against magic_rune_manager.py, which already owns bh_rune_pouch/divine_rune_pouch. Adds a loadout picker (runepouch_select_container) the looting bag had no counterpart for
League secondinv 15:12-18, view 2	Reading ~league_secondinv_allowed
Prepot device 15:57-93, view 5	Reading ~is_prepot_device and ~prepot_device_loadouts_init; four loadouts
"Empty containers" 12:45 and 192:32	Goes last — depends which containers exist
Coal bag, if1 bit 5	Its storage isn't in the cache at all. Needs a chosen container, not a derivation
"""

import logging
from functools import partial

from api.config import refs
from api.bank import bank_storage
from api.bank.bank_storage import (
    BANK_DEFAULT_CAPACITY, BANK_PURCHASABLE_CAPACITY,
)
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (INV_BANK, INV_WORN, _get_inv, get_inv,
                             inv_send, inv_send_stop)
from api.player_output.interfaces import pack_combined
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (if_open_main_side_pair, if_set_text,
                                      run_client_script)
from api.script.script_dsl import (on_if_close_id,
                                   on_op_loc_generic,
                                   on_op_npc_generic)

from . import (bank_controls, bank_fillers, bank_incinerator, bank_item_ops, bank_looting_bag,
               bank_placeholders, bank_reorder, bank_settings, bank_side_ops,
               bank_side_view, bank_storage_popup, bank_tabs, bank_tutorial, bank_worn,
               deposit_box, group_storage, slot_locks)
from .bank_controls import (
    CS2_MESLAYER_CLOSE, MESLAYER_MODE_OBJSEARCH, _OP_SLOTS,
)

logger = logging.getLogger("rsprox.content.bank")

# symbols/interface.sym — 12 bankmain, 15 bankside
IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

# rsmod bank_components.confirmation_overlay_target = "bankmain:popup".
COMP_POPUP = refs.components.bankmain_popup         # bankmain:popup

# Header fraction: occupied (12:5) / line (12:6) / capacity (12:8).
# 12:5 is set CLIENT-side by [proc,bankmain_finishbuilding]
# (`if_settext(tostring($int14), $component7)`), so only the capacity
# half is ours.
COMP_CAPACITY_TEXT = refs.components.bankmain_capacity        # bankmain:capacity
COMP_CAPACITY_LAYER = refs.components.bankmain_capacity_layer       # bankmain:capacity_layer
COMP_TOOLTIP = refs.components.bankmain_tooltip            # bankmain:tooltip

# rsmod ClientScripts.tooltip:
#   runClientScript(1495, text, container.packed, tooltip.packed)
CS2_TOOLTIP = refs.client_scripts.bank_capacity_explanation

def _grant_bank_events(session, bank, backpack):
    """[rsmod BankOpenScript.setBankIfEvents]

    Runtime grants, not login-time _EVENT_TABLE rows: the grid range is
    the CONTAINER'S size, which is per-player state, so it cannot be a
    boot-time constant.  rsmod grants these from onIfOpen(bank_side)
    for the same reason.

    IF_SETEVENTS controls whether the client SENDS the server a packet.
    It does not create the menu entry — cc_setop already did that,
    client-side.  So "the menu appeared" does not mean the grant
    worked, and "nothing happened" does not mean it didn't.  The only
    evidence either way is an IF_BUTTONX line in the log.

    Ranges are end-INCLUSIVE, matching rsmod (`start = range.first`,
    `end = range.last`) and the existing _EVENT_TABLE rows.  Both wire
    fields are 16-bit, so 1409 is comfortably in range.
    """
    bank_item_ops.grant_events(session, bank, backpack)
    bank_tabs.grant_events(session, bank)

    bank_worn.grant_events(session, backpack)

    bank_incinerator.grant_events(session, bank)

    # DELIBERATELY NOT GRANTED (rsmod does, out of scope):
    #   bankmain:items  lastIndex+10..+18 (Op1) — not a drag range,
    #                   and nothing routes it yet.
    #   bankside:lootingbag_items 15:11, league inv, prepot device
    #   bankmain:dropdown_content


def is_bank_open(session):
    return IFACE_BANKMAIN in (getattr(session, "open_modal_ifaces", None) or ())


def _send_capacity(session):
    """[rsmod BankOpenScript.onBankOpen — ifSetText + tooltip]

    Only the capacity half of the header.  The occupied count (12:5)
    is written by the client in [proc,bankmain_finishbuilding] on
    every rebuild, so sending it would be redundant and would fight
    the client on the next inv transmit.
    """
    capacity = bank_storage.bank_capacity(session)
    if_set_text(session, COMP_CAPACITY_TEXT, str(capacity))
    run_client_script(
        session, CS2_TOOLTIP,
        f"Members' capacity: {BANK_DEFAULT_CAPACITY}<br>"
        f"A banker can sell you up to "
        f"{BANK_PURCHASABLE_CAPACITY} more.",
        pack_combined(*COMP_CAPACITY_LAYER),
        pack_combined(*COMP_TOOLTIP))


def open_bank(session, server):
    """[rsmod Player.openBank + BankOpenScript.onBankOpen]

    getOrPut the container, open both panels, grant events, populate
    the side-op masks, transmit.  Order matches rsmod's onBankOpen,
    which runs setBankIfEvents and setBanksideExtraOps before
    startInvTransmit.

    `server` is threaded from startup rather than read off the
    session — session.server does not exist (nothing in the tree
    references it, and it is not in PlayerSession.ENTITY_ATTRS).
    """
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)
    # bank_viewcontainer is a varbit on bankcert, so it rides the varps
    # map into the save file and a bag view left open at logout is
    # still 1 here.
    #
    # THE FLUSH MUST PRECEDE THE OPEN.  bankside.if3 15:0 carries
    # onload=bankside_init, and [clientscript,bankside_init] calls
    # ~bankside_switchview at load — reading %bank_viewcontainer at
    # that instant — then registers its vartransmit hook on the NEXT
    # line.  set_varbit only marks varp 115 dirty, and
    # if_open_main_side_pair writes straight to the socket, so
    # flushing afterwards showed the bag panel at load and corrected
    # it a moment later: the panel visibly opened and closed.
    #
    # Same trap as CS2 3413 in bank_tutorial._tutorial_show_page and %if1..%if4 in
    # open_group_storage.  Any varp an onload hook reads has to be on
    # the wire before IF_OPENSUB.
    bank_side_view.set_view(session, bank_side_view.VIEW_ITEMS)
    _flush_varps(session)
    # transparency -2, NOT the -1 default — see the module docstring.
    if_open_main_side_pair(session, IFACE_BANKMAIN, IFACE_BANKSIDE,
                           colour=-1, transparency=-2)
    _grant_bank_events(session, bank, backpack)
    _send_capacity(session)
    bank_side_ops.refresh_side_ops(session, server)
    # rsmod queues this a tick after opening (BankOpenScript.kt:82,
    # queue(bank_compress, 1)) to escape the interface-open protected
    # access; nothing here needs that, so it runs inline — before the
    # transmit, so the client draws the repaired state.
    bank_storage.compress_bank(session, bank)
    # The worn panel starts hidden and the view toggle is entirely
    # client-side, so there is no event telling us it opened — the
    # texts have to be right before it can be shown.
    combat = getattr(server, "combat_system", None)
    bank_worn.send_bonuses(session, getattr(combat, "equip_ctx", None)
                           if combat else None)
    inv_send(session, bank)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info(f"[{session.username}] bank opened "
                f"({bank.occupied_space()}/{bank.size} used)")


def _on_bank_close(session):
    """[rsmod BankOpenScript.onBankClose, BankOpenScript.kt:76-83]

    The item-search input is a mes-layer the BANK opened, so it goes
    when the bank does — closing the interface out from under it would
    otherwise strand it in the chatbox.

    stopInvTransmit first, then mesLayerClose — rsmod's order
    (BankOpenScript.kt:77-78).  The client drops its cached bank on
    the stop; open_bank's inv_send resends it in full.

    rsmod also queues the compress pass here; bank_storage.compress_bank runs on
    open instead, which covers the same ground one tick later.
    """
    inv_send_stop(session, get_inv(session, INV_BANK))
    run_client_script(session, CS2_MESLAYER_CLOSE,
                      MESLAYER_MODE_OBJSEARCH)
    bank_tutorial.on_bank_closed(session)


def _deposit_box_actions():
    """Bind the existing shared operations without a reverse interface import."""
    return deposit_box.DepositBoxActions(
        deposit=bank_item_ops.deposit,
        deposit_inventory=bank_item_ops.on_deposit_inventory,
        deposit_worn=partial(bank_worn.on_deposit_worn, deposit_all=bank_item_ops.deposit_all),
        worn_slot_op=partial(bank_worn.on_worn_slot_op,
                             refresh_side_ops=bank_side_ops.refresh_side_ops),
        side_extra_op=bank_side_ops.on_side_extra_op,
        refresh_side_ops=bank_side_ops.refresh_side_ops,
        drag_side_grid=partial(bank_reorder.on_drag_side_grid,
                               refresh_side_ops=bank_side_ops.refresh_side_ops),
        setting_toggle=partial(bank_settings.on_setting_toggle,
                               refresh_side_ops=bank_side_ops.refresh_side_ops),
    )


class BankOpenScript(PluginScript):
    def startup(self, context, server):
        # Handlers are published with keyword args and differ between
        # the two paths — loc gets (session, dispatcher, info), npc gets
        # (session, npc, info) plus interaction/tick.  `**_` absorbs
        # both, so one shape serves.
        # EquipCtx first — several handlers below capture it.  Read the
        # same way the API inventory scripts do; combat_system is
        # built at game_server.py:711, before load_plugins at :945.
        bus = context.event_bus
        combat = getattr(server, "combat_system", None)
        equip_ctx = getattr(combat, "equip_ctx", None) if combat else None
        if equip_ctx is None:
            logger.warning("bank: no EquipCtx — 'Deposit worn items' "
                           "and the Wear side-op will not work")

        for _op in _OP_SLOTS:
            on_op_loc_generic(bus, _op, "bank",
                              lambda session, _s=server, **_:
                                  open_bank(session, _s))
            on_op_npc_generic(bus, _op, "bank",
                              lambda session, _s=server, **_:
                                  open_bank(session, _s))

        bank_item_ops.register_grid_handlers(bus, server, equip_ctx)

        bank_controls.register_handlers(bus)

        bank_settings.register_handlers(bus, server, bank_side_ops.refresh_side_ops)

        bank_placeholders.register_handlers(bus, server)
        slot_locks.register_handlers(bus, COMP_POPUP)

        bank_tabs.register_handlers(bus, server)

        bank_reorder.register_handlers(bus, server, bank_side_ops.refresh_side_ops)

        bank_controls.register_swap_handler(bus)

        bank_worn.register_handlers(bus, server, equip_ctx, deposit=bank_item_ops.deposit,
                                    refresh_side_ops=bank_side_ops.refresh_side_ops)
        bank_reorder.register_worn_handler(bus, server, bank_side_ops.refresh_side_ops)

        bank_fillers.register_handlers(bus, server)

        bank_incinerator.register_handlers(bus, server)

        deposit_box.register_handlers(bus, server, equip_ctx, _deposit_box_actions())

        bank_tabs.register_search_handler(bus)

        # rsmod onIfClose(bank_main).  Fired from the CLOSE_MODAL
        # branch in player_input_process.
        on_if_close_id(bus, IFACE_BANKMAIN,
                       lambda session, **_: _on_bank_close(session))

        bank_item_ops.register_deposit_handler(bus, server)
        bank_worn.register_deposit_handler(bus, server, equip_ctx,
                                           deposit_all=bank_item_ops.deposit_all)

        bank_looting_bag.register_handlers(bus, server, deposit_all=bank_item_ops.deposit_all)

        # ── storage popup tab + tutorial ─────────────────────────
        # Preserve the original order; the tutorial owns its button
        # and overlay registrations.
        bank_tutorial.register_open_handler(bus, server)
        bank_storage_popup.register_popup_handlers(bus, server)
        group_storage.register_handlers(bus, server, open_bank)
        bank_storage_popup.register_potionstore_handler(bus)

        bank_tutorial.register_overlay_handlers(bus, server, open_bank)

        logger.info("BankOpenScript: 'Bank' op registered on loc and "
                    "npc slots 1-5 (booths use op2, bankers op3); "
                    "deposit on 15:3, withdraw on 12:12 "
                    f"(examine op {bank_item_ops.OP_EXAMINE_BANK}, confirmed by "
                    f"click); side-op masks on varps "
                    f"{bank_side_ops.VARP_IF2_WEAR}/{bank_side_ops.VARP_IF3_CONSUMABLE}")