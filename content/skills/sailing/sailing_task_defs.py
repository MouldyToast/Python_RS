"""
content/skills/sailing/sailing_task_defs.py — Port task system data.

All IDs extracted from RuneLite port-tasks plugin v1.6.0 (nucleon/coopermor)
and cross-referenced against osrs-dumps rev-239 varbit.sym.

Covers the courier/bounty delivery task system:
  - 5-slot task varbit schema (ID, TAKEN, DELIVERED, COUNT per slot)
  - DB table 197 column layout (task definitions from cache)
  - Task reward XP table (260+ dbrow→XP entries)
  - Notice board interface (941:3)
  - Board reset mechanic (8 completions per UTC day)

Install: content/skills/sailing/sailing_task_defs.py
"""

from typing import Dict, Optional

from api.config import refs

# ═══════════════════════════════════════════════════════════════════
# TASK SLOT VARBITS
#
# The task system has 5 slots (0–4).  Each slot tracks one active
# task via four varbits.  The server writes the task's unique ID
# (from DB table 197 col 0) into the ID varbit; the client reads
# it to display the task in the sidepanel / ledger.
# ═══════════════════════════════════════════════════════════════════

TASK_SLOTS = {
    0: {
        'id': refs.varbits.port_task_slot_0_id,
        'taken': refs.varbits.port_task_slot_0_cargo_taken,
        'delivered': refs.varbits.port_task_slot_0_cargo_delivered,
        'count': refs.varbits.bounty_task_item_counter_1,
    },
    1: {
        'id': refs.varbits.port_task_slot_1_id,
        'taken': refs.varbits.port_task_slot_1_cargo_taken,
        'delivered': refs.varbits.port_task_slot_1_cargo_delivered,
        'count': refs.varbits.bounty_task_item_counter_2,
    },
    2: {
        'id': refs.varbits.port_task_slot_2_id,
        'taken': refs.varbits.port_task_slot_2_cargo_taken,
        'delivered': refs.varbits.port_task_slot_2_cargo_delivered,
        'count': refs.varbits.bounty_task_item_counter_3,
    },
    3: {
        'id': refs.varbits.port_task_slot_3_id,
        'taken': refs.varbits.port_task_slot_3_cargo_taken,
        'delivered': refs.varbits.port_task_slot_3_cargo_delivered,
        'count': refs.varbits.bounty_task_item_counter_4,
    },
    4: {
        'id': refs.varbits.port_task_slot_4_id,
        'taken': refs.varbits.port_task_slot_4_cargo_taken,
        'delivered': refs.varbits.port_task_slot_4_cargo_delivered,
        'count': refs.varbits.bounty_task_item_counter_5,
    },
}

# Flat sets for fast varbit→slot lookup
VB_TASK_IDS       = {s["id"]        for s in TASK_SLOTS.values()}
VB_TASK_TAKEN     = {s["taken"]     for s in TASK_SLOTS.values()}
VB_TASK_DELIVERED = {s["delivered"] for s in TASK_SLOTS.values()}
VB_TASK_COUNT     = {s["count"]     for s in TASK_SLOTS.values()}
VB_ALL_TASK       = VB_TASK_IDS | VB_TASK_TAKEN | VB_TASK_DELIVERED | VB_TASK_COUNT

# Reverse: varbit → (slot_index, field_name)
_VB_TO_SLOT = {}
for _slot, _vbs in TASK_SLOTS.items():
    for _field, _vb in _vbs.items():
        _VB_TO_SLOT[_vb] = (_slot, _field)

def varbit_to_slot(varbit_id: int) -> Optional[tuple]:
    """Return (slot_index, field_name) for a task varbit, or None."""
    return _VB_TO_SLOT.get(varbit_id)

# Miscellaneous task varbits
VB_LAST_CARGO_TAKEN = refs.varbits.port_task_last_cargo_taken


# ═══════════════════════════════════════════════════════════════════
# NOTICE BOARD INTERFACE
# ═══════════════════════════════════════════════════════════════════

IF_NOTICEBOARD       = refs.interfaces.port_task_board
COMP_NOTICEBOARD_LIST = refs.components.port_task_board_container     # packed: 61669379 = 941 << 16 | 3
# Task dbrow is read from widget.onOpListener[3]

# Board resets after 8 task completions per UTC day.
NOTICEBOARD_RESET_COUNT = 8

# Completion detected by chat message prefix:
MSG_TASK_COMPLETE_PREFIX = "You have finished the "


