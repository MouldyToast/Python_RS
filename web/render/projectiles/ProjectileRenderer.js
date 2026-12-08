export class ProjectileRenderer {
    constructor(cache) { this.cache = cache; }

    drawFrame(manager, now, { resolve, level, baseX, baseZ, matrix, translucentDraws, drawPass }) {
        for (const { projectile, pose, age } of manager.update(now, resolve)) {
            if (projectile.launch.source.plane !== level && projectile.launch.target.plane !== level) continue;
            const model = this.cache.prepare(projectile.launch.projectileId, age);
            if (!model || !pose) continue;
            const offset = [pose.x / 128 - baseX - 32, -pose.z / 128, pose.y / 128 - baseZ - 32];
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
