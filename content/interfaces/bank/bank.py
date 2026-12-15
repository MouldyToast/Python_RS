"""
content/interfaces/bank/bank.py — opening the bank.

[rsmod: content/interfaces/bank/scripts/BankOpenScript.kt +
 content/generic/locs/banks/BankBooth.kt +
 content/generic/npcs/banker/Banker.kt]

Deliverable 2 of the bank arc: interfaces 12 (bankmain) and 15
(bankside) open as a main/side pair and inv 95 is transmitted.
Item ops, IF_SETEVENTS grants, tabs and the capacity text are
Deliverables 3 and 4.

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
    - No stopInvTransmit on close: inv_send is a one-shot full send and
      there is no transmit state to stop.  The client can go stale if
      the bank changes while open; Deliverable 4's per-op resend covers
      it.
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

from api.config import refs
from engine.events.event_bus import EventBus, PluginScript
from engine.game.item import item_meta, item_stack
from engine.game.inv import (INV_BANK, INV_GROUP_STORAGE,
                             INV_INVENTORY, INV_LOOTING_BAG,
                             INV_PLAYER_TEMP, INV_WORN,
                             _get_inv, get_inv, inv_add, inv_send,
                             inv_send_stop)
from api.player_output.dialogs import register_pausebutton_handler
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.ui_api import (close_modals, confirm_overlay,
                                      count_dialog, if_close_sub,
                                      if_open_main_modal,
                                      if_open_main_side_pair,
                                      if_open_overlay,
                                      if_set_events, if_set_text, mes,
                                      run_client_script)
from api.script.script_dsl import (on_if_button_id, on_if_close_id,
                                   on_if_drag, on_op_loc_generic,
                                   on_op_npc_generic)

logger = logging.getLogger("rsprox.content.bank")

# symbols/interface.sym — 12 bankmain, 15 bankside
IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

# symbols/component.sym.  All three are `type=layer` with no static
# `events=` in the .if3 — dynamic containers whose children are
# cc_create'd at runtime, so every one needs a grant.
COMP_BANK_ITEMS = refs.components.bankmain_items     # bankmain:items   — the bank grid
COMP_BANK_TABS = refs.components.bankmain_tabs      # bankmain:tabs    — the tab row
COMP_SIDE_ITEMS = refs.components.bankside_items      # bankside:items   — backpack grid

# Bulk deposit buttons.  All three declare events=2 in bankmain.if3,
# so they send without a grant.
#   12:45 depositcontainers "Empty containers" — looting bag / rune
#         pouch, out of scope.
COMP_NOTE = refs.components.bankmain_note.child                 # bankmain:note  "Enable/Disable Notes"
COMP_DEPOSIT_INV = refs.components.bankmain_depositinv.child          # bankmain:depositinv  "Deposit inventory"
COMP_DEPOSIT_WORN = refs.components.bankmain_depositworn.child         # bankmain:depositworn "Deposit worn items"

# Placeholder controls.  Both events=2 (Op1) in bankmain.if3 — no
# grant.  12:40 is type=graphic with
# opbase=<col=ff9040>Always set placeholders</col>; 12:140 is a
# type=layer whose children [proc,script1272] cc_creates, but the op
# lives on the layer itself and the static events= covers it.
COMP_PLACEHOLDER_TOGGLE = refs.components.bankmain_placeholder.child   # bankmain:placeholder
COMP_RELEASE_PLACEHOLDERS = refs.components.bankmain_release_placeholders.child  # bankmain:release_placeholders
# bankmain:locks — the sibling [proc,script1272] builds in the same
# call, ~script1272($release_placeholders, $locks).  events=6 static.
COMP_LOCKS = refs.components.bankmain_locks.child

# Interface 906 bank_side_locks + its init CS2.  The lock feature is
# client-owned throughout: clientscripts 7787/7788/7791 write varp
# 4611 bank_locked_slots directly and rsmod implements none of it.
# The server opens the panel and closes it; nothing else.
IFACE_BANK_SIDE_LOCKS = refs.interfaces.bank_side_locks
CS2_BANK_SIDE_LOCKS_INIT = refs.client_scripts.bank_side_locks_init

# 906:10 / 906:11 — events=2 static in bank_side_locks.if3, so both
# send Op1 without a grant.  906:8 (the slot grid) has NO events, and
# that asymmetry is the whole shape of this deliverable.
COMP_LOCKS_IGNORE = refs.components.bank_side_locks_ignorelocks
COMP_LOCKS_EXTRAOPTIONS = refs.components.bank_side_locks_extraoptions
# type=layer, children cc_created by [clientscript,bank_side_locks_init],
# no static events — needs a grant, like 12:12 and 15:3.
COMP_LOCKS_SLOTS = refs.components.bank_side_locks_slots

# symbols/varp.sym:4612.  bits 0-27 bank_side_slot_overview, one per
# backpack slot; bit 30 ignoreinvlocks; bit 31 showop.
VARP_BANK_LOCKED_SLOTS = refs.varps.bank_locked_slots
VARBIT_LOCKS_IGNORE = refs.varbits.bank_side_slot_ignoreinvlocks       # bank_side_slot_ignoreinvlocks
VARBIT_LOCKS_SHOWOP = refs.varbits.bank_side_slot_showop      # bank_side_slot_showop
BANK_LOCK_SLOTS = 28             # bits 0-27 only — see _toggle_slot_lock

# bankmain:search — events=2, op1=Search in bankmain.if3, so no grant.
# The search itself is entirely client-side: the filter lives in varcs
# (meslayermode 5, meslayerinput 359) that never cross the wire, and
# bankmain_build does the filtering.  All the server owns is the
# %bank_currenttab reset below.
COMP_SEARCH = refs.components.bankmain_search.child

# rsmod bank_components.confirmation_overlay_target = "bankmain:popup".
COMP_POPUP = refs.components.bankmain_popup         # bankmain:popup

# bankmain:swap_insert.  events=2 (Op1) — no grant.  The .if3's
# `onop=bankmain_depositall(...)` is a static default that
# [proc,bankmain_swapinsert] replaces at runtime; that clientscript
# only flashes the graphic and writes nothing.
COMP_SWAP_INSERT = refs.components.bankmain_swap_insert.child

# symbols/varbit.sym; basevar `bankinsert`, bit 0 — single-bit.
# [clientscript,bankmain_swapinsert_op] writes it client-side.
VARBIT_INSERT_MODE = refs.varbits.bank_insertmode

# rsmod bank_comsubs.tab_extended_slots_offset, offset by
# bank.indices.last: the subs the client sends when an obj is dropped
# just past a tab's last item.  Offset 19 is the main tab, 20..28 are
# tabs 1..9 — rsmod reads it as forIndex(tabIndex - 1) ?: Main.
EXT_TAB_OFFSET_FIRST = 19
EXT_TAB_OFFSET_LAST = 28

# Header fraction: occupied (12:5) / line (12:6) / capacity (12:8).
# 12:5 is set CLIENT-side by [proc,bankmain_finishbuilding]
# (`if_settext(tostring($int14), $component7)`), so only the capacity
# half is ours.
COMP_CAPACITY_TEXT = refs.components.bankmain_capacity        # bankmain:capacity
COMP_CAPACITY_LAYER = refs.components.bankmain_capacity_layer       # bankmain:capacity_layer
COMP_TOOLTIP = refs.components.bankmain_tooltip            # bankmain:tooltip

# ── worn view ─────────────────────────────────────────────────────
# The eleven visible equipment slots.  All carry events=1030 in
# bankmain.if3 — Op1|Op2|Op10, i.e. 2 + 4 + 1024 — so they send
# WITHOUT a grant, and 12:61 wornitems_container is only their parent
# layer.  The handover lists 12:61 as needing a grant; it does not.
COMP_WORN_SLOTS = {
    refs.components.bankmain_wornslot0.child: 0,
    refs.components.bankmain_wornslot1.child: 1,
    refs.components.bankmain_wornslot2.child: 2,
    refs.components.bankmain_wornslot3.child: 3,
    refs.components.bankmain_wornslot4.child: 4,
    refs.components.bankmain_wornslot5.child: 5,
    refs.components.bankmain_wornslot7.child: 7,
    refs.components.bankmain_wornslot9.child: 9,
    refs.components.bankmain_wornslot10.child: 10,
    refs.components.bankmain_wornslot12.child: 12,
    refs.components.bankmain_wornslot13.child: 13,
}
COMP_EXTRA_QUIVER_AMMO = refs.components.bankmain_extra_quiver_ammo.child        # same events=1030

# rsmod bank_components.worn_inventory — the BACKPACK as shown while
# the worn view is up.  type=layer, hide=yes, no static events, so
# this one does need a grant.
COMP_SIDE_WORNOPS = refs.components.bankside_wornops         # bankside:wornops

# 12:107 bankmain:wornitems_button is DELIBERATELY absent.
# [proc,bankmain_viewbuttons] performs the whole items/worn switch
# client-side — every if_sethide, the relabel, and %bank_wornmode —
# and rebinds its own op with if_setonop.  The component carries no
# events= and we grant it none, so the click never reaches us.

# rsmod ClientScripts.statGroupTooltip:
#   runClientScript(7065, tooltip.packed, container.packed, text)
# NOTE the argument order differs from CS2_TOOLTIP (1495), which is
# (text, container, tooltip).
CS2_STAT_TOOLTIP = refs.client_scripts.stat_group_tooltip

# [rsmod Player.setBankWornBonuses].  Left: the interface-84 component
# equipment_bonus_texts keys its dict by.  Right: bankmain's
# equivalent.  Pairing them explicitly rather than by dict order keeps
# this correct if equipment_bonus_texts is ever reordered.
#
# NOT transposed.  content/interfaces/equipment_tab.py swaps magicdef/rangedef on
# interface 84; setBankWornBonuses writes "Range:" to bankmain:rangedef
# and "Magic:" to bankmain:magicdef with no swap.  See the patch notes.
_WORN_BONUS_COMPS = (
    ("equipment_stabatt", refs.components.bankmain_stabatt),
    ("equipment_slashatt", refs.components.bankmain_slashatt),
    ("equipment_crushatt", refs.components.bankmain_crushatt),
    ("equipment_magicatt", refs.components.bankmain_magicatt),
    ("equipment_rangeatt", refs.components.bankmain_rangeatt),
    ("equipment_attackspeedbase", refs.components.bankmain_attackspeedbase),
    ("equipment_attackspeedactual", refs.components.bankmain_attackspeedactual),
    ("equipment_stabdef", refs.components.bankmain_stabdef),
    ("equipment_slashdef", refs.components.bankmain_slashdef),
    ("equipment_crushdef", refs.components.bankmain_crushdef),
    ("equipment_rangedef", refs.components.bankmain_rangedef),
    ("equipment_magicdef", refs.components.bankmain_magicdef),
    ("equipment_meleestrength", refs.components.bankmain_meleestrength),
    ("equipment_rangestrength", refs.components.bankmain_rangestrength),
    ("equipment_magicdamage", refs.components.bankmain_magicdamage),
    ("equipment_prayer", refs.components.bankmain_prayer),
    ("equipment_typemultiplier", refs.components.bankmain_typemultiplier),
    ("equipment_slayermultiplier", refs.components.bankmain_slayermultiplier),
)

_UNDEAD_TOOLTIP = (
    "Increases your effective accuracy and damage against undead "
    "creatures. For multi-target Ranged and Magic attacks, this "
    "applies only to the primary target. It does not stack with the "
    "Slayer multiplier."
)

# ── bank fillers ──────────────────────────────────────────────────
# symbols/obj.sym.  dump.obj: stackable=never, cost=0, weight=0g,
# desc="Fills your bank." — one slot each, which is the whole point.
# No certlink and no placeholderlink, so _cert and _placeholder_for
# already return None for it.
OBJ_BANK_FILLER = 20594

# symbols/varbit.sym; basevar lotr_region, bits 28-31.
# [clientscript,script2210] writes it client-side from
# enum_1907(component -> int), so the server mirrors the value the
# clicked component names rather than flipping.
VARBIT_FILLER_MODE = refs.varbits.bank_fillermode

# enum_1907, verbatim — and identical to rsmod's BankFillerMode
# varValues.  bank_filler_all is absent from the enum and takes its
# default of 0.  All six carry events=2 in bankmain.if3; the _text
# twins carry none, so no click can land on those.
COMP_FILLER_MODES = {
    refs.components.bankmain_bank_filler_1.child: 1,    # bank_filler_1
    refs.components.bankmain_bank_filler_10.child: 2,    # bank_filler_10
    refs.components.bankmain_bank_filler_50.child: 3,    # bank_filler_50
    refs.components.bankmain_bank_filler_x.child: 4,    # bank_filler_x
    refs.components.bankmain_bank_filler_all.child: 0,    # bank_filler_all  (enum default)
}
COMP_FILLER_CONFIRM = refs.components.bankmain_bank_filler_confirm.child      # bankmain:bank_filler_confirm, "Fill"

FILLER_MODE_X = 4
# [rsmod BankFillerMode.toCount] — X prompts instead, and mode 0
# ("All") is deliberately absent: _on_filler_confirm reads this with
# `.get(mode, _ALL)`, so All takes the default and _add_fillers clamps
# it to free space.  Keeping _ALL out of a module-level literal also
# keeps this block ahead of where _ALL is declared.
_FILLER_COUNTS = {1: 1, 2: 10, 3: 50}

# The two withdraw ops the filler branch answers to.  Not intuitive,
# but they are the entries the menu already offers on any bank item.
OP_FILLER_REMOVE_ONE = 7       # "Withdraw-All"
OP_FILLER_REMOVE_ALL = 8       # "Withdraw-All-but-1"

# ── incinerator ───────────────────────────────────────────────────
# 12:54 incinerator_target carries events=1048576 in bankmain.if3 —
# bit 20, DragTarget alone.  NOT registered: [clientscript,
# bankmain_reorder] opens the confirmation itself when the drag lands
# there, and rsmod registers no onIfModalDrag for it either.  The
# IF_BUTTOND still arrives, finds no if_drag handler and is dropped.
#
# 12:55 incinerator_confirm is type=layer, hide=yes, with no static
# events, so it DOES need a grant.
COMP_INCINERATOR_CONFIRM = refs.components.bankmain_incinerator_confirm

# [proc,script1317] pads the confirmation grid with hidden rectangles
# from sub 1 up to sub `slot`, so the item's own subcomponent lands at
# slot + 1.  This is the ONE place in the bank where comsub is offset
# from the slot, and the padding loop is what makes it so.  rsmod's
# grant starts at 1 for the same reason — sub 0 is the background.
INCINERATOR_SUB_OFFSET = 1

# ── deposit box ───────────────────────────────────────────────────
# symbols/interface.sym — 192 bank_depositbox.  A standalone modal
# over the same inv 95, with its OWN op numbering and its own
# quantity var; it is not a second view of interface 12.
IFACE_DEPOSITBOX = refs.interfaces.bank_depositbox

# type=layer, children cc_created by [clientscript,
# bank_depositbox_init] — the only component here needing a grant.
COMP_BOX_INVENTORY = refs.components.bank_depositbox_inventory

COMP_BOX_DEPOSIT_WORN = refs.components.bank_depositbox_deposit_worn.child
COMP_BOX_DEPOSIT_INV = refs.components.bank_depositbox_deposit_inv.child
COMP_BOX_DEPOSITWORN_TOGGLE = refs.components.bank_depositbox_depositworn_toggle.child
COMP_BOX_LOCK_MENU = refs.components.bank_depositbox_lock_menu.child        # bank_depositbox:lock_menu, events=6
COMP_BOX_POPUP = refs.components.bank_depositbox_popup     # bank_depositbox:popup — overlay anchor

# [proc,script1648] passes the mode as its last argument per button.
COMP_BOX_QUANTITY = {
    refs.components.bank_depositbox_1.child: 0,     # "1"
    refs.components.bank_depositbox_5.child: 1,     # "5"
    refs.components.bank_depositbox_10.child: 4,     # "10"
    refs.components.bank_depositbox_x.child: 3,     # "X"
    refs.components.bank_depositbox_all.child: 2,     # "All"
}
BOX_MODE_X = 3

# enum_2737, wearpos -> component.  bankmain's layout again, so
# _on_worn_slot_op serves unchanged.  All carry events=1030.
COMP_BOX_WORN_SLOTS = {
    refs.components.bank_depositbox_slot0.child: 0,
    refs.components.bank_depositbox_slot1.child: 1,
    refs.components.bank_depositbox_slot2.child: 2,
    refs.components.bank_depositbox_slot3.child: 3,
    refs.components.bank_depositbox_slot4.child: 4,
    refs.components.bank_depositbox_slot5.child: 5,
    refs.components.bank_depositbox_slot7.child: 7,
    refs.components.bank_depositbox_slot9.child: 9,
    refs.components.bank_depositbox_slot10.child: 10,
    refs.components.bank_depositbox_slot12.child: 12,
    refs.components.bank_depositbox_slot13.child: 13,
}
COMP_BOX_QUIVER_AMMO = refs.components.bank_depositbox_extra_quiver_ammo.child

# symbols/varbit.sym; basevar prayer23, bits 28-31.
VARBIT_BOX_MODE = refs.varbits.depositbox_mode
# symbols/varp.sym — a VARP, not a varbit, unlike the bank's
# bank_requestedquantity.
VARP_BOX_REQUESTED = refs.varps.depositbox_requestedquantity

# [proc,bank_depositbox_drawslot].  Ops 2-6 keep fixed meanings; the
# selected quantity is promoted to op1 and removed from its usual
# slot, which is why only op1 depends on the mode.  In mode 0 nothing
# is promoted, op1 is never set, and a left-click takes op2.
_BOX_FIXED = {2: 1, 3: 5, 4: 10}
BOX_OP_X = 5
BOX_OP_ALL = 6
BOX_OP_EXTRA = 9
BOX_OP_EXAMINE = 10

# dump.loc category_276 — 26 members, and the discriminator that
# separates real deposit boxes from the 60 locs carrying an op whose
# text is exactly "Deposit" (party room chest, motherlode hopper,
# tithe sacks, lunar dream logs, raids food troughs, ...).
LOC_CATEGORY_DEPOSITBOX = "category_276"

# rsmod ClientScripts.tooltip:
#   runClientScript(1495, text, container.packed, tooltip.packed)
CS2_TOOLTIP = refs.client_scripts.bank_capacity_explanation

# [proc,bankmain_tabicon]: cc_create(tabs, ..., calc($tab + 9 + 1)).
# Tab 0 -> sub 10, tabs 1-9 -> subs 11..19.
TAB_MAIN = 10
TAB_OTHER_FIRST = 11
TAB_OTHER_LAST = 19

# ── tabs ──────────────────────────────────────────────────────────
# Tab NUMBERS, as opposed to the comsubs above:
#   0     "view all items" — slots [sum(tab_1..tab_9), bank.size)
#   1..9  a block of `bank_tab_N` slots, laid end to end from 0
#   15    potion storage — a separate container, not handled here
# [clientscript,bankmain_switchtab] accepts 0..9 and 15 only.
TAB_ALL = 0
TAB_POTIONSTORE = 15
TAB_LAST = 9

# symbols/varbit.sym.  All nine are 13-bit (startbit..endbit spans 13),
# so a tab can hold far more than the 800 cap.
VARBIT_TAB_SIZE = {
    1: refs.varbits.bank_tab_1,   # bank_tab_1   prayer23      bits 0-12
    2: refs.varbits.bank_tab_2,   # bank_tab_2   prayer23      bits 13-25
    3: refs.varbits.bank_tab_3,   # bank_tab_3   prayer25      bits 0-12
    4: refs.varbits.bank_tab_4,   # bank_tab_4   prayer25      bits 13-25
    5: refs.varbits.bank_tab_5,   # bank_tab_5   prayer26      bits 0-12
    6: refs.varbits.bank_tab_6,   # bank_tab_6   prayer26      bits 13-25
    7: refs.varbits.bank_tab_7,   # bank_tab_7   bankdeposit   bits 0-12
    8: refs.varbits.bank_tab_8,   # bank_tab_8   bankdeposit   bits 13-25
    9: refs.varbits.bank_tab_9,   # bank_tab_9   bank_extratab bits 0-12
}

# rsmod bank_varbits.selected_tab.  Lives on `bankcert` bits 4-7,
# alongside bank_withdrawnotes — which is why mirroring it here also
# fixes the note toggle resetting the open tab (see
# bank_settings_toggles_v1.md's shared-varp note).
VARBIT_CURRENT_TAB = refs.varbits.bank_currenttab

# rsmod tracks a bank_tab_main size varbit as well.  It does NOT exist
# in rev-239 dump.varbit — find("bank_tab_main") carries no cache hash
# — and [proc,bank_gettabrange] derives the main tab's end as 1410
# rather than from a count.  Nothing here stores a main-tab size.

# ── storage popup tab ─────────────────────────────────────────────
# [proc,script9219] builds the whole popup tab client-side, gating on
# ~is_group_iron and %mm_potion_storage_unlocked, and binds
# if_setonop("script9220(...)") to 12:52 and 12:124.  script9220 opens
# with `if ($int4 ! 1) { return; }` where $int4 is event_op, so the
# ONLY ops it handles are the two op1s.  Everything else on these
# components reaches the server.
#
# All five carry static events= in bankmain.if3 (2, 14, 2, 2, 2) — no
# grants.  events is sum(2**op): 14 = op1|op2|op3.
COMP_BANK_TUT = refs.components.bankmain_bank_tut.child               # bankmain:bank_tut            events=2
COMP_POPUP_OUT = refs.components.bankmain_popup_button_out.child             # bankmain:popup_button_out    events=14
COMP_POPUP_IN = refs.components.bankmain_popup_button_in.child             # bankmain:popup_button_in     events=2
COMP_GIM_STORAGE = refs.components.bankmain_gim_storage.child          # bankmain:gim_storage         events=2
COMP_POTIONSTORE_BUTTON = refs.components.bankmain_potionstore_button.child   # bankmain:potionstore_button  events=2

# [proc,script9219]'s labels on 12:52:
#   1 "Open storage tab"  2 "Group Storage"  3 "Potion Storage"
# Op1 mirrors a client action; 2 and 3 are shortcuts that skip opening
# the tab and have no client handler at all.
OP_POPUP_GIM = 2
OP_POPUP_POTIONSTORE = 3

# symbols/varbit.sym; basevar bank_extratab, bits 20-22.
# [clientscript,script9220] writes it — 1 from popup_button_out, 0
# from popup_button_in.  CLIENT-owned, and one of the three entries in
# the shared-varp clobber table: bank_extratab also carries bank_tab_9
# (bits 0-12) and bank_setting_forget_popup (bit 23), and
# flush_changed sends the whole varp.  Mirroring is what stops a tab-9
# resize from collapsing the popup tab under the player.
VARBIT_POPUP_TAB_OPEN = refs.varbits.bank_popuptab_open

# basevar potionstore_base_var_1, bits 1-4.
# [clientscript,bankmain_switchtab] stores the outgoing tab here on
# the way into tab 15 and reads it back on the way out.
VARBIT_POTIONSTORE_PREV_TAB = refs.varbits.potionstore_previous_tab
# basevar mm_rewards_transmit, bit 0.  [proc,potionstore_button_init]
# hides 12:126 and clears its op when this is 0, so the button only
# exists once the Mahogany Homes reward is unlocked.
VARBIT_POTIONSTORE_UNLOCKED = refs.varbits.mm_potion_storage_unlocked
# basevar magic_carpet_var, bits 3-5.  [proc,is_group_iron] is
# literally `%ironman = 4 | %ironman = 5 | %ironman = 6`.
VARBIT_IRONMAN = refs.varbits.ironman
_GROUP_IRONMAN_MODES = (4, 5, 6)

# ── bank tutorial ─────────────────────────────────────────────────
# [rsmod content/interfaces/bank/scripts/BankTutorialScript.kt]
#
# The client's own 12:4 handler, [clientscript,script3375], is a
# sound plus if_setop(1, "") plus if_setonop(null).  It opens nothing.
IFACE_SCREENHIGHLIGHT = refs.interfaces.screenhighlight         # symbols/interface.sym
COMP_HIGHLIGHT_PAUSE = refs.components.screenhighlight_pausebutton     # screenhighlight:pausebutton
COMP_HIGHLIGHT_NEXT = refs.components.screenhighlight_continue     # screenhighlight:continue
COMP_HIGHLIGHT_PREV = refs.components.screenhighlight_previous     # screenhighlight:previous
COMP_BANK_HIGHLIGHT = refs.components.bankmain_bank_highlight     # bankmain:bank_highlight
COMP_SIDE_HIGHLIGHT = refs.components.bankside_bankside_highlight      # bankside:bankside_highlight

# [proc,highlight_button] builds each page button with
# ~v2_stone_button_filled, which cc_creates subs 0..8 and RETURNS 9 —
# so the clickable text lands on sub 9 and nothing else on the
# component is clickable.  rsmod grants exactly 9..9.
HIGHLIGHT_BUTTON_SUB = 9

CS2_HIGHLIGHT_NOCLICK = refs.client_scripts.highlight_noclick        # highlight_noclick(component)
CS2_HIGHLIGHT_NOCLICK_CLEAR = refs.client_scripts.highlight_noclick_clear  # highlight_noclick_clear(component)
CS2_HIGHLIGHT_START = refs.client_scripts.highlight_start          # highlight_start(component)
CS2_HIGHLIGHT_SCREEN = refs.client_scripts.highlight_screen         # highlight_screen(...)
CS2_HIGHLIGHT_HIDE_LAYER = refs.client_scripts.highlight_screen_hide_layer     # highlight_screen_hide_layer(com)
CS2_HIGHLIGHT_TEXTBOX = refs.client_scripts.highlight_textbox        # highlight_textbox(...)

# rsmod tutorial_current_page / tutorial_total_pages.  BOTH client
# scripts read them: [proc,highlight_textbox] draws the "n/N" counter
# with if_settext("<tostring(calc(1 + %hnt_hint_step))>/..."), and
# [clientscript,highlight_textbox] picks Continue vs Finish and greys
# Previous on page 0.  See _tutorial_show_page for why that forces a
# flush.
VARBIT_HINT_STEP = refs.varbits.hnt_hint_step            # hnt_hint_step
VARBIT_HINT_MAX_STEP = refs.varbits.hnt_hint_max_step        # hnt_hint_max_step

# ^setpos_abs_* — rsmod api/config/Constants.kt:108-112.
SETPOS_ABS_TOP = 0
SETPOS_ABS_LEFT = 0
SETPOS_ABS_BOTTOM = 2
SETPOS_ABS_RIGHT = 2

# rsmod's Page.transparency is 100 on all thirteen pages, so it is a
# constant here rather than a fourteenth column of the same number.
TUTORIAL_TRANSPARENCY = 100

# [rsmod BankTutorialScript.pages].  Columns are CS2 3409's arguments
# after the target component, minus transparency:
#
#   (text, offX, offY, offH, offW, setposh, setposv, hide_box)
#
# hide_box is rsmod's hideCom7 — [proc,highlight_screen]'s last
# argument, which if_sethides screenhighlight:background (664:7), the
# highlight rectangle itself.  True means "dim everything, point at
# nothing".
#
# TWO DIVERGENCES FROM RSMOD, both in the text only:
#   - rsmod's strings are .trimIndent() blocks, so each continuation
#     line carries a literal newline plus the leading space that was
#     meant to be the word separator.  Collapsed to one line here.
#     [proc,script3416] measures with `paraheight`, i.e. the client
#     word-wraps, so the newlines were never load-bearing.
#   - page 7 closes two <col> tags with <col=ffffff> in rsmod.  Fixed.
#     These strings are rsmod's own authoring, not cache data — the
#     file's own comment says "Consider moving these to cache" — so
#     there is no cache entry to defer to.
_TUTORIAL_PAGES = (
    ("This is your bank. No one else can touch it but you.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("The bank is used to <col=ffffff>store</col> your items. You can "
     "click on an item in your inventory to <col=ffffff>move it into "
     "your bank</col>.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("If you want to move <col=ffffff>everything</col> from your "
     "<col=ffffff>inventory</col> into the bank, you can use the "
     "<col=ffffff>deposit all button</col>.",
     44, 44, 39, 2, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 0),
    ("This is the <col=ffffff>deposit worn button</col> that will move "
     "<col=ffffff>all</col> your <col=ffffff>worn</col> items into the "
     "bank for you.",
     44, 44, 2, 2, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 0),
    ("If you want to deposit or withdraw <col=ffffff>more than one "
     "item</col>, you can <col=ffffff>right-click</col> on the item "
     "and select a <col=ffffff>quantity</col> of the item to withdraw.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("You can also <col=ffffff>change the amount</col> of items moved "
     "by changing the <col=ffffff>quantity buttons</col>.",
     130, 40, 203, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("You can also withdraw items as <col=ffffff>bank notes</col>. You "
     "withdraw an item as a bank note by changing the <col=ffffff>"
     "withdraw option to note</col>. Items that <col=ffffff>stack and "
     "untradable items can't be withdrawn as bank notes</col>.",
     105, 40, 102, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("<col=ffffff>Bank notes</col> are useful when you need to "
     "<col=ffffff>transfer a large amount of goods</col> around the "
     "game. You are able to sell them using the Grand Exchange, to "
     "stores and to other players. <col=ffffff>To turn them back into "
     "items, deposit them into the bank and withdraw them as an "
     "item</col>.",
     105, 40, 102, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("You can drag items around the bank to move them. There are "
     "<col=ffffff>two types of item movement</col>, swap and insert. "
     "If you have <col=ffffff>swap</col> selected, when you "
     "<col=ffffff>drag an item onto another</col> in the bank then the "
     "<col=ffffff>items will swap position</col> with each other.",
     105, 40, 102, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("Here you can <col=ffffff>create or manage your bank tabs</col>. "
     "If you have space, there will be a <col=ffffff>tab with a + "
     "icon</col> on it. You can <col=ffffff>drag an item onto it to "
     "create a bank tab</col>. You can <col=ffffff>right-click on a "
     "tab </col>and select <col=ffffff>'Collapse tab'</col> to remove "
     "the tab and <col=ffffff>move the items</col> in the tab "
     "<col=ffffff>to the main bank tab</col>. You can have a maximum "
     "of 9 custom tabs.",
     409, 46, 40, 32, SETPOS_ABS_LEFT, SETPOS_ABS_TOP, 0),
    ("If you want to <col=ffffff>stop items moving around your "
     "bank</col> when you withdraw an item, you can <col=ffffff>create "
     "a placeholder</col> to keep an unusable copy in your bank. "
     "Simply<col=ffffff> right-click on an item</col> in the bank and "
     "<col=ffffff>click on the placeholder option</col>. "
     "Alternatively, you can <col=ffffff>toggle</col> on the "
     "<col=ffffff>placeholder button</col> to <col=ffffff>"
     "automatically create a placeholder</col> when withdrawing an "
     "item.",
     409, 46, 40, 32, SETPOS_ABS_LEFT, SETPOS_ABS_TOP, 0),
    ("You can <col=ffffff>equip items</col> while the <col=ffffff>bank "
     "is open</col>. To do this,<col=ffffff> withdraw the armour and "
     "weapons</col> you want, then <col=ffffff>right-click the item "
     "and click the wear option</col>. You can also <col=ffffff>eat "
     "and drink</col> items in your inventory while the <col=ffffff>"
     "bank is open</col> too, by <col=ffffff>selecting the eat or "
     "drink option</col> instead.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("Alternatively, you can access the <col=ffffff>equipment "
     "tab</col> here and equip items in your inventory by "
     "<col=ffffff>left-clicking instead</col>.",
     30, 30, 10, 40, SETPOS_ABS_LEFT, SETPOS_ABS_TOP, 0),
)

# ── group storage ─────────────────────────────────────────────────
# symbols/interface.sym.  A main/side pair like 12/15, opened from
# 12:125 gim_storage or 12:52 op2.  rsmod implements none of this —
# grep for shared_bank across the tree is empty — so the rev-239 CS2
# is the only source.
IFACE_SHARED_BANK = refs.interfaces.shared_bank
IFACE_SHARED_BANK_SIDE = refs.interfaces.shared_bank_side

# Both are bare type=layer with no static events= — the only two
# components on either interface that need a grant.  Everything else
# on 724 declares events=2 in shared_bank.if3.
COMP_GROUP_ITEMS = refs.components.shared_bank_items        # shared_bank:items
COMP_GROUP_SIDE_ITEMS = refs.components.shared_bank_side_items    # shared_bank_side:items

COMP_GROUP_CLOSE = refs.components.shared_bank_close.child                # events=2, op1=*
COMP_GROUP_MAIN_BANK = refs.components.shared_bank_main_bank.child            # events=2, op1=* "Back to bank"
COMP_GROUP_UNLOCKS = refs.components.shared_bank_storage_unlocks.child             # events=2, op1="Storage Unlocks"
COMP_GROUP_COMPRESS = refs.components.shared_bank_compress.child            # events=2, op1="Shuffle items up"
COMP_GROUP_SEARCH = refs.components.shared_bank_search.child              # events=2, op1="Search"
COMP_GROUP_DEPOSIT_INV = refs.components.shared_bank_depositinv.child         # events=2, op1="Deposit inventory"
COMP_GROUP_SWAP_INSERT = refs.components.shared_bank_swap_insert.child         # events=2, op1=*
COMP_GROUP_NOTE = refs.components.shared_bank_note.child                # events=2, op1=*
COMP_GROUP_SAVE = refs.components.shared_bank_save_button.child                # events=2, op1="Save"
COMP_GROUP_POPUP = refs.components.shared_bank_popup        # shared_bank:popup — overlay anchor

# [clientscript,shared_bank_init] reads all four at onload.  THESE ARE
# VARPS 261-264 — the same four _refresh_side_ops writes as the
# bankside extra-op bit masks (VARP_IF1_SPECIAL and friends), reused
# here with completely different meanings.  Safe only because 724/725
# replace 12/15 in the modal slots and open_bank re-runs
# _refresh_side_ops on the way back.  Deliverable 10 must not assume
# it owns these.
VARP_GROUP_COUNT = refs.varps.if1      # %if1 — occupied count in the header
VARP_GROUP_ACCESS = refs.varps.if2     # %if2 — 0 view / 1 deposit / 2 full
VARP_GROUP_SLOTS = refs.varps.if3      # %if3 — unlocked slots; cell count AND text
VARP_GROUP_SHOW_BACK = refs.varps.if4  # %if4 — 1 shows "Back to bank" on 724:9

# [proc,shared_bank_drawcap]'s branches: <1 renders "View only",
# <2 "Deposit only", else the count.  The wiki's "only one player can
# access it at a time" is what this gates; solo, the only player
# always holds it.
GROUP_ACCESS_FULL = 2

# dump.inv declares inv_group_temp at 200 — the wiki's maximum — and
# %if3 gates how many of those cells the client draws.  Flat 200 here:
# the unlock tasks, their slot rewards and the five-week eligibility
# gate are all group-account state that does not exist on this server.
GROUP_STORAGE_SLOTS = 200

# symbols/varbit.sym.  NO clientscript writes it — only
# [proc,shared_bank_closebutton] reads it, to relabel 724:3 to "Save
# and Close" and swap its op to opsound (i.e. hand the close to the
# server).  Held at 0 so the close keeps the standard
# closebutton_click path; see the module note on write-through.
VARBIT_GROUP_HASEDITED = refs.varbits.gim_shared_bank_hasedited

# [proc,shared_bank_drawitem].  Ops 1-8 are byte-identical to
# bankmain's, so _WITHDRAW_FIXED and _leftclick_qty are reused.  Ops 9
# (charges) and 10 (placeholder) do NOT exist here, and Examine moves
# from 11 to 10.
GROUP_OP_X = 6
GROUP_OP_ALL = 7
GROUP_OP_ALL_BUT_1 = 8
GROUP_OP_EXAMINE = 10

# [proc,shared_bank_side_drawitem].  NOT bankside's numbering —
# _DEPOSIT_FIXED is {3: 1, 4: 5, 5: 10, 8: _ALL} and this is not, and
# there is no Deposit-All-but-1.
_GROUP_DEPOSIT_FIXED = {2: 1, 3: 5, 4: 10}
GROUP_SIDE_OP_X = 6
GROUP_SIDE_OP_ALL = 7


def _ops(*nums):
    """OR together IfEvent.OpN for each N."""
    mask = 0
    for n in nums:
        mask |= getattr(IfEvent, f"Op{n}")
    return mask


# bankmain:items — ops 1..11.  ONE WIDER THAN RSMOD, which grants
# Op1..Op10: rev 239's [proc,script669] + [proc,bankmain_drawitem] put
# Configure-Charges at 9, Placeholder at 10 and Examine at **11**.
# Verified not to be a cc_setop/wire offset: [proc,inventory_setophelds]
# uses cc_setop(10,"Examine") and combat_equipment_ops.BUTTON_OP_EXAMINE
# is 10, so the numbering is 1:1.
#
# Configure-Charges is dispatched to the clicked item's plugin.
_MASK_BANK_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)
                    | IfEvent.Depth2 | IfEvent.DragTarget)

# bankside:items — ops 1..10 per [proc,bankside_drawitem].  Matches
# rsmod's sideInvOp exactly, Depth1 (NOT Depth2 — the handover omits
# this).
_MASK_SIDE_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
                    | IfEvent.Depth1 | IfEvent.DragTarget)

# Tab 0: cc_setop(1,"View all items") + cc_setop(7,"Remove
# placeholders") — both confirmed in [proc,bankmain_tabicon].
_MASK_TAB_MAIN = _ops(1, 7) | IfEvent.DragTarget

# Tabs 1-9: VERIFIED.  [proc,bankmain_tabicon] delegates the numbered
# tabs to [proc,script507], which opens with
#     cc_setop(1, "View tab");
#     cc_setop(6, "Collapse tab");
#     cc_setop(7, "Remove placeholders");
# — exactly rsmod's mask.  Ops 6 and 7 are granted here and land in
# 3B; until then _on_tab_op logs them.
_MASK_TAB_OTHER = _ops(1, 6, 7) | IfEvent.Depth1 | IfEvent.DragTarget


# ── bank state ────────────────────────────────────────────────────
# symbols/varbit.sym.  Both are CLIENT varbits: the client reads them
# to decide which ops to show ([proc,bankside_drawitem]), so the
# server must read the same values to interpret the click.
VARBIT_QUANTITY_TYPE = refs.varbits.bank_quantity_type        # left-click quantity mode
VARBIT_REQUESTED_QUANTITY = refs.varbits.bank_requestedquantity   # last X entered
# basevar `bankcert`, single bit.  Also in bankmain_init's
# if_setonvartransmit list, so echoing it rebuilds the grid — harmless
# and matches what a real toggle does.
VARBIT_WITHDRAW_NOTES = refs.varbits.bank_withdrawnotes       # withdraw as bank notes

# ── settings toggles ──────────────────────────────────────────────
# 12:130 .. 12:139.  [clientscript,script1428] wires all ten at
# bankmain load with
#     if_setonop("script<N>(event_op, $component, cc_getid)", $comp)
# and every one of the ten script<N> bodies is the same three lines:
#     if ($int0 ! 1) { return; }
#     %<varbit> = calc(1 - %<varbit>);
#     ~<redraw>($component);
# The CLIENT owns the value and relabels the button itself.  Same
# shape as COMP_NOTE — see _on_note_toggle for why a one-component
# toggle can be mirrored by flipping the server's own copy.
#
# All ten are single-bit in dump.varbit (startbit == endbit), so
# `1 - x` and `0 if current else 1` are the same operation.
# All ten carry events=2 (Op1) in bankmain.if3 — NO grant.
#
# rsmod BankSettingsScript.kt:47-51 has only the first five; the
# other five post-date it and come from the rev-239 CS2.
COMP_SETTING_TOGGLES = {
    refs.components.bankmain_incinerator_toggle.child: refs.varbits.bank_showincinerator,
    refs.components.bankmain_banktut_toggle.child: refs.varbits.bank_hidebanktut,
    refs.components.bankmain_sideops_toggle.child: refs.varbits.bank_hidesideops,
    refs.components.bankmain_bankops_toggle.child: refs.varbits.bank_bankops_toggle_on,
    refs.components.bankmain_depositinv_toggle.child: refs.varbits.bank_hidedepositinv,
    refs.components.bankmain_depositworn_toggle.child: refs.varbits.bank_hidedepositworn,
    refs.components.bankmain_depositcontainers_toggle.child: refs.varbits.bank_hidedepositcontainers,
    refs.components.bankmain_popup_tab_forgetpos.child: refs.varbits.bank_setting_forget_popup,
    refs.components.bankmain_depositpotion_toggle.child: refs.varbits.bank_depositpotion,
    refs.components.bankmain_chuggingbarrel_toggle.child: refs.varbits.bank_chugging_fill_open,
}

# The only toggle that does more than mirror.  rsmod's
# toggleInvItemOptions (BankSettingsScript.kt:79-82) flips the var
# then re-runs setBanksideExtraOps.
COMP_SIDEOPS_TOGGLE = refs.components.bankmain_sideops_toggle.child

# The deposit box's own "Deposit worn items" toggle — 192:42, writing
# depositbox_hidedepositworn (bank_extratab bit 24), separate from
# bankmain's 12:135 / bank_hidedepositworn.  Same client-owned shape,
# so it reuses _on_setting_toggle.
COMP_BOX_SETTING_TOGGLES = {
    refs.components.bank_depositbox_depositworn_toggle.child: refs.varbits.depositbox_hidedepositworn,
}

# Gates withdraw op 9 (Configure-Charges), which is not implemented.
# Mirrored so the read is ready when it is.
VARBIT_BANKOPS_ON = refs.varbits.bank_bankops_toggle_on

# [proc,script2579] — the label the client puts on the default op:
#   0 -> "1"   1 -> "5"   2 -> "10"
#   3 -> tostring(max(1, %bank_requestedquantity))
#   4 -> "All"
_QTY_BY_MODE = {0: 1, 1: 5, 2: 10}

# rsmod uses Int.MAX_VALUE for "All" and lets the transfer clamp.
_ALL = 0x7FFFFFFF

# rsmod bank_constants.default_capacity.  Capacity is server-only
# state — rsmod hides it behind a varbit on a SYNTHETIC varp
# (inv_capacity_65530), absent from the cache, so nothing is sent.
BANK_DEFAULT_CAPACITY = 800
# rsmod bank_constants.purchasable_capacity — tooltip text only; no
# banker dialogue sells it yet.
BANK_PURCHASABLE_CAPACITY = 400


def bank_capacity(session):
    return getattr(session, "bank_capacity", None) or BANK_DEFAULT_CAPACITY


def _leftclick_qty(session):
    """[rsmod resolveLeftClickQty] via [proc,script2579]."""
    mode = session.varps.get_varbit(VARBIT_QUANTITY_TYPE)
    if mode == 3:
        return max(1, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))
    if mode == 4:
        return _ALL
    return _QTY_BY_MODE.get(mode, 1)


def _last_x_qty(session):
    """[rsmod resolveLastDepositQty] = max(1, lastQtyInput)."""
    return max(1, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))


# ── quantity buttons ──────────────────────────────────────────────
# 12:29/31/33/35/37.  ALL FIVE already declare `events=` in
# bankmain.if3 (2 = Op1; 6 = Op1|Op2 on X), so they need NO grant —
# adding one would be the Part 4.2 mistake.
#
# Mode numbers come from [proc,bankmain_quantity_buttons]'s
# if_setonop("bankmain_quantity_op(..., N)", $componentN) calls, read
# against bankmain_init's onload argument order.
COMP_QUANTITY = {
    refs.components.bankmain_quantity1.child: 0,     # quantity1
    refs.components.bankmain_quantity5.child: 1,     # quantity5
    refs.components.bankmain_quantity10.child: 2,     # quantity10
    refs.components.bankmain_quantityx.child: 3,     # quantityx
    refs.components.bankmain_quantityall.child: 4,     # quantityall
}
QUANTITY_MODE_X = 3
COMP_QUANTITY_X = refs.components.bankmain_quantityx.child

_DIALOG_TITLE = "Enter amount:"


def _set_custom_quantity(session, amount):
    """[rsmod BankSettingsScript.selectQuantityX]

        leftClickQtyMode = if (lastQtyInput == 0) One else X

    The zero fallback matters: without it the menu would offer
    "Withdraw-0".
    """
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    session.varps.set_varbit(VARBIT_QUANTITY_TYPE,
                             0 if amount == 0 else QUANTITY_MODE_X)


def _on_quantity_button(session, mode, op):
    """[rsmod BankSettingsScript quantity_1..all + selectQuantityX]

    The CLIENT has ALREADY set %bank_quantity_type itself —
    [clientscript,bankmain_quantity_op] does `%bank_quantity_type =
    $int6` with no server round trip.  This mirrors it server-side so
    _leftclick_qty reads the same value the menu was drawn from.
    Without it the button highlights, the ops relabel, and the server
    keeps using its stale value.

    Echoing the varbit back is harmless (the client already holds it)
    and is what makes the setting persist: it rides the varps map into
    the save file.
    """
    if mode != QUANTITY_MODE_X:
        session.varps.set_varbit(VARBIT_QUANTITY_TYPE, mode)
        return
    if op == 2:                       # "Set custom quantity"
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session: _set_custom_quantity(_s, n))
        return
    # Op1 reuses the stored value without prompting.
    _set_custom_quantity(
        session, session.varps.get_varbit(VARBIT_REQUESTED_QUANTITY))


def _on_note_toggle(session):
    """[rsmod BankSettingsScript withdraw_mode_item/note]

    [clientscript,bankmain_itemnote_op] has ALREADY flipped
    %bank_withdrawnotes client-side and relabelled the button.  This
    mirrors it so withdraw() reads the same value the button shows.

    Unlike the quantity buttons — five components, each naming an
    absolute mode — this is one component that toggles, so the server
    flips its own copy and relies on the two staying in step.  They
    do: both start at 0 after VARP_RESET, both flip once per click,
    and the login varp flush pushes the server's value to the client.
    If a second path ever writes this varbit, that assumption breaks.
    """
    current = session.varps.get_varbit(VARBIT_WITHDRAW_NOTES)
    session.varps.set_varbit(VARBIT_WITHDRAW_NOTES, 0 if current else 1)


def _on_placeholder_toggle(session, op):
    """[rsmod BankSettingsScript.kt:39
        onIfModalButton(comps.always_placehold)
            { alwaysPlacehold = !alwaysPlacehold }]

    [clientscript,bankmain_toggleplaceholders_op] has already written
    the varbit — but note the shape: it writes an ABSOLUTE value
    (`%bank_leaveplaceholders = $int2`), which
    [proc,bankmain_toggleplaceholders] picked as the opposite of its
    own copy when it bound the op.  The wire click carries no payload,
    so the server can only flip, and the two stay in step for the same
    reason the note toggle does — both start at 0 after VARP_RESET and
    both change once per click.

    Flipping this to 1 also removes "Placeholder" from the grid menu
    ([proc,script669] gates cc_setop(10, ...) on the varbit being 0),
    which the client does off its own copy without a rebuild.
    """
    if op != 1:
        return
    current = session.varps.get_varbit(VARBIT_LEAVE_PLACEHOLDERS)
    session.varps.set_varbit(VARBIT_LEAVE_PLACEHOLDERS,
                             0 if current else 1)


def _release_placeholders(session, server, confirmed):
    """[rsmod BankInvScript.removePlaceholders — the no-tab overload]

    Silent when nothing was removed, per rsmod: only the per-tab
    overload carries "You don't have any placeholders to release.",
    and the whole-bank path is already guarded by the caller.
    """
    if not confirmed:
        return
    bank = get_inv(session, INV_BANK)
    removed = 0
    for i in range(bank.size):
        entry = bank[i]
        if entry is not None and _is_placeholder(server, entry[0]):
            bank[i] = None
            removed += 1
    if removed:
        inv_send(session, bank)


def _on_release_placeholders(session, server, op):
    """[rsmod BankSettingsScript.selectReleasePlaceholders ->
        BankInvScript.releasePlaceholders]

    The client greys the button and rebinds its op to a bare
    opsound when it counts no placeholders ([proc,script1272]), but
    the component's events= is static, so the click still arrives.
    The containsPlaceholder guard is rsmod's and is what makes that
    click a no-op rather than an empty confirmation prompt.

    rsmod plays synths.paper_turn after a successful removal.  That
    synth has no entry in symbols/synth.sym in this dump, so it is
    omitted rather than guessed; [clientscript,script1273] already
    plays synth_2266 on the click.
    """
    if op != 1:
        return
    bank = get_inv(session, INV_BANK)
    if not any(s is not None and _is_placeholder(server, s[0])
               for s in bank):
        return
    confirm_overlay(
        session, COMP_POPUP,
        "Release all placeholders?",
        "This option will release <col=ffb83f>all</col> the "
        "placeholders throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=ff0000>Cancel</col>",
        "<col=0dc10d>Release them all</col>",
        lambda ok, _s=session, _sv=server:
            _release_placeholders(_s, _sv, ok))


def _on_setting_toggle(session, server, child, varbit, op):
    """[rsmod BankSettingsScript.kt:47-51 + toggleInvItemOptions]

    One handler for all ten.  The client has ALREADY flipped the
    varbit and relabelled the button — script1428's op scripts do
    `%<varbit> = calc(1 - %<varbit>)` with no server round trip — so
    this mirrors it, exactly as _on_note_toggle does for bankcert.

    The op gate mirrors the CS2's own `if ($int0 ! 1) { return; }`.
    It is belt-and-braces: events=2 grants Op1 alone, so nothing else
    can arrive.

    Echoing the varbit back is what makes the setting persist — it
    rides the varps map into the save file — and is harmless for the
    bit itself, which the client already holds.  See the shared-varp
    note below for the cost of echoing the whole varp.
    """
    if op != 1:
        return
    current = session.varps.get_varbit(varbit)
    session.varps.set_varbit(varbit, 0 if current else 1)

    # rsmod toggleInvItemOptions re-runs setBanksideExtraOps after the
    # flip.  The masks themselves do NOT depend on the varbit —
    # PlayerExtensions.kt:38-83 has no gate, and the suppression lives
    # in [proc,bankside_extraop]'s opening
    #     if (%bank_hidesideops = 1) { return(""); }
    # — so this is a refresh, not a recompute.  Kept because rsmod
    # does it and because it costs nothing: set_varp only marks dirty
    # on an actual change.
    if child == COMP_SIDEOPS_TOGGLE:
        _refresh_side_ops(session, server)


def _uncert(server, obj_id):
    """Noted obj -> its unnoted form.  [rsmod ObjTypeList.uncert]

    dump.obj marks a noted item with `certtemplate=`; its `certlink=`
    names the unnoted symbol.  Unnoted items also carry `certlink=`
    (pointing the other way), so certtemplate is what identifies a
    note.  Returns obj_id unchanged if it isn't one.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        return obj_id
    defn = defs.objs.get(obj_id)
    if defn is None or "certtemplate" not in defn.raw:
        return obj_id
    target = defs.objs_by_sym.get(defn.raw.get("certlink"))
    return obj_id if target is None else target.id


