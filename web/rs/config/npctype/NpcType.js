import { EntityOps } from "../EntityOps.js";

export function npcTypeHasModel(type) {
    const ids = type?.modelIds;
    return !!ids && ids.length > 0 && ids.every(id => id >= 0);
}

const sequenceFields = {
    13: ["idle"], 14: ["walk"], 15: ["turnLeft"], 16: ["turnRight"],
    17: ["walk", "walkBack", "walkLeft", "walkRight"],
    114: ["run"], 115: ["run", "runBack", "runLeft", "runRight"],
    116: ["crawl"], 117: ["crawl", "crawlBack", "crawlLeft", "crawlRight"],
};

function nullableShort(buffer) {
    const value = buffer.readUnsignedShort();
    return value === 65535 ? -1 : value;
}

export function getNpcMovementSeqSet(visible, parent) {
    const own = visible.sequences;
    return parent && !(own.idle >= 0 || own.walk >= 0) ? parent.sequences : own;
}

export class NpcType {
    name = "null";
    actions = new Array(5);
    combatLevel = -1;
    isInteractable = true;
    drawMapDot = true;
    isFollower = false;
    lowPriorityFollowerOps = false;
    entityOps = new EntityOps();
    modelIds = [];
    chatheadModelIds = [];
    recolorFrom = [];
    recolorTo = [];
    retextureFrom = [];
    retextureTo = [];
    size = 1;
    footprintSize = -1;
    widthScale = 128;
    heightScale = 128;
    ambient = 0;
    contrast = 0;
    sequences = {};

    transform(varManager, loader) {
        if (!this.transforms) return;
        let index = -1;
        if (this.transformVarbit !== -1) index = varManager.getVarbit(this.transformVarbit);
        else if (this.transformVarp !== -1) index = varManager.getVarp(this.transformVarp);
        const id = this.transforms[index] ?? this.transforms.at(-1);
        if (id !== -1) return loader.load(id);
    }

    decodeOpcode(op, b) {
        if (sequenceFields[op]) {
            for (const field of sequenceFields[op]) this.sequences[field] = nullableShort(b);
        } else if ([1, 60, 61, 62].includes(op)) {
            const ids = Array.from({length: b.readUnsignedByte()}, () =>
                op >= 61 ? b.readInt() : b.readUnsignedShort());
            if (op === 1 || op === 61) this.modelIds = ids;
            else this.chatheadModelIds = ids;
        } else if (op === 2) {
            this.name = b.readString();
        } else if (op === 3) {
            b.readString();
        } else if (op >= 30 && op <= 34) {
            const action = b.readString();
            if (action.toLowerCase() !== "hidden") this.actions[op - 30] = action;
        } else if (op === 93) {
            this.drawMapDot = false;
        } else if (op === 95) {
            this.combatLevel = b.readUnsignedShort();
        } else if (op === 107) {
            this.isInteractable = false;
        } else if (op === 122) {
            this.isFollower = true;
        } else if (op === 123) {
            this.lowPriorityFollowerOps = true;
        } else if (op === 12) {
            this.size = b.readUnsignedByte();
        } else if (op === 40 || op === 41) {
            const from = op === 40 ? this.recolorFrom : this.retextureFrom;
            const to = op === 40 ? this.recolorTo : this.retextureTo;
            for (let n = b.readUnsignedByte(); n > 0; n--) {
                from.push(b.readUnsignedShort());
                to.push(b.readUnsignedShort());
            }
        } else if (op === 97) {
            this.widthScale = b.readUnsignedShort();
        } else if (op === 98) {
            this.heightScale = b.readUnsignedShort();
        } else if (op === 100) {
            this.ambient = b.readByte();
        } else if (op === 101) {
            this.contrast = b.readByte();
        } else if (op === 102) {
            this.headIconSpriteIds = [];
            this.headIconSpriteIndices = [];
            for (let mask = b.readUnsignedByte(); mask; mask >>= 1) {
                if (!(mask & 1)) continue;
                this.headIconSpriteIds.push(b.readBigSmart());
                this.headIconSpriteIndices.push(b.readUnsignedSmart() - 1);
            }
        } else if (op === 106 || op === 118) {
            this.transformVarbit = nullableShort(b);
            this.transformVarp = nullableShort(b);
            const fallback = op === 118 ? nullableShort(b) : -1;
            this.transforms = Array.from({length: b.readUnsignedByte() + 1}, () => nullableShort(b));
            this.transforms.push(fallback);
        } else if (op === 126) {
            this.footprintSize = b.readUnsignedShort();
        } else if (op === 249) {
            for (let n = b.readUnsignedByte(); n > 0; n--) {
                const string = b.readUnsignedByte();
                b.readMedium();
                if (string) b.readString();
                else b.readInt();
            }
        } else if (op === 251) {
            const index = b.readUnsignedByte();
            const subId = b.readUnsignedByte();
            this.entityOps.addSubOp(index, subId, b.readString());
        } else if (op === 252 || op === 253) {
            const index = b.readUnsignedByte();
            const subId = op === 253 ? b.readUnsignedShort() : undefined;
            const varpId = b.readUnsignedShort(), varbitId = b.readUnsignedShort();
            const min = b.readInt(), max = b.readInt(), name = b.readString();
            const condition = {varpId, varbitId, min, max, name};
            if (op === 252) this.entityOps.addConditionalOp(index, condition);
            else this.entityOps.addConditionalSubOp(index, subId, condition);
        } else if (op === 203) {
            const count = b.readUnsignedByte() + 1;
            b.offset += count * 5;
        } else if ([18, 42, 44, 45, 74, 75, 76, 77, 78, 79, 103, 124, 204, 211, 213, 214, 215, 216].includes(op)) {
            b.readUnsignedShort();
        } else if ([200, 201, 202, 205, 206, 207, 208, 209, 212].includes(op)) {
            b.readUnsignedByte();
        } else if (![99, 109, 111, 130, 145, 147, 210].includes(op)) {
            throw new Error("Unknown revision 243 NPC opcode " + op);
        }
    }
}
