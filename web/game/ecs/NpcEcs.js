// Server tile and sequence state for ordinary NPCs in the observer's root world.
const dx = [-1, 0, 1, -1, 1, -1, 0, 1];
const dz = [-1, -1, -1, 0, 0, 1, 1, 1];
const walkDirection = [5, 6, 7, 3, 4, 0, 1, 2];
const spawnDirection = [6, 5, 3, 0, 1, 2, 4, 7];

export class NpcEcs {
    constructor() {
        this.actors = new Map();
    }

    applyNpcInfoFrame(frame, receivedAt, tick) {
        for (const id of frame.removals) this.actors.delete(id);
        for (const n of frame.spawns) {
            const actor = this.actors.get(n.npcId) ?? {};
            Object.assign(actor, { baseType: n.typeId, x: n.tileX, z: n.tileY,
                level: n.level, rotation: n.rot, direction: spawnDirection[n.rot >> 8] });
            this.actors.set(n.npcId, actor);
        }
        for (const { npcId, directions } of frame.movements) {
            const actor = this.actors.get(npcId);
            for (const direction of directions) {
                actor.x += dx[direction];
                actor.z += dz[direction];
                actor.direction = walkDirection[direction];
                actor.rotation = spawnDirection.indexOf(actor.direction) << 8;
            }
        }
        for (const [id, block] of frame.updateBlocks) {
            if (block.faceEntity !== undefined) this.actors.get(id).interactionIndex = block.faceEntity;
            if (block.seq) {
                this.actors.get(id).action = { stamp: tick, seqId: block.seq.id,
                    delay: block.seq.delay, receivedAt };
            }
        }
    }

    visibleNpcs(metadata, now) {
        const visible = [];
        for (const entry of metadata) {
            const actor = this.actors.get(entry.id);
            if (!actor || actor.baseType !== entry.baseType) continue;
            const action = actor.action;
            visible.push({ ...entry, ...actor, action: action
                ? { ...action, age: (now - action.receivedAt) / 20 }
                : entry.action });
        }
        return visible;
    }
}
