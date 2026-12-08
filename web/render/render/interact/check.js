import { InteractType } from "../../InteractType.js";

export async function checkInteractions(host) {
    const click = host.interactionClick;
    host.interactionClick = undefined;
    if (!click || click.socket.readyState !== WebSocket.OPEN ||
        click.client.clientState.selectedItem !== click.selectedItem) return;

    const raycaster = host.sceneRaycaster;
    const maps = host.mapManager?.renderMeshes;
    const ray = host.screenToRay(click.clientX, click.clientY);
    host.pendingInteractionClick = click;
    let hits;
    try {
        hits = ray ? await raycaster.raycast(ray, {
            maxHits: 1000, basePlane: host.getPlayerRawPlane(), focalPx: ray.focalPx,
        }) : [];
        if (host.pendingInteractionClick !== click || host.sceneRaycaster !== raycaster ||
            host.mapManager?.renderMeshes !== maps ||
            click.socket.readyState !== WebSocket.OPEN ||
            click.client.clientState.selectedItem !== click.selectedItem) return;
    } finally {
        if (host.pendingInteractionClick === click) host.pendingInteractionClick = undefined;
    }
    const hit = hits.find(hit => hit.interactType === InteractType.LOC);
    if (!hit) {
        click.client.clearItemSelection();
        return;
    }

    const menuEntry = {
        option: "Use",
        targetId: hit.interactId,
        targetName: `${click.selectedItem.name} -> ${hit.name ?? "null"}`,
        tile: {x: hit.tileX, y: hit.tileY},
        ctrl: click.ctrlKey,
        onClick: entry => click.client.useSelectedItemOnFromMenu(entry, click.socket),
    };
    menuEntry.onClick(menuEntry);
}