def _cert(server, obj_id):
    """Unnoted obj -> its bank-note form, or None if it has none.
    [rsmod ObjType.canCert]

        !stackable && certlink > 0 && certtemplate == 0
                   && objvar.isEmpty()

    The objvar clause is NOT enforced: rev-239 dump.obj exposes no
    such field, and obj_charges.py tracks charges by varobj rather
    than by an obj field.  A charged item that live refuses to note
    may be notable here.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        return None
    defn = defs.objs.get(obj_id)
    if defn is None:
        return None
    raw = defn.raw
    if raw.get("stackable") == "yes":
        return None          # already stackable — nothing to note
    if "certtemplate" in raw:
        return None          # it IS a note
    link = raw.get("certlink")
    if not link:
        return None          # no noted counterpart exists
    target = defs.objs_by_sym.get(link)
    return None if target is None else target.id


def _is_placeholder(server, obj_id):
    """[rsmod ObjType.isPlaceholder = placeholdertemplate != 0]

    dump.obj marks the placeholder form with
    `placeholdertemplate=template_for_placeholder`; the real item does
    not carry it.  Both forms carry `placeholderlink` pointing at each
    other, so — exactly as with certlink/certtemplate — the template
    field is what tells the two apart.

    The client's own test is the same relation read the other way:
    [proc,script1272] counts a slot when
    `oc_unplaceholder($obj) ! $obj`.
    """
    defn = _objdef(server, obj_id)
    return defn is not None and "placeholdertemplate" in defn.raw


def _placeholder_for(server, obj_id):
    """Real obj -> its placeholder form, or None if it has none.
    [rsmod ObjTypeList.placeholder / ObjType.hasPlaceholder]

    19304 objs carry placeholderlink and 9652 carry
    placeholdertemplate, so roughly half the linked objs are the
    placeholders themselves — passing one in returns None rather than
    walking back to the real item.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        return None
    defn = defs.objs.get(obj_id)
    if defn is None:
        return None
    raw = defn.raw
    if "placeholdertemplate" in raw:
        return None          # it IS a placeholder
    link = raw.get("placeholderlink")
    if not link:
        return None          # no placeholder form exists
    target = defs.objs_by_sym.get(link)
    return None if target is None else target.id


