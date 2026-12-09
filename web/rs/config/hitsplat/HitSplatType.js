// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../../io/ByteBuffer.js";
import { Type } from "../Type.js";
export class HitSplatType extends Type {
    fontId = -1;
    textColor = 0xffffff;
    textPattern = "";
    leftSpriteId = -1;
    leftSpriteId2 = -1;
    middleSpriteId = -1;
    rightSpriteId = -1;
    iconSpriteId = -1;
    xOffset = 0;
    yOffset = 0;
    textOffsetY = 0;
    displayCycles = 70;
    fadeStartCycle = -1;
    compareType = -1;
    varbitId = -1;
    varpId = -1;
    multihitsplats;
    decodeOpcode(opcode, buffer) {
        if (opcode === 1) {
            this.fontId = buffer.readBigSmart();
        } else if (opcode === 2) {
            this.textColor = buffer.readMedium();
        } else if (opcode === 3) {
            this.leftSpriteId = buffer.readBigSmart();
        } else if (opcode === 4) {
            this.leftSpriteId2 = buffer.readBigSmart();
        } else if (opcode === 5) {
            this.middleSpriteId = buffer.readBigSmart();
        } else if (opcode === 6) {
            this.rightSpriteId = buffer.readBigSmart();
        } else if (opcode === 7) {
            this.xOffset = buffer.readShort();
        } else if (opcode === 8) {
            const b = buffer.readByte();
            if (b !== 0) {
                buffer.offset--;
            }
            this.textPattern = buffer.readString();
        } else if (opcode === 9) {
            this.displayCycles = buffer.readUnsignedShort();
        } else if (opcode === 10) {
            this.yOffset = buffer.readShort();
        } else if (opcode === 11) {
            this.fadeStartCycle = 0;
        } else if (opcode === 12) {
            this.compareType = buffer.readUnsignedByte();
        } else if (opcode === 13) {
            this.textOffsetY = buffer.readShort();
        } else if (opcode === 14) {
            this.fadeStartCycle = buffer.readUnsignedShort();
        } else if (opcode === 17 || opcode === 18) {
            let varbit = buffer.readUnsignedShort();
            if (varbit === 0xffff) varbit = -1;
            this.varbitId = varbit;
            let varp = buffer.readUnsignedShort();
            if (varp === 0xffff) varp = -1;
            this.varpId = varp;
            let defaultId = -1;
            if (opcode === 18) {
                defaultId = buffer.readUnsignedShort();
                if (defaultId === 0xffff) defaultId = -1;
            }
            const length = buffer.readUnsignedByte();
            const arr = new Array(length + 2);
            for(let i = 0; i <= length; i++){
                let v = buffer.readUnsignedShort();
                if (v === 0xffff) v = -1;
                arr[i] = v;
            }
            arr[length + 1] = defaultId;
            this.multihitsplats = arr;
        }
    }
}