# ═══════════════════════════════════════════════════════════════════
# DB TABLE 197 — TASK DEFINITIONS (from cache)
#
# Both courier and bounty tasks live in the same table.
# Discrimination: courier when col5 ≠ col6, bounty when col5 == col6.
# ═══════════════════════════════════════════════════════════════════

TASK_DB_TABLE = 197

# Column layout — client.getDBTableField(rowId, column, tupleIndex)
#   col  tuple  type     description
#   ───  ─────  ────     ───────────
#     0    0    int      task unique ID (→ slot ID varbit)
#     1    0    String   task name (human-readable)
#     3    0    int      sailing level required
#     4    0    int      notice board port dbrow
#     5    0    int      cargo/start port dbrow
#     6    0    int      delivery/end port dbrow
#    16    0    int      cargo item ID (courier only)
#    16    1    int      cargo quantity  (courier only)
#    18    0    int      bounty NPC ID (alive, bounty only)
#    19    0    int      dead NPC ID   (corpse, bounty only)
#    20    0    int      bounty item ID (loot drop, bounty only)
#    21    0    int      bounty item quantity
#    22    0    int      bounty item rarity
TASK_COL_ID              = (0, 0)
TASK_COL_NAME            = (1, 0)
TASK_COL_LEVEL           = (3, 0)
TASK_COL_NOTICEBOARD     = (4, 0)
TASK_COL_CARGO_PORT      = (5, 0)
TASK_COL_DELIVERY_PORT   = (6, 0)
TASK_COL_CARGO_ITEM      = (16, 0)
TASK_COL_CARGO_QTY       = (16, 1)
TASK_COL_BOUNTY_NPC      = (18, 0)
TASK_COL_DEAD_NPC        = (19, 0)
TASK_COL_BOUNTY_ITEM     = (20, 0)
TASK_COL_BOUNTY_QTY      = (21, 0)
TASK_COL_BOUNTY_RARITY   = (22, 0)


# ═══════════════════════════════════════════════════════════════════
# BOUNTY CORPSE
# ═══════════════════════════════════════════════════════════════════

BOUNTY_CORPSE_DESPAWN_MS = 180_000   # 3 minutes


# ═══════════════════════════════════════════════════════════════════
# CARGO CARRYING STATE (capture-confirmed)
#
# When the player picks up task cargo (from a ledger or cargo hold),
# the crate goes into the WORN equipment container (inv 94) at
# weapon slot 3.  Varbit 19134 controls the visual carrying state
# and drives the cargo hold multiloc (_cargo vs _no_cargo variants).
# ═══════════════════════════════════════════════════════════════════

VB_CARRYING_CARGO      = refs.varbits.sailing_carrying_cargo   # 0=empty hands, 1=carrying a crate
INV_WORN               = 94     # worn equipment container
CARGO_WORN_SLOT        = 3      # weapon slot — where the crate goes
SEQ_PICKUP_TABLE       = 832    # human_pickuptable — pickup/deposit/deliver anim


# ═══════════════════════════════════════════════════════════════════
# TASK COMPLETION TRACKING (capture-confirmed)
# ═══════════════════════════════════════════════════════════════════

VP_TASKS_COMPLETED       = refs.varps.port_tasks_completed   # port_tasks_completed (lifetime total)
VB_TASKS_COMPLETED_TODAY = refs.varbits.port_tasks_completed_today  # port_tasks_completed_today (daily, resets UTC midnight)
# Board resets after VB_TASKS_COMPLETED_TODAY reaches 8 (NOTICEBOARD_RESET_COUNT)


# ═══════════════════════════════════════════════════════════════════
# NOTICE BOARD INTERFACE — CAPTURE-CONFIRMED PROTOCOL
#
# Opening the notice board (oploc1 on noticeboard loc):
#   runclientscript 2524 [-1, -3]              — toplevel_mainmodal_open
#   if_opensub 161:16 → 941 modal              — port_task_board
#   runclientscript 8912 [dbrow×8]             — port_task_board_init (8 tasks)
#   if_setevents 941:3 [0..48, OP1]            — enable task list clicks
#
# Clicking a task (if_buttonx 941:3, sub=N, op=1):
#   if_opensub 941:5 → 942 overlay             — port_task_info popup
#   runclientscript 8900 [941:5, dbrow, 0, 0]  — port_task_info_draw
#
# Accepting (resume_p_countdialog count=1):
#   varbit slot_id = task_unique_id             — task assigned to slot
#   message_game "You have accepted the ..."
#   popup closes, board reopens
#
# Declining / browsing (resume_p_countdialog count=0):
#   popup closes, board reopens
# ═══════════════════════════════════════════════════════════════════

