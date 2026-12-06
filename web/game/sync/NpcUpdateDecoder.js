import { BitStream } from "./BitStream.js";

// NpcInfoFrame follows TSPS game/sync/NpcUpdateDecoder. The bit layout,
// direction indices and alternate byte orders here are revision 243 V6.
const typeWidths = [12, 14, 17, 24];
const rotations = [768, 1024, 1280, 512, 1536, 256, 0, 1792];
const movementDirections = [5, 6, 7, 3, 4, 0, 1, 2];

function readBlock(s, clientCycle) {
    let mask = s.byte();
    if (mask & 4) mask |= s.byte() << 8;
    if (mask & 0x2000) mask |= s.byte() << 16;
    if (mask & 0x200000) mask |= s.byte() << 24;
    const supported = 0x400 | 4 | 0x2000 | 0x200000 | 0x800 | 0x80 | 8 | 2 | 0x10000 | 0x1000000;
    if (mask & ~supported) throw new Error("Unsupported NPC_INFO mask " + mask.toString(16));
    const block = {};
    if (mask & 0x800) block.visibleOps = (s.byte() - 128) & 255;
    if (mask & 0x80) {
        block.say = "";
        for (let ch = s.byte(); ch; ch = s.byte()) block.say += String.fromCharCode(ch);
    }
    if (mask & 0x400) {
        const signed = value => (value << 24) >> 24;
        const altShort = () => ((s.byte() - 128) & 255) + 256 * s.byte();
        block.exactMove = {
            startDeltaX: signed(s.byte()), startDeltaY: signed(s.byte() - 128),
            endDeltaX: signed(-s.byte()), endDeltaY: signed(s.byte() - 128),
            startCycle: clientCycle + altShort(), endCycle: clientCycle + s.readBits(16),
            direction: altShort(),
        };
    }
    if (mask & 8) {
        const mode = (s.byte() - 128) & 255;
        if (mode === 24) block.faceEntity = -1;
        else if (mode === 8) {
            const x = s.smart(), y = s.smart();
            if (s.smart() !== 0x11) throw new Error("Unsupported NPC face-loc footprint");
            block.faceTile = { x, y };
        } else if (mode === 16 || mode === 80) {
            block.faceAngle = { angle: s.smart(), instant: Boolean(mode & 64) };
        } else {
            if (mode !== 0 || s.smart() !== 2) throw new Error("Unsupported NPC facing mode");
            const high = s.readBits(16);
            const player = high & 0x8000 ? (high & 0x7fff) * 65536 + s.readBits(16) : high;
            block.faceEntity = 0x10000 + player;
            block.fallbackAngle = s.smart();
        }
    }
    if (mask & 2) {
        const id = ((s.byte() - 128) & 255) + 256 * s.byte();
        block.seq = { id: id === 65535 ? -1 : id, delay: s.byte() };
    }
    if (mask & 0x10000) {
        block.hitsplats = Array.from({ length: s.byte() }, () => ({
            type: s.smart(), damage: s.smart(), delayCycles: s.smart(), maximum: s.smart(),
        }));
    }
    if (mask & 0x1000000) {
        block.healthBars = Array.from({ length: s.byte() }, () => {
            const id = s.smart(), cycleOffset = s.smart(), delayCycles = s.smart();
            if (cycleOffset !== 0) throw new Error("Unsupported NPC headbar transition");
            const health = s.byte();
            return { id, cycleOffset, delayCycles, health, health2: health };
        });
    }
    return block;
}

export class NpcUpdateDecoder {
    constructor() { this.reset(); }

    reset() {
        this.npcIndices = [];
        this.typeIds = new Map();
    }

    decode(buffer, { large, localTileX, localTileY, level, clientCycle = 0, worldViewId = -1 }) {
        const s = new BitStream(buffer);
        const count = s.byte();
        if (count > this.npcIndices.length) throw new Error("NPC_INFO observer slot mismatch");
        const removals = this.npcIndices.slice(count);
        const localNpcIds = [], pending = [], movements = [], spawns = [];
        for (const npcId of this.npcIndices.slice(0, count)) {
            if (s.readBits(1)) {
                const kind = s.readBits(2);
                if (kind === 3) { removals.push(npcId); continue; }
                if (kind === 2) throw new Error("Unsupported V6 traversal");
                if (kind === 1) {
                    movements.push({ npcId, directions: [movementDirections[s.readBits(3)]], traversals: [1] });
                }
                if (kind === 0 || s.readBits(1)) pending.push(npcId);
            }
            localNpcIds.push(npcId);
        }
        const width = large ? 8 : 6;
        let terminated = false;
        while (s.remaining >= 16) {
            const npcId = s.readBits(16);
            if (npcId === 65535) { terminated = true; break; }
            const typeId = s.readBits(typeWidths[s.readBits(2)]);
            const teleport = Boolean(s.readBits(1));
            if (s.readBits(1)) pending.push(npcId);
            const rot = rotations[s.readBits(3)];
            const tileX = localTileX + s.signed(width);
            if (s.readBits(1)) throw new Error("Unsupported V6 spawn clock");
            const tileY = localTileY + s.signed(width);
            spawns.push({ npcId, typeId, tileX, tileY, level, rot, teleport, worldViewId });
            localNpcIds.push(npcId);
        }
        if (pending.length && !terminated) throw new Error("Missing NPC_INFO terminator");
        s.pos = Math.ceil(s.pos / 8) * 8;
        const updateBlocks = new Map(pending.map(id => [id, readBlock(s, clientCycle)]));
        if (s.remaining) throw new Error("Trailing NPC_INFO bytes");
        const readded = new Set(spawns.filter(n => this.typeIds.get(n.npcId) === n.typeId).map(n => n.npcId));
        const removed = removals.filter(id => !readded.has(id));
        for (const id of removed) this.typeIds.delete(id);
        for (const n of spawns) this.typeIds.set(n.npcId, n.typeId);
        this.npcIndices = localNpcIds.slice();
        return { spawns, movements, removals: removed, updateBlocks, localNpcIds };
    }
}