# ── bankside extra ops ────────────────────────────────────────────
# [proc,bankside_extraop] reads four generic scratch varps.  We drive
# the wear and consumable masks; the other two are written as 0 so a
# stale value left by another interface can't surface a phantom op.
# [proc,bankside_extraop].  if1 is keyed by OBJ TYPE, in a switch_obj;
# if2/if3/if4 are keyed by SLOT, via testbit(%ifN, $int).  That is why
# only if1 needs the containers themselves to exist:
#   if1 bit 0-4  rcu_pouch_small..colossal  -> "Empty"   (10B)
#   if1 bit 5    coal_bag                   -> "Fill"    (10C)
# The looting bag is NOT in that switch — it falls to the default
# branch and takes its op from if3, because obj 11941 has iop1=Open
# and no param_148, so oc_iop($obj, 1) resolves to "Open".
VARP_IF1_SPECIAL = refs.varps.if1      # rune pouch / coal bag — lands with 10B/10C
VARP_IF2_WEAR = refs.varps.if2         # per-slot: oc_iop(obj, param_148)
VARP_IF3_CONSUMABLE = refs.varps.if3   # per-slot: oc_iop(obj, 1) — eat/drink,
                            # and "Open" on a container like 11941
VARP_IF4_FILL = refs.varps.if4         # per-slot: "Fill" — no rsmod equivalent

# ── looting bag (15:5-11) ─────────────────────────────────────────
# symbols/component.sym.  Only 15:11 needs a grant; 15:6 and 15:8
# carry events=2 in bankside.if3.
COMP_LOOTINGBAG_CONTAINER = refs.components.bankside_lootingbag_container.child    # type=layer, hide=yes
COMP_LOOTINGBAG_BANKALL = refs.components.bankside_lootingbag_bankall.child      # events=2, op1="Deposit loot"
COMP_LOOTINGBAG_DISMISS = refs.components.bankside_lootingbag_dismiss.child      # events=2, op1="Dismiss"
COMP_LOOTINGBAG_ITEMS = refs.components.bankside_lootingbag_items # bare layer — no static events

# symbols/varbit.sym; basevar bankcert, bits 1-3.
#
# SHARES varp 115 WITH bank_currenttab (bits 4-7) AND
# bank_withdrawnotes.  flush_changed sends the whole varp, and
# bankside_init wires if_setonvartransmit("bankside_switchview(...)
# {bankcert, bank_viewcontainer_obj}", $universe) — so every tab click
# and note toggle re-runs the view switch against whatever the server
# holds.  Mirroring is what stops the first tab click after opening the
# bag from collapsing the panel.  Same clobber as bank_extratab.
VARBIT_VIEW_CONTAINER = refs.varbits.bank_viewcontainer

# [proc,bankside_switchview]'s branches.
VIEW_ITEMS = 0
VIEW_LOOTING_BAG = 1
VIEW_LEAGUE_SECONDINV = 2       # 10C
VIEW_RUNE_POUCH = 3             # 10B — 3 and 4 both select it
VIEW_PREPOT_DEVICE = 5          # 10C

# symbols/varp.sym, type `obj`.  Only read by switchview's prepot and
# league branches, but it is in the vartransmit list, so it is left at
# the obj that opened the view for fidelity.
VARP_VIEW_CONTAINER_OBJ = refs.varps.bank_viewcontainer_obj

# symbols/obj.sym.  iop1=Open, iop2=Check, iop3=Deposit.
OBJ_LOOTING_BAG = 11941

# ── essence pouches (%if1 bits 0-4) ───────────────────────────────
# NOT the rune pouch.  These are the Runecrafting essence pouches —
# dump.obj gives 5509 name="Small pouch", desc="...for storing
# essence".  The rune pouch is bh_rune_pouch 12791 /
# divine_rune_pouch 27281 and lives in magic_rune_manager.py.
#
# [proc,bankside_extraop] uses %if1 only to swap the op STRING:
#   $string = oc_param($obj, param_595)     -> "Fill"
#   if (testbit(%if1, N)) { $string = "Empty"; }
# Obj 5509 carries param=param_595,Fill, so the bit does not enable
# the op — it flips Fill to Empty.
#
# Bit order is [proc,bankside_extraop]'s case order, and the degraded
# variants share their parent's bit (its switch lists them in the same
# case).  dump.varbit for the count varbits; all five are server-owned,
# so unlike bankcert there is no client write to mirror.
#                      obj      count varbit  base varp / bits
_ESSENCE_POUCH_BITS = (
    (5509,  603),      # rcu_pouch_small      abyssal_pouches1  0-2
    (5510,  604),      # rcu_pouch_medium     abyssal_pouches1  3-8
    (5512,  605),      # rcu_pouch_large      abyssal_pouches1  9-17
    (5514,  606),      # rcu_pouch_giant      abyssal_pouches1  18-29
    (26784, 13682),    # rcu_pouch_colossal   abyssal_pouches3  0-5
)

# Degraded variants, mapped to the same bit as their parent —
# [proc,bankside_extraop] lists each alongside its parent in one case,
# e.g. `case rcu_pouch_medium, rcu_pouch_medium_degrade`.  Small has no
# degraded form.
_ESSENCE_POUCH_DEGRADE = {5511: 5510, 5513: 5512,
                          5515: 5514, 26786: 26784}

_ESSENCE_POUCH_OBJS = (frozenset(o for o, _ in _ESSENCE_POUCH_BITS)
                       | frozenset(_ESSENCE_POUCH_DEGRADE))

PARAM_WEAR_OP_INDEX = 148   # dump.param: type=int, default=2
PARAM_STATIC_EXTRAOP = "param_595"   # type=string, default empty

# rsmod uses content.food || content.potion.  Rev 239 exposes no such
# content group — categories are fine-grained (category_58 is cooked
# fish, 51 members; potions are category_69) — so this is derived from
# the COMPLETE set of distinct iop1 verbs in dump.obj instead.  The
# client renders oc_iop($obj, 1) regardless, so whatever the bit
# surfaces is the item's own label.
#
# Eat 341, Drink 809, Heal 4 (bandages: Castle Wars / Soul Wars / ToB /
# VMQ3), Consume 2 (Saradomin's light, Scarred scraps), Chew 1 (rotten
# onion), Chomp 1 (rotten turnip).  It is a RULE, not a derivation.
_CONSUME_OPS = frozenset(("eat", "drink", "heal", "consume",
                          "chew", "chomp"))


def _objdef(server, obj_id):
    defs = getattr(server, "entity_defs", None)
    return defs.objs.get(obj_id) if defs is not None else None


def _has_wear_op(server, obj_id):
    """[rsmod setBanksideExtraOps]

        val wearBit = type.wearpos1 != -1
        if (wearBit) {
            val i = type.param(params.wear_op_index)
            if (type.hasInvOp(i)) wearBits = wearBits or (1 shl slot)
        }

    The wearpos gate is load-bearing.  param_148 defaults to 2, and
    iop2 is Wear/Wield/Equip on 5278 objs but also "Check steps" on 884
    clue scrolls, plus Check, Remove-one, Open, Empty.  Without the
    gate every clue scroll would offer "Check steps" in the bank.
    """
    defn = _objdef(server, obj_id)
    if defn is None or not defn.raw.get("wearpos"):
        return False
    idx = defn.param_int(PARAM_WEAR_OP_INDEX, 2)
    if idx < 1:
        return False
    return bool(defn.raw.get(f"iop{idx}"))


def _is_consumable(server, obj_id):
    """iop1 is a consumption verb.  See _CONSUME_OPS."""
    defn = _objdef(server, obj_id)
    if defn is None:
        return False
    return (defn.raw.get("iop1", "").strip().lower() in _CONSUME_OPS)


def _has_static_extra_op(server, obj_id):
    """param_595 — a fixed extra-op string on the obj.  The CS2 keeps
    it in preference to any computed op, so those slots are skipped.
    [rsmod: extraOpText.isNotBlank() -> continue]"""
    defn = _objdef(server, obj_id)
    if defn is None:
        return False
    return bool(defn.params.get(PARAM_STATIC_EXTRAOP, "").strip())


def _refresh_side_ops(session, server):
    """[rsmod Player.setBanksideExtraOps]

    Recompute the per-slot masks for bankside:items.  Cheap to call —
    set_varp only marks dirty on an actual change.

    No ordering constraint against inv_send: bankside_init wires
    if_setonvartransmit over {..., if1, if2, if3, if4, ...}, so any
    change to these rebuilds the panel by itself.
    """
    backpack = _get_inv(session)
    wear_bits = 0
    consume_bits = 0
    for slot in range(backpack.size):
        entry = backpack[slot]
        if entry is None:
            continue
        obj_id = entry[0]
        if _has_static_extra_op(server, obj_id):
            continue
        if _has_wear_op(server, obj_id):       # wear wins, per rsmod
            wear_bits |= 1 << slot
        elif obj_id == OBJ_LOOTING_BAG or _is_consumable(server,
                                                         obj_id):
            # if3 renders oc_iop(obj, 1) — "Eat"/"Drink" on a
            # consumable, "Open" on obj 11941.  One mask, because
            # [proc,bankside_extraop] makes no distinction: the
            # looting bag is absent from its switch_obj and takes the
            # default branch.
            consume_bits |= 1 << slot

    # if1 is keyed by OBJ TYPE, not by slot — [proc,bankside_extraop]
    # switches on the obj — so it is computed from the pouch count
    # varbits rather than from the backpack scan above, and is set
    # whether or not the pouch is currently held.
    #
    # DIVERGENCE: [proc,inventory_op_override] decides the INVENTORY op
    # with ~script3197(count, capacity, type), which also returns false
    # when the pouch is full or holds essence the backpack has none of.
    # The bank's rule is not in the cache.  count > 0 is script3197's
    # own `count = 0 -> Fill` branch and is the reading that makes the
    # op useful here: "Empty" whenever there is something to empty.
    special_bits = 0
    for bit, (_obj, count_varbit) in enumerate(_ESSENCE_POUCH_BITS):
        if session.varps.get_varbit(count_varbit) > 0:
            special_bits |= 1 << bit

    session.varps.set_varp(VARP_IF2_WEAR, wear_bits)
    session.varps.set_varp(VARP_IF3_CONSUMABLE, consume_bits)
    session.varps.set_varp(VARP_IF1_SPECIAL, special_bits)
    # Bit 5 is the coal bag (obj 12019).  Still zero, and not an
    # oversight: there is NO coal bag container or count anywhere in the
    # cache — inv.sym, varbit.sym and varp.sym are all empty for it — so
    # its storage has to be chosen rather than derived.
    #
    # if4 stays zeroed too; it is a per-slot "Fill" mask with no rsmod
    # equivalent and nothing populates it yet.
    session.varps.set_varp(VARP_IF4_FILL, 0)

def _set_view(session, view, obj_id=0):
    """Select which bankside container panel is showing.
    [proc,bankside_switchview]

    Nothing to run — bankside_init wires the switch over
    {bankcert, bank_viewcontainer_obj}, so writing the varbit IS the
    switch.  No flush either: unlike shared_bank_init this is a
    vartransmit hook, not an onload, so it fires whenever the varp
    lands rather than at a fixed moment.
    """
    session.varps.set_varbit(VARBIT_VIEW_CONTAINER, view)
    session.varps.set_varp(VARP_VIEW_CONTAINER_OBJ, obj_id)


def _open_lootingbag_view(session, server, obj_id):
    """"Open" on a looting bag in the bankside panel.

    The op reaches here because _refresh_side_ops sets the slot's if3
    bit — [proc,bankside_extraop]'s default branch then renders
    oc_iop($obj, 1), which for obj 11941 is "Open".  It is the same
    mask the eat/drink op uses; if3 is not consumable-specific, that is
    just what it has been used for so far.

    The grant on 15:11 is here rather than in _grant_bank_events
    because the panel is hidden until now, and re-granting on each open
    costs one packet against carrying a range for a panel that is
    usually not visible.
    """
    bag = get_inv(session, INV_LOOTING_BAG)
    _set_view(session, VIEW_LOOTING_BAG, obj_id)
    if_set_events(session, COMP_LOOTINGBAG_ITEMS, 0, bag.size - 1,
                  _MASK_LOOTINGBAG_ITEMS)
    inv_send(session, bag)


def _on_lootingbag_dismiss(session, op):
    """15:8 Dismiss.

    bankside_init binds this client-side —
    if_setonop("bankside_switchview(event_op, null, ..., 0)",
    $lootingbag_dismiss) — so the client has already returned to view
    0.  The component still carries events=2 and the click arrives
    here; this mirrors it.  Without the mirror the server's bankcert
    copy keeps bits 1-3 at 1, and the next tab click resends the varp
    and puts the player back in the bag.
    """
    if op != 1:
        return
    _set_view(session, VIEW_ITEMS)


def _on_lootingbag_deposit(session, server, op):
    """15:6 "Deposit loot" — the whole bag into the bank.

    Its onop is opsound(event_op, -1), the click sound and nothing
    else, so the transfer is entirely ours.

    deposit_all() takes a source container and is already the
    every-occupied-slot path used by "Deposit inventory", so the bag
    needs no special case — it is a 28-slot container like any other.
    """
    if op != 1:
        return
    bag = get_inv(session, INV_LOOTING_BAG)
    deposit_all(session, server, bag)
    inv_send(session, bag)


def _on_lootingbag_op(session, server, op, sub):
    """Op on 15:11 lootingbag_items — withdraw from the bag.

    [proc,bankside_bag_draw] governs the table.  Registered so the
    grant added in _open_lootingbag_view has something to answer;
    unrecognised ops are logged with their number so the table can be
    corrected from a real click rather than guessed.
    """
    bag = get_inv(session, INV_LOOTING_BAG)
    if not 0 <= sub < bag.size:
        return
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, bag, sub)
        return
    logger.info(f"[{session.username}] looting bag: op {op} sub={sub} "
                f"— table not yet confirmed against "
                f"[proc,bankside_bag_draw]")


# Slots to register the op-text handler across.  Booths use op2,
# bankers use op3; covering 1-5 means neither has to be special-cased
# and a variant with the op in another slot still works.
_OP_SLOTS = (1, 2, 3, 4, 5)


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
    if_set_events(session, COMP_BANK_ITEMS,
                  0, bank.size - 1, _MASK_BANK_ITEMS)
    if_set_events(session, COMP_SIDE_ITEMS,
                  0, backpack.size - 1, _MASK_SIDE_ITEMS)
    if_set_events(session, COMP_BANK_TABS,
                  TAB_MAIN, TAB_MAIN, _MASK_TAB_MAIN)
    if_set_events(session, COMP_BANK_TABS,
                  TAB_OTHER_FIRST, TAB_OTHER_LAST, _MASK_TAB_OTHER)

    # Extended tab slots — the subs the client sends when an obj is
    # dropped just past a tab's last item.  rsmod grants exactly this
    # range as DragTarget (BankOpenScript.kt:107-109).  The container
    # really does allocate that far: [proc,bankmain_build] hides
    # children up to calc(1410 + 9 * 3) = 1437.
    if_set_events(session, COMP_BANK_ITEMS,
                  bank.size - 1 + EXT_TAB_OFFSET_FIRST,
                  bank.size - 1 + EXT_TAB_OFFSET_LAST,
                  IfEvent.DragTarget)

    # bankside:wornops — the backpack grid the worn view swaps in.
    # type=layer, hide=yes, no static events, children cc_created, so
    # this needs a grant where the eleven worn SLOTS on bankmain do
    # not (they carry events=1030 in the .if3).
    # rsmod: Op1 wear, Op9 deposit, Op10 examine, Depth1, DragTarget.
    if_set_events(session, COMP_SIDE_WORNOPS,
                  0, backpack.size - 1,
                  _ops(1, 9, 10) | IfEvent.Depth1 | IfEvent.DragTarget)

    # bankmain:incinerator_confirm — Op1 on subs 1..bank.size.
    # rsmod: ifSetEvents(incinerator_confirm, 1..bank.size, Op1).
    # It starts at 1 because [proc,script1317] puts the background at
    # sub 0 and the item at slot + 1.
    if_set_events(session, COMP_INCINERATOR_CONFIRM,
                  INCINERATOR_SUB_OFFSET,
                  bank.size, _ops(1))

    # DELIBERATELY NOT GRANTED (rsmod does, out of scope):
    #   bankmain:items  lastIndex+10..+18 (Op1) — not a drag range,
    #                   and nothing routes it yet.
    #   bankside:wornops        15:4   — worn view
    #   bankside:lootingbag_items 15:11, league inv, prepot device
    #   bankmain:incinerator_confirm, bankmain:dropdown_content