CS2_MAINMODAL_OPEN    = refs.client_scripts.toplevel_mainmodal_open     # toplevel_mainmodal_open
CS2_TASK_BOARD_INIT   = refs.client_scripts.port_task_board_init     # port_task_board_init (args: 8 dbrows)
CS2_TASK_INFO_DRAW    = refs.client_scripts.port_task_info_draw     # port_task_info_draw (args: com, dbrow, int, int)

IF_TASK_INFO          = refs.interfaces.port_task_info      # port_task_info (detail popup)
COMP_TASK_BOARD_POPUP = refs.components.port_task_board_popup # port_task_board:popup (overlay slot for 942)

TASK_BOARD_SLOTS      = 8        # number of tasks shown on the board
TASK_BOARD_EVENTS_END = 48       # if_setevents end index for 941:3

# Accept/decline via resume_p_countdialog
TASK_ACCEPT  = 1
TASK_DECLINE = 0


# ═══════════════════════════════════════════════════════════════════
# CARGO PICKUP — CAPTURE-CONFIRMED PROTOCOL
#
# Player clicks the LEDGER loc at the cargo port (not a separate obj).
# The ledger loc IDs are in sailing_defs.py DockDef.ledger_loc_id.
#
# Tick N (face ledger):
#   player faces ledger
#
# Tick N+1 (pickup):
#   varbit 19575 = 1           — slot TAKEN
#   varbit 19590 = 1           — last_cargo_taken
#   varbit 19134 = 1           — carrying_cargo (visual)
#   sequence 832               — human_pickuptable
#   update_inv_partial worn(94) slot=3 = cargo_item
#   synth 2739 delay=15
#   objectbox dialog: "You pick up a crate of ..."
#   combat_interface title = cargo name
# ═══════════════════════════════════════════════════════════════════

SYNTH_CARGO_PICKUP    = 2739     # cargo pickup from ledger (delay 15)
SYNTH_CARGO_PICKUP_DELAY = 15


# ═══════════════════════════════════════════════════════════════════
# CARGO DEPOSIT INTO HOLD — CAPTURE-CONFIRMED PROTOCOL
#
# Player clicks cargo hold loc while carrying cargo (worn slot 3).
# This is DIFFERENT from the normal cargo hold "Open" flow — it
# deposits the carried crate directly, doesn't open the UI.
#
# Tick N:
#   sequence 832               — human_pickuptable
#   update_inv_partial worn(94) slot=3 = -1  (cleared)
#   synth 10903 (withdraw sound reused) + 10908 (hold close)
#
# Tick N+1:
#   varbit 19134 = 0           — carrying_cargo cleared
#   message_game "You deposit some cargo into the cargo hold."
#   appearance refresh
#   synth 10905
# ═══════════════════════════════════════════════════════════════════

SYNTH_CARGO_DEPOSIT   = 10905    # cargo deposited into hold
SYNTH_CARGO_WITHDRAW  = 10903    # cargo withdrawn from hold to hands
SYNTH_HOLD_CLOSE_WITHDRAW = 10908  # hold closes after withdraw


# ═══════════════════════════════════════════════════════════════════
# CARGO WITHDRAW FROM HOLD — CAPTURE-CONFIRMED PROTOCOL
#
# Player opens cargo hold normally, clicks the cargo crate item.
# Crate moves from hold to worn slot 3, hold UI closes immediately.
#
# Tick N (click item in hold):
#   if_buttonx 943:10, sub=slot, obj=cargo_item, op=1
#   sequence 832
#   update_inv_partial worn(94) slot=3 = cargo_item
#   synth 10903 + 10908
#   if_closesub 943 + 944
#
# Tick N+1:
#   varbit 19134 = 1           — carrying_cargo set
#   appearance refresh
# ═══════════════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════════════
# CARGO DELIVERY — CAPTURE-CONFIRMED PROTOCOL
#
# Player clicks the LEDGER at the delivery port while carrying cargo.
#
# Tick N (face ledger):
#   varbit 19590 = 0           — last_cargo_taken cleared
#   varbit 19576 = 1           — slot DELIVERED
#   sequence 832
#   synth 2739 delay=15
#
# Tick N+1 (reward):
#   varbit 19134 = 0           — carrying cleared
#   varp 5207 += 1             — lifetime tasks completed
#   varbit 19591 += 1          — daily tasks completed
#   varbit 19574 = 0           — slot ID cleared
#   varbit 19575 = 0           — slot TAKEN cleared
#   varbit 19576 = 0           — slot DELIVERED cleared
#   message_game "You have finished the ... port task and been given N coins as payment."
#   message_game mesbox "You deliver the crate ... and complete your courier task!"
#   update_inv_partial inv(93) — coins added
#   update_inv_partial worn(94) slot=3 = -1
#   update_stat_v2 sailing XP
#   synth 10791
#   objectbox dialog with cargo item
#
# Tick N+2:
#   Port master NPC dialog: "Thanks, sailor. Here's your payment."
#   (NPC = port_task_master at the delivery dock)
# ═══════════════════════════════════════════════════════════════════

