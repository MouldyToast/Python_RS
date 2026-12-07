import { ByteBuffer } from "../../io/ByteBuffer.js";
import { DefaultsGroup } from "./DefaultsGroup.js";

export class GraphicsDefaults {
    compass = -1;
    mapEdge = -1;
    mapScenes = -1;
    mapFunctions = -1;
    headIconsPk = -1;
    headIconsPrayer = -1;
    headIconsHint = -1;
    mapMarkers = -1;
    crosses = -1;
    mapDots = -1;
    scrollBars = -1;
    modIcons = -1;
    headingIndicatorModels = [-1, -1];

    static async load(index) {
        const file = (await index.getArchive(DefaultsGroup.GRAPHICS))?.get(0);
        if (!file) throw new Error("GraphicsDefaults: File not found");
        const defaults = new GraphicsDefaults();
        defaults.decode(new ByteBuffer(file));
        return defaults;
    }

    decode(buffer) {
        for (let opcode; (opcode = buffer.readUnsignedByte()) !== 0;) this.decodeOpcode(opcode, buffer);
    }

    decodeOpcode(opcode, buffer) {
        switch (opcode) {
            case 1:
                buffer.readMedium();
                break;
            case 2:
            case 6:
                this.compass = buffer.readBigSmart();
                this.mapEdge = buffer.readBigSmart();
                this.mapScenes = buffer.readBigSmart();
                this.headIconsPk = buffer.readBigSmart();
                this.headIconsPrayer = buffer.readBigSmart();
                this.headIconsHint = buffer.readBigSmart();
                this.mapMarkers = buffer.readBigSmart();
                this.crosses = buffer.readBigSmart();
                this.mapDots = buffer.readBigSmart();
                this.scrollBars = buffer.readBigSmart();
                this.modIcons = buffer.readBigSmart();
                if (opcode === 6) buffer.readBigSmart();
                break;
            case 3:
                this.flamePalettes = Array.from({length: 3}, () =>
                    Array.from({length: 5}, () => buffer.readMedium()));
                break;
            case 4:
                this.headingIndicatorModels = [buffer.readBigSmart(), buffer.readBigSmart()];
                break;
            case 5:
                this.headingIndicatorModels = [buffer.readInt(), buffer.readInt()];
                break;
        }
    }
}