def _tab_size(session, tab):
    """Item count held by tab 1..9.  0 for the main tab."""
    varbit = VARBIT_TAB_SIZE.get(tab)
    return 0 if varbit is None else session.varps.get_varbit(varbit)


def _set_tab_size(session, tab, size):
    varbit = VARBIT_TAB_SIZE.get(tab)
    if varbit is not None:
        session.varps.set_varbit(varbit, max(0, size))


def _tab_range(session, bank, tab):
    """(start, end) for a tab — END-EXCLUSIVE.
    [proc,bank_gettabrange], verbatim:

        tab 1      -> (0, %bank_tab_1)
        tab 2..9   -> (sum of the lower tabs, that + %bank_tab_N)
        otherwise  -> (sum of all nine, 1410)

    [proc,bankmain_build] draws a slot when
    `$int25 >= $int38 & $int25 < $int39`, which is what makes the
    upper bound exclusive.  rsmod's slotRange is the same range as an
    inclusive IntRange.
    """
    start = 0
    for n in range(1, TAB_LAST + 1):
        size = _tab_size(session, n)
        if n == tab:
            return start, start + size
        start += size
    return start, bank.size


def _tab_of_slot(session, bank, slot):
    """Which tab owns `slot`.  [rsmod BankTab.forSlot]

    Returns TAB_ALL for anything at or past the numbered tabs, which
    is the main tab by definition — unlike rsmod's forSlot, this
    cannot return null, because the main tab runs to the container
    end rather than to a tracked size.
    """
    start = 0
    for n in range(1, TAB_LAST + 1):
        size = _tab_size(session, n)
        if start <= slot < start + size:
            return n
        start += size
    return TAB_ALL


def _current_tab(session):
    tab = session.varps.get_varbit(VARBIT_CURRENT_TAB)
    # 15 is potion storage, a separate container.  Treat it as the
    # main tab for placement rather than indexing off the end.
    return tab if 0 <= tab <= TAB_LAST else TAB_ALL


def _compact_empty_tabs(session, from_tab):
    """Pull every tab size down one place from `from_tab`.
    [rsmod BankInvScript.compactEmptyTabs]

    An emptied tab does not linger: tab 3 going empty makes the old
    tab 4 the new tab 3, and tab 9 becomes 0.  The slots themselves
    do not move — the ranges are derived, so re-labelling the sizes
    is the whole operation.
    """
    for n in range(from_tab, TAB_LAST + 1):
        _set_tab_size(session, n, _tab_size(session, n + 1)
                      if n < TAB_LAST else 0)
    if _current_tab(session) > _last_used_tab(session):
        session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)


def _last_used_tab(session):
    """Highest numbered tab that still holds anything."""
    last = 0
    for n in range(1, TAB_LAST + 1):
        if _tab_size(session, n) > 0:
            last = n
    return last


def _insert_gap(bank, index):
    """Open `index` by pushing [index, first_free) down one slot.
    [rsmod's rightShift(startSlot = tabSlots.last + 1, shiftCount = 1)]

    Relies on the packing invariant: the free space is one contiguous
    run at the tail, so first_free() is both the lowest empty slot and
    the end of the occupied region.  False if the bank is full.
    """
    free = bank.first_free()
    if free is None or free < index:
        return False
    for i in range(free, index, -1):
        bank[i] = bank[i - 1]
    bank[index] = None
    return True


def _trim_tab(session, bank, tab):
    """Compact one tab's range and close the gap it leaves behind.
    [rsmod trimGapsAndReturnTrailingGaps(tab)]

    rsmod runs BankSlots.shiftLeadingGapsToTail over the tab's range,
    counts the trailing gaps that opened, decreases the tab by that
    many, then leftShifts the whole remainder of the bank down by the
    same amount.  Against a dense Python list that is one pass:
    rewrite the range from its own non-empty entries, then pull
    everything above the range down over the shortfall.

    Correct for any number of gaps anywhere in the range — which the
    3A version was not, and which clearing a tab's placeholders needs.

    Returns the number of gaps closed.
    """
    start, end = _tab_range(session, bank, tab)
    items = [bank[i] for i in range(start, end) if bank[i] is not None]
    gaps = (end - start) - len(items)
    if gaps <= 0:
        return 0

    write = start
    for entry in items:
        bank[write] = entry
        write += 1
    for i in range(end, bank.size):
        bank[write] = bank[i]
        write += 1
    for i in range(write, bank.size):
        bank[i] = None

    if tab != TAB_ALL:
        _set_tab_size(session, tab, _tab_size(session, tab) - gaps)
        if _tab_size(session, tab) == 0:
            _compact_empty_tabs(session, tab)
    return gaps


def _bank_slot_freed(session, bank, slot):
    """A slot went empty — close the gap and shrink its tab.
    [rsmod notifySlotUpdate(slot)]

    Called only when the slot really is None.  Leaving a placeholder
    keeps the slot occupied, so neither the tab size nor the packing
    changes — which is why withdraw calls this on the else branch
    only.
    """
    _trim_tab(session, bank, _tab_of_slot(session, bank, slot))


def _collapse_tab(session, bank, tab):
    """Empty a tab into the main tab.  [rsmod BankInvScript.collapseTab]

    rsmod first fills any gaps the main tab has, then bulkShifts the
    remainder to targetTabSlots.last.  Under the packing invariant the
    main tab has no interior gaps, so targetEmptySlots is always empty
    and every item takes the bulkShift path — which makes the whole
    operation "move this block to the end of the occupied region".
    The tabs above it slide down by the block's length; their SIZES
    are unchanged, because a size describes a block, not a position.

    rsmod's closing bookkeeping — trim, two decreaseSize calls,
    compactEmptyTabs — reduces to setting the tab to 0 and relabelling.
    """
    start, end = _tab_range(session, bank, tab)
    if end <= start:
        return
    block = [bank[i] for i in range(start, end)]
    rest = [bank[i] for i in range(end, bank.size) if bank[i] is not None]

    write = start
    for entry in rest:
        bank[write] = entry
        write += 1
    for entry in block:
        bank[write] = entry
        write += 1
    for i in range(write, bank.size):
        bank[i] = None

    _set_tab_size(session, tab, 0)
    _compact_empty_tabs(session, tab)


def _remove_tab_placeholders(session, server, bank, tab):
    """Clear every placeholder inside one tab.
    [rsmod BankInvScript.removePlaceholders(tab)]

    Distinct from _release_placeholders, which covers the whole bank
    behind a confirmation.  This one has no prompt and no sound —
    only rsmod's whole-bank overload plays synths.paper_turn.

    Returns False when the tab held none, so the caller can send
    rsmod's message.
    """
    start, end = _tab_range(session, bank, tab)
    if end <= start:
        return False
    removed = 0
    for i in range(start, end):
        entry = bank[i]
        if entry is not None and _is_placeholder(server, entry[0]):
            bank[i] = None
            removed += 1
    if removed == 0:
        return False
    _trim_tab(session, bank, tab)
    return True


def _reorder_tabs(session, bank, from_tab, into_tab):
    """Move tab `from_tab` to `into_tab`'s position.
    [rsmod BankInvScript.dragTab]

    rsmod bulkShifts the block to intoSlots.first when moving a higher
    tab down and to intoSlots.last when moving a lower tab up, then
    rotates the size varbits through the intervening tabs and writes
    the moved tab's size into the destination.

    Both halves are one list move: the occupied prefix is the tab
    blocks laid end to end, so relocating a block and applying the
    same rotation to the size list keeps them in step.  Doing it that
    way makes the two directions one branch instead of two.
    """
    start, end = _tab_range(session, bank, from_tab)
    size = end - start
    if size <= 0:
        return
    block = [bank[i] for i in range(start, end)]
    others = [bank[i] for i in range(bank.size)
              if not (start <= i < end)]

    sizes = [_tab_size(session, n) for n in range(1, TAB_LAST + 1)]
    del sizes[from_tab - 1]
    sizes.insert(into_tab - 1, size)

    insert_at = sum(sizes[:into_tab - 1])
    merged = others[:insert_at] + block + others[insert_at:]
    for i in range(bank.size):
        bank[i] = merged[i]
    for n, value in enumerate(sizes, start=1):
        _set_tab_size(session, n, value)


def _compress_bank(session, bank):
    """Repair pass over every tab.  [rsmod BankInvScript.compressBank,
    queued from BankOpenScript.kt:82 as queue(bank_compress, 1)]

    A no-op while the packing invariant holds; it exists so a bank
    saved before tabs existed, or left inconsistent by a bug, is
    corrected on the next open rather than compounding.

    The index is only advanced when a tab came back unchanged: a tab
    that shrinks to nothing makes _compact_empty_tabs pull the next
    one into its place, so that index has to be re-examined.  Total
    tab size strictly decreases whenever the index holds, which is
    what terminates the loop.
    """
    n = 1
    while n <= TAB_LAST:
        before = _tab_size(session, n)
        _trim_tab(session, bank, n)
        if _tab_size(session, n) == before:
            n += 1
    _trim_tab(session, bank, TAB_ALL)


def _bank_slot_for(bank, banked_id, capacity, placeholder_id=None):
    """Existing stack of banked_id, else its placeholder, else the
    lowest free slot inside capacity, else None.  [rsmod invDeposit's
    containedObjSlot / prioritySlot, with the tab branches collapsed —
    tab 0 spans the whole bank and we have no tabs.]

    rsmod BankInvScript.kt:234-235:

        val placeholder = objTypes.placeholder(objType)
        bank.indexOfFirst { it?.id == obj.id || it?.id == placeholder.id }

    — one scan matching EITHER id, so whichever comes first in slot
    order wins.  The caller resolves placeholder_id; this stays a pure
    function of the container.

    Depositing onto a placeholder slot replaces it: the caller writes
    (banked_id, have + moved) and `have` is the placeholder's count,
    which is 0.
    """
    for i in range(bank.size):
        slot = bank[i]
        if slot is None:
            continue
        if slot[0] == banked_id:
            return i
        if placeholder_id is not None and slot[0] == placeholder_id:
            return i
    free = bank.first_free()
    if free is None or free >= capacity:
        return None
    return free


def _bank_place(session, server, bank, banked_id, capacity, *, separate=False):
    """Slot for a deposit of banked_id, opening one if the selected
    tab has no room.  [rsmod invDeposit's prioritySlot + rightShift]

    rsmod's order (BankInvScript.kt:232-268):

      1. containedObjSlot — the obj or its placeholder ANYWHERE in the
         bank, tab irrelevant.  An existing stack always wins.
      2. else the first empty slot inside the selected tab's range.
         With the packing invariant there is never one for a numbered
         tab, so this only fires for the main tab.
      3. else, for a numbered tab, rightShift from `tabSlots.last + 1`
         and land there, growing the tab by one.

    The gap in step 3 is opened before the deposit is known to
    succeed, matching rsmod's transaction.  It cannot strand one: the
    only later failure is the stack-overflow check, and that branch is
    unreachable here — a step-3 target is empty, so `have` is 0 and
    `have + count` cannot exceed a 32-bit stack.

    The capacity test is rsmod's `bank.occupiedSpace() >= bankCapacity`
    rather than the positional `free >= capacity` this replaces.  Under
    the packing invariant first_free() equals occupied_space(), so the
    two agree; rsmod's reads correctly if the invariant is ever broken.
    """
    ph_id = _placeholder_for(server, banked_id)
    for i in range(bank.size):
        entry = bank[i]
        if entry is not None and (entry[0] == ph_id or (
                not separate and entry[0] == banked_id and not item_meta(entry))):
            return i

    if bank.occupied_space() >= capacity:
        return None

    tab = _current_tab(session)
    start, end = _tab_range(session, bank, tab)
    for i in range(start, end):
        if bank[i] is None:
            return i

    if tab == TAB_ALL:
        return None          # the main tab already runs to the end
    if not _insert_gap(bank, end):
        return None
    _set_tab_size(session, tab, _tab_size(session, tab) + 1)
    return end


def add_banked_item(session, server, bank, obj_id, amount):
    """Add a stackable refund to its existing stack or the selected bank tab."""
    slot = _bank_place(session, server, bank, obj_id, bank_capacity(session))
    if slot is None:
        return False
    entry = bank[slot]
    held = entry[1] if entry is not None else 0
    if held + amount > _ALL:
        return False
    bank[slot] = (obj_id, held + amount)
    return True


def remove_banked_item(session, bank, obj_id, amount):
    """Remove from matching stacks, keeping bank tab counts and slots packed."""
    changes = []
    for slot, entry in enumerate(bank):
        if not amount:
            break
        if entry is None or entry[0] != obj_id:
            continue
        used = min(entry[1], amount)
        amount -= used
        left = entry[1] - used
        changes.append((slot, item_stack(obj_id, left, item_meta(entry)) if left else None))
    for slot, item in reversed(changes):
        bank[slot] = item
        if item is None:
            _bank_slot_freed(session, bank, slot)


def deposit(session, server, slot, count):
    """Move up to `count` of the obj in backpack `slot` into the bank.
    [rsmod BankInvScript.invDeposit]

    `count` is a REQUEST, capped by how many of that obj the backpack
    holds in total — not by the clicked slot
    (objtx Transaction.kt:434, `min(from.totalCount(obj.id), count)`).
    Deposit-5 on a non-stackable therefore takes five, spread across
    slots.
    """
    backpack = _get_inv(session)
    bank = get_inv(session, INV_BANK)

    if not 0 <= slot < backpack.size:
        return
    entry = backpack[slot]
    if entry is None:
        inv_send(session, backpack)      # rsmod resendSlot — resync
        return

    obj_id = entry[0]
    total = sum(s[1] for s in backpack if s is not None and s[0] == obj_id)
    count = min(count, total)
    if count < 1:
        return

    if any(s is not None and s[0] == obj_id and item_meta(s) for s in backpack):
        order = [slot] + [i for i in range(backpack.size) if i != slot]
        for i in order:
            if count <= 0:
                break
            entry = backpack[i]
            if entry is not None and entry[0] == obj_id:
                if not _deposit_one(session, server, backpack, i):
                    break
                count -= entry[1]
        inv_send(session, backpack)
        inv_send(session, bank)
        _refresh_side_ops(session, server)
        return

    banked_id = _uncert(server, obj_id)
    capacity = bank_capacity(session)
    target = _bank_place(session, server, bank, banked_id, capacity)
    if target is None:
        mes(session, "You don't have enough space in your bank account.")
        return

    existing = bank[target]
    have = existing[1] if existing is not None else 0
    if have + count > _ALL:
        mes(session, "You already have a full stack of that item "
                     "in the bank.")
        return

    # Drain the clicked slot first, then ascending.  ASSUMPTION: rsmod
    # passes preferredSlot=fromSlot into simpleTransfer but the order
    # of the remainder was not traced.  Only observable on
    # non-stackables.
    left = count
    order = [slot] + [i for i in range(backpack.size) if i != slot]
    for i in order:
        if left <= 0:
            break
        s = backpack[i]
        if s is None or s[0] != obj_id:
            continue
        take = min(s[1], left)
        rest = s[1] - take
        backpack[i] = (obj_id, rest) if rest > 0 else None
        left -= take

    moved = count - left
    if moved < 1:
        return
    bank[target] = (banked_id, have + moved)

    inv_send(session, backpack)
    inv_send(session, bank)
    _refresh_side_ops(session, server)


def deposit_all(session, server, from_inv):
    """Every occupied slot of `from_inv` into the bank.
    [rsmod BankInvScript.depositInventory]

    Moves each slot's exact contents rather than looping deposit(),
    whose count is capped by the source TOTAL of that obj — correct
    for a single click, but it would rescan the container per slot
    here and imply the per-slot counts matter.  rsmod uses a
    whole-container invMoveInv for the same reason.

    Stops at the first item that won't fit, leaving the rest in place.
    Returns True if anything moved.
    """
    bank = get_inv(session, INV_BANK)
    if from_inv.is_empty():
        mes(session, "You have nothing to deposit.")
        return False

    capacity = bank_capacity(session)
    moved_any = False
    no_space = False

    # "the bank's standard Deposit options will avoid depositing items
    # from the locked slots" — [clientscript,bank_side_locks_init].
    # Every bulk-deposit entry point routes through here, the deposit
    # box included, so the rule lands once.
    if all(from_inv[s] is None or _slot_locked(session, from_inv, s)
           for s in range(from_inv.size)):
        mes(session, "You have nothing to deposit.")
        return False

    for slot in range(from_inv.size):
        entry = from_inv[slot]
        if entry is None:
            continue
        if _slot_locked(session, from_inv, slot):
            continue
        obj_id, count = entry
        banked_id = _uncert(server, obj_id)
        target = _bank_place(session, server, bank, banked_id, capacity,
                             separate=bool(item_meta(entry)))
        if target is None:
            no_space = True
            break
        existing = bank[target]
        have = existing[1] if existing is not None else 0
        if have + count > _ALL:
            no_space = True
            break
        bank[target] = entry if item_meta(entry) else (banked_id, have + count)
        from_inv[slot] = None
        moved_any = True

    if no_space:
        mes(session, "You don't have enough space in your bank account.")
    return moved_any


def _on_deposit_inventory(session, server):
    """[rsmod BankInvScript.depositInv]"""
    backpack = _get_inv(session)
    if not deposit_all(session, server, backpack):
        return
    inv_send(session, backpack)
    inv_send(session, get_inv(session, INV_BANK))
    _refresh_side_ops(session, server)


def _on_deposit_worn(session, server, equip_ctx):
    """[rsmod BankInvScript.depositWorn]

    rsmod snapshots each wearpos, deposits, then fires
    notifyWornUnequip for every slot that changed.  Our equivalent is
    one call to after_equipment_change, which covers appearance,
    bonuses, the combat tab, autocast reload and disarming the spec.

    Without it the player deposits their gear and keeps wearing it on
    screen, with stale bonuses and an armed spec for a weapon they no
    longer hold.
    """
    worn = get_inv(session, INV_WORN)
    if not deposit_all(session, server, worn):
        return
    inv_send(session, get_inv(session, INV_BANK))

    if equip_ctx is None:
        # Degrade rather than raise inside a click handler.
        inv_send(session, worn)
        logger.warning(f"[{session.username}] deposit worn: no EquipCtx "
                       f"— appearance and bonuses NOT updated")
        return
    # Sends invs 93 and 94 itself, so the bank was the only extra send.
    from api.inv_plugin.combat_equipment_ops import after_equipment_change
    after_equipment_change(equip_ctx, session)


def _examine(session, server, inv, slot):
    """dump.obj `desc=`.  rsmod objExamine."""
    entry = inv[slot] if 0 <= slot < inv.size else None
    if entry is None:
        return
    defs = getattr(server, "entity_defs", None)
    defn = defs.objs.get(entry[0]) if defs is not None else None
    desc = defn.raw.get("desc") if defn is not None else None
    mes(session, desc or "It's an item.")


# Op -> deposit quantity.  [proc,bankside_drawitem], confirmed by the
# Deliverable 3 click experiment (left-click arrived as op 2).
#   1  View/Configure  — containers only, client-side, no server op
#   7  Deposit-X       — needs the count dialog, deferred
#   9  extra op        — needs setBanksideExtraOps varps, deferred
_DEPOSIT_FIXED = {3: 1, 4: 5, 5: 10, 8: _ALL}
_OP_EXAMINE_SIDE = 10


def _prompted_deposit(session, server, slot, amount):
    """Resume of the Deposit-X dialog.

    The slot is re-read inside deposit(), so a bank change while the
    dialog was open cannot move the wrong item — same guarantee rsmod
    gets from re-reading `inventory[slot]` after its coroutine resumes.
    The obj could still have CHANGED in that slot; rsmod doesn't check
    that either.
    """
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    if amount > 0:
        deposit(session, server, slot, amount)


def _prompted_withdraw(session, server, slot, amount):
    """Resume of the Withdraw-X dialog."""
    amount = max(0, int(amount))
    session.varps.set_varbit(VARBIT_REQUESTED_QUANTITY, amount)
    if amount > 0:
        withdraw(session, server, slot, amount)


def _on_side_extra_op(session, server, equip_ctx, slot):
    """[rsmod BankInvScript.clickBanksideExtraOp]

    rsmod: wearable -> opHeld2(slot), consumable -> opHeld1(slot).

    equip_from_inv is the same entry point the normal inventory "Wear"
    click uses (combat_plugin -> handle_inventory_click ->
    equip_from_inv) and calls after_equipment_change itself
    (combat_equipment_ops.py:210), so appearance, bonuses, combat tab
    and autocast are all handled.

    The consumable branch is INTENTIONALLY INERT: the op is shown so
    the menu matches live, but there is no eating system to route to.
    When one exists, this is the only place that changes — the mask is
    already correct.  No chat message; a message would imply the game
    had an opinion.
    """
    backpack = _get_inv(session)
    entry = backpack[slot] if 0 <= slot < backpack.size else None
    if entry is None:
        inv_send(session, backpack)      # resync
        return
    obj_id = entry[0]

    if _has_wear_op(server, obj_id):
        if equip_ctx is None:
            logger.warning(f"[{session.username}] bank extra op: no "
                           f"EquipCtx — cannot equip")
            return
        from api.inv_plugin.combat_equipment_ops import equip_from_inv
        equip_from_inv(equip_ctx, session, slot)
        # rsmod re-runs setBanksideExtraOps after a successful equip.
        _refresh_side_ops(session, server)
        return

    if obj_id == OBJ_LOOTING_BAG:
        _open_lootingbag_view(session, server, obj_id)
        return

    if obj_id in _ESSENCE_POUCH_OBJS:
        # INTENTIONALLY INERT, on the same grounds as the consumable
        # branch below.  Filling and emptying an essence pouch is a
        # Runecrafting feature — its own degradation curve, essence
        # types and level-gated capacity, reachable from the inventory
        # via iop1/iop3 with no bank involved.  rsmod models the
        # bankside extra op as a shortcut to the item's own held op
        # (clickBanksideExtraOp -> opHeld1/opHeld2), so when a pouch
        # system exists this becomes a call into it and nothing else
        # here changes.
        #
        # The bit set in _refresh_side_ops is what makes the menu
        # correct in the meantime: "Empty" on a pouch with contents,
        # "Fill" on an empty one.  No chat message — a message would
        # imply the game had an opinion.
        base = _ESSENCE_POUCH_DEGRADE.get(obj_id, obj_id)
        logger.info(f"[{session.username}] bank extra op: essence "
                    f"pouch obj {obj_id} (base {base}) slot {slot} — "
                    f"no pouch system, op shown for parity only")
        return

    if _is_consumable(server, obj_id):
        logger.info(f"[{session.username}] bank extra op: consume "
                    f"obj {obj_id} slot {slot} — no eating system, "
                    f"op shown for parity only")
        return


