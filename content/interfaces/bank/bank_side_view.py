"""Shared bank-side container view selection, mirrored to server varps.

Revision 243: bankside_switchview (491), bankside_init, bank_viewcontainer
(9727 on varp 115) and bank_viewcontainer_obj (4385).
Reference TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1: Bank.open
and LootingBag.plugin.js viewInBank/dismissBankView. Keep the existing
Python_RS reset value of 0 and pre-open flush at the caller.
"""

from api.config import refs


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

def set_view(session, view, obj_id=0):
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
