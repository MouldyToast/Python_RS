def on_default_ap_npc2(context, action):
    context.event_bus.subscribe_keyed("npc_ap2_default", -1, action)


def on_default_op_npc2(context, action):
    context.event_bus.subscribe_keyed("npc_op2_default", -1, action)