def _on_side_op(session, server, equip_ctx, op, sub):
    """[rsmod BankInvScript.sideInvOp]"""
    if op == _OP_EXAMINE_SIDE:
        # [proc,bankside_drawitem] relabels op 10 Lock-slot/Unlock-slot
        # when ~script7795 holds, so the same wire op means two things.
        if _locking_active(session):
            _toggle_slot_lock(session, sub)
            return
        _examine(session, server, _get_inv(session), sub)
        return
    if op == 2:
        deposit(session, server, sub, _leftclick_qty(session))
        return
    if op == 6:
        deposit(session, server, sub, _last_x_qty(session))
        return
    if op == 7:                       # Deposit-X
        # rsmod stores the input in lastQtyInput but does NOT change
        # the quantity mode — only the X button does that.
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _slot=sub:
                         _prompted_deposit(_s, _sv, _slot, n))
        return
    if op == 9:                       # the extra op — Wear / Eat / Drink
        _on_side_extra_op(session, server, equip_ctx, sub)
        return
    count = _DEPOSIT_FIXED.get(op)
    if count is None:
        logger.info(f"[{session.username}] bank: unhandled side op "
                    f"{op} sub={sub}")
        return
    deposit(session, server, sub, count)


def withdraw(session, server, slot, count, placehold=False):
    """Move up to `count` out of bank `slot` into the backpack.
    [rsmod BankInvScript.mainInvWithdraw]

    `count` is capped by the CLICKED SLOT's count, not a bank-wide
    total — rsmod uses `obj.count`.  The bank always-stacks, so an obj
    occupies exactly one slot and the two are the same number; the
    asymmetry with deposit (which caps by the backpack total) is real
    and comes from the backpack NOT always-stacking.

    `placehold` is rsmod's transaction flag
    (BankInvScript.kt:163, `alwaysPlacehold || op == Op9`).  Op 9 there
    is op 10 here — rev 239 inserted Configure-Charges at 9.  The
    varbit half is read below rather than by the caller, so every
    entry point honours "Always set placeholders" without repeating
    the check.

    Neither the isPlaceholder nor the bank-filler branch is here:
    rsmod tests both before the op switch, so they live in
    _on_main_op where a click is intercepted for every op.
    """
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)

    if not 0 <= slot < bank.size:
        return
    entry = bank[slot]
    if entry is None:
        inv_send(session, bank)          # rsmod resendSlot — resync
        return

    obj_id, held = entry
    count = min(count, held)
    if count < 1:
        return

    # Withdraw-as-note.  The BANK always stores unnoted, so only what
    # lands in the backpack changes — the slot below is decremented by
    # obj_id either way, keeping this symmetric with deposit's
    # _uncert.  Notes are stackable, so a noted withdrawal either
    # fits whole or not at all.
    want_notes = bool(session.varps.get_varbit(VARBIT_WITHDRAW_NOTES))
    give_id = obj_id
    if want_notes and not item_meta(entry):
        cert_id = _cert(server, obj_id)
        if cert_id is not None:
            give_id = cert_id

    # Backpack stack overflow — rsmod's transfer guards this; inv_add
    # would silently wrap.
    existing = sum(s[1] for s in backpack
                   if s is not None and s[0] == give_id)
    if existing + count > _ALL:
        mes(session, "You don't have enough inventory space.")
        return

    # inv_add already implements "take what fits": stackables merge or
    # claim one free slot, non-stackables fill one slot each and stop.
    moved = inv_add(backpack, server, give_id, count, meta=item_meta(entry))

    if moved < 1:
        mes(session, "You don't have enough inventory space.")
        return

    rest = held - moved
    if rest > 0:
        bank[slot] = (obj_id, rest)
    else:
        # Only an emptied slot can take a placeholder, and only if the
        # obj has one — dump.obj gives placeholderlink to 19304 objs,
        # so plenty do not.  A partial withdrawal (moved < count for
        # want of backpack space) leaves rest > 0 and no placeholder,
        # which is right: the stack is still there.
        leave = placehold or bool(
            session.varps.get_varbit(VARBIT_LEAVE_PLACEHOLDERS))
        ph_id = _placeholder_for(server, obj_id) if leave else None
        if ph_id is not None:
            bank[slot] = (ph_id, 0)     # slot stays occupied
        else:
            bank[slot] = None
            _bank_slot_freed(session, bank, slot)

    # rsmod messages AFTER a successful transfer — the item still
    # comes out, unnoted, and the player is told why.
    if want_notes and give_id == obj_id:
        mes(session, "This item cannot be withdrawn as a note.")

    if moved < count:
        mes(session, "You don't have enough inventory space to "
                     "withdraw that many.")

    inv_send(session, backpack)
    inv_send(session, bank)
    # rsmod calls setBanksideExtraOps at the end of every withdraw.
    _refresh_side_ops(session, server)


# Op -> withdraw quantity.  [proc,script669], ops 1-8 identical in
# rsmod's mainInvWithdraw.  Ops 1/5/7/8 depend on runtime state and
# are resolved in the dispatcher.
#   6   Withdraw-X          — needs the count dialog, deferred
#   9   Configure-Charges   — out of scope (rsmod reads 9 as
#                             all+placeholder; rev 239 disagrees)
#   10  Placeholder         — handled in _on_main_op: withdraw all
#                             with placehold=True
_WITHDRAW_FIXED = {2: 1, 3: 5, 4: 10}

# [proc,script669] cc_setop(10, "Placeholder"), gated on
# %bank_leaveplaceholders = 0.  rsmod's equivalent is Op9
# (BankInvScript.kt:163) — the same one-op offset that moved Examine
# from 10 to 11.
OP_PLACEHOLDER_BANK = 10

# symbols/varbit.sym; basevar prayer26 (1053), bit 29 — single-bit.
VARBIT_LEAVE_PLACEHOLDERS = refs.varbits.bank_leaveplaceholders

# Rev-239 [proc,bankmain_drawitem] puts Examine at 11, one further out
# than rsmod's Op10, because rev 239 inserted Configure-Charges at 9,
# pushing Placeholder to 10 and Examine to 11.  CONFIRMED by click —
# rsmod's mainInvOp table is a revision behind for this grid.
OP_EXAMINE_BANK = 11
OP_CONFIGURE_CHARGES = 9
BANK_ITEM_OP_EVENT = "bank:item-op"


def is_bank_open(session):
    return IFACE_BANKMAIN in (getattr(session, "open_modal_ifaces", None) or ())


def _on_main_op(session, server, op, sub):
    """[rsmod BankInvScript.mainInvOp]"""
    bank = get_inv(session, INV_BANK)

    if op == OP_EXAMINE_BANK:
        _examine(session, server, bank, sub)
        return

    entry = bank[sub] if 0 <= sub < bank.size else None
    if entry is None:
        inv_send(session, bank)
        return

    # rsmod tests isPlaceholder BEFORE the op switch
    # (BankInvScript.kt:124-127), so ANY op on a placeholder clears
    # the slot — left-click, Withdraw-5, All-but-1 alike.  Examine is
    # already handled above, matching rsmod's mainInvOp, which routes
    # Op10 to objExamine before it reaches mainInvWithdraw.
    #
    # Reaching withdraw() with a placeholder would be a silent no-op
    # instead: held is 0, so min(count, held) is 0 and it returns
    # before touching anything.
    if _is_placeholder(server, entry[0]):
        bank[sub] = None
        _bank_slot_freed(session, bank, sub)
        inv_send(session, bank)
        return

    # rsmod tests this immediately after isPlaceholder and above the
    # op switch (BankInvScript.kt:127-136), so every op other than
    # these two is a no-op on a filler.  Examine is unaffected — it is
    # handled before we get here.
    if _is_filler(entry[0]):
        if op == OP_FILLER_REMOVE_ONE:          # "Withdraw-All"
            bank[sub] = None
            _bank_slot_freed(session, bank, sub)
            inv_send(session, bank)
        elif op == OP_FILLER_REMOVE_ALL:        # "Withdraw-All-but-1"
            _on_remove_fillers(session, server)
        return

    bus = getattr(server, "bus", None)
    if bus is not None and bus.publish(
            BANK_ITEM_OP_EVENT, EventBus.compose_key(entry[0], op),
            session=session, bank=bank, slot=sub, item=entry):
        return

    held = entry[1]

    if op == 6:                       # Withdraw-X
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _slot=sub:
                         _prompted_withdraw(_s, _sv, _slot, n))
        return

    if op == 1:
        count = _leftclick_qty(session)
    elif op == 5:
        count = _last_x_qty(session)
    elif op == 7:                     # All
        count = held
    elif op == 8:                     # All-but-1
        count = held - 1
    elif op == OP_PLACEHOLDER_BANK:   # 10 — withdraw all, leave one
        # [proc,script669]:
        #     if (%bank_leaveplaceholders = 0) {
        #         cc_setop(10, "Placeholder");
        #     }
        # so this op only appears while the toggle is OFF; with it on,
        # every withdrawal places one and the menu entry is redundant.
        withdraw(session, server, sub, held, placehold=True)
        return
    else:
        count = _WITHDRAW_FIXED.get(op)

    if count is None:
        logger.info(
            f"[{session.username}] bank: UNHANDLED main op {op} "
            f"sub={sub}. If that was 'Examine', set OP_EXAMINE_BANK = "
            f"{op} (currently {OP_EXAMINE_BANK}).")
        return

    withdraw(session, server, sub, count)


def _send_capacity(session):
    """[rsmod BankOpenScript.onBankOpen — ifSetText + tooltip]

    Only the capacity half of the header.  The occupied count (12:5)
    is written by the client in [proc,bankmain_finishbuilding] on
    every rebuild, so sending it would be redundant and would fight
    the client on the next inv transmit.
    """
    capacity = bank_capacity(session)
    if_set_text(session, COMP_CAPACITY_TEXT, str(capacity))
    run_client_script(
        session, CS2_TOOLTIP,
        f"Members' capacity: {BANK_DEFAULT_CAPACITY}<br>"
        f"A banker can sell you up to "
        f"{BANK_PURCHASABLE_CAPACITY} more.",
        pack_combined(*COMP_CAPACITY_LAYER),
        pack_combined(*COMP_TOOLTIP))


def _is_filler(obj_id):
    """[rsmod ObjType.isType(bank_objs.filler)] — an id compare."""
    return obj_id == OBJ_BANK_FILLER


def _add_fillers(session, server, count):
    """[rsmod BankInvScript.addBankFillers]

    Fillers always go to the MAIN tab, never the selected one —
    rsmod hardcodes `targetTab = BankTab.Main`.  They fill empty slots
    from the main tab's start up to the capacity, so on a densely
    packed bank that is the run immediately after the last item.

    rsmod builds them as InvObj(filler, vars = 1) so later
    transactions cannot merge them.  Nothing here merges a slot it did
    not place — the bank's always-stack rule only applies through
    _bank_place, which fillers never reach — so they are stored as an
    ordinary (obj, 1).
    """
    bank = get_inv(session, INV_BANK)
    capacity = bank_capacity(session)
    free = capacity - bank.occupied_space()
    if free <= 0:
        mes(session, "Your bank is already full, so there is no "
                     "reason to add any bank fillers.")
        return

    count = min(free, max(0, int(count)))
    if count == 0:
        return

    start, _end = _tab_range(session, bank, TAB_ALL)
    added = 0
    for slot in range(start, min(capacity, bank.size)):
        if added >= count:
            break
        if bank[slot] is None:
            bank[slot] = (OBJ_BANK_FILLER, 1)
            added += 1

    if added == 0:
        mes(session, "Your bank is already full, so there is no "
                     "reason to add any bank fillers.")
        return
    mes(session, f"You add {added} bank "
                 f"{'filler' if added == 1 else 'fillers'} to your bank.")
    inv_send(session, bank)


def _clear_fillers(session, server, confirmed):
    """[rsmod BankInvScript.removeFillers, past the confirmation]"""
    if not confirmed:
        return
    bank = get_inv(session, INV_BANK)
    tabs = set()
    for slot in range(bank.size):
        entry = bank[slot]
        if entry is not None and _is_filler(entry[0]):
            tabs.add(_tab_of_slot(session, bank, slot))
            bank[slot] = None
    if not tabs:
        return
    # rsmod notifies each affected tab; _trim_tab is that per tab, and
    # closing a lower tab's gaps shifts the higher ones, so they go in
    # ascending order with the main tab last.
    for tab in sorted(tabs, key=lambda t: (t == TAB_ALL, t)):
        _trim_tab(session, bank, tab)
    inv_send(session, bank)


def _on_remove_fillers(session, server):
    """[rsmod BankInvScript.removeFillers] — the confirmation half."""
    confirm_overlay(
        session, COMP_POPUP,
        "Clear all fillers?",
        "This option will clear <col=ffb83f>all</col> the bank "
        "fillers throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=ff0000>Cancel</col>",
        "<col=0dc10d>Clear them all</col>",
        lambda ok, _s=session, _sv=server: _clear_fillers(_s, _sv, ok))


def _on_filler_mode(session, mode, op):
    """[rsmod BankSettingsScript bank_fillers_1 .. _all]

    [clientscript,script2210] has already written %bank_fillermode
    from enum_1907 and redrawn the five buttons.  The mode is decided
    by WHICH component was clicked, so the server writes the same
    absolute value rather than flipping — no drift, unlike the note
    toggle.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_FILLER_MODE, mode)


def _on_filler_confirm(session, server, op):
    """[rsmod BankSettingsScript.selectBankFillerFill]

    [clientscript,script2212] plays a sound and nothing else, so every
    part of this is ours.  X prompts; the other four are fixed, with
    "All" as _ALL for _add_fillers to clamp against free space.
    """
    if op != 1:
        return
    mode = session.varps.get_varbit(VARBIT_FILLER_MODE)
    if mode == FILLER_MODE_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server:
                         _add_fillers(_s, _sv, n))
        return
    _add_fillers(session, server, _FILLER_COUNTS.get(mode, _ALL))


def _send_worn_bonuses(session, equip_ctx):
    """[rsmod Player.setBankWornBonuses]

    combat_equipment_ops.equipment_bonus_texts already computes every
    one of these for the equipment-stats interface, including the
    magic-damage arithmetic (Tumeken's x3, Virtus additive) — so this
    reads its output and re-points each line at bankmain's copy of the
    same panel rather than recomputing.

    The lookup goes through `components` by attribute name so that a
    line renamed on interface 84 fails loudly here instead of silently
    dropping a stat.
    """
    if equip_ctx is None:
        return
    from api.config.refs import components
    from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts

    texts = equipment_bonus_texts(equip_ctx, session)
    for name, dst in _WORN_BONUS_COMPS:
        src = getattr(components, name, None)
        if src is None:
            logger.warning(f"bank worn bonuses: components.{name} is "
                           f"gone — {dst} not sent")
            continue
        text = texts.get(src)
        if text is None:
            logger.warning(f"bank worn bonuses: no text for {name}")
            continue
        if_set_text(session, dst, text)

    # rsmod attaches this to the Undead line only.
    run_client_script(session, CS2_STAT_TOOLTIP,
                      pack_combined(*COMP_TOOLTIP),
                      pack_combined(12, 99),
                      _UNDEAD_TOOLTIP)


def _deposit_one(session, server, from_inv, slot):
    """Move one slot of an arbitrary container into the bank.

    deposit() reads the backpack by name and caps by the backpack's
    total of that obj, neither of which suits a worn slot.  This is
    deposit_all's inner body for a single slot, so it goes through
    _bank_place and lands in the selected tab like everything else.

    Returns False and messages on failure, matching deposit().
    """
    entry = from_inv[slot] if 0 <= slot < from_inv.size else None
    if entry is None:
        return False
    obj_id, count = entry
    banked_id = _uncert(server, obj_id)
    bank = get_inv(session, INV_BANK)
    target = _bank_place(session, server, bank, banked_id,
                         bank_capacity(session), separate=bool(item_meta(entry)))
    if target is None:
        mes(session, "You don't have enough space in your bank account.")
        return False
    existing = bank[target]
    have = existing[1] if existing is not None else 0
    if have + count > _ALL:
        mes(session, "You already have a full stack of that item "
                     "in the bank.")
        return False
    bank[target] = entry if item_meta(entry) else (banked_id, have + count)
    from_inv[slot] = None
    return True


def _on_worn_slot_op(session, server, equip_ctx, wearpos, op):
    """[rsmod BankInvScript.wornOp]

    Op1 removes to the backpack and Op10 examines — both of which
    combat_equipment_ops.handle_worn_click already does for the
    equipment tab, including the worn-op bus dispatch.  Op2 is the
    bank-only one: straight from the worn slot into the bank.
    """
    worn = get_inv(session, INV_WORN)
    entry = worn[wearpos] if 0 <= wearpos < worn.size else None
    if entry is None:
        return

    if op == 2:                       # Deposit
        if not _deposit_one(session, server, worn, wearpos):
            return
        inv_send(session, get_inv(session, INV_BANK))
        inv_send(session, worn)
        if equip_ctx is not None:
            # rsmod fires notifyWornUnequip; ours is the one call that
            # covers appearance, bonuses, combat tab and autocast.
            from api.inv_plugin.combat_equipment_ops import (
                after_equipment_change)
            after_equipment_change(equip_ctx, session)
        _send_worn_bonuses(session, equip_ctx)
        _refresh_side_ops(session, server)
        return

    if equip_ctx is None:
        logger.warning(f"[{session.username}] bank worn op {op}: no "
                       f"EquipCtx")
        return
    from api.inv_plugin.combat_equipment_ops import handle_worn_click
    handle_worn_click(equip_ctx, session, wearpos, op)
    if op != _OP_EXAMINE_SIDE:
        _send_worn_bonuses(session, equip_ctx)
        _refresh_side_ops(session, server)


def _on_side_worn_op(session, server, equip_ctx, op, sub):
    """[rsmod BankInvScript.wornInvOp] — the backpack grid while the
    worn view is showing.  Op1 equips, Op9 deposits, Op10 examines.

    Note the ops differ from bankside:items, where Op1 is unused and
    the deposit ops run 2..8.  Same container, different panel.
    """
    backpack = _get_inv(session)
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, backpack, sub)
        return
    entry = backpack[sub] if 0 <= sub < backpack.size else None
    if entry is None:
        inv_send(session, backpack)
        return

    if op == 9:                       # Deposit
        deposit(session, server, sub, entry[1])
        _send_worn_bonuses(session, equip_ctx)
        return

    if op == 1:                       # Wear
        if equip_ctx is None:
            logger.warning(f"[{session.username}] bank worn wear: no "
                           f"EquipCtx")
            return
        from api.inv_plugin.combat_equipment_ops import equip_from_inv
        equip_from_inv(equip_ctx, session, sub)
        # rsmod re-runs both only when the equip replaced something;
        # running them unconditionally costs one varp compare each.
        _refresh_side_ops(session, server)
        _send_worn_bonuses(session, equip_ctx)
        return

    logger.info(f"[{session.username}] bank: unhandled worn-side op "
                f"{op} sub={sub}")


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
    # Same trap as CS2 3413 in _tutorial_show_page and %if1..%if4 in
    # open_group_storage.  Any varp an onload hook reads has to be on
    # the wire before IF_OPENSUB.
    _set_view(session, VIEW_ITEMS)
    _flush_varps(session)
    # transparency -2, NOT the -1 default — see the module docstring.
    if_open_main_side_pair(session, IFACE_BANKMAIN, IFACE_BANKSIDE,
                           colour=-1, transparency=-2)
    _grant_bank_events(session, bank, backpack)
    _send_capacity(session)
    _refresh_side_ops(session, server)
    # rsmod queues this a tick after opening (BankOpenScript.kt:82,
    # queue(bank_compress, 1)) to escape the interface-open protected
    # access; nothing here needs that, so it runs inline — before the
    # transmit, so the client draws the repaired state.
    _compress_bank(session, bank)
    # The worn panel starts hidden and the view toggle is entirely
    # client-side, so there is no event telling us it opened — the
    # texts have to be right before it can be shown.
    combat = getattr(server, "combat_system", None)
    _send_worn_bonuses(session, getattr(combat, "equip_ctx", None)
                       if combat else None)
    inv_send(session, bank)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info(f"[{session.username}] bank opened "
                f"({bank.occupied_space()}/{bank.size} used)")


# rsmod ClientScripts.mesLayerClose: runClientScript(101, layerMode).
# The clientscript is mode-guarded —
#   if (%meslayermode = $int | %meslayermode <= 0 | $int <= 0)
# — so asking for 11 closes the item search and leaves a count dialog
# (mode 7) alone.  A pending Deposit-X cannot be eaten by this.
CS2_MESLAYER_CLOSE = refs.client_scripts.meslayer_close
MESLAYER_MODE_OBJSEARCH = 11


def _on_bank_close(session):
    """[rsmod BankOpenScript.onBankClose, BankOpenScript.kt:76-83]

    The item-search input is a mes-layer the BANK opened, so it goes
    when the bank does — closing the interface out from under it would
    otherwise strand it in the chatbox.

    stopInvTransmit first, then mesLayerClose — rsmod's order
    (BankOpenScript.kt:77-78).  The client drops its cached bank on
    the stop; open_bank's inv_send resends it in full.

    rsmod also queues the compress pass here; _compress_bank runs on
    open instead, which covers the same ground one tick later.
    """
    inv_send_stop(session, get_inv(session, INV_BANK))
    run_client_script(session, CS2_MESLAYER_CLOSE,
                      MESLAYER_MODE_OBJSEARCH)
    # Esc during the tutorial closes bankmain out from under the
    # overlay and publishes if_close, but nothing resumes the
    # pausebutton — so the page counter would stay live and a later
    # stray Op1 on 664:31 would redraw an overlay whose parent is
    # gone.  Dropping the state is the whole fix; the two clear CS2s
    # are pointless once bankmain has closed.
    #
    # This does NOT fire on the tutorial's own transitions:
    # close_modals sends IF_CLOSESUB and publishes nothing, so only a
    # client-sent CLOSE_MODAL reaches here.
    session.bank_tutorial_page = None


def _open_lock_panel(session, target):
    """Open bank_side_locks (906) over `target`.  No rsmod equivalent.

    Same choreography as ui_api.confirm_overlay, because it is the
    same client helper — popupoverlay's [clientscript,script4212] and
    [clientscript,bank_side_locks_init] both call ~script4206(clamp,
    fader, window, 0, $component).  Overlay sub on the popup
    component, then the init CS2 with that component packed as its one
    argument; ~script612 wires if_setonsubchange and
    if_setondialogabort on it, which is what dismisses the panel when
    the bank closes underneath it.

    Both close paths end in resume_countdialog — Done via
    [proc,script614]:9, click-outside via [clientscript,script4207]:19
    — so the reply lands on RESUME_P_COUNTDIALOG like a confirm
    overlay's cancel.  The int is always 0 here, so there is no answer
    to read.

    This borrows session.pending_count_input, so opening the panel
    discards a pending Withdraw-X exactly as a second count dialog
    would.  Same trade ui_api.confirm_overlay documents.
    """
    def _resume(_count, _s=session, _t=target):
        if_close_sub(_s, _t, "bank_side_locks")

    session.pending_count_input = _resume
    if_open_overlay(session, IFACE_BANK_SIDE_LOCKS, target)
    run_client_script(session, CS2_BANK_SIDE_LOCKS_INIT,
                      pack_combined(*target))
    # After the init CS2, which cc_creates the cells this addresses.
    if_set_events(session, COMP_LOCKS_SLOTS,
                  0, BANK_LOCK_SLOTS - 1, _ops(1))


def _on_locks_button(session, op, target):
    """Op1 on bankmain:locks (12:141) or bank_depositbox:lock_menu
    (192:34).  Both are events=6 layers whose op text [proc,script1272]
    sets at runtime, so neither needs a grant, and the client's own
    onop is opsound(event_op, 6) — a sound and nothing else.
    """
    if op != 1:
        logger.info(f"[{session.username}] locks button: unhandled "
                    f"op {op}")
        return
    _open_lock_panel(session, target)


def _locking_active(session):
    """[proc,script7795] — whether op 10 reads Lock-slot or Examine.

        %bank_side_slot_ignoreinvlocks = 0 & %bank_side_slot_showop = 1

    Both varbits are client-owned and mirrored by
    _on_locks_panel_toggle, so this is a local read.  It is false
    after VARP_RESET, which is why op 10 says Examine on a fresh
    login until the player turns extra options on.
    """
    return (session.varps.get_varbit(VARBIT_LOCKS_IGNORE) == 0
            and session.varps.get_varbit(VARBIT_LOCKS_SHOWOP) == 1)


def _on_locks_panel_toggle(session, varbit, op):
    """Op1 on 906:10 ignorelocks / 906:11 extraoptions.

    Client-owned mirror, same shape as _on_setting_toggle: clientscripts
    7788 and 7791 have already flipped the varbit and relabelled the
    button, so this only echoes it back to keep the server's gate
    correct and to persist it into the save file.

    The showop guard is [clientscript,bank_side_locks_extraoptions_op]'s
    own — it flips showop only `if (%bank_side_slot_ignoreinvlocks =
    0)`.  Without it the mirror inverts a bit the client left alone.
    ignorelocks itself (7788) is unguarded.
    """
    if op != 1:
        return
    if (varbit == VARBIT_LOCKS_SHOWOP
            and session.varps.get_varbit(VARBIT_LOCKS_IGNORE) != 0):
        return
    current = session.varps.get_varbit(varbit)
    session.varps.set_varbit(varbit, 0 if current else 1)


def _toggle_slot_lock(session, slot):
    """Flip bit `slot` of varp 4611.
    [clientscript,bank_side_locks_opslot] does the same client-side.

    The range guard is load-bearing, not defensive: bits 28-31 of this
    varp are ignoreinvlocks and showop, so an out-of-range slot would
    silently turn the lock feature itself on or off rather than raise.
    """
    if not 0 <= slot < BANK_LOCK_SLOTS:
        logger.warning(f"[{session.username}] lock toggle: slot "
                       f"{slot} outside 0..{BANK_LOCK_SLOTS - 1}")
        return
    pv = session.varps
    pv.set_varp(VARP_BANK_LOCKED_SLOTS,
                pv.get_varp(VARP_BANK_LOCKED_SLOTS) ^ (1 << slot))


def _on_locks_grid_click(session, op, sub):
    """Op1 on a cell of 906:8.
    [clientscript,bank_side_locks_opslot], which has already flipped
    the bit client-side — this keeps our copy level with it.

    The ignoreinvlocks gate is that clientscript's own:
        if (%bank_side_slot_ignoreinvlocks = 0) { ...flip... }
    Skipping it here would flip a bit the client left alone, and the
    two copies would disagree from then on.
    """
    if op != 1:
        return
    if session.varps.get_varbit(VARBIT_LOCKS_IGNORE) != 0:
        return
    _toggle_slot_lock(session, sub)


def _slot_locked(session, inv, slot):
    """Whether bulk deposit should skip this slot.
    [proc,bank_side_locked_slot] + [proc,script7794]

    script7794 returns false for any inv but 93, so locking is a
    backpack-only rule — the worn deposit and the bank grid are
    untouched by it.
    """
    if inv.inv_id != INV_INVENTORY:
        return False
    if session.varps.get_varbit(VARBIT_LOCKS_IGNORE) != 0:
        return False
    locked = session.varps.get_varp(VARP_BANK_LOCKED_SLOTS)
    return bool(locked & (1 << slot)) if 0 <= slot < BANK_LOCK_SLOTS \
        else False


def _on_search_toggle(session, op):
    """[clientscript,bankmain_search_toggle]

    Everything the search does is client-side — ~meslayer_mode11 opens
    the input, bankmain_build applies the filter, and both the string
    and the mode are varcs the server cannot see.  One line of that
    script is ours:

        %bank_currenttab = 0;

    It sits ABOVE the open/close branch, so toggling search either way
    drops the view to "view all".  _bank_place reads the mirrored
    varbit to choose a deposit's tab, so without this the server keeps
    filling a tab the player has stopped looking at.

    The bank-tags refusal returns before that line, so a refused
    toggle must not reset the tab.  We never reach it —
    %banktags_active_tag is a varc, bank tags are unimplemented, and
    it reads -1 — but the ordering is the client's and is kept rather
    than flattened.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)


