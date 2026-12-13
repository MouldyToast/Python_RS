export class GfxManager {
    npcs = new Map();
    players = new Map();
    world = new Set();

    spawnAtTile({id, tile, height, delay, worldViewId}, cycle) {
        if (id >= 0) this.world.add({spotId: id, tile, height, worldViewId, startCycle: cycle + delay});
    }

    clearWorldView(id) {
        for (const effect of this.world) {
            if (effect.worldViewId === id) this.world.delete(effect);
        }
    }

    *updateWorld(now, cache) {
        for (const effect of this.world) {
            const age = now / 20 - effect.startCycle;
            const model = cache.prepare(effect.spotId, age, false);
            if (model === null) this.world.delete(effect);
            else if (model && age >= 0) yield {model, effect};
        }
    }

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

    spawnAttachedToPlayer({ index, id, height, slot, delay }, clientCycle) {
        let entry = this.players.get(index);
        if (id < 0) {
            entry?.slots.delete(slot);
            if (entry?.slots.size === 0) this.players.delete(index);
            return;
        }
        if (!entry) {
            entry = { slots: new Map() };
            this.players.set(index, entry);
        }
        entry.slots.set(slot, { spotId: id, height, startCycle: clientCycle + delay });
    }

    clearNpc(id) { this.npcs.delete(id); }

    *update(now, actors, cache) {
        for (const [id, { spawn, slots }] of this.npcs) {
            const actor = actors.get(id);
            if (!actor || actor.spawn !== spawn) {
                this.npcs.delete(id);
                continue;
            }
            yield* this.updateSlots(now, actor, slots, cache);
            if (!slots.size) this.npcs.delete(id);
        }
    }

    *updatePlayers(now, playerById, cache) {
        for (const [id, entry] of this.players) {
            const actor = playerById(id);
            if (!actor || (entry.name !== undefined && actor.name !== entry.name)) {
                this.players.delete(id);
                continue;
            }
            entry.name = actor.name;
            yield* this.updateSlots(now, actor, entry.slots, cache);
            if (!entry.slots.size) this.players.delete(id);
        }
    }

    *updateSlots(now, actor, slots, cache) {
        for (const [slot, effect] of slots) {
            if (Math.floor(now / 20) >= effect.startCycle) effect.startTime ??= now;
            const age = effect.startTime === undefined ? -1 : (now - effect.startTime) / 20;
            const model = cache.prepare(effect.spotId, age, false);
            if (model === null) slots.delete(slot);
            else if (model) yield { actor, model, effect };
        }
    }
}
