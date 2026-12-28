// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { markWidgetInteractionDirty } from "./WidgetInteraction.js";
import { GroupCache } from "../rs/cache/CacheIndex.js";
import { ByteBuffer } from "../rs/io/ByteBuffer.js";

const listenerNames = [
    "onLoad",
    "onMouseOver",
    "onMouseLeave",
    "onTargetLeave",
    "onTargetEnter",
    "onVarTransmit",
    "onInvTransmit",
    "onStatTransmit",
    "onTimer",
    "onOp",
    "onMouseRepeat",
    "onClick",
    "onClickRepeat",
    "onRelease",
    "onHold",
    "onDrag",
    "onDragComplete",
    "onScroll",
];

export class WidgetLoader {
    constructor(interfacesIndex) {
        this.groups = new GroupCache(async groupId => {
            const files = await interfacesIndex.getArchive(groupId);
            if (!files?.size) return;

            const widgets = new Map();
            let root;
            for (const [fileId, data] of files) {
                const uid = (groupId << 16) | fileId;
                const widget = this.decodeWidget(uid, data);
                widgets.set(uid, widget);
                if (widget.parentUid === -1 && (!root || fileId === 0)) root = widget;
            }
            return { root, widgets };
        }, 128);
    }

    loadWidgetGroup(groupId) {
        return this.groups.get(groupId);
    }

    decodeWidget(uid, data) {
        if (data[0] !== 0xff) throw new Error(`Unsupported widget format for widget ${uid}`);
        return this.decodeIf3(uid, data);
    }

