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

    // Pinned OverlayFloorType.setHsl followed by ColorUtil.packHsl.
    static packedHsl(rgb) {
        const r = (rgb >> 16 & 255) / 256, g = (rgb >> 8 & 255) / 256, b = (rgb & 255) / 256;
        const low = Math.min(r, g, b);
        const high = Math.max(r, g, b);
        const light = (low + high) / 2;
        const delta = high - low;
        let hue = 0, sat = 0;
        if (delta) {
            sat = delta / (light < 0.5 ? low + high : 2 - high - low);
            if (high === r) hue = (g - b) / delta;
            else if (high === g) hue = 2 + (b - r) / delta;
            else hue = 4 + (r - g) / delta;
        }
        const l = Math.trunc(light * 256);
        let saturation = Math.min(255, Math.trunc(sat * 256));
        for (const threshold of [179, 192, 217, 243]) if (l > threshold) saturation >>= 1;
        return ((Math.trunc(hue / 6 * 256 / 4) << 10) + ((saturation >> 5) << 7) + (l >> 1)) & 65535;
    }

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
