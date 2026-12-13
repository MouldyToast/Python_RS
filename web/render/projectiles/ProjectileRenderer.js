const RS_TO_RADIANS = 0.00306796157;

export class ProjectileRenderer {
    constructor(cache) { this.cache = cache; }

    drawFrame(manager, now, { resolve, level, baseX, baseZ, heightOrigin, matrix, translucentDraws, drawPass }) {
        for (const { projectile, active, age } of manager.update(now, resolve)) {
            if ((projectile.sourcePlacement?.plane ?? projectile.launch.source.plane) !== level &&
                (projectile.targetPlacement?.plane ?? projectile.launch.target.plane) !== level) continue;
            const model = this.cache.prepare(projectile.launch.projectileId, age);
            if (!model || !active) continue;
            const { x, y, z } = projectile.getPosition();
            const { yaw, pitch } = projectile.getRotation();
            // Keep TSPS's packed pitch precision. Geometry has already flipped cache Y,
            // so the model's pitch rotates in the opposite direction in the draw shader.
            const pose = { yaw: yaw * RS_TO_RADIANS, pitch: -(pitch & 0x7f0) * RS_TO_RADIANS };
            const offset = [x / 128 - baseX - 32, heightOrigin - z / 128, y / 128 - baseZ - 32];
            if (model.opaqueEnd) drawPass(projectile, model, pose, offset, 0, model.opaqueEnd, 0);
            if (model.opaqueEnd < model.count) {
                const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
                translucentDraws.push({
                    depth, draw: () => drawPass(projectile, model, pose, offset, model.opaqueEnd, model.count, 3),
                });
            }
        }
    }

}
