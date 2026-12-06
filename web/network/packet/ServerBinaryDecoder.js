import { BitStream } from "../../game/sync/BitStream.js";
import { deriveRegionsFromTemplates } from "../../common/instance/InstanceTypes.js";

export function decodeServerPacket(type, bytes) {
    const reader = new BitStream(bytes);
    const readZoneX = () => (reader.byte() << 8) | ((reader.byte() - 128) & 255);
    if (type === "rebuild_normal") {
        reader.pos = (bytes.length - 4) * 8;
        const regionX = readZoneX();
        const low = (reader.byte() - 128) & 255;
        return { type, payload: { regionX, regionY: (reader.byte() << 8) | low } };
    }
    if (type !== "rebuild_region") throw new Error("Unknown rebuild packet");
    const forceReload = ((128 - reader.byte()) & 255) === 1;
    const regionX = readZoneX();
    const regionY = reader.readBits(16);
    const keyCount = reader.readBits(16);
    const templateChunks = Array.from({ length: 4 }, () =>
        Array.from({ length: 13 }, () =>
            Array.from({ length: 13 }, () => reader.readBits(1) ? reader.readBits(26) : -1)));
    reader.pos = Math.ceil(reader.pos / 8) * 8;
    const xteaKeys = Array.from({ length: keyCount }, () =>
        Array.from({ length: 4 }, () => reader.signed(32)));
    const mapRegions = deriveRegionsFromTemplates(templateChunks);
    return { type, payload: { regionX, regionY, forceReload, templateChunks, xteaKeys, mapRegions } };
}
