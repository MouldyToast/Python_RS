export class SpotAnimType {
    sequenceId = -1;
    widthScale = 128;
    heightScale = 128;
    orientation = 0;
    ambient = 0;
    contrast = 0;

    decodeOpcode(opcode, buffer) {
        switch (opcode) {
            case 1: this.modelId = buffer.readUnsignedShort(); break;
            case 2: this.sequenceId = buffer.readUnsignedShort(); break;
            case 3: this.modelId = buffer.readInt(); break;
            case 4: this.widthScale = buffer.readUnsignedShort(); break;
            case 5: this.heightScale = buffer.readUnsignedShort(); break;
            case 6: this.orientation = buffer.readUnsignedShort(); break;
            case 7: this.ambient = buffer.readUnsignedByte(); break;
            case 8: this.contrast = buffer.readUnsignedByte(); break;
            case 9: buffer.readString(); break;
            case 10: break;
            case 42: buffer.readUnsignedShort(); break;
            case 40:
            case 41: {
                const count = buffer.readUnsignedByte();
                const pairs = Array.from({ length: count }, () =>
                    [buffer.readUnsignedShort(), buffer.readUnsignedShort()]);
                if (opcode === 40) this.recolor = pairs;
                else this.retexture = pairs;
                break;
            }
            default: throw new Error(`Unknown spot animation opcode ${opcode}`);
        }
    }
}
