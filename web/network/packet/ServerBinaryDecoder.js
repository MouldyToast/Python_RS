import { BitStream } from "../../game/sync/BitStream.js";
import { deriveRegionsFromTemplates } from "../../common/instance/InstanceTypes.js";
import { ByteBuffer } from "../../rs/io/ByteBuffer.js";

const unadd = byte => (byte - 128) & 255;
const slotIndex = value => value === 65535 ? -1 : value;

function requireLength(bytes, length) {
    if (bytes.length !== length) throw new RangeError(`Invalid revision-243 packet length (expected ${length})`);
}

function readScriptArray(reader, type) {
    const length = reader.readVarInt2();
    // Each element occupies at least one byte. Leave room for the final script ID.
    if (length < 0 || length > reader.data.byteLength - reader.offset - 4) {
        throw new RangeError("Invalid RUNCLIENTSCRIPT array length");
    }
    const values = new Array(length);
    for (let i = 0; i < length; i++) {
        if (type === "X") {
            values[i] = reader.readString();
        } else {
            const packed = reader.readVarInt2();
            values[i] = (packed >>> 1) ^ -(packed & 1);
        }
    }
    return values;
}

function decodeWidgetOrVarp(type, bytes, context) {
    switch (type) {
        case "if_open_top":
            requireLength(bytes, 2);
            return {type: "widget", payload: {action: "set_root", groupId: (bytes[1] << 8) | unadd(bytes[0]),
                ...(context?.transfers && {transfers: new Map(context.transfers)})}};
        case "if_open_sub": {
            requireLength(bytes, 7);
            const reader = new ByteBuffer(bytes);
            const payload = {action: "open_sub", groupId: reader.readUnsignedShort(),
                targetUid: reader.readInt(), mode: (128 - reader.readUnsignedByte()) & 255};
            for (const key of ["varps", "varbits", "hiddenUids", "mountId"]) {
                if (context?.[key]) payload[key] = context[key];
            }
            for (const key of ["preScripts", "postScripts"]) {
                if (!context?.[key]) continue;
                payload[key] = context[key].map(encoded => {
                    const data = Uint8Array.from(atob(encoded), ch => ch.charCodeAt(0));
                    const {scriptId, args} = decodeWidgetOrVarp("run_client_script", data).payload;
                    return {scriptId, args};
                });
            }
            return {type: "widget", payload};
        }
        case "if_close_sub":
            requireLength(bytes, 4);
            return {type: "widget", payload: {action: "close_sub", targetUid: new ByteBuffer(bytes).readInt()}};
        case "update_inv_stoptransmit":
            requireLength(bytes, 2);
            return {type: "widget", payload: {action: "inventory_stop_transmit",
                inventoryId: bytes[0] | (bytes[1] << 8)}};
        case "update_inv_full":
        case "update_inv_partial": {
            const reader = new ByteBuffer(bytes);
            const other = reader.readInt() < -70000;
            const id = reader.readUnsignedShort() + (other ? 32768 : 0);
            const full = type === "update_inv_full";
            const size = full ? reader.readUnsignedShort() : undefined;
            const entries = [];
            while (reader.offset < bytes.length && (!full || entries.length < size)) {
                const slot = full ? entries.length : reader.readUnsignedSmart();
                let count, itemId;
                if (full) {
                    count = (-reader.readUnsignedByte()) & 255;
                    if (count === 255) count = reader.readInt() >>> 0;
                    const low = unadd(reader.readUnsignedByte());
                    itemId = ((reader.readUnsignedByte() << 8) | low) - 1;
                } else {
                    itemId = reader.readUnsignedShort() - 1;
                    count = itemId < 0 ? 0 : reader.readUnsignedByte();
                    if (count === 255) count = reader.readInt() >>> 0;
                }
                entries.push({slot, itemId, count});
            }
            if (reader.offset !== bytes.length || (full && entries.length !== size)) throw new RangeError("Invalid inventory payload");
            return {type: "inventory", payload: {id, entries, size}};
        }
        case "run_weight":
            return {type: "run_weight", payload: {kg: new ByteBuffer(bytes).readShort()}};
        case "run_energy":
            requireLength(bytes, 2);
            return {type: "run_energy", payload: {units: new ByteBuffer(bytes).readUnsignedShort()}};
        case "update_stat": {
            requireLength(bytes, 7);
            const reader = new ByteBuffer(bytes);
            return {type: "stat", payload: {id: (128 - reader.readUnsignedByte()) & 255,
                xp: reader.readInt() >>> 0, invisibleBoost: (128 - reader.readUnsignedByte()) & 255,
                level: (-reader.readUnsignedByte()) & 255}};
        }
        case "if_set_object": {
            requireLength(bytes, 10);
            const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
            return {type: "widget", payload: {action: "set_item", uid: view.getInt32(4, true),
                itemId: slotIndex((bytes[8] << 8) | unadd(bytes[9])),
                quantity: (view.getUint16(0, true) << 16) | view.getUint16(2, true)}};
        }
        case "if_set_anim":
        case "if_set_npc_head": {
            requireLength(bytes, 6);
            const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
            const uid = view.getInt32(0);
            return {type: "widget", payload: type === "if_set_anim"
                ? {action: "set_animation", uid, animationId: slotIndex(view.getUint16(4, true))}
                : {action: "set_npc_head", uid, npcId: slotIndex(view.getUint16(4))}};
        }
        case "if_set_player_head":
            requireLength(bytes, 4);
            return {type: "widget", payload: {action: "set_player_head",
                uid: (bytes[2] << 24) | (bytes[3] << 16) | (bytes[0] << 8) | bytes[1]}};
        case "if_set_text": {
            const reader = new ByteBuffer(bytes);
            const uid = reader.readInt();
            const text = reader.readString();
            if (reader.offset !== bytes.length) throw new RangeError("Trailing IF_SETTEXT bytes");
            return {type: "widget", payload: {action: "set_text", uid, text}};
        }
        case "if_set_hide": {
            requireLength(bytes, 5);
            const uid = (bytes[1] << 24) | (bytes[0] << 16) | (bytes[3] << 8) | bytes[2];
            return {type: "widget", payload: {action: "set_hidden", uid, hidden: bytes[4] === 1}};
        }
        case "if_set_events_v2": {
            requireLength(bytes, 16);
            const view = new DataView(bytes.buffer, bytes.byteOffset, 16);
            return {type: "widget", payload: {
                action: "set_flags_range",
                flags: (bytes[2] << 24) | (bytes[3] << 16) | (bytes[0] << 8) | bytes[1],
                fromSlot: slotIndex((bytes[4] << 8) | unadd(bytes[5])),
                uid: view.getInt32(6, true),
                toSlot: slotIndex(view.getUint16(10, true)),
                opMask: view.getInt32(12, true),
            }};
        }
        case "trigger_ondialogabort":
            requireLength(bytes, 0);
            return {type: "widget", payload: {action: type}};
        case "run_client_script": {
            const reader = new ByteBuffer(bytes);
            const descriptor = reader.readString();
            const args = new Array(descriptor.length);
            for (let index = args.length - 1; index >= 0; index--) {
                switch (descriptor[index]) {
                    case "s": args[index] = reader.readString(); break;
                    case "Ï": args[index] = reader.readLong(); break;
                    case "W":
                    case "X": args[index] = readScriptArray(reader, descriptor[index]); break;
                    case "i": args[index] = reader.readInt(); break;
                    default: throw new Error(`Unknown RUNCLIENTSCRIPT argument type ${descriptor[index]}`);
                }
            }
            const scriptId = reader.readInt();
            if (reader.offset !== bytes.length) throw new RangeError("Trailing RUNCLIENTSCRIPT bytes");
            return {type: "widget", payload: {action: "run_script", scriptId, args, ...(context?.promptId && {promptId: context.promptId})}};
        }
        case "set_player_op": {
            const reader = new ByteBuffer(bytes);
            const slot = (128 - reader.readUnsignedByte()) & 255;
            const option = reader.readString();
            const priority = reader.readUnsignedByte() === 127;
            if (reader.offset !== bytes.length || slot < 1 || slot > 8) throw new RangeError("Invalid SET_PLAYER_OP");
            return {type, payload: {slot, option: option === "null" ? "" : option, priority}};
        }
        case "hide_obj_ops":
        case "hide_npc_ops":
            requireLength(bytes, 1);
            return {type, payload: {hidden: bytes[0] === 1}};
        case "varp_small":
            requireLength(bytes, 3);
            return {type: "varp", payload: {
                varpId: (bytes[2] << 8) | unadd(bytes[1]),
                value: (unadd(bytes[0]) << 24) >> 24,
            }};
        case "varp_large":
            requireLength(bytes, 6);
            return {type: "varp", payload: {
                varpId: (bytes[4] << 8) | unadd(bytes[5]),
                value: (bytes[1] << 24) | (bytes[0] << 16) | (bytes[3] << 8) | bytes[2],
            }};
        case "varp_long": {
            requireLength(bytes, 10);
            const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
            const word = i => (view.getUint16(i + 2) << 16) | view.getUint16(i);
            const value = (BigInt(word(0)) << 32n) | BigInt(word(4) >>> 0);
            return {type, payload: {varpId: view.getUint16(8, true), value}};
        }
        case "varp_reset":
            requireLength(bytes, 0);
            return {type, payload: {}};
    }
}

