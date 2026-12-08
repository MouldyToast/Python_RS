// TSPS builds world-space triangles from the NPC pose using the draw transform.
export function buildNpcModelHighlightTriangles(geometry, worldX, ground, worldZ, heading) {
    if (!geometry?.length) return;
    const cos = Math.cos(heading), sin = Math.sin(heading);
    const points = [];
    for (let i = 0; i < geometry.length; i += 27) {
        // Fully transparent faces have no visible surface to pick.
        const material = geometry[i + 8];
        if (((material - Math.floor(material)) * 2048) % 256 === 255) continue;
        for (let j = i; j < i + 27; j += 9) {
            const x = geometry[j], z = geometry[j + 2];
            points.push([worldX + x * cos - z * sin, ground + geometry[j + 1], worldZ + x * sin + z * cos]);
        }
    }
    return points;
}
