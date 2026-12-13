export class GfxRenderer {
    constructor(cache) { this.cache = cache; }

    drawFrame(manager, now, { actors, npcPlacement, playerById, playerPlacement, worldPlacement, matrix, translucentDraws, drawPass }) {
        const draw = ({model, effect}, placement) => {
            if (!placement) return;
            const {offset, yaw = 0, worldViewId, transform = matrix} = placement;
            this.drawModel(effect, model, {yaw, pitch: 0}, offset, transform, translucentDraws, drawPass,
                worldViewId, transform[15] - matrix[15]);
        };
        for (const instance of manager.updateWorld(now, this.cache)) draw(instance, worldPlacement(instance.effect));
        for (const { actor, model, effect } of manager.update(now, actors, this.cache)) {
            draw({model, effect}, npcPlacement(actor, effect.height));
        }
        if (!playerById) return;
        for (const { actor, model, effect } of manager.updatePlayers(now, playerById, this.cache)) {
            draw({model, effect}, playerPlacement(actor, effect.height));
        }
    }

    drawModel(effect, model, pose, offset, matrix, translucentDraws, drawPass, worldViewId, depthOffset) {
        if (model.opaqueEnd) drawPass(effect, model, pose, offset, 0, model.opaqueEnd, 0, worldViewId);
        if (model.opaqueEnd < model.count) {
            const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
            translucentDraws.push({
                worldViewId, depth: depth + depthOffset,
                draw: () => drawPass(effect, model, pose, offset, model.opaqueEnd, model.count, 3, worldViewId),
            });
        }
    }
}
