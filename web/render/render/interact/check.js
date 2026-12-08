import { InteractType } from "../../InteractType.js";

export function checkInteractions(host) {
    const click = host.interactionClick;
    host.interactionClick = undefined;
    if (!click || click.socket.readyState !== WebSocket.OPEN ||
        click.client.clientState.selectedItem !== click.selectedItem) return;

    const ray = host.screenToRay(click.clientX, click.clientY);
    const hits = ray ? host.sceneRaycaster.raycast(ray, {maxHits: 1000, basePlane: host.getPlayerRawPlane(), focalPx: ray.focalPx}) : [];
    const hit = hits.find(hit => hit.interactType === InteractType.LOC);
    if (!hit) {
        click.client.clearItemSelection();
        return;
    }

    const menuEntry = {
        option: "Use",
        targetId: hit.interactId,
        targetName: `${click.selectedItem.name} -> ${hit.name}`,
        tile: {x: hit.tileX, y: hit.tileY},
        ctrl: click.ctrlKey,
        onClick: entry => click.client.useSelectedItemOnFromMenu(entry, click.socket),
    };
    menuEntry.onClick(menuEntry);
}
