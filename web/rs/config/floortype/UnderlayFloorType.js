export class UnderlayFloorType {
    textureId = -1;
    textureSize = 128;
    blockShadow = true;

    decodeOpcode(opcode, buffer) {
        switch (opcode) {
            case 1: this.rgbColor = buffer.readMedium(); break;
            case 2: {
                const id = buffer.readUnsignedShort();
                this.textureId = id === 65535 ? -1 : id;
                break;
            }
            case 3: this.textureSize = buffer.readUnsignedShort(); break;
            case 4: this.blockShadow = false; break;
            case 5: break;
            default: throw new Error(`Unknown underlay opcode ${opcode}`);
        }
    }

    setHsl(rgb) {
        const r = ((rgb >> 16) & 255) / 256;
        const g = ((rgb >> 8) & 255) / 256;
        const b = (rgb & 255) / 256;
        const low = Math.min(r, g, b), high = Math.max(r, g, b);
        const light = (high + low) / 2;
        let hue = 0, sat = 0;
        if (high !== low) {
            const delta = high - low;
            sat = delta / (light < 0.5 ? high + low : 2 - high - low);
            if (high === r) hue = (g - b) / delta;
            else if (high === g) hue = 2 + (b - r) / delta;
            else hue = 4 + (r - g) / delta;
        }
        this.hueMultiplier = Math.max(1, Math.trunc(512 * (sat * Math.min(light, 1 - light))));
        this.hue = Math.trunc(this.hueMultiplier * (hue / 6));
        this.saturation = Math.min(255, Math.trunc(sat * 256));
        this.lightness = Math.trunc(light * 256);
    }
}