SYNTH_TASK_COMPLETE   = 10791    # delivery completion synth

# Port task master NPCs (one per dock, handle delivery dialog)
NPC_TASK_MASTER_PORT_SARIM    = 15459
NPC_TASK_MASTER_PANDEMONIUM   = 15461

# Object box interface (shared with other systems)
IF_OBJECTBOX          = refs.interfaces.objectbox      # objectbox — item display dialog
COMP_OBJECTBOX_ITEM   = refs.components.objectbox_item # objectbox:item
COMP_OBJECTBOX_TEXT   = refs.components.objectbox_text # objectbox:text
CARGO_ITEM_ZOOM       = 400      # zoom/count for objectbox display

MSG_TASK_ACCEPTED     = "You have accepted the <col=0090bc>{name}</col> port task."
MSG_CARGO_PICKUP      = "You pick up a crate of {cargo}."
MSG_CARGO_DEPOSIT     = "You deposit some cargo into the cargo hold."
MSG_CARGO_DELIVER     = "You deliver the crate of {cargo} and complete your courier task!"
MSG_TASK_REWARD       = "You have finished the <col=0090bc>{name}</col> port task and been given <col=0090bc>{coins} coins</col> as payment."
MSG_TASK_MASTER_THANKS = "Thanks, sailor. Here's your payment."


# ═══════════════════════════════════════════════════════════════════
# DISEMBARK DOCK VARBITS (capture-confirmed)
#
# Set when disembarking — track which dock the boat is at.
# These are in sailing_defs.py as part of the boarding state, but
# listed here for task system reference (delivery port detection).
# ═══════════════════════════════════════════════════════════════════

VB_BOAT_1_PORT              = refs.varbits.sailing_boat_1_port  # sailing_boat_1_port
VB_LAST_DOCK                = refs.varbits.sailing_boarded_boat_last_dock  # sailing_boarded_boat_last_dock
VB_LAST_STANDARD_DOCK       = refs.varbits.sailing_boarded_boat_last_standard_dock  # sailing_boarded_boat_last_standard_dock


# ═══════════════════════════════════════════════════════════════════
# TASK REWARD XP
#
# dbrow → sailing XP awarded on task completion.
# Extracted from RuneLite port-tasks TaskReward enum.
# ═══════════════════════════════════════════════════════════════════

