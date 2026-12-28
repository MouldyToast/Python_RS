import { npcActorId } from "../../../game/ecs/NpcEcs.js";
import { applyNpcSpecificEffect } from "../../../game/sync/NpcSpecificEffects.js";
import { registerWorldSpotAnimation } from "../../../render/render/overlays4.js";

export function handleInboundWorld(client, type, payload, worldView, receivedAt) {
    if (type === "varp_long") {
        client.enqueueWidgetWork(() => client.cs2Vm?.varManager.setVarpLong(payload.varpId, payload.value));
        return true;
    }
    if (type === "projectile") {
        client.clientState.projectileManager.launch(payload, receivedAt, client.renderer?.resolveProjectileEndpoint);
        client.renderer?.requestProjectileDraw?.();
        return true;
    }
    if (type === "world_spot" || type === "npc_spot" || type === "player_spot") {
        const gfx = client.clientState.gfxManager;
        const cycle = Math.floor(receivedAt / 20);
        if (type === "world_spot") registerWorldSpotAnimation(gfx, payload, cycle);
        else if (type === "player_spot") gfx.spawnAttachedToPlayer(payload, cycle);
        else applyNpcSpecificEffect(client.npcEcs, gfx, {
            ...payload, index: npcActorId(payload.index, worldView?.id),
        }, cycle);
        client.renderer?.requestEffectDraw?.();
        return true;
    }
    if (type === "camera_target" || type === "camera_reset") {
        // The bridge places rebuilds and WORLDENTITY_INFO before actor targets.
        // Bind the allocation, never just the reusable world-view number.
        const boat = payload?.kind === 2 ? client.worldViewManager.getWorldEntity(payload.index) : undefined;
        client.clientState.cameraTarget = boat?.hasPosition && client.activeWorldEntityIds.includes(boat.worldViewId)
            ? boat : undefined;
        client.clientState.helmHeading = undefined;
        client.renderer?.requestEffectDraw?.();
        return true;
    }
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
        client.worldRenderer?.applyWorldEntityLoc(worldView.id, type, payload, receivedAt);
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