function decodeScenery(type, bytes, {buildBase, zone, worldViewId, level} = {}) {
    const unneg = byte => (-byte) & 255;
    const unsub = byte => (128 - byte) & 255;
    const signed = byte => (byte << 24) >> 24;
    if (type === "zone_partial" || type === "zone_full") {
        requireLength(bytes, 3);
        if (!buildBase) throw new RangeError("Missing revision-243 zone base");
        const full = type === "zone_full";
        return {type, payload: {
            level: full ? unneg(bytes[2]) : unadd(bytes[0]),
            x: buildBase[0] + signed(unadd(bytes[1])),
            y: buildBase[1] + signed(full ? unneg(bytes[0]) : unsub(bytes[2])),
        }};
    }
    if (type === "map_anim" || type === "map_anim_specific") {
        const specific = type === "map_anim_specific";
        requireLength(bytes, specific ? 8 : 6);
        if (specific ? !buildBase : !zone) return {type: "loc_without_zone"};
        const local = specific ? bytes[2] : unneg(bytes[3]);
        const x = (specific ? buildBase[0] + (bytes[1] & 248) : zone.x) + ((local >> 4) & 7);
        const y = (specific ? buildBase[1] + (bytes[0] & 248) : zone.y) + (local & 7);
        return {type: "world_spot", payload: {
            tile: {x, y, level: specific ? level ?? 0 : zone.level}, worldViewId,
            id: specific ? unadd(bytes[6]) | bytes[7] << 8 : unadd(bytes[1]) | bytes[2] << 8,
            delay: specific ? bytes[4] << 8 | bytes[5] : bytes[4] | bytes[5] << 8,
            height: bytes[specific ? 3 : 0],
        }};
    }
    if (type !== "loc_del" && type !== "loc_anim" && type !== "loc_add_change_v3" && type !== "loc_add_change_v4") return;
    if (!zone) return {type: "loc_without_zone"};
    const reader = new ByteBuffer(bytes);
    const read = () => reader.readUnsignedByte();
    const ops = [];
    let locId, opFlags, coord, props, animId;
    if (type === "loc_del") {
        requireLength(bytes, 2);
        props = read();
        coord = unneg(read());
    } else if (type === "loc_anim") {
        requireLength(bytes, 4);
        coord = unneg(read());
        props = unadd(read());
        const low = unadd(read());
        animId = slotIndex(low | (read() << 8));
    } else if (type === "loc_add_change_v3") {
        opFlags = unsub(read());
        const count = unadd(read());
        for (let i = 0; i < count; i++) ops.push([unadd(read()), reader.readString()]);
        const low = read();
        locId = low | (read() << 8);
        coord = read();
        props = read();
    } else {
        props = unadd(read());
        coord = unsub(read());
        const count = unneg(read());
        for (let i = 0; i < count; i++) ops.push([unsub(read()), reader.readString()]);
        opFlags = unneg(read());
        locId = reader.readMedium();
    }
    if (reader.offset !== bytes.length) throw new RangeError("Invalid loc payload");
    const payload = {tile: {x: zone.x + ((coord >> 4) & 7), y: zone.y + (coord & 7)},
        level: zone.level, shape: (props >> 2) & 31, rotation: props & 3};
    if (type === "loc_del") return {type, payload};
    if (type === "loc_anim") return {type, payload: {...payload, animId}};
    return {type: "loc_add_change", payload: {...payload, locId, opFlags, ops}};
}