TASK_REWARDS: Dict[int, int] = {
    8664:    78,  8665:   155,  8666:    79,  8668:   289,  8669:   578,
    8670:    78,  8673:   300,  8675:   353,  8676:   706,  8677:   262,
    8678:   554,  8679:  1011,  8680:   655,  8681:  6525,  8683:    78,
    8684:   155,  8685:    89,  8686:   178,  8687:   300,  8689:    78,
    8690:    99,  8692:   296,  8693:   591,  8696:   377,  8697:   755,
    8698:   308,  8701:   331,  8702:    79,  8703:   158,  8704:    89,
    8705:   178,  8706:   169,  8708:    88,  8709:   110,  8711:   193,
    8718:  1001,  8721:   289,  8722:   578,  8723:   154,  8725:   197,
    8726:   394,  8732:   296,  8733:   591,  8734:   116,  8736:   206,
    8737:   413,  8738:  1078,  8740:   185,  8741:   339,  8744:   720,
    8749:   285,  8750:   601,  8751:   131,  8752:   231,  8753:  1597,
    8755:   277,  8756:    69,  8759:    69,  8761:   139,  8765:   120,
    8770:  1736,  8777:   631,  8779:   164,  8782:   369,  8783:   738,
    8784:   130,  8787:   180,  8788:   361,  8789:   944,  8791:   982,
    8794:   976,  8797:   514,  8799:   509,  8804:   669,  8810:   720,
    8811:  1440,  8812:   720,  8813:  1440,  8816:   693,  8817:  1386,
    8818:   789,  8819:  1656,  8820:   926,  8823:  1506,  8827:  1088,
    8831:  1296,  8843:  2727,  8846:  3212,  8848:  2176,  8850:  1018,
    8852:  1574,  8856:  1227,  8858:  1001,  8859:  2002,  8862:  1250,
    8863:  1348,  8864:  2618,  8865:  2714,  8869:  4227,  8870:  1463,
    8873:  1319,  8874:  2639,  8875:  3319,  8877:  1319,  8881:  1840,
    8882:  3513,  8883:  7026,  8884:   625,  8892:    91,  8896:   810,
    8909:  3826,  8911:   264,  8912:   506,  8913:   810,  8917:   330,
    8921:   385,  8922:  2025,  8926:  2252,  8927:   990,  8928:  2318,
    8933:   907,  8934:   486,  8936:  1528,  8937:   435,  8940:  4188,
    8941:  2076,  8946:  1937,  8949:   212,  8950:   424,  8951:  1232,
    8952:  2464,  8953:  1896,  8954:  3793,  8955:   347,  8960:  3541,
    8964:  2687,  8966:  4707,  8970:   486,  8972:   810,  8974:  1171,
    8977:  2015,  8979:  3016,  8982:  9913,  8984:  2639,  8985:  3744,
    8987:  2094,  8988:  4030,  8989:  1817,  8990:  3635,  8991:  1817,
    8992:  3793,  8994:  1872,  8996:  2094,  8997:  4346,  8998:  3121,
    9000:  3961,  9001:  7921,  9002:  4884,  9006:  1221,  9012:  1140,
    9022:  3286,  9024:  5531,  9025:  1140,  9026:  2279,  9027:  1669,
    9028:  3175,  9029:  4477,  9030:  8791,  9031:  1440,  9034:  2442,
    9035:  4721,  9036:  3541,  9037:  7082,  9040:  2746,  9041:  5277,
    9044:   869,  9047:  2529,  9048:  4778,  9049:  9556,  9053:  2710,
    9054:  5277,  9056:  3691,  9057:  2246,  9058:  4493,  9061:  4583,
    9063:   869,  9064:  1580,  9067:  3003,  9068:  6005,  9069:   977,
    9073:  5294,  9074:  1422,  9076:  5294,  9077: 10588,  9078:  1935,
    9079:  4051,  9082:  2025,  9083:  4231,  9084:  1575,  9085:  3151,
    9086:  2746,  9087:  5491,  9088:  2464,  9090:  3168,  9092:  9092,
    9094:  5851,  9096:  7381,  9097:  6571,  9098: 13142,  9099:  4374,
    9100: 12670,  9108:  3465,  9109:  3465,  9111:  8800,  9112:  3465,
    9114: 11825,  9119:  3465,  9122:  3465,  9123:  3465,  9141: 11825,
    9144:  3465,  9153: 11825,  9156: 40370,  9160:  8800,  9163: 40370,
    9164: 11825,  9167: 14575,  9169: 40370,  9173: 11825,  9175: 14575,
    9177: 11825,  9181: 40370,  9182: 11825,  9187:  3465,  9190: 40370,
    9194:  3465,  9196: 19910,  9198: 40370,  9206: 11825,  9207:  3465,
    9209: 40370,  9215: 40370,  9216: 40370,  9218: 47080,  9219: 14575,
    9221:  3465,  9224: 11825,  9232: 40370,  9233: 25135,  9236: 40370,
    9238: 40370,  9241: 14575,  9242:  8800,  9243: 19910,  9244: 40370,
    9245: 47080,  9246: 47080,  9248: 14575,  9249: 47080,  9250: 47080,
    9251: 19910,  9253: 47080,  9254: 40370,  9255: 40370,  9256: 47080,
    9257: 19910,  9259: 14575,  9260: 47080,  9261: 19910, 13310: 47080,
   13311: 47080,
}

def task_reward_xp(dbrow: int) -> int:
    """Return the sailing XP reward for a task, or 0 if unknown."""
    return TASK_REWARDS.get(dbrow, 0)