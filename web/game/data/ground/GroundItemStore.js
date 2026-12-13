import { ObjStackability } from "../../../rs/config/objtype/ObjStackability.js";

const tileKey = (x, y, level, worldViewId) => `${worldViewId ?? -1},${x},${y},${level}`;

export class GroundItemStore {
    stacksById = new Map();
    pilesByTile = new Map();
    types = new Map();

    update(snapshot) {
        const next = new Map();
        const piles = new Map();
        for (const {uid, itemId, count, x, z, level, opFlags, worldViewId} of snapshot) {
            const previous = this.stacksById.get(uid);
            const stack = previous?.quantity === count && previous.opFlags === opFlags && previous.worldViewId === worldViewId &&
                previous.itemId === itemId && previous.tile.x === x && previous.tile.y === z && previous.tile.level === level
                ? previous : {id: uid, itemId, quantity: count, tile: {x, y: z, level}, opFlags,
                    ...(worldViewId === undefined ? {} : {worldViewId})};
            next.set(uid, stack);
            const key = tileKey(x, z, level, worldViewId);
            if (!piles.has(key)) piles.set(key, []);
            piles.get(key).push(stack);
        }
        for (const [key, pile] of piles) {
            const existing = this.pilesByTile.get(key);
            if (!existing) continue;
            const byId = new Map(pile.map(stack => [stack.id, stack]));
            const ordered = [];
            for (const stack of existing) {
                if (byId.has(stack.id)) ordered.push(byId.get(stack.id));
                byId.delete(stack.id);
            }
            piles.set(key, ordered.concat([...byId.values()]));
        }
        this.stacksById = next;
        this.pilesByTile = piles;
    }

    getAllStacks() { return this.stacksById.values(); }
    getStackById(id) { return this.stacksById.get(id); }
    getStacksAt(x, y, level, worldViewId) { return this.pilesByTile.get(tileKey(x, y, level, worldViewId)) ?? []; }

    getPileAt(x, y, level, worldViewId) {
        const pile = this.getStacksAt(x, y, level, worldViewId);
        let best = 0, value = -Infinity;
        for (let i = 0; i < pile.length; i++) {
            const stack = pile[i];
            const type = this.types.get(stack.itemId);
            const cost = (type?.price ?? 0) *
                (type?.stackability === ObjStackability.ALWAYS ? Math.min(stack.quantity + 1, 2147483647) : 1);
            if (cost > value) {
                value = cost;
                best = i;
            }
        }
        if (best > 0) pile.unshift(pile.splice(best, 1)[0]);
        return pile.slice();
    }
}
