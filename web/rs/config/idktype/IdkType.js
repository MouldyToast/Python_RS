import { ByteBuffer } from "../../io/ByteBuffer.js";

export class IdkType {
    constructor(bytes) {
        const buffer = new ByteBuffer(bytes);
        this.modelIds = [];
        this.recolors = [];
        this.retextures = [];
        this.ifModelIds = [];
        for (let opcode; (opcode = buffer.readUnsignedByte());) {
            if (opcode === 1) this.bodyPartyId = buffer.readUnsignedByte();
            else if (opcode === 3) this.nonSelectable = true;
            else if (opcode === 2 || opcode === 5) {
                this.modelIds = Array.from({length: buffer.readUnsignedByte()}, () =>
                    opcode === 2 ? buffer.readUnsignedShort() : buffer.readInt());
            } else if (opcode === 40 || opcode === 41) {
                const pairs = opcode === 40 ? this.recolors : this.retextures;
                for (let i = buffer.readUnsignedByte(); i > 0; i--)
                    pairs.push([buffer.readUnsignedShort(), buffer.readUnsignedShort()]);
            } else if (opcode >= 60 && opcode < 80) {
                this.ifModelIds[opcode % 10] = opcode < 70 ? buffer.readUnsignedShort() : buffer.readInt();
            } else throw new Error("Unknown identity kit opcode " + opcode);
        }
    }
}
