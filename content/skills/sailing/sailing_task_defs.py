"""Live port-task protocol constants. Task identities and supplemental XP are
joined by api/sailing/port_task_tables.py at startup.

The slot schema follows the existing revision-243 varbits; interactions use
the capture-backed timing until separately verified in the client.
"""

from api.config import refs

# Task slot state: unique task ID, taken, delivered and bounty count per slot.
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
VB_LAST_CARGO_TAKEN = refs.varbits.port_task_last_cargo_taken
VP_TASKS_COMPLETED       = refs.varps.port_tasks_completed
VB_TASKS_COMPLETED_TODAY = refs.varbits.port_tasks_completed_today

# Notice board protocol (941/942).
IF_NOTICEBOARD       = refs.interfaces.port_task_board
COMP_NOTICEBOARD_LIST = refs.components.port_task_board_container
CS2_MAINMODAL_OPEN    = refs.client_scripts.toplevel_mainmodal_open
CS2_TASK_BOARD_INIT   = refs.client_scripts.port_task_board_init
CS2_TASK_INFO_DRAW    = refs.client_scripts.port_task_info_draw
IF_TASK_INFO          = refs.interfaces.port_task_info
COMP_TASK_BOARD_POPUP = refs.components.port_task_board_popup
TASK_BOARD_SLOTS      = 8
TASK_BOARD_EVENTS_END = 48

# Carrying state and capture-backed interaction timing.
VB_CARRYING_CARGO      = refs.varbits.sailing_carrying_cargo
SEQ_PICKUP_TABLE       = 832
SYNTH_CARGO_PICKUP    = 2739
SYNTH_CARGO_PICKUP_DELAY = 15
SYNTH_CARGO_DEPOSIT   = 10905
SYNTH_CARGO_WITHDRAW  = 10903
SYNTH_HOLD_CLOSE_WITHDRAW = 10908
SYNTH_TASK_COMPLETE   = 10791

# The two existing capture-backed post-delivery dialogue bindings.
NPC_TASK_MASTER_PORT_SARIM    = 15459
NPC_TASK_MASTER_PANDEMONIUM   = 15461

# Existing live feedback.
MSG_TASK_ACCEPTED     = "You have accepted the <col=0090bc>{name}</col> port task."
MSG_CARGO_PICKUP      = "You pick up a crate of {cargo}."
MSG_CARGO_DEPOSIT     = "You deposit some cargo into the cargo hold."
MSG_CARGO_DELIVER     = "You deliver the crate of {cargo} and complete your courier task!"
MSG_TASK_REWARD       = "You have finished the <col=0090bc>{name}</col> port task and been given <col=0090bc>{coins} coins</col> as payment."
MSG_TASK_MASTER_THANKS = "Thanks, sailor. Here's your payment."