const messageText = new TextDecoder("windows-1252");

function decodeMessageGame(bytes) {
    const reader = new ByteBuffer(bytes);
    const readText = () => {
        const start = reader.offset;
        reader.readString();
        return messageText.decode(bytes.subarray(start, reader.offset - 1));
    };
    const chatType = reader.readUnsignedSmart();
    const hasName = reader.readUnsignedByte();
    if (hasName > 1) throw new RangeError("Invalid MESSAGE_GAME name flag");
    const from = hasName ? readText() : "";
    const text = readText();
    if (reader.offset !== bytes.length) throw new RangeError("Trailing MESSAGE_GAME bytes");
    return {chatType, from, text};
}

function readPositionDelta(reader) {
    const packedWidths = reader.byte();
    const readComponent = shift => {
        const width = [0, 8, 16, 32][(packedWidths >> shift) & 3];
        return width ? reader.signed(width) : 0;
    };
    return {x: readComponent(0), y: readComponent(2), z: readComponent(4), orientation: readComponent(6)};
}

// Revision 243 V7 packs both dimensions in one transformed byte and sends
// spawn coordinates relative to the root build area.
function decodeWorldEntityInfo(bytes, buildBase) {
    const reader = new BitStream(bytes);
    const oldCount = reader.byte();
    const oldUpdates = Array.from({length: oldCount}, () => {
        const updateType = reader.byte();
        if (updateType > 3) throw new RangeError("Invalid WORLDENTITY_INFO update");
        const positionDelta = updateType >= 2 ? readPositionDelta(reader) : undefined;
        if (updateType !== 0 && reader.byte() !== 0) {
            throw new RangeError("Unsupported WORLDENTITY_INFO update flags");
        }
        return {updateType, positionDelta};
    });
    const newSpawns = [];
    while (reader.remaining) {
        if (!buildBase) throw new Error("WORLDENTITY_INFO spawn requires the root build area");
        const entityIndex = reader.readBits(16);
        const drawMode = reader.byte();
        if (reader.byte() !== 128) throw new RangeError("Unsupported WORLDENTITY_INFO spawn flags");
        const configId = reader.readBits(16);
        const size = (128 - reader.byte()) & 255;
        const position = readPositionDelta(reader);
        position.x += buildBase[0] * 128;
        position.z += buildBase[1] * 128;
        position.orientation &= 2047;
        newSpawns.push({entityIndex, configId, drawMode, sizeX: size >> 4, sizeZ: size & 15, position});
    }
    return {oldCount, oldUpdates, newSpawns, buildBase};
}

