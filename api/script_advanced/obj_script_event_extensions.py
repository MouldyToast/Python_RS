def on_default_op_obj3(context, action):
    context.event_bus.subscribe("obj_op3_default", -1, action)
