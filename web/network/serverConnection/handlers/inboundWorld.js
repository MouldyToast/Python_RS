export function handleInboundWorld(client, type, payload, worldView) {
    if (type === "set_interaction_mode") {
        client.interactionModes.set(payload.worldId, payload.tileMode, payload.entityMode);
        return true;
    }
    if (type === "reset_interaction_mode") {
        client.interactionModes.reset(payload.worldId);
        return true;
    }
    if (type === "world_entity_info") {
        client.handleWorldEntityInfo(payload);
        return true;
    }
    if (type === "rebuild_worldentity") {
        client.handleRebuildWorldEntity(payload);
        return true;
    }
    if (type === "destination") {
        client.clientState.destination = payload;
        client.onMinimapRender?.();
        return true;
    }
    if (type === "set_player_op") {
        client.clientState.playerOptions.set(payload.slot, payload);
        return true;
    }
    if (type === "hide_obj_ops") {
        client.clientState.hideObjOps = payload.hidden;
        return true;
    }
    if (type === "hide_npc_ops") {
        client.clientState.hideNpcOps = payload.hidden;
        return true;
    }
    if (type === "loc_without_zone") return true;
    if (worldView) {
        if (type === "zone_partial" || type === "zone_full") worldView.locZone = payload;
        client.worldRenderer?.applyWorldEntityLoc(worldView.id, type, payload);
        return true;
    }
    if (type === "zone_partial" || type === "zone_full") {
        client.locZone = payload;
        if (type === "zone_full") client.onZoneFullFollows(payload);
        return true;
    }
    if (type === "loc_add_change") {
        client.onLocAddChange(payload.locId, payload.tile, payload.level,
            payload.shape, payload.rotation, payload.opFlags);
        return true;
    }
    if (type === "loc_del") {
        client.onLocDel(payload.tile, payload.level, payload.shape, payload.rotation);
        return true;
    }
    if (type === "loc_anim") {
        client.onLocAnim(payload.tile, payload.level, payload.shape, payload.rotation, payload.animId);
        return true;
    }
    return false;
}