function decodeRebuildWorldEntity(bytes, {worldViewId, configId, sizeX, sizeZ}) {
    const reader = new BitStream(bytes);
    const baseX = reader.readBits(16);
    const baseY = reader.readBits(16);
    const mapCount = reader.readBits(16);
    const templateChunks = Array.from({length: 4}, () =>
        Array.from({length: sizeX}, () =>
            Array.from({length: sizeZ}, () => reader.readBits(1) ? reader.readBits(26) : -1)));
    const mapRegions = deriveRegionsFromTemplates(templateChunks);
    if (reader.remaining >= 8 || mapRegions.length !== mapCount) {
        throw new RangeError("Invalid REBUILD_WORLDENTITY templates");
    }
    return {entityIndex: worldViewId, configId, sizeX, sizeZ, baseX, baseY, templateChunks, mapRegions};
}

function decodeHintArrow(bytes) {
    requireLength(bytes, 6);
    const reader = new ByteBuffer(bytes);
    const position = reader.readUnsignedByte();
    switch (position) {
        case 0: return {arrowType: 0};
        case 1: return {arrowType: 1, index: reader.readUnsignedShort()};
        case 10: return {arrowType: 3, index: reader.readUnsignedShort()};
        case 11: return {arrowType: 4, index: reader.readUnsignedShort(),
            height: (reader.readUnsignedByte() << 16) | reader.readUnsignedShort()};
        case 2:
        case 3:
        case 4:
        case 5:
        case 6: return {arrowType: 2, x: reader.readUnsignedShort(), y: reader.readUnsignedShort(),
            height: reader.readUnsignedByte(), position};
        default: throw new RangeError("Invalid revision-243 hint arrow type");
    }
}