def _on_tab_op(session, server, op, sub):
    """[rsmod BankInvScript.selectTab]

    [proc,bankmain_tabicon] creates the icons at calc($tab + 9 + 1),
    so the tab number is comsub - TAB_MAIN: sub 10 is the main icon
    (tab 0) and subs 11..19 are tabs 1..9.  rsmod computes the same
    thing as `comsub - other_tabs.first` with a null-to-Main fallback.

    Op 1 only.  [clientscript,bankmain_switchtab] returns immediately
    unless op is 1, and has ALREADY written %bank_currenttab and
    rebuilt the panel.  This mirrors it — but unlike the note toggle,
    the value is carried by the click rather than flipped blind, so
    the two cannot drift.
    """
    tab = sub - TAB_MAIN
    if not TAB_ALL <= tab <= TAB_LAST:
        return

    bank = get_inv(session, INV_BANK)

    if op == 7:                       # Remove placeholders
        # rsmod selectTab routes Op7 for the main icon and the
        # numbered tabs alike, so this sits above the empty-tab guard
        # — the main tab is never "empty" in the guard's sense.
        if not _remove_tab_placeholders(session, server, bank, tab):
            mes(session, "You don't have any placeholders to release.")
            return
        inv_send(session, bank)
        return

    if tab == TAB_ALL:
        if op == 1:
            session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)
        return

    if op == 6:                       # Collapse tab
        if _tab_size(session, tab) == 0:
            return
        _collapse_tab(session, bank, tab)
        inv_send(session, bank)
        return

    if op != 1:
        logger.info(f"[{session.username}] bank: unhandled tab op "
                    f"{op} on tab {tab}")
        return

    if tab != TAB_ALL and _tab_size(session, tab) == 0:
        # rsmod's guard.  Not reachable from the rev-239 client: an
        # empty tab is drawn as the "New tab" slot, whose op1 is bound
        # to opsound and never reaches us.
        mes(session, "To create a new tab, drag items from your bank "
                     "onto this tab.")
        return
    session.varps.set_varbit(VARBIT_CURRENT_TAB, tab)


def _drop_index(bank, from_slot, target, target_empty):
    """Where the dragged obj ends up, as a post-removal index.
    [rsmod dragMainInvExtendedSlot's intoSlotOffset + the empty-target
    swap/leftShift branch]

    rsmod runs two branches — shiftInsert when the target holds
    something, swap plus leftShift when it does not.  Against a dense
    list both are pop-then-insert; they differ only in that removing
    a lower slot first shifts an empty higher target down by one.
    """
    if target_empty and from_slot < target:
        return target - 1
    return target


def _on_drag_to_tab(session, server, sel_sub, tgt_sub, sel_obj):
    """[rsmod BankInvScript.dragIntoTab -> dragMainInvExtendedSlot]

    The only way to create a tab.  [proc,bankmain_tabicon] binds
    cc_setondragcomplete on every icon including the "New tab" slot,
    whose op1 is a bare opsound — so a click cannot do this.

    rsmod (BankInvScript.kt:608-657):

        intoSlots  = intoTab.slotRange
        emptySlot  = first gap in intoSlots            (normally none)
        intoSlot   = emptySlot ?: intoSlots.last
        offset     = 1 if emptySlot is null and fromSlot > intoSlot
        targetSlot = intoSlot + offset
        ... move ...
        fromTab.decreaseSize()
        if emptySlot is null: intoTab.increaseSize()

    An empty tab has an empty range, so intoSlots.last is one BELOW
    its start — with the offset that resolves to the tab's first slot,
    which is exactly where a new tab begins.
    """
    bank = get_inv(session, INV_BANK)
    if not 0 <= sel_sub < bank.size:
        return
    entry = bank[sel_sub]
    if entry is None:
        logger.info(f"[{session.username}] tab drop rejected: "
                    f"slot {sel_sub} is empty")
        inv_send(session, bank)          # rsmod resendSlot — resync
        return

    into_tab = tgt_sub - TAB_MAIN
    if not TAB_ALL <= into_tab <= TAB_LAST:
        return
    if not _move_slot_to_tab(session, bank, sel_sub, into_tab):
        inv_send(session, bank)
        return
    inv_send(session, bank)
    logger.info(f"[{session.username}] bank drag: slot {sel_sub} "
                f"-> tab {into_tab}")


def _move_slot_to_tab(session, bank, sel_sub, into_tab):
    """Move one slot into another tab.
    [rsmod BankInvScript.dragMainInvExtendedSlot]

    Reached two ways — a drop on a tab icon (12:10) and a drop on a
    tab's extended slot (12:12, subs lastIndex+19..+28).  rsmod routes
    both here for the same reason.

    False when the move is refused, so the caller can resync.
    """
    from_tab = _tab_of_slot(session, bank, sel_sub)
    if from_tab == into_tab:
        return False

    start, end = _tab_range(session, bank, into_tab)
    empty_slot = next((i for i in range(start, end)
                       if bank[i] is None), None)
    into_slot = empty_slot if empty_slot is not None else end - 1
    offset = 1 if (empty_slot is None and sel_sub > into_slot) else 0
    target = into_slot + offset
    if not 0 <= target < bank.size:
        inv_send(session, bank)
        return

    dest = _drop_index(bank, sel_sub, target, bank[target] is None)
    moved = bank[sel_sub]
    if sel_sub < dest:
        for i in range(sel_sub, dest):
            bank[i] = bank[i + 1]
    else:
        for i in range(sel_sub, dest, -1):
            bank[i] = bank[i - 1]
    bank[dest] = moved

    if from_tab != TAB_ALL:
        _set_tab_size(session, from_tab, _tab_size(session, from_tab) - 1)
    if empty_slot is None and into_tab != TAB_ALL:
        _set_tab_size(session, into_tab, _tab_size(session, into_tab) + 1)

    if from_tab != TAB_ALL and _tab_size(session, from_tab) == 0:
        _compact_empty_tabs(session, from_tab)
    return True


def _on_drag_tab(session, server, sel_sub, tgt_sub):
    """Reorder tabs by dragging one icon onto another.
    [rsmod BankInvScript.dragTab]

    Both ends are on 12:10, whose DragTarget grant already exists.
    [clientscript,bankmain_dragtab_graphic] and its _text twin only
    flash the icon; the move is ours.  Their guards are reproduced
    below — the client refuses the drag when either end resolves to
    tab 0 or is absent from the used-tab bitmask, so the server that
    accepted it anyway would disagree with what the player saw:

        $int6 = calc($int1 - (9 + 1));
        $int7 = calc($int3 - (9 + 1));
        if ($int6 = 0 | $int7 = 0 | testbit($int4, $int6) = ^false
                                  | testbit($int4, $int7) = ^false) {
            return;
        }

    `testbit(bitmask, n)` is the client's "tab n holds something",
    which is _tab_size(n) > 0 here.
    """
    from_tab = sel_sub - TAB_MAIN
    into_tab = tgt_sub - TAB_MAIN
    if not (1 <= from_tab <= TAB_LAST and 1 <= into_tab <= TAB_LAST):
        return                        # main icon, or off the row
    if from_tab == into_tab:
        return
    if _tab_size(session, from_tab) == 0 or _tab_size(session, into_tab) == 0:
        return

    bank = get_inv(session, INV_BANK)
    _reorder_tabs(session, bank, from_tab, into_tab)
    inv_send(session, bank)
    logger.info(f"[{session.username}] bank: tab {from_tab} moved to "
                f"position {into_tab}")


def _on_swap_insert_toggle(session, op):
    """[rsmod BankSettingsScript.kt:35-36 rearrange_mode_swap/_insert]

    rsmod has two components, one per mode.  Rev 239 merged them into
    the single 12:23 toggle, so the server flips rather than assigning
    — the note-toggle shape, with the same in-step argument.

    [clientscript,bankmain_swapinsert_op] has already written the
    varbit and [proc,bankmain_swapinsert] has already relabelled the
    button.  The .if3's `onop=bankmain_depositall(...)` never runs:
    bankmain_swapinsert rebinds the op at load, and depositall only
    flashes the graphic.
    """
    if op != 1:
        return
    current = session.varps.get_varbit(VARBIT_INSERT_MODE)
    session.varps.set_varbit(VARBIT_INSERT_MODE, 0 if current else 1)


def _on_drag_main_grid(session, server, sel_sub, tgt_sub, sel_obj):
    """Reorder inside the bank grid.
    [rsmod dragMainInv; rev-239 [clientscript,bankmain_reorder]]

    The client's rules, in its order:

      * a drop on an extended tab slot is a tab move, not a reorder
      * both slots must be in the SAME tab, or the drag is refused —
        the client will not draw a cross-tab reorder, so neither will
        we.  rsmod does allow it; rev 239 governs.
      * swap when insert mode is off, when the slots are adjacent, or
        when the target is empty and in the main tab
      * otherwise an insert onto an empty slot is refused
      * otherwise shift the range and land on the target

    _on_group_drag_grid is NOT this function with the tabs removed.
    [clientscript,shared_bank_reorder] puts target-empty inside its
    swap condition unconditionally, so 724 has no "insert onto empty is
    refused" branch — the qualifier bankmain applies is `in the main
    tab`, and 724 has no tabs to apply it with.
    """
    bank = get_inv(session, INV_BANK)

    ext_first = bank.size - 1 + EXT_TAB_OFFSET_FIRST
    ext_last = bank.size - 1 + EXT_TAB_OFFSET_LAST
    if ext_first <= tgt_sub <= ext_last:
        into_tab = tgt_sub - ext_first
        if not 0 <= sel_sub < bank.size or bank[sel_sub] is None:
            inv_send(session, bank)
            return
        if not _move_slot_to_tab(session, bank, sel_sub, into_tab):
            inv_send(session, bank)      # rsmod resendSlot
            return
        inv_send(session, bank)
        logger.info(f"[{session.username}] bank drag: slot {sel_sub} "
                    f"-> tab {into_tab} (extended slot {tgt_sub})")
        return

    if not (0 <= sel_sub < bank.size and 0 <= tgt_sub < bank.size):
        return
    if sel_sub == tgt_sub:
        return
    # NO obj verification.  _handle_if_buttond skips it for this
    # packet by design — the server re-reads the slot below and never
    # acts on the client's claim, so the only thing the check can do
    # is reject a drag that was fine.
    entry = bank[sel_sub]
    if entry is None:
        logger.info(f"[{session.username}] bank drag rejected: "
                    f"slot {sel_sub} is empty")
        inv_send(session, bank)
        return

    into_tab = _tab_of_slot(session, bank, tgt_sub)
    from_tab = _tab_of_slot(session, bank, sel_sub)
    if from_tab != into_tab:
        # [clientscript,bankmain_reorder] refuses this too.
        logger.info(f"[{session.username}] bank drag rejected: "
                    f"slot {sel_sub} is tab {from_tab}, slot "
                    f"{tgt_sub} is tab {into_tab}")
        inv_send(session, bank)
        return

    target = bank[tgt_sub]
    insert = bool(session.varps.get_varbit(VARBIT_INSERT_MODE))
    adjacent = abs(tgt_sub - sel_sub) == 1

    if not insert or adjacent or (target is None
                                  and into_tab == TAB_ALL):
        bank[sel_sub], bank[tgt_sub] = bank[tgt_sub], bank[sel_sub]
    elif target is None:
        # An insert has nothing to shift against.
        logger.info(f"[{session.username}] bank drag rejected: insert "
                    f"onto empty slot {tgt_sub}")
        inv_send(session, bank)
        return
    else:
        moved = bank[sel_sub]
        if sel_sub < tgt_sub:
            for i in range(sel_sub, tgt_sub):
                bank[i] = bank[i + 1]
        else:
            for i in range(sel_sub, tgt_sub, -1):
                bank[i] = bank[i - 1]
        bank[tgt_sub] = moved

    inv_send(session, bank)


def _on_drag_side_grid(session, server, sel_sub, tgt_sub, sel_obj):
    """Reorder the backpack inside the bank.
    [rsmod dragSideInv -> invMoveToSlot, which is invSwap]

    A plain swap — [clientscript,bankside_reorder] draws the two slots
    exchanged and has no %bank_insertmode branch anywhere in it, so
    the toggle does not reach this grid.

    rsmod re-runs setBanksideExtraOps afterwards; the per-slot masks
    are indexed by slot, so a swap invalidates them.
    """
    backpack = _get_inv(session)
    if not (0 <= sel_sub < backpack.size
            and 0 <= tgt_sub < backpack.size):
        return
    if sel_sub == tgt_sub:
        return
    entry = backpack[sel_sub]
    if entry is None:
        logger.info(f"[{session.username}] bankside drag rejected: "
                    f"slot {sel_sub} is empty")
        inv_send(session, backpack)
        return

    backpack[sel_sub], backpack[tgt_sub] = (backpack[tgt_sub],
                                            backpack[sel_sub])
    inv_send(session, backpack)
    _refresh_side_ops(session, server)


def _box_leftclick_qty(session):
    """op1's quantity, which is whatever the mode promoted there.

    Mode 0 never sets op1 at all — [proc,bank_depositbox_drawslot]'s
    default case starts at op2 — so a left-click arrives as op2 and
    this is unreachable for it.  It still answers 1, so a client that
    does send op1 in mode 0 deposits one rather than nothing.
    """
    mode = session.varps.get_varbit(VARBIT_BOX_MODE)
    if mode == 1:
        return 5
    if mode == 4:
        return 10
    if mode == 2:
        return _ALL
    if mode == BOX_MODE_X:
        return max(1, session.varps.get_varp(VARP_BOX_REQUESTED))
    return 1


def _box_prompted_deposit(session, server, slot, amount):
    """Resume of the deposit box's Deposit-X dialog.

    The quantity is stored on VARP 1794, not a varbit — the deposit
    box keeps its own, separate from the bank's
    bank_requestedquantity.
    """
    amount = max(0, int(amount))
    session.varps.set_varp(VARP_BOX_REQUESTED, amount)
    if amount > 0:
        deposit(session, server, slot, amount)


def _on_box_grid_op(session, server, equip_ctx, op, sub):
    """[proc,bank_depositbox_drawslot] — the deposit box's own ops.

    NOT bankside's numbering: op2..op6 are the fixed quantities, op9
    is the same extra op the bankside shows, and op10 is Examine
    (Lock-slot once deliverable 9 lands).  Deposits go through
    deposit() unchanged, so they land in the selected bank tab —
    rsmod's invDeposit reads selectedTab whatever interface asked.
    """
    if op == BOX_OP_EXAMINE:
        # [proc,bank_depositbox_drawslot] gates on the same ~script7795
        # as bankside, so both grids gain locking together.
        if _locking_active(session):
            _toggle_slot_lock(session, sub)
            return
        _examine(session, server, _get_inv(session), sub)
        return
    if op == BOX_OP_EXTRA:
        _on_side_extra_op(session, server, equip_ctx, sub)
        return
    if op == BOX_OP_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server, _slot=sub:
                         _box_prompted_deposit(_s, _sv, _slot, n))
        return
    if op == BOX_OP_ALL:
        deposit(session, server, sub, _ALL)
        return
    if op == 1:
        deposit(session, server, sub, _box_leftclick_qty(session))
        return
    count = _BOX_FIXED.get(op)
    if count is None:
        logger.info(f"[{session.username}] deposit box: unhandled op "
                    f"{op} sub={sub}")
        return
    deposit(session, server, sub, count)


def _on_box_quantity(session, mode, op):
    """The five quantity buttons.  Same shape as the bank's — the
    client owns %depositbox_mode and the value is named by whichever
    component was clicked, so there is no drift.

    Unlike the bank's X button this one does not prompt: the mode is
    set here and the amount comes from the grid's Deposit-X op.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_BOX_MODE, mode)


def open_deposit_box(session, server):
    """Open interface 192 over the same inv 95.

    The extra op on the grid is [proc,bankside_extraop], the same one
    the bankside uses, reading varps 261-264 — which is why
    _refresh_side_ops runs here too.  bank_depositbox_init's
    vartransmit list names if1..if4, so a mask change rebuilds the
    panel on its own.
    """
    bank = get_inv(session, INV_BANK)
    backpack = _get_inv(session)
    if_open_main_modal(session, IFACE_DEPOSITBOX)
    if_set_events(session, COMP_BOX_INVENTORY,
                  0, backpack.size - 1,
                  _ops(1, 2, 3, 4, 5, 6, 9, 10)
                  | IfEvent.Depth1 | IfEvent.DragTarget)
    _refresh_side_ops(session, server)
    inv_send(session, backpack)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info(f"[{session.username}] deposit box opened "
                f"({bank.occupied_space()}/{bank.size} banked)")


def _on_deposit_box_loc(session, server, info):
    """Loc op filter.

    Sixty locs carry an op whose text is exactly "Deposit" and most
    are not deposit boxes, so the op text alone is not enough — unlike
    "Bank", where it is.  dump.loc's category_276 is the deposit-box
    category and separates them cleanly, the same way category_684
    identifies bank booths.
    """
    defn = info.get("defn") if info else None
    if defn is None or defn.category != LOC_CATEGORY_DEPOSITBOX:
        return
    open_deposit_box(session, server)


def _on_incinerate(session, server, op, sub):
    """[rsmod BankInvScript.incinerate]

    The comsub is the bank slot plus one — [proc,script1317] builds
    the confirmation with hidden filler rectangles from sub 1 to sub
    `slot` precisely so the item's own subcomponent lands there.  This
    is the only component in the bank where comsub is not the slot.

    rsmod also verifies the clicked obj against the slot.  The obj
    does not reach here — _handle_if_button forwards op and sub only —
    and the server reads the slot itself, so nothing is taken on
    trust either way.

    The placeholder guard is rsmod's.  [proc,script1317] refuses to
    open the confirmation for one, with its own message, so this only
    matters if a click arrives that the client did not draw.
    """
    if op != 1:
        return
    bank = get_inv(session, INV_BANK)
    slot = sub - INCINERATOR_SUB_OFFSET
    entry = bank[slot] if 0 <= slot < bank.size else None
    if entry is None:
        inv_send(session, bank)          # rsmod resendSlot
        return
    if _is_placeholder(server, entry[0]):
        return

    bank[slot] = None
    _bank_slot_freed(session, bank, slot)
    inv_send(session, bank)
    logger.info(f"[{session.username}] incinerated {entry[1]} x obj "
                f"{entry[0]} from bank slot {slot}")


# ── storage popup tab ─────────────────────────────────────────────

# _flush_varps: canonical body lives in api/player_output/output.py —
# the "kept local" rationale died when batch 1 (move #3b) made
# output._flush_varps THE shared name. Only _tutorial_show_page and
# _end_bank_tutorial call it.
from api.player_output.output import _flush_varps


def _on_popup_tab_toggle(session, value, op):
    """Op1 on 12:52 popup_button_out / 12:124 popup_button_in.

    [clientscript,script9220] has already written %bank_popuptab_open
    and re-hidden the three components; it takes the value as a bound
    argument, 1 from popup_button_out and 0 from popup_button_in.
    This mirrors the write.

    The mirror matters more here than for the other client-owned bits.
    bank_popuptab_open shares varp bank_extratab with bank_tab_9 and
    bank_setting_forget_popup, and flush_changed sends the whole
    32-bit varp — so without a mirror the next tab-9 resize sends
    bits 20-22 as zero and collapses the popup tab under the player.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_POPUP_TAB_OPEN, value)