    decodeIf3(uid, data) {
        const buf = new ByteBuffer(data);
        buf.readByte(); // skip version marker
        const groupId = (uid >>> 16) & 0xffff;
        const fileId = uid & 0xffff;
        const type = buf.readByte();
        const contentType = buf.readUnsignedShort();
        const rawX = buf.readShort();
        const rawY = buf.readShort();
        const rawWidth = buf.readUnsignedShort();
        const rawHeight = type === 9 ? buf.readShort() : buf.readUnsignedShort();
        const widthMode = buf.readByte();
        const heightMode = buf.readByte();
        const xPositionMode = buf.readByte();
        const yPositionMode = buf.readByte();
        let parentId = buf.readUnsignedShort();
        if (parentId === 0xffff) parentId = -1;
        else parentId += uid & ~0xffff;
        const hidden = buf.readUnsignedByte() === 1;

        const w = {
            uid,
            // id is the packed (groupId<<16)|fileId identifier.
            // childIndex is -1 for static widgets loaded from cache.
            // Only dynamic widgets (CC_CREATE) have childIndex set to their slot index (>= 0).
            id: uid,
            childIndex: -1,
            groupId,
            fileId,
            isIf3: true,
            type,
            contentType,
            rawX,
            rawY,
            rawWidth,
            rawHeight,
            x: 0,
            y: 0,
            width: rawWidth,
            height: rawHeight,
            widthMode,
            heightMode,
            xPositionMode,
            yPositionMode,
            parentUid: parentId,
            hidden,
            isHidden: hidden, // BUGFIX: Sync isHidden for render visibility checks
            cachedHidden: hidden, // Store original for fallback when scripts change it
            // Initialize runtime state fields
            rootIndex: -1,
            cycle: -1,
            modelFrame: 0,
            modelFrameCycle: 0,
            aspectWidth: 1,
            aspectHeight: 1,
            scrollX: 0,
            scrollY: 0,
            scrollWidth: 0,
            scrollHeight: 0,
            itemId: -1,
            itemQuantity: 0,
        };

        // Type-specific decoding (MUST come before listeners)
        if (type === 0) {
            w.scrollWidth = buf.readUnsignedShort();
            w.scrollHeight = buf.readUnsignedShort();
            w.noClickThrough = buf.readUnsignedByte() === 1;
        } else if (type === 5) {
            // OSRS IF3 type-5 widgets store their active sprite in spriteId.
            w.spriteId = buf.readInt();
            w.spriteAngle = buf.readUnsignedShort();
            w.spriteTiling = buf.readUnsignedByte() === 1;
            w.opacity = buf.readUnsignedByte();
            w.borderType = buf.readUnsignedByte();
            w.graphicShadow = buf.readInt();
            w.shadowColor = w.graphicShadow;
            w.flippedV = buf.readUnsignedByte() === 1;
            w.flippedH = buf.readUnsignedByte() === 1;
        } else if (type === 6) {
            w.modelId = buf.readInt();
            w.modelOffsetX = buf.readShort();
            w.modelOffsetY = buf.readShort();
            w.rotationX = buf.readUnsignedShort();
            w.rotationY = buf.readUnsignedShort();
            w.rotationZ = buf.readUnsignedShort();
            w.modelZoom = buf.readUnsignedShort();
            // CS2 parity: modelAngle* opcodes operate on the same values as cached rotations.
            w.modelAngleX = w.rotationX;
            w.modelAngleY = w.rotationY;
            w.modelAngleZ = w.rotationZ;
            let seqId = buf.readUnsignedShort();
            w.sequenceId = seqId === 0xffff ? -1 : seqId;
            w.modelOrthog = buf.readUnsignedByte() === 1;
            buf.readUnsignedShort(); // unknown
            if (widthMode !== 0) {
                buf.readUnsignedShort(); // unused
            }
            if (heightMode !== 0) {
                buf.readUnsignedShort(); // unknown
            }
        } else if (type === 4) {
            let fontId = buf.readUnsignedShort();
            w.fontId = fontId === 0xffff ? -1 : fontId;
            w.text = buf.readString();
            w.lineHeight = buf.readUnsignedByte();
            w.xTextAlignment = buf.readUnsignedByte();
            w.yTextAlignment = buf.readUnsignedByte();
            w.textShadowed = buf.readUnsignedByte() === 1;
            w.textColor = buf.readInt();
            w.color = w.textColor;
        } else if (type === 3) {
            w.textColor = buf.readInt();
            w.color = w.textColor;
            w.filled = buf.readUnsignedByte() === 1;
            w.opacity = buf.readUnsignedByte();
        } else if (type === 9) {
            w.lineWidth = buf.readUnsignedByte();
            w.textColor = buf.readInt();
            w.color = w.textColor;
            w.lineDirection = buf.readUnsignedByte() === 1;
        }

        // Flags, actions, and misc
        w.flags = buf.readMedium();
        // Extract targetMask from flags (bits 11-16) - used by CS2 if_gettargetmask
        // This determines if a widget can be used in targeting mode (e.g., spell targeting)
        w.targetMask = (w.flags >> 11) & 0x3f;
        w.dataText = buf.readString();
        const actionCount = buf.readUnsignedByte();
        if (actionCount > 0) {
            w.actions = [];
            for (let i = 0; i < actionCount; i++) {
                w.actions.push(buf.readString());
            }
        }
        w.dragZoneSize = buf.readUnsignedByte();
        w.dragThreshold = buf.readUnsignedByte();
        w.isScrollBar = buf.readUnsignedByte() === 1;
        w.spellActionName = buf.readString();
        // Set targetVerb from spellActionName if targetMask is set
        // This enables spell/item targeting mode when the widget is clicked
        if (w.targetMask > 0 && w.spellActionName && w.spellActionName.trim().length > 0) {
            w.targetVerb = w.spellActionName;
        }

        // Read all listeners in fixed order (this is how OSRS does it)
        for (const name of listenerNames) w[name] = this.readListener(buf);
        w.varTransmitTriggers = this.readTriggers(buf);
        w.invTransmitTriggers = this.readTriggers(buf);
        w.statTransmitTriggers = this.readTriggers(buf);

        w.hasListener = listenerNames.some(name => w[name] !== null);
        if (buf.offset !== data.byteLength) throw new Error(`Unexpected IF3 data for widget ${uid}`);
        markWidgetInteractionDirty(w);
        return w;
    }

    /**
     * Read a listener (script args array) from buffer
     */
    readListener(buf) {
        const count = buf.readUnsignedByte();
        if (count === 0) return null;
        const args = new Array(count);
        for (let i = 0; i < count; i++) {
            const type = buf.readUnsignedByte();
            if (type === 0) {
                args[i] = buf.readInt();
            } else if (type === 1) {
                args[i] = buf.readString();
            } else {
                throw new Error(`Unknown widget listener argument type ${type}`);
            }
        }
        return args;
    }

    /**
     * Read trigger IDs array from buffer
     */
    readTriggers(buf) {
        const count = buf.readUnsignedByte();
        if (count === 0) return null;
        const triggers = new Array(count);
        for (let i = 0; i < count; i++) {
            triggers[i] = buf.readInt();
        }
        return triggers;
    }
}
