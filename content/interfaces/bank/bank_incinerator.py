"""Bank incinerator confirmation and its dynamic button grants.

Ownership reference: TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1,
Bank.ts handleDrag -> incinerateDragged -> bank:incinerate, handled by
server/plugins/interface/DestroyItem.plugin.js openBank/confirmDestroy.
Python_RS retains its existing rev243 client-owned confirmation, not
TSPS's separate server-owned destroy dialog or additional veto hooks.
The shared bank settings handler still mirrors bank_showincinerator.
"""

import logging

from api.bank import bank_item_forms, bank_storage
from api.config import refs
from api.player_output.ui_api import if_set_events
from api.script.script_dsl import on_if_button_id
from engine.game.inv import INV_BANK, get_inv, inv_send
from .bank_controls import _ops

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
# 12:54 incinerator_target is handled by the client's bankmain_reorder
# (285) / bankmain_incinerate_request (9534) scripts. No server drag
# handler: only the later confirmation reaches the item-removal path.
# 12:55 incinerator_confirm is a hidden layer without static transmitop.
COMP_INCINERATOR_CONFIRM = refs.components.bankmain_incinerator_confirm

# bankmain_incineratortarget_request (1317) creates the background at
# sub 0 and pads the remaining children so the Destroy button is at
# bank slot + 1. bankmain_incinerator_enableop (1318) enables Op1.
INCINERATOR_SUB_OFFSET = 1


def grant_events(session, bank):
    """Grant the original Op1 range, including the final bank slot."""
    if_set_events(session, COMP_INCINERATOR_CONFIRM,
                  INCINERATOR_SUB_OFFSET,
                  bank.size, _ops(1))


def _on_incinerate(session, server, op, sub):
    """[rsmod BankInvScript.incinerate]

    The comsub is the bank slot plus one, as constructed by
    bankmain_incineratortarget_request. Preserve the existing slot lookup,
    empty-slot resync and placeholder guard.

    Unlike rsmod, this normal button route receives only op and sub,
    not the original displayed item ID. No new validation or pending
    confirmation state is introduced by the extraction.
    """
    if op != 1:
        return
    bank = get_inv(session, INV_BANK)
    slot = sub - INCINERATOR_SUB_OFFSET
    entry = bank[slot] if 0 <= slot < bank.size else None
    if entry is None:
        inv_send(session, bank)          # rsmod resendSlot
        return
    if bank_item_forms.is_placeholder(server, entry[0]):
        return

    bank[slot] = None
    bank_storage.bank_slot_freed(session, bank, slot)
    inv_send(session, bank)
    logger.info(f"[{session.username}] incinerated {entry[1]} x obj "
                f"{entry[0]} from bank slot {slot}")


def register_handlers(bus, server):
    """Register confirmation in the bank's existing startup order."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_INCINERATOR_CONFIRM[1],
                    lambda session, op=1, sub=-1, _s=server, **_:
                        _on_incinerate(session, _s, op, sub))