export function decodeServerPacket(type, bytes, context) {
    if (type === "world_entity_info") return {type, payload: decodeWorldEntityInfo(bytes, context.buildBase)};
    if (type === "rebuild_worldentity") return {type, payload: decodeRebuildWorldEntity(bytes, context)};
    if (type === "camera_target") {
        requireLength(bytes, 5);
        const reader = new ByteBuffer(bytes);
        const kind = -reader.readUnsignedByte() & 255;
        return {type, payload: {kind, index: reader.data.getInt32(1, true)}};
    }
    if (type === "camera_reset") {
        requireLength(bytes, 0);
        return {type};
    }
    if (type === "set_interaction_mode" || type === "reset_interaction_mode") {
        requireLength(bytes, type === "set_interaction_mode" ? 4 : 2);
        return {type, payload: {worldId: new ByteBuffer(bytes).readShort(), tileMode: bytes[2], entityMode: bytes[3]}};
    }
    if (type === "chat_filter_settings") {
        requireLength(bytes, 2);
        return {type: "chat_filter_settings", payload: {publicChatMode: (-bytes[0]) & 255, tradeChatMode: bytes[1]}};
    }
    if (type === "chat_filter_private") {
        requireLength(bytes, 1);
        return {type: "chat_filter_settings", payload: {privateChatMode: bytes[0]}};
    }
    if (type === "hint_arrow") return {type, payload: decodeHintArrow(bytes)};
    if (type === "set_map_flag_v2") {
        requireLength(bytes, 4);
        const coordinate = new ByteBuffer(bytes).readInt();
        return {type: "destination", payload: coordinate === -1 ? undefined :
            {x: (coordinate >>> 14) & 0x3fff, y: coordinate & 0x3fff, level: (coordinate >>> 28) & 3}};
    }
    if (type === "message_game") return {type, payload: decodeMessageGame(bytes)};
    const scenery = decodeScenery(type, bytes, context);
    if (scenery) return scenery;
    const widgetOrVarp = decodeWidgetOrVarp(type, bytes, context);
    if (widgetOrVarp) return widgetOrVarp;
    if (type === "projectile") {
        const launch = decodeProjectile(bytes);
        if (context?.worldViewId !== undefined) {
            launch.source.worldViewId = launch.target.worldViewId = context.worldViewId;
        }
        return {type, payload: launch};
    }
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
    const mapCount = reader.readBits(16);
    const templateChunks = Array.from({ length: 4 }, () =>
        Array.from({ length: 13 }, () =>
            Array.from({ length: 13 }, () => reader.readBits(1) ? reader.readBits(26) : -1)));
    const mapRegions = deriveRegionsFromTemplates(templateChunks);
    if (reader.remaining >= 8 || mapRegions.length !== mapCount) {
        throw new RangeError("Invalid REBUILD_REGION templates");
    }
    return { type, payload: { regionX, regionY, forceReload, templateChunks, mapRegions } };
}

function decodeProjectile(bytes) {
    if (bytes.length !== 27) throw new RangeError("Invalid rev 243 PROJANIM_SPECIFIC_V5 length");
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
