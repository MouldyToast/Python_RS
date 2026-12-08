export class GfxRenderer {
    constructor(cache) { this.cache = cache; }

    drawFrame(manager, now, { actors, position, matrix, translucentDraws, drawPass }) {
        for (const { actor, model, effect } of manager.update(now, actors, this.cache)) {
            const offset = position(actor, effect.height);
            if (!offset) continue;
            const pose = { yaw: 0, pitch: 0 };
            if (model.opaqueEnd) drawPass(effect, model, pose, offset, 0, model.opaqueEnd, 0);
            if (model.opaqueEnd < model.count) {
                const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
                translucentDraws.push({
                    depth, draw: () => drawPass(effect, model, pose, offset, model.opaqueEnd, model.count, 3),
                });
            }
        }
    }
}
