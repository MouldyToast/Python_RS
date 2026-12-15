"""Storage popup-tab state and routing for the personal bank.

Ownership reference: TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1,
groupstorage/Buttons.GroupStorage.js bankButton -> Access.openFromBank
and banksettings/PotionStorage.BankSettings.js widget routing -> openStorage.
Retain Python_RS's existing group_storage opener and native rev243 client
tab mirrors (CS2 9219, 9220, 504, 6078/9612). This module does not implement
potion contents, potion deposit routing, or a new group-storage model.
"""

import logging

from api.bank.bank_storage import (TAB_ALL, TAB_LAST, TAB_POTIONSTORE,
                                   VARBIT_CURRENT_TAB)
from api.config import refs
from api.script.script_dsl import on_if_button_id
from . import group_storage

logger = logging.getLogger("rsprox.content.bank")
IFACE_BANKMAIN = refs.interfaces.bankmain

# ── storage popup tab ─────────────────────────────────────────────
# bank_storage_popuptab (9219) builds the popup tab client-side,
# gating on ~is_group_iron and %mm_potion_storage_unlocked, and binds
# if_setonop("bank_popuptab_op(...)") to 12:52 and 12:124. Script 9220
# opens with `if ($int4 ! 1) { return; }` where $int4 is event_op, so the
# ONLY ops it handles are the two op1s.  Everything else on these
# components reaches the server.
#
# Rev243 bankmain.if3 has transmitop=1,2,3 on popup_button_out
# and transmitop=1 on popup_button_in / potionstore_button — no grants.
COMP_POPUP_OUT = refs.components.bankmain_popup_button_out.child
COMP_POPUP_IN = refs.components.bankmain_popup_button_in.child
COMP_POTIONSTORE_BUTTON = refs.components.bankmain_potionstore_button.child

# [proc,bank_storage_popuptab] (9219)'s labels on 12:52:
#   1 "Open storage tab"  2 "Group Storage"  3 "Potion Storage"
# Op1 mirrors a client action; 2 and 3 are shortcuts that skip opening
# the tab and have no client handler at all.
OP_POPUP_GIM = 2
OP_POPUP_POTIONSTORE = 3

# symbols/varbit.sym; basevar bank_extratab, bits 20-22.
# [clientscript,bank_popuptab_op] (9220) writes it — 1 from popup_button_out, 0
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


def _on_popup_tab_toggle(session, value, op):
    """Op1 on 12:52 popup_button_out / 12:124 popup_button_in.

    [clientscript,bank_popuptab_op] (9220) has already written %bank_popuptab_open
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

    Placement is unaffected: bank_storage.current_tab still folds 15 to TAB_ALL,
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
              carries transmitop=1, the click arrives here too, and the
              write below is a mirror that changes nothing.

      12:52 op3  bank_popuptab_op (9220) returns unless event_op = 1, so the client
              did NOT switch.  Here the server's write IS the switch —
              bankmain_init registers
              if_setonvartransmit("bankmain_build(...){..., bankcert,
              ...}", $items), so flushing bankcert rebuilds the grid.

    UNVERIFIED: the cache proves op3 reaches the server and that no
    clientscript consumes it.  It does not prove live treats it as
    "switch to the potion store" rather than as a dead entry.  rsmod
    implements neither. Preserve the existing shortcut behavior.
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


def _on_popup_out_op(session, server, op):
    """12:52 popup_button_out — transmitop=1,2,3.

    [proc,bank_storage_popuptab] (9219) labels them "Open storage tab", "Group Storage"
    and "Potion Storage", and binds bank_popuptab_op (9220), which returns unless
    event_op = 1.  So op1 mirrors a client action and ops 2-3 are the
    whole action.
    """
    if op == 1:
        _on_popup_tab_toggle(session, 1, op)
    elif op == OP_POPUP_GIM:
        group_storage._on_gim_storage(session, server, 1)
    elif op == OP_POPUP_POTIONSTORE:
        _on_potionstore_button(session, 1)
    else:
        logger.info(f"[{session.username}] bank: unhandled popup tab "
                    f"op {op}")


def register_popup_handlers(bus, server):
    """The two client popup controls precede group-storage registration."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_POPUP_OUT,
                    lambda session, op=1, _s=server, **_:
                        _on_popup_out_op(session, _s, op))
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_POPUP_IN,
                    lambda session, op=1, **_:
                        _on_popup_tab_toggle(session, 0, op))


def register_potionstore_handler(bus):
    """Keep the direct potion button after group-storage registration."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_POTIONSTORE_BUTTON,
                    lambda session, op=1, **_:
                        _on_potionstore_button(session, op))
