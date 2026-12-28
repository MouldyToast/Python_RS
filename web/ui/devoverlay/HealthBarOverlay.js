export function initHealthBarAssets(loader) {
    const ids = new Set();
    for (const id of [0, 2, 11]) {
        const definition = loader.load(id);
        if (definition?.backSpriteId >= 0) ids.add(definition.backSpriteId);
        if (definition?.frontSpriteId >= 0) ids.add(definition.frontSpriteId);
    }
    return Array.from(ids, id => [id]);
}

// Revision 243 headbars emitted by the NPC_INFO producer.
export function drawHealthBar(draw, bar, cycle, x, y) {
    const definition = draw.definitions?.healthBars.load(bar.id);
    const segments = definition?.width ?? (bar.id === 2 ? 40 : 30);
    const name = "standard_health_" + segments;
    const fadeStart = definition?.int3 ?? (bar.id === 2 ? 280 : -1);
    const fadeDuration = (definition?.int5 ?? 300) - fadeStart;
    const alpha = fadeStart >= 0 && fadeDuration > 0
        ? Math.min(1, Math.trunc((bar.end - cycle) * 256 / fadeDuration) / 255) : 1;
    const empty = draw.sprite(definition?.backSpriteId >= 0 ? definition.backSpriteId : name + ",1");
    const full = draw.sprite(definition?.frontSpriteId >= 0 ? definition.frontSpriteId : name + ",0");
    if (!empty || !full) return;
    const left = Math.round(x - empty.width / 2), top = Math.round(y - empty.height);
    draw.image(empty, left, top, 1, alpha);
    const width = Math.max(bar.health > 0 ? 1 : 0, Math.floor(full.width * bar.health / segments));
    if (width) draw.image(full, left, top, Math.min(1, width / full.width), alpha);
}
