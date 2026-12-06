def npc_type_has_model(npc):
    return npc is not None and bool(npc.models) and all(model_id >= 0 for model_id in npc.models)
