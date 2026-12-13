// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { ByteBuffer } from "../../io/ByteBuffer.js";

export class WorldEntityType {
    basePlane = 0;
    baseXOffset = 0;
    baseYOffset = 0;
    boundsX = 0;
    boundsY = 0;
    boundsWidth = 0;
    boundsHeight = 0;
    name = "null";
    isInteractable = false;
    actions = Array(5).fill(null);
    idleAnimationId = -1;
    spriteId = -1;
    sceneTintHsl = 39188;

    decode(data) {
        const buffer = new ByteBuffer(data);
        for (let opcode; (opcode = buffer.readUnsignedByte()) !== 0;) {
            switch (opcode) {
                case 2: this.basePlane = buffer.readUnsignedByte(); break;
                case 4: this.baseXOffset = buffer.readShort(); break;
                case 5: this.baseYOffset = buffer.readShort(); break;
                case 6: this.boundsX = buffer.readShort(); break;
                case 7: this.boundsY = buffer.readShort(); break;
                case 8: this.boundsWidth = buffer.readUnsignedShort(); break;
                case 9: this.boundsHeight = buffer.readUnsignedShort(); break;
                case 12: this.name = buffer.readString(); break;
                case 14: this.isInteractable = true; break;
                case 15: case 16: case 17: case 18: case 19: {
                    const action = buffer.readString();
                    this.actions[opcode - 15] = action.toLowerCase() === "hidden" ? null : action;
                    this.isInteractable = true;
                    break;
                }
                case 20: buffer.readUnsignedShort(); break;
                case 23: case 24: buffer.readUnsignedByte(); break;
                case 25: this.idleAnimationId = buffer.readUnsignedShort(); break;
                case 26: this.spriteId = buffer.readBigSmart(); break;
                case 27: this.sceneTintHsl = buffer.readUnsignedShort(); break;
                default: throw new RangeError(`Unknown world entity type opcode ${opcode}`);
            }
        }
    }
}