def _on_gim_storage(session, server, op):
    """Op1 on 12:125 gim_storage, and op2 on 12:52.

    [proc,script5300] sets the op text and binds NO if_setonop, so
    this op is entirely server-side.  It only exists on a group
    ironman: script5300 clears the ops and script9219 if_sethides the
    component unless ~is_group_iron, which is %ironman in (4, 5, 6).

    rsmod implements no group storage, so the rev-239 CS2 is the only
    source — see bank_group_storage_a_v1.md for the derivation.
    close_modals first because open_group_storage opens into the same
    two modal slots bankmain and bankside occupy.
    """
    if op != 1:
        return
    if session.varps.get_varbit(VARBIT_IRONMAN) not in _GROUP_IRONMAN_MODES:
        return
    close_modals(session)
    open_group_storage(session, server)


def _select_potionstore(session):
    """[clientscript,bankmain_switchtab]'s tab-15 branch, mirrored:

        if (%bank_currenttab = 15 & $int14 = 15) {
            $int14 = %potionstore_previous_tab;
        }
        ...
        if ($int14 = 15) { %potionstore_previous_tab = %bank_currenttab; }
        %bank_currenttab = $int14;

    Keeping the server's copy of bank_currenttab in step is not
    cosmetic.  It lives on varp bankcert bits 4-7 alongside
    bank_withdrawnotes, and flush_changed resends the whole varp — so
    a stale copy drags the client back out of the potion store the
    next time the note toggle flips.

    Placement is unaffected: _current_tab still folds 15 to TAB_ALL,
    which is deliberate.  The potion store's CONTENTS are ~120
    potionstore_* varbits driven by if_setonvartransmit on 12:58 and
    are not implemented — this is the tab plumbing only.
    """
    current = session.varps.get_varbit(VARBIT_CURRENT_TAB)
    if current == TAB_POTIONSTORE:
        prev = session.varps.get_varbit(VARBIT_POTIONSTORE_PREV_TAB)
        session.varps.set_varbit(
            VARBIT_CURRENT_TAB,
            prev if TAB_ALL <= prev <= TAB_LAST else TAB_ALL)
        return
    session.varps.set_varbit(VARBIT_POTIONSTORE_PREV_TAB, current)
    session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_POTIONSTORE)


def _on_potionstore_button(session, op):
    """Op1 on 12:126 potionstore_button, and op3 on 12:52.

    THE TWO PATHS ARE NOT THE SAME and it is worth being explicit:

      12:126  [clientscript,bankmain_init] binds its onop to
              bankmain_switchtab(..., event_op, 15, ...), so the
              client has ALREADY switched.  The component still
              carries events=2, the click arrives here too, and the
              write below is a mirror that changes nothing.

      12:52 op3  script9220 returns unless event_op = 1, so the client
              did NOT switch.  Here the server's write IS the switch —
              bankmain_init registers
              if_setonvartransmit("bankmain_build(...){..., bankcert,
              ...}", $items), so flushing bankcert rebuilds the grid.

    UNVERIFIED: the cache proves op3 reaches the server and that no
    clientscript consumes it.  It does not prove live treats it as
    "switch to the potion store" rather than as a dead entry.  rsmod
    implements neither.  See the open question at the end of this
    patch.
    """
    if op != 1:
        return
    if session.varps.get_varbit(VARBIT_POTIONSTORE_UNLOCKED) != 1:
        # [proc,potionstore_button_init] hides the button and clears
        # its op when the reward is locked, so this should be
        # unreachable.  Logged rather than silently mirrored.
        logger.info(f"[{session.username}] bank: potion store click "
                    f"with mm_potion_storage_unlocked = 0")
        return
    _select_potionstore(session)


def _on_popup_out_op(session, op):
    """12:52 popup_button_out — events=14, so ops 1-3 all arrive.

    [proc,script9219] labels them "Open storage tab", "Group Storage"
    and "Potion Storage", and binds script9220, which returns unless
    event_op = 1.  So op1 mirrors a client action and ops 2-3 are the
    whole action.
    """
    if op == 1:
        _on_popup_tab_toggle(session, 1, op)
    elif op == OP_POPUP_GIM:
        _on_gim_storage(session, 1)
    elif op == OP_POPUP_POTIONSTORE:
        _on_potionstore_button(session, 1)
    else:
        logger.info(f"[{session.username}] bank: unhandled popup tab "
                    f"op {op}")


# ── bank tutorial ─────────────────────────────────────────────────

def _open_bank_no_events(session):
    """[rsmod Player.openBankWithoutEvents]

    rsmod sets disableIfEvents around ifOpenMainSidePair; here the
    grants are an explicit call in open_bank, so "without events" is
    just the pair on its own.  Same (-1, -2) as open_bank — see the
    module docstring for why the transparency is not cosmetic.

    Re-opening is what makes the bank inert for the tutorial's
    duration: IF_OPENSUB reinitialises the interface and drops the
    previous open's IF_SETEVENTS grants.
    """
    if_open_main_side_pair(session, IFACE_BANKMAIN, IFACE_BANKSIDE,
                           colour=-1, transparency=-2)


def _tutorial_show_page(session, index):
    """[rsmod BankTutorialScript.showPage]"""
    (text, off_x, off_y, off_h, off_w,
     pos_h, pos_v, hide_box) = _TUTORIAL_PAGES[index]
    session.bank_tutorial_page = index
    session.varps.set_varbit(VARBIT_HINT_STEP, index)

    # THE FLUSH IS LOAD-BEARING.  set_varbit only marks the varp dirty
    # (varbits.py:199-201); the send is a tick away
    # (player_main_process.py:46) or, on a button click, AFTER the
    # handler returns (player_input_process.py:265-268) — while
    # run_client_script writes straight to the socket via _send_now.
    # Without this, the client runs 3413 against the PREVIOUS page's
    # numbers, and BOTH consumers are wrong: [proc,highlight_textbox]
    # draws "n/N" from %hnt_hint_step and %hnt_hint_max_step, and
    # [clientscript,highlight_textbox] reads the same two to choose
    # Continue vs Finish and to grey Previous on page 0.
    _flush_varps(session)

    run_client_script(session, CS2_HIGHLIGHT_SCREEN,
                      pack_combined(*COMP_BANK_HIGHLIGHT),
                      off_x, off_y, off_h, off_w, pos_h, pos_v,
                      TUTORIAL_TRANSPARENCY, hide_box)
    # rsmod's colour = -1 and showCom29 = true.  The third argument is
    # isLastPage, which [clientscript,highlight_textbox] passes on as
    # ~highlight_button's $boolean — it is what makes Finish resume the
    # pausebutton instead of sending another Op1.  The fourth shows
    # screenhighlight:close (664:29), the X.
    run_client_script(session, CS2_HIGHLIGHT_TEXTBOX, text, -1,
                      1 if index == len(_TUTORIAL_PAGES) - 1 else 0,
                      1, pack_combined(*COMP_BANK_HIGHLIGHT))


def _start_bank_tutorial(session, server, op):
    """Op1 on 12:4 bank_tut.
    [rsmod BankTutorialScript.selectTutorial + begin]

    Order is rsmod's exactly: noclick, overlay, page-button grants,
    highlight_start, page 0, pausebutton grant.  The two page-button
    grants land before [proc,highlight_button] has cc_created sub 9 —
    that is fine and is what rsmod does, because IF_SETEVENTS stores a
    range against the component rather than against existing children.

    rsmod's begin() ends in pauseButton(), a suspension.  There are no
    coroutines here, so the tail (ifClose + openBank) moves into
    _end_bank_tutorial, which the RESUME_PAUSEBUTTON handler calls.
    """
    if op != 1:
        return
    if getattr(session, "bank_tutorial_page", None) is not None:
        return

    close_modals(session)
    _open_bank_no_events(session)
    session.bank_tutorial_page = 0
    session.varps.set_varbit(VARBIT_HINT_MAX_STEP, len(_TUTORIAL_PAGES))

    run_client_script(session, CS2_HIGHLIGHT_NOCLICK,
                      pack_combined(*COMP_SIDE_HIGHLIGHT))
    if_open_overlay(session, IFACE_SCREENHIGHLIGHT, COMP_BANK_HIGHLIGHT)
    for _comp in (COMP_HIGHLIGHT_NEXT, COMP_HIGHLIGHT_PREV):
        if_set_events(session, _comp, HIGHLIGHT_BUTTON_SUB,
                      HIGHLIGHT_BUTTON_SUB, _ops(1))
    run_client_script(session, CS2_HIGHLIGHT_START,
                      pack_combined(*COMP_BANK_HIGHLIGHT))
    _tutorial_show_page(session, 0)
    # rsmod ifSetEvents(tutorial_close_button, -1..-1, PauseButton) —
    # the name is misleading, the component is 664:9 pausebutton, not
    # 664:29 close.  -1..-1 is the whole-component range.
    if_set_events(session, COMP_HIGHLIGHT_PAUSE, -1, -1,
                  IfEvent.PauseButton)
    logger.info(f"[{session.username}] bank tutorial started "
                f"({len(_TUTORIAL_PAGES)} pages)")


def _on_tutorial_page_button(session, delta):
    """Op1 sub 9 on 664:31 continue / 664:32 previous.
    [rsmod BankTutorialScript.nextPage / previousPage]

    An out-of-range step REDRAWS the current page rather than being
    ignored, which is rsmod's `showPage(tutorialPage)` fallback and is
    not cosmetic: [clientscript,highlight_next] has already run
    cc_setonop(null) and cc_setop(1, "") on the button it was clicked
    from, so the button is dead client-side until 3413 rebuilds it.
    Ignoring the click would strand it.
    """
    index = getattr(session, "bank_tutorial_page", None)
    if index is None:
        return
    target = index + delta
    if not 0 <= target < len(_TUTORIAL_PAGES):
        target = index
    _tutorial_show_page(session, target)


def _end_bank_tutorial(session, server):
    """[rsmod BankTutorialScript.onTutorialClose + selectTutorial tail]

    Reached from RESUME_PAUSEBUTTON on 664:9.  Both client exits land
    there: [clientscript,highlight_next] fires
    if_resume_pausebutton on the last page (Finish), and
    [clientscript,highlight_close_op] fires the same for the X.

    rsmod splits this — onIfClose(tutorial_overlay) does the two clear
    scripts, selectTutorial's tail does ifClose + openBank.  Nothing
    publishes "if_close" for an OVERLAY here (ui_api._note_open_modal
    records modal slots only), so both halves run in one place.

    The two clear scripts act on 12:108 and 15:58, which live inside
    bankmain and bankside — so they must go out BEFORE close_modals
    takes those interfaces down.
    """
    if getattr(session, "bank_tutorial_page", None) is None:
        return
    session.bank_tutorial_page = None
    run_client_script(session, CS2_HIGHLIGHT_HIDE_LAYER,
                      pack_combined(*COMP_BANK_HIGHLIGHT))
    run_client_script(session, CS2_HIGHLIGHT_NOCLICK_CLEAR,
                      pack_combined(*COMP_SIDE_HIGHLIGHT))
    if_close_sub(session, COMP_BANK_HIGHLIGHT, "bank tutorial")
    close_modals(session)
    open_bank(session, server)
    # handle_resume_pausebutton does NOT flush afterwards the way
    # _handle_if_button does (dialogs.py:111-131), and open_bank's
    # _compress_bank writes tab sizes.  Flush here or they sit until
    # the next tick and the reopened grid draws pre-compression.
    _flush_varps(session)


# ── group storage ─────────────────────────────────────────────────

# Ops 1-8 plus Examine, matching the other side grids.  The exact
# table is [proc,bankside_bag_draw]'s and is not yet confirmed against
# a live click — _on_lootingbag_op logs anything it does not know, so
# the first real right-click settles it.
_MASK_LOOTINGBAG_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 10)
                          | IfEvent.Depth1)

_MASK_GROUP_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 8, 10)
                     | IfEvent.Depth2 | IfEvent.DragTarget)
_MASK_GROUP_SIDE_ITEMS = (_ops(1, 2, 3, 4, 5, 6, 7, 10)
                          | IfEvent.Depth1 | IfEvent.DragTarget)
# DragTarget matters because both [clientscript,shared_bank_reorder]
# and [clientscript,shared_bank_side_reorder] only REDRAW the affected
# cells — neither writes the inv.  The client's move is optimistic and
# the server performs the real one, so without the grant the display
# and the container diverge until the next transmit.


def _group_send(session, storage, backpack):
    """Transmit both containers the shared bank reads.

    inv_player_temp (660) is kept as a straight mirror of inv 93
    rather than a staged copy — see the write-through note.  Only
    changed slots are written so Inv.modified stays meaningful and
    partial transmit keeps working.
    """
    staged = get_inv(session, INV_PLAYER_TEMP)
    for i in range(staged.size):
        want = backpack[i] if i < backpack.size else None
        if staged[i] != want:
            staged[i] = want
    inv_send(session, storage)
    inv_send(session, staged)
    session.varps.set_varp(VARP_GROUP_COUNT, storage.occupied_space())


def _group_place(session, server, storage, banked_id, *, separate=False):
    """First slot that can take `banked_id`.  No tabs, no placeholders,
    no fillers — group storage has none of the three, so this is the
    whole of _bank_place's job here.

    Merges into an existing stack first because 659 is stack="always",
    exactly like the bank.
    """
    for i in range(GROUP_STORAGE_SLOTS):
        entry = storage[i]
        if (not separate and entry is not None and entry[0] == banked_id
                and not item_meta(entry)):
            return i
    for i in range(GROUP_STORAGE_SLOTS):
        if storage[i] is None:
            return i
    return None


def _group_withdraw(session, server, slot, count):
    """724:10 — group storage into the backpack.

    Modelled on withdraw() minus the three things group storage does
    not have: tabs, placeholders and fillers.  Kept separate rather
    than adding a container argument to withdraw(), which is the most
    patched function in this file and is entangled with all three.

    Withdraw-as-note applies — [clientscript,shared_bank_init] wires
    ~bankmain_itemnote to 724:23 against the same bankcert varbit — so
    the _cert branch is carried over verbatim.
    """
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not 0 <= slot < GROUP_STORAGE_SLOTS:
        return
    entry = storage[slot]
    if entry is None:
        _group_send(session, storage, backpack)   # resync
        return

    obj_id, held = entry
    count = min(count, held)
    if count < 1:
        return

    want_notes = bool(session.varps.get_varbit(VARBIT_WITHDRAW_NOTES))
    give_id = obj_id
    if want_notes and not item_meta(entry):
        cert_id = _cert(server, obj_id)
        if cert_id is not None:
            give_id = cert_id

    existing = sum(s[1] for s in backpack
                   if s is not None and s[0] == give_id)
    if existing + count > _ALL:
        mes(session, "You don't have enough inventory space.")
        return

    moved = inv_add(backpack, server, give_id, count, meta=item_meta(entry))
    if moved < 1:
        mes(session, "You don't have enough inventory space.")
        return

    rest = held - moved
    storage[slot] = (obj_id, rest) if rest > 0 else None

    if want_notes and give_id == obj_id:
        mes(session, "This item cannot be withdrawn as a note.")
    if moved < count:
        mes(session, "You don't have enough inventory space to "
                     "withdraw that many.")

    _group_send(session, storage, backpack)


def _group_deposit(session, server, slot, count):
    """725:0 — backpack into group storage.

    Same count semantics as deposit(): the request is capped by the
    backpack TOTAL of that obj, not by the clicked slot, and the
    clicked slot drains first.  See deposit()'s docstring for the
    source on both.
    """
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not 0 <= slot < backpack.size:
        return
    entry = backpack[slot]
    if entry is None:
        _group_send(session, storage, backpack)   # resync
        return

    obj_id = entry[0]
    total = sum(s[1] for s in backpack
                if s is not None and s[0] == obj_id)
    count = min(count, total)
    if count < 1:
        return

    if any(s is not None and s[0] == obj_id and item_meta(s) for s in backpack):
        order = [slot] + [i for i in range(backpack.size) if i != slot]
        for i in order:
            if count <= 0:
                break
            entry = backpack[i]
            if entry is None or entry[0] != obj_id:
                continue
            target = _group_place(session, server, storage, obj_id, separate=bool(item_meta(entry)))
            if target is None:
                mes(session, "You don't have enough space in your group storage.")
                break
            if item_meta(entry) or storage[target] is None:
                storage[target] = entry
            else:
                storage[target] = (obj_id, storage[target][1] + entry[1])
            backpack[i] = None
            count -= entry[1]
        _group_send(session, storage, backpack)
        return

    banked_id = _uncert(server, obj_id)
    target = _group_place(session, server, storage, banked_id)
    if target is None:
        mes(session, "You don't have enough space in your group "
                     "storage.")
        return

    existing = storage[target]
    have = existing[1] if existing is not None else 0
    if have + count > _ALL:
        mes(session, "You already have a full stack of that item "
                     "in your group storage.")
        return

    left = count
    order = [slot] + [i for i in range(backpack.size) if i != slot]
    for i in order:
        if left <= 0:
            break
        s = backpack[i]
        if s is None or s[0] != obj_id:
            continue
        take = min(s[1], left)
        rest = s[1] - take
        backpack[i] = (obj_id, rest) if rest > 0 else None
        left -= take

    moved = count - left
    if moved < 1:
        return
    storage[target] = (banked_id, have + moved)
    _group_send(session, storage, backpack)


def _on_group_grid_op(session, server, op, sub):
    """Op on 724:10.  [proc,shared_bank_drawitem]'s table."""
    storage = get_inv(session, INV_GROUP_STORAGE)
    if not 0 <= sub < GROUP_STORAGE_SLOTS:
        return

    if op == GROUP_OP_EXAMINE:
        _examine(session, server, storage, sub)
        return
    if op == 1:
        _group_withdraw(session, server, sub, _leftclick_qty(session))
        return
    if op in _WITHDRAW_FIXED:
        _group_withdraw(session, server, sub, _WITHDRAW_FIXED[op])
        return
    if op == 5:
        _group_withdraw(session, server, sub, _last_x_qty(session))
        return
    if op == GROUP_OP_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda amount, _sl=sub, _s=server:
                         _group_withdraw(session, _s, _sl, amount))
        return
    if op == GROUP_OP_ALL:
        _group_withdraw(session, server, sub, _ALL)
        return
    if op == GROUP_OP_ALL_BUT_1:
        entry = storage[sub]
        if entry is not None and entry[1] > 1:
            _group_withdraw(session, server, sub, entry[1] - 1)
        return
    logger.info(f"[{session.username}] group storage: unhandled grid "
                f"op {op} sub={sub}")


def _on_group_side_op(session, server, op, sub):
    """Op on 725:0.  [proc,shared_bank_side_drawitem]'s table — NOT
    bankside's, and with no Deposit-All-but-1."""
    backpack = _get_inv(session)
    if not 0 <= sub < backpack.size:
        return

    if op == GROUP_SIDE_OP_ALL:
        _group_deposit(session, server, sub, _ALL)
        return
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, backpack, sub)
        return
    if op == 1:
        _group_deposit(session, server, sub, _leftclick_qty(session))
        return
    if op in _GROUP_DEPOSIT_FIXED:
        _group_deposit(session, server, sub, _GROUP_DEPOSIT_FIXED[op])
        return
    if op == 5:
        _group_deposit(session, server, sub, _last_x_qty(session))
        return
    if op == GROUP_SIDE_OP_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda amount, _sl=sub, _s=server:
                         _group_deposit(session, _s, _sl, amount))
        return
    logger.info(f"[{session.username}] group storage: unhandled side "
                f"op {op} sub={sub}")


def _on_group_deposit_inv(session, server):
    """724:18 "Deposit inventory".  Every occupied backpack slot."""
    backpack = _get_inv(session)
    for slot in range(backpack.size):
        if backpack[slot] is not None:
            _group_deposit(session, server, slot, _ALL)


def _on_group_drag_grid(session, server, sel_sub, tgt_sub, sel_obj):
    """Reorder inside 724:10.  [clientscript,shared_bank_reorder]

    Its rule, verbatim:

        if (%bank_insertmode = 0 | $int4 = calc($int2 + 1)
            | $int4 = calc($int2 - 1) | $obj9 = null) { swap }

    NOT _on_drag_main_grid's.  Target-empty sits inside the swap
    condition unconditionally here, where bankmain refuses an insert
    onto empty unless the slot is in the main tab — there are no tabs
    to qualify it with.  Everything tab-shaped in _on_drag_main_grid
    (EXT_TAB_OFFSET, _move_slot_to_tab, _tab_of_slot, the cross-tab
    refusal) has no counterpart on 724 at all.

    No obj verification, for the same reason _on_drag_main_grid gives:
    the slot is re-read below and the client's claim is never acted on.

    The client refuses drags while searching and the server cannot see
    that state, so a drag mid-search arrives with no client-side move
    behind it.  Every path below ends in _group_send, which corrects
    the display either way.
    """
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not (0 <= sel_sub < GROUP_STORAGE_SLOTS
            and 0 <= tgt_sub < GROUP_STORAGE_SLOTS):
        return
    if sel_sub == tgt_sub:
        return
    if storage[sel_sub] is None:
        logger.info(f"[{session.username}] group storage drag "
                    f"rejected: slot {sel_sub} is empty")
        _group_send(session, storage, backpack)
        return

    insert = bool(session.varps.get_varbit(VARBIT_INSERT_MODE))
    adjacent = abs(tgt_sub - sel_sub) == 1

    if not insert or adjacent or storage[tgt_sub] is None:
        storage[sel_sub], storage[tgt_sub] = (storage[tgt_sub],
                                             storage[sel_sub])
    else:
        moved = storage[sel_sub]
        if sel_sub < tgt_sub:
            for i in range(sel_sub, tgt_sub):
                storage[i] = storage[i + 1]
        else:
            for i in range(sel_sub, tgt_sub, -1):
                storage[i] = storage[i - 1]
        storage[tgt_sub] = moved

    _group_send(session, storage, backpack)


