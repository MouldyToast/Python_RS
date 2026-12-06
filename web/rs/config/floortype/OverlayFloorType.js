export class OverlayFloorType {
    textureId = -1;
    secondaryTextureId = -1;
    secondaryRgb = -1;
    hideUnderlay = true;
    textureSize = 128;
    blockShadow = true;
    textureBrightness = 8;
    blendTexture = false;
    underwaterColor = 0x122b3d;
    waterOpacity = 16;

    decodeOpcode(opcode, buffer) {
        switch (opcode) {
            case 1: this.primaryRgb = buffer.readMedium(); break;
            case 2: this.textureId = buffer.readUnsignedByte(); break;
            case 3: {
                const id = buffer.readUnsignedShort();
                this.textureId = id === 65535 ? -1 : id;
                break;
            }
            case 5: this.hideUnderlay = false; break;
            case 6: buffer.readString(); break;
            case 7: this.secondaryRgb = buffer.readMedium(); break;
            case 8: break;
            case 9: this.textureSize = buffer.readUnsignedShort(); break;
            case 10: this.blockShadow = false; break;
            case 11: this.textureBrightness = buffer.readUnsignedByte(); break;
            case 12: this.blendTexture = true; break;
            case 13: this.underwaterColor = buffer.readMedium(); break;
            case 14: this.waterOpacity = buffer.readUnsignedByte(); break;
            case 15: {
                const id = buffer.readUnsignedShort();
                this.secondaryTextureId = id === 65535 ? -1 : id;
                break;
            }
            case 16: buffer.readUnsignedByte(); break;
            default: throw new Error(`Unknown overlay opcode ${opcode}`);
        }
    }
}
