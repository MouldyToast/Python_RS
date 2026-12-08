export class GfxManager {
    npcs = new Map();

    spawnAttachedToNpc(actor, { id, height, slot, delay }, clientCycle) {
        let slots = this.npcs.get(actor.id)?.slots;
        if (id < 0) {
            slots?.delete(slot);
            if (slots?.size === 0) this.npcs.delete(actor.id);
            return;
        }
        if (!slots || this.npcs.get(actor.id).spawn !== actor.spawn) {
            slots = new Map();
            this.npcs.set(actor.id, { spawn: actor.spawn, slots });
        }
        slots.set(slot, { spotId: id, height, startCycle: clientCycle + delay });
    }

    clearNpc(id) { this.npcs.delete(id); }

    *update(now, actors, cache) {
        for (const [id, { spawn, slots }] of this.npcs) {
            const actor = actors.get(id);
            if (!actor || actor.spawn !== spawn) {
                this.npcs.delete(id);
                continue;
            }
            for (const [slot, effect] of slots) {
                if (Math.floor(now / 20) >= effect.startCycle) effect.startTime ??= now;
                const age = effect.startTime === undefined ? -1 : (now - effect.startTime) / 20;
                const model = cache.prepare(effect.spotId, age, false);
                if (model === null) slots.delete(slot);
                else if (model) yield { actor, model, effect };
            }
            if (!slots.size) this.npcs.delete(id);
        }
    }
}