def _on_group_drag_side(session, server, sel_sub, tgt_sub, sel_obj):
    """Reorder inside 725:0.  [clientscript,shared_bank_side_reorder]

    A plain two-cell swap — that script has NO %bank_insertmode branch,
    which is why this is not _on_drag_side_grid.

    The cells show inv_player_temp, which is a mirror of inv 93, so the
    real move is in the backpack and _group_send re-mirrors.  Writing
    660 directly would be undone by the next mirror pass.
    """
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    if not (0 <= sel_sub < backpack.size
            and 0 <= tgt_sub < backpack.size):
        return
    if sel_sub == tgt_sub:
        return
    if backpack[sel_sub] is None:
        _group_send(session, storage, backpack)
        return

    backpack[sel_sub], backpack[tgt_sub] = (backpack[tgt_sub],
                                           backpack[sel_sub])
    _group_send(session, storage, backpack)


def _on_group_compress(session, server, op):
    """724:14 "Shuffle items up".

    Server-owned: the component's onop is bankmain_depositall, which is
    only the pressed/unpressed graphic swap, and no clientscript
    compacts anything.

    NOT a port of _compress_bank — that is _trim_tab over TAB_LAST tabs
    plus TAB_ALL, and there are no tabs here.  A forward-compaction
    preserving order is both the simpler thing and what the op text
    says.
    """
    if op != 1:
        return
    storage = get_inv(session, INV_GROUP_STORAGE)
    packed = [storage[i] for i in range(GROUP_STORAGE_SLOTS)
              if storage[i] is not None]
    # Already packed exactly when the first len(packed) slots are all
    # occupied — no holes to shuffle out of, so no transmit.
    if all(storage[i] is not None for i in range(len(packed))):
        return
    for i in range(GROUP_STORAGE_SLOTS):
        want = packed[i] if i < len(packed) else None
        if storage[i] != want:
            storage[i] = want
    _group_send(session, storage, _get_inv(session))


def _on_group_close(session):
    """724 closed.  Mirrors _on_bank_close's meslayer half.

    [clientscript,shared_bank_search_toggle] opens the client's search
    entry with ~meslayer_mode11 and the server never learns a search is
    running — ~bankmain_searching is varc.  Closing the interface with
    one open would strand the layer, so the close is unconditional,
    exactly as _on_bank_close does it for 12.

    No inv_send_stop: 659 must keep its transmit state for the next
    open, and 660 is rebuilt from the backpack every send anyway.
    """
    run_client_script(session, CS2_MESLAYER_CLOSE,
                      MESLAYER_MODE_OBJSEARCH)


def open_group_storage(session, server):
    """Open 724 + 725 over inv 659.

    THE FLUSH IS LOAD-BEARING and for the same reason the tutorial's
    is: shared_bank_init is an `onload=` hook, so it runs the moment
    IF_OPENSUB lands and reads %if1..%if4 as they stand THEN.  Those
    are set_varp writes, which only mark the varp dirty — send them
    first or the client builds the grid from the previous values, and
    on a fresh login that means %if3 = 0 and a bank with no cells.
    """
    storage = get_inv(session, INV_GROUP_STORAGE)
    backpack = _get_inv(session)

    session.varps.set_varp(VARP_GROUP_COUNT, storage.occupied_space())
    session.varps.set_varp(VARP_GROUP_ACCESS, GROUP_ACCESS_FULL)
    session.varps.set_varp(VARP_GROUP_SLOTS, GROUP_STORAGE_SLOTS)
    session.varps.set_varp(VARP_GROUP_SHOW_BACK, 1)
    session.varps.set_varbit(VARBIT_GROUP_HASEDITED, 0)
    _flush_varps(session)

    if_open_main_side_pair(session, IFACE_SHARED_BANK,
                           IFACE_SHARED_BANK_SIDE,
                           colour=-1, transparency=-2)
    if_set_events(session, COMP_GROUP_ITEMS,
                  0, GROUP_STORAGE_SLOTS - 1, _MASK_GROUP_ITEMS)
    if_set_events(session, COMP_GROUP_SIDE_ITEMS,
                  0, backpack.size - 1, _MASK_GROUP_SIDE_ITEMS)
    _group_send(session, storage, backpack)
    logger.info(f"[{session.username}] group storage opened "
                f"({storage.occupied_space()}/{GROUP_STORAGE_SLOTS} "
                f"used)")


def _on_group_save(session, server, op):
    """724:27 Save.  ~options_bigbutton_init($save_button, "Save",
    "Refresh", b12_full) — two labels, one button.

    Live stages edits against the group's authoritative copy while you
    hold the access lease, and Save commits them.  Writing through
    means there is nothing to commit, so Save IS Refresh: re-transmit
    both containers and clear the dirty flag.  Not a stub — with one
    editor there is no second copy to reconcile.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_GROUP_HASEDITED, 0)
    _group_send(session, get_inv(session, INV_GROUP_STORAGE),
                _get_inv(session))


def _on_group_back_to_bank(session, server, op):
    """724:9 main_bank, labelled "Back to bank" when %if4 = 1.

    close_modals first: open_bank opens into the same two modal slots,
    and leaving 724/725 in them would have the client tear down the
    shared bank AFTER the personal bank had already been opened into
    the slot.
    """
    if op != 1:
        return
    close_modals(session)
    open_bank(session, server)
    _flush_varps(session)


def _on_group_unlocks(session, op):
    """724:12 "Storage Unlocks" — interface 743
    gim_shared_bank_unlocks.

    The unlock tasks, their slot rewards and the five-week eligibility
    gate are group-account state this server has none of, and
    GROUP_STORAGE_SLOTS is flat 200 — the cap — so there is nothing
    left to unlock and nothing for 743 to show.  The message is
    invented; live says something else.
    """
    if op != 1:
        return
    mes(session, f"All {GROUP_STORAGE_SLOTS} group storage slots are "
                 f"already unlocked.")


class BankOpenScript(PluginScript):
    def startup(self, bus, server):
        # Handlers are published with keyword args and differ between
        # the two paths — loc gets (session, dispatcher, info), npc gets
        # (session, npc, info) plus interaction/tick.  `**_` absorbs
        # both, so one shape serves.
        # EquipCtx first — several handlers below capture it.  Read the
        # same way the API inventory scripts do; combat_system is
        # built at game_server.py:711, before load_plugins at :945.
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

        # bankside:items — deposit.  IF_BUTTONX carries the obj id as
        # well as the sub, but _handle_if_button does not forward it
        # (player_input_process.py:190 passes only op and sub).  Not
        # needed — deposit reads the server's own slot, so the client's
        # claim is never trusted — but it does mean we cannot detect a
        # desync and resend.  Worth wiring through if ghost items ever
        # show up.
        on_if_button_id(bus, IFACE_BANKSIDE, COMP_SIDE_ITEMS[1],
                        lambda session, op=1, sub=-1, _s=server,
                        _c=equip_ctx, **_:
                            _on_side_op(session, _s, _c, op, sub))

        # bankmain:items — withdraw.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_ITEMS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_main_op(session, _s, op, sub))

        # Quantity buttons.  No grants — all five carry static
        # `events=` in bankmain.if3 already.
        for _child, _mode in COMP_QUANTITY.items():
            on_if_button_id(bus, IFACE_BANKMAIN, _child,
                            lambda session, op=1, _m=_mode, **_:
                                _on_quantity_button(session, _m, op))

        # Notes toggle.  events=2 in bankmain.if3 — no grant.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_NOTE,
                        lambda session, **_: _on_note_toggle(session))

        # Settings toggles.  All ten carry events=2 in bankmain.if3 —
        # no grant, same as the quantity buttons.  Bound through
        # default args so the loop variables are captured per handler.
        for _child, _varbit in COMP_SETTING_TOGGLES.items():
            on_if_button_id(bus, IFACE_BANKMAIN, _child,
                            lambda session, op=1, _ch=_child,
                            _vb=_varbit, _s=server, **_:
                                _on_setting_toggle(session, _s, _ch,
                                                   _vb, op))

        # Placeholder controls.  Both events=2 in bankmain.if3 — no
        # grant.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_PLACEHOLDER_TOGGLE,
                        lambda session, op=1, **_:
                            _on_placeholder_toggle(session, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_RELEASE_PLACEHOLDERS,
                        lambda session, op=1, _s=server, **_:
                            _on_release_placeholders(session, _s, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_LOCKS,
                        lambda session, op=1, **_:
                            _on_locks_button(session, op, COMP_POPUP))

        # Interface 906's two client-owned toggles.  events=2 static —
        # no grant.  The 28-slot grid (906:8) has no events and stays
        # invisible to us; see the divergence note in
        # bank_locked_slots_9b_v1.md.
        for _comp, _vb in ((COMP_LOCKS_IGNORE, VARBIT_LOCKS_IGNORE),
                           (COMP_LOCKS_EXTRAOPTIONS,
                            VARBIT_LOCKS_SHOWOP)):
            on_if_button_id(bus, IFACE_BANK_SIDE_LOCKS, _comp[1],
                            lambda session, op=1, _v=_vb, **_:
                                _on_locks_panel_toggle(session, _v, op))

        # 906:8 — the panel's own 28-cell grid, granted in
        # _open_lock_panel.  [clientscript,bank_side_locks_opslot]
        # gates its client-side flip on ignoreinvlocks = 0; mirror
        # that or the two copies drift apart.
        on_if_button_id(bus, IFACE_BANK_SIDE_LOCKS, COMP_LOCKS_SLOTS[1],
                        lambda session, op=1, sub=-1, **_:
                            _on_locks_grid_click(session, op, sub))

        # Tab icons — 12:10 subs 10..19, granted in
        # _grant_bank_events.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_TABS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_tab_op(session, _s, op, sub))

        # Drag an item from the grid onto a tab icon.  rsmod:
        # onIfModalDrag(main_inventory, tabs).  DragTarget is already
        # in _MASK_TAB_MAIN and _MASK_TAB_OTHER, so no new grant.
        on_if_drag(bus, "bankmain:items", "bankmain:tabs",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_drag_to_tab(session, _s, sel_sub, tgt_sub,
                                       sel_obj))

        # Tab icon onto tab icon — reorder.  rsmod:
        # onIfModalDrag(bank_components.tabs).  Same component both
        # ends, so the composed key is tabs/tabs.
        on_if_drag(bus, "bankmain:tabs", "bankmain:tabs",
                   lambda session, sel_sub=-1, tgt_sub=-1, _s=server,
                   **_:
                       _on_drag_tab(session, _s, sel_sub, tgt_sub))

        # Grid reorder.  DragTarget on 12:12 and 15:3 has been granted
        # since the first bank patch — these drags were already being
        # sent and falling through to a decode log.
        on_if_drag(bus, "bankmain:items", "bankmain:items",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_drag_main_grid(session, _s, sel_sub,
                                          tgt_sub, sel_obj))
        on_if_drag(bus, "bankside:items", "bankside:items",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_drag_side_grid(session, _s, sel_sub,
                                          tgt_sub, sel_obj))

        # Swap/insert toggle.  events=2 in bankmain.if3 — no grant.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_SWAP_INSERT,
                        lambda session, op=1, **_:
                            _on_swap_insert_toggle(session, op))

        # Worn slots.  events=1030 in bankmain.if3 — no grant.  These
        # are whole components, not a grid, so the wearpos is baked
        # into the registration rather than read off comsub.
        for _child, _wearpos in COMP_WORN_SLOTS.items():
            on_if_button_id(bus, IFACE_BANKMAIN, _child,
                            lambda session, op=1, _wp=_wearpos,
                            _s=server, _c=equip_ctx, **_:
                                _on_worn_slot_op(session, _s, _c,
                                                 _wp, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_EXTRA_QUIVER_AMMO,
                        lambda session, op=1, _s=server,
                        _c=equip_ctx, **_:
                            _on_worn_slot_op(session, _s, _c, 13, op))

        # bankside:wornops — the backpack under the worn view.
        on_if_button_id(bus, IFACE_BANKSIDE, COMP_SIDE_WORNOPS[1],
                        lambda session, op=1, sub=-1, _s=server,
                        _c=equip_ctx, **_:
                            _on_side_worn_op(session, _s, _c, op, sub))
        on_if_drag(bus, "bankside:wornops", "bankside:wornops",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_drag_side_grid(session, _s, sel_sub,
                                          tgt_sub, sel_obj))

        # Bank fillers.  All six carry events=2 in bankmain.if3 — no
        # grants.  The mode is bound per component, matching
        # enum_1907, so no comsub is involved.
        for _child, _mode in COMP_FILLER_MODES.items():
            on_if_button_id(bus, IFACE_BANKMAIN, _child,
                            lambda session, op=1, _m=_mode, **_:
                                _on_filler_mode(session, _m, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_FILLER_CONFIRM,
                        lambda session, op=1, _s=server, **_:
                            _on_filler_confirm(session, _s, op))

        # Incinerator confirmation.  Granted in _grant_bank_events;
        # the target itself (12:54) is client-side only.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_INCINERATOR_CONFIRM[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_incinerate(session, _s, op, sub))

        # ── deposit box (interface 192) ──────────────────────────
        # Registered on the op text like the bank, but the handler
        # filters on category_276 — "Deposit" is not distinctive.
        for _op in _OP_SLOTS:
            on_op_loc_generic(bus, _op, "deposit",
                              lambda session, info=None, _s=server, **_:
                                  _on_deposit_box_loc(session, _s, info))

        on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_INVENTORY[1],
                        lambda session, op=1, sub=-1, _s=server,
                        _c=equip_ctx, **_:
                            _on_box_grid_op(session, _s, _c, op, sub))

        on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_DEPOSIT_INV,
                        lambda session, _s=server, **_:
                            _on_deposit_inventory(session, _s))
        on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_DEPOSIT_WORN,
                        lambda session, _s=server, _c=equip_ctx, **_:
                            _on_deposit_worn(session, _s, _c))

        for _child, _mode in COMP_BOX_QUANTITY.items():
            on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                            lambda session, op=1, _m=_mode, **_:
                                _on_box_quantity(session, _m, op))

        # Worn slots — enum_2737 is bankmain's layout, events=1030.
        for _child, _wearpos in COMP_BOX_WORN_SLOTS.items():
            on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                            lambda session, op=1, _wp=_wearpos,
                            _s=server, _c=equip_ctx, **_:
                                _on_worn_slot_op(session, _s, _c,
                                                 _wp, op))
        on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_QUIVER_AMMO,
                        lambda session, op=1, _s=server,
                        _c=equip_ctx, **_:
                            _on_worn_slot_op(session, _s, _c, 13, op))

        # 192:32 deposit_lootingbag is deliverable 10.  Static events,
        # so it will send — logged rather than left to look broken.
        on_if_button_id(bus, IFACE_DEPOSITBOX, 32,
                        lambda session, op=1, **_:
                            logger.info(
                                f"[{session.username}] deposit box: "
                                f"'Empty containers' not implemented"))
        on_if_button_id(bus, IFACE_DEPOSITBOX, COMP_BOX_LOCK_MENU,
                        lambda session, op=1, **_:
                            _on_locks_button(session, op,
                                             COMP_BOX_POPUP))

        on_if_drag(bus, "bank_depositbox:inventory",
                   "bank_depositbox:inventory",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_drag_side_grid(session, _s, sel_sub,
                                          tgt_sub, sel_obj))

        for _child, _varbit in COMP_BOX_SETTING_TOGGLES.items():
            on_if_button_id(bus, IFACE_DEPOSITBOX, _child,
                            lambda session, op=1, _ch=_child,
                            _vb=_varbit, _s=server, **_:
                                _on_setting_toggle(session, _s, _ch,
                                                   _vb, op))

        # Search.  events=2 in bankmain.if3 — no grant.  The filter is
        # client-side; this only mirrors the tab reset.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_SEARCH,
                        lambda session, op=1, **_:
                            _on_search_toggle(session, op))

        # rsmod onIfClose(bank_main).  Fired from the CLOSE_MODAL
        # branch in player_input_process.
        on_if_close_id(bus, IFACE_BANKMAIN,
                       lambda session, **_: _on_bank_close(session))

        on_if_button_id(bus, IFACE_BANKMAIN, COMP_DEPOSIT_INV,
                        lambda session, _s=server, **_:
                            _on_deposit_inventory(session, _s))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_DEPOSIT_WORN,
                        lambda session, _s=server, _c=equip_ctx, **_:
                            _on_deposit_worn(session, _s, _c))

        # ── looting bag (15:5-11) ────────────────────────────────
        # 15:6 and 15:8 carry events=2 in bankside.if3; 15:11 is
        # granted in _open_lootingbag_view, when the panel is shown.
        on_if_button_id(bus, IFACE_BANKSIDE, COMP_LOOTINGBAG_BANKALL,
                        lambda session, op=1, _s=server, **_:
                            _on_lootingbag_deposit(session, _s, op))
        on_if_button_id(bus, IFACE_BANKSIDE, COMP_LOOTINGBAG_DISMISS,
                        lambda session, op=1, **_:
                            _on_lootingbag_dismiss(session, op))
        on_if_button_id(bus, IFACE_BANKSIDE, COMP_LOOTINGBAG_ITEMS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_lootingbag_op(session, _s, op, sub))

        # ── storage popup tab + tutorial ─────────────────────────
        # All five carry static events= in bankmain.if3 (2, 14, 2, 2,
        # 2) — no grants, same as the quantity buttons.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_TUT,
                        lambda session, op=1, _s=server, **_:
                            _start_bank_tutorial(session, _s, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_POPUP_OUT,
                        lambda session, op=1, **_:
                            _on_popup_out_op(session, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_POPUP_IN,
                        lambda session, op=1, **_:
                            _on_popup_tab_toggle(session, 0, op))
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_GIM_STORAGE,
                        lambda session, op=1, _s=server, **_:
                            _on_gim_storage(session, _s, op))

        # ── group storage (724 / 725) ────────────────────────────
        # Only the two grids need grants; every other component on
        # 724 declares events=2 in shared_bank.if3.
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_ITEMS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_group_grid_op(session, _s, op, sub))
        on_if_button_id(bus, IFACE_SHARED_BANK_SIDE,
                        COMP_GROUP_SIDE_ITEMS[1],
                        lambda session, op=1, sub=-1, _s=server, **_:
                            _on_group_side_op(session, _s, op, sub))
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_DEPOSIT_INV,
                        lambda session, _s=server, **_:
                            _on_group_deposit_inv(session, _s))
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SAVE,
                        lambda session, op=1, _s=server, **_:
                            _on_group_save(session, _s, op))
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_MAIN_BANK,
                        lambda session, op=1, _s=server, **_:
                            _on_group_back_to_bank(session, _s, op))
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_UNLOCKS,
                        lambda session, op=1, **_:
                            _on_group_unlocks(session, op))

        # 724 reuses bankmain's own procs for these three, against the
        # same varbits — ~bankmain_swapinsert, ~bankmain_itemnote and
        # ~bankmain_quantity_buttons are all called from
        # [clientscript,shared_bank_init] — so the existing handlers
        # serve unchanged.
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_NOTE,
                        lambda session, **_: _on_note_toggle(session))
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SWAP_INSERT,
                        lambda session, op=1, **_:
                            _on_swap_insert_toggle(session, op))
        # NOT COMP_QUANTITY — 724's quantity children sit two higher
        # than bankmain's.  component.sym:
        #   bankmain     29 quantity1 .. 37 quantityall
        #   shared_bank  31 quantity1 .. 39 quantityall
        # The modes are the same 0..4 in the same order, and
        # QUANTITY_MODE_X = 3 lands on 724:37 quantityx, which is what
        # routes the "Set custom quantity" op2 branch.
        for _child, _mode in ((31, 0), (33, 1), (35, 2),
                              (37, 3), (39, 4)):
            on_if_button_id(bus, IFACE_SHARED_BANK, _child,
                            lambda session, op=1, _m=_mode, **_:
                                _on_quantity_button(session, _m, op))

        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_COMPRESS,
                        lambda session, op=1, _s=server, **_:
                            _on_group_compress(session, _s, op))

        # 724:16 search is entirely client-side — shared_bank_search
        # _toggle runs meslayer_mode11 and shared_bank_update, and both
        # ~bankmain_searching and ~bankmain_filterstring are varc the
        # server cannot read.  It still has events=2, so the click
        # arrives; there is nothing to do with it.  NOT
        # _on_search_toggle, whose only action is zeroing
        # bank_currenttab, and 724 has no tabs.
        on_if_button_id(bus, IFACE_SHARED_BANK, COMP_GROUP_SEARCH,
                        lambda session, **_: None)

        on_if_drag(bus, "shared_bank:items", "shared_bank:items",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_group_drag_grid(session, _s, sel_sub,
                                           tgt_sub, sel_obj))
        on_if_drag(bus, "shared_bank_side:items",
                   "shared_bank_side:items",
                   lambda session, sel_sub=-1, tgt_sub=-1, sel_obj=-1,
                   _s=server, **_:
                       _on_group_drag_side(session, _s, sel_sub,
                                           tgt_sub, sel_obj))

        on_if_close_id(bus, IFACE_SHARED_BANK,
                       lambda session, **_: _on_group_close(session))

        # 724:8 countdown gets no code.  It is a bare type=layer with
        # no events, no onload and no op, and shared_bank_init never
        # calls [clientscript,shared_bank_init_timer] (CS2 5265) — the
        # server drives that timer or the layer stays empty.  It is the
        # access lease: how long you hold exclusive access before
        # another member can take it.  With one member there is no
        # second claimant, so never running 5265 is the correct
        # behaviour rather than a gap.
        on_if_button_id(bus, IFACE_BANKMAIN, COMP_POTIONSTORE_BUTTON,
                        lambda session, op=1, **_:
                            _on_potionstore_button(session, op))

        # screenhighlight (664).  Both page buttons are granted Op1 on
        # sub 9 in _start_bank_tutorial — [proc,v2_stone_button_filled]
        # returns 9, so that is the only clickable sub.
        on_if_button_id(bus, IFACE_SCREENHIGHLIGHT,
                        COMP_HIGHLIGHT_NEXT[1],
                        lambda session, op=1, **_:
                            _on_tutorial_page_button(session, 1))
        on_if_button_id(bus, IFACE_SCREENHIGHLIGHT,
                        COMP_HIGHLIGHT_PREV[1],
                        lambda session, op=1, **_:
                            _on_tutorial_page_button(session, -1))
        # Finish and the X both end in if_resume_pausebutton on 664:9,
        # so RESUME_PAUSEBUTTON is the single exit.
        # dialogs.handle_resume_pausebutton calls this POSITIONALLY as
        # handler(session, child, sub) — the three parameters are
        # required, not decorative.
        register_pausebutton_handler(
            IFACE_SCREENHIGHLIGHT,
            lambda session, child, sub, _s=server:
                _end_bank_tutorial(session, _s))

        logger.info("BankOpenScript: 'Bank' op registered on loc and "
                    "npc slots 1-5 (booths use op2, bankers op3); "
                    "deposit on 15:3, withdraw on 12:12 "
                    f"(examine op {OP_EXAMINE_BANK}, confirmed by "
                    f"click); side-op masks on varps "
                    f"{VARP_IF2_WEAR}/{VARP_IF3_CONSUMABLE}")