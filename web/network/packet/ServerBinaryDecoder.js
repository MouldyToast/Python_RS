import { BitStream } from "../../game/sync/BitStream.js";
import { deriveRegionsFromTemplates } from "../../common/instance/InstanceTypes.js";

export function decodeServerPacket(type, bytes) {
    if (type === "projectile") return { type, payload: decodeProjectile(bytes) };
    if (type === "npc_spot" || type === "player_spot" || type === "sound") {
        const length = type === "sound" ? 5 : 9;
        if (bytes.length !== length) throw new RangeError("Invalid rev 243 effect packet length");
        const view = new DataView(bytes.buffer, bytes.byteOffset, length);
        if (type === "sound") {
            return { type, payload: { soundId: view.getUint16(0), loops: bytes[2], delay: view.getUint16(3) } };
        }
        if (type === "player_spot") {
            const id = view.getUint16(1, true);
            return { type, payload: {
                index: view.getUint16(7, true), id: id === 65535 ? -1 : id,
                height: view.getUint16(3, true), delay: view.getUint16(5, true),
                slot: (128 - bytes[0]) & 255,
            } };
        }
        return { type, payload: {
            index: ((bytes[0] - 128) & 255) | (bytes[1] << 8),
            height: view.getUint16(2), delay: view.getUint16(4),
            id: view.getUint16(6) === 65535 ? -1 : view.getUint16(6),
            slot: (128 - bytes[8]) & 255,
        } };
    }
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

function decodeProjectile(bytes) {
    if (bytes.length !== 27) throw new RangeError("Invalid rev 243 PROJANIM_SPECIFIC_V4 length");
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const unadd = index => (bytes[index] - 128) & 255;
    const altShort = index => (bytes[index + 1] << 8) | unadd(index);
    const actor = raw => raw === 0 ? undefined : {
        kind: raw & 0x800000 ? "player" : "npc",
        serverId: raw & 0x800000 ? 0xffffff - raw : raw - 1,
    };
    const endpoint = (coordinate, actorRef) => ({
        tileX: (coordinate >>> 14) & 0x3fff,
        tileY: coordinate & 0x3fff,
        plane: coordinate >>> 28,
        actor: actorRef,
    });
    return {
        projectileId: altShort(14),
        source: endpoint(view.getUint32(4),
            actor(bytes[18] | (bytes[19] << 8) | (bytes[20] << 16))),
        target: endpoint(view.getUint32(0, true),
            actor((bytes[9] << 16) | bytes[10] | (bytes[11] << 8))),
        sourceHeight: altShort(16),
        endHeight: altShort(23),
        slope: unadd(8),
        startPos: (bytes[25] << 8) | unadd(26),
        startCycleOffset: view.getUint16(12),
        endCycleOffset: altShort(21),
    };
}
