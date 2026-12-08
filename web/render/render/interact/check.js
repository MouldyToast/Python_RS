// TSPS loc-use entry from scene hits. The world canvas invokes the primary entry.
export function getLocUseEntry(scene, event, selectedItem) {
    const hit = scene?.locsAt(event.clientX, event.clientY)[0];
    if (!hit) return;
    return {
        option: "Use",
        targetName: `${selectedItem.name} -> ${hit.name}`,
        targetId: hit.interactId,
        tile: {x: hit.tileX, y: hit.tileY},
        ctrl: event.ctrlKey,
    };
}
