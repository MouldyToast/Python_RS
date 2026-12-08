import { ByteBuffer } from "../../io/ByteBuffer.js";
import { OverlayFloorType } from "./OverlayFloorType.js";
import { UnderlayFloorType } from "./UnderlayFloorType.js";

function decodeFloor(Type, bytes) {
    const floor = new Type();
    const buffer = new ByteBuffer(bytes);
    for (let opcode; (opcode = buffer.readUnsignedByte()) !== 0;) {
        floor.decodeOpcode(opcode, buffer);
    }
    return floor;
}

function material(rgb, textureId) {
    return [rgb === 0xff00ff ? null : rgb ?? null, textureId < 0 ? null : textureId];
}

export async function loadFloorMaterials(index) {
    const [underlayFiles, overlayFiles] = await Promise.all([index.getArchive(1), index.getArchive(4)]);
    const underlays = {}, overlays = {}, components = {}, secondaryColors = {};
    for (const [id, data] of underlayFiles) {
        const type = decodeFloor(UnderlayFloorType, data);
        const entry = material(type.rgbColor, type.textureId);
        underlays[id] = entry;
        if (entry[0] == null) continue;
        type.setHsl(entry[0]);
        components[id + 1] = [type.hue, type.saturation, type.lightness, type.hueMultiplier, 1];
    }
    for (const [id, data] of overlayFiles) {
        const type = decodeFloor(OverlayFloorType, data);
        overlays[id] = material(type.primaryRgb, type.textureId);
        if (type.secondaryRgb !== -1) secondaryColors[id] = type.secondaryRgb;
    }
    return {underlays, overlays, components, secondaryColors};
}
