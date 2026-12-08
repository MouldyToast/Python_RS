export class GfxRenderer {
    constructor(cache) { this.cache = cache; }

    drawFrame(manager, now, { actors, position, playerById, playerPlacement, matrix, translucentDraws, drawPass }) {
        for (const { actor, model, effect } of manager.update(now, actors, this.cache)) {
            const offset = position(actor, effect.height);
            if (offset) this.drawModel(effect, model, { yaw: 0, pitch: 0 }, offset, matrix, translucentDraws, drawPass);
        }
        if (!playerById) return;
        for (const { actor, model, effect } of manager.updatePlayers(now, playerById, this.cache)) {
            const placement = playerPlacement(actor, effect.height);
            if (placement) {
                this.drawModel(effect, model, { yaw: placement.yaw, pitch: 0 }, placement.offset,
                    matrix, translucentDraws, drawPass);
            }
        }
    }

    drawModel(effect, model, pose, offset, matrix, translucentDraws, drawPass) {
        if (model.opaqueEnd) drawPass(effect, model, pose, offset, 0, model.opaqueEnd, 0);
        if (model.opaqueEnd < model.count) {
            const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
            translucentDraws.push({
                depth, draw: () => drawPass(effect, model, pose, offset, model.opaqueEnd, model.count, 3),
            });
        }
    }
}
