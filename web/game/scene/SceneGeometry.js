// Adapted from TSPS game/scene/SceneGeometry.ts.
export function sceneTileHeight(host, x, y, plane, anchorX = x, anchorY = y) {
    const samplePlane = host.getHeightSamplePlaneForTile(Math.floor(anchorX), Math.floor(anchorY), plane);
    return host.getTileHeightAtPlane(x, y, samplePlane);
}
