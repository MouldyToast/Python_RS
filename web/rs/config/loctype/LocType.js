const locText = new TextDecoder("windows-1252");

export class LocType {
    constructor(id) {
        this.id = id;
        this.sizeX = this.sizeY = 1;
        this.seqId = this.transformVarbit = this.transformVarp = this.mapSceneId = this.mapFunctionId = -1;
        this.seqRandomStart = true;
        this.clipped = true;
        this.clipType = 2;
        this.blocksProjectile = true;
        this.decorDisplacement = 16;
        this.isInteractive = -1;
    }

    decodeOpcode(op, b) {
        if ([1, 5, 6, 7].includes(op)) {
            const count = b.readUnsignedByte();
            const typed = op === 1 || op === 6;
            if (!count || this.models) {
                b.offset += count * ((op >= 6 ? 4 : 2) + Number(typed));
                return;
            }
            this.models = {};
            for (let n = 0; n < count; n++) {
                const id = op >= 6 ? b.readInt() : b.readUnsignedShort();
                const shape = typed ? b.readUnsignedByte() : 10;
                this.firstModelType ??= shape;
                // Typed definitions select the first matching shape. Untyped parts merge.
                if (typed) this.models[shape] ??= [id];
                else (this.models[10] ??= []).push(id);
            }
        } else if (op === 2 || op === 3 || (op >= 30 && op < 35)) {
            const start = b.offset;
            b.readString();
            const value = locText.decode(new Uint8Array(
                b.data.buffer, b.data.byteOffset + start, b.offset - start - 1));
            if (op === 2) this.name = value;
            if (op >= 30) (this.actions ??= [null, null, null, null, null])[op - 30] = value.toLowerCase() === "hidden" ? null : value;
        } else if (op === 14) this.sizeX = b.readUnsignedByte();
        else if (op === 15) this.sizeY = b.readUnsignedByte();
        else if (op === 73) this.obstructsGround = true;
        else if (op === 17) {
            this.clipType = 0;
            this.blocksProjectile = false;
        } else if (op === 18) this.blocksProjectile = false;
        else if (op === 27) this.clipType = 1;
        else if (op === 75) this.supportItems = b.readUnsignedByte() === 1;
        else if (op === 19) this.isInteractive = b.readUnsignedByte();
        else if (op === 21) this.contourGroundType = 1;
        else if (op === 22) this.mergeNormals = true;
        else if (op === 24) {
            const id = b.readUnsignedShort();
            this.seqId = id === 65535 ? -1 : id;
        } else if (op === 28) this.decorDisplacement = b.readUnsignedByte();
        else if (op === 29) this.ambient = b.readByte();
        else if (op === 39) this.contrast = b.readByte() * 25;
        else if (op === 40 || op === 41) {
            const pairs = Array.from({length: b.readUnsignedByte()}, () => [b.readUnsignedShort(), b.readUnsignedShort()]);
            if (op === 40) this.recolor = pairs;
            else this.retexture = pairs;
        } else if (op === 62) this.isRotated = true;
        else if (op === 64) this.clipped = false;
        else if (op >= 65 && op <= 67) (this.resize ??= [128, 128, 128])[op - 65] = b.readUnsignedShort();
        else if (op >= 70 && op <= 72) (this.offset ??= [0, 0, 0])[op - 70] = b.readShort();
        else if ([77, 92, 97, 98].includes(op)) {
            const nullableShort = () => {
                const id = b.readUnsignedShort();
                return id === 65535 ? -1 : id;
            };
            this.transformVarbit = nullableShort();
            this.transformVarp = nullableShort();
            const readId = op >= 97 ? () => b.readMedium() << 8 >> 8 : nullableShort;
            const fallback = op === 92 || op === 98 ? readId() : -1;
            this.transforms = Array.from({length: b.readUnsignedByte() + 1}, readId);
            this.transforms.push(fallback);
        } else if (op === 79) {
            b.offset += 6;
            const count = b.readUnsignedByte();
            b.offset += count * 2;
        } else if (op === 81) {
            this.contourGroundType = 2;
            this.contourGroundParam = b.readByte() * 256;
        } else if (op === 89) this.seqRandomStart = false;
        else if (op === 94) this.contourGroundType = 4;
        else if (op >= 100 && op <= 102) {
            b.offset += [2, 13, 14][op - 100];
            b.readString();
        } else if (op === 249) {
            for (let n = b.readUnsignedByte(); n > 0; n--) {
                const string = b.readUnsignedByte();
                b.offset += 3;
                if (string) b.readString();
                else b.offset += 4;
            }
        } else if (op === 96) this.thickness = b.readUnsignedByte();
        else if ([69, 91, 95].includes(op)) b.offset++;
        else if (op === 68) this.mapSceneId = b.readUnsignedShort();
        else if (op === 82) this.mapFunctionId = b.readUnsignedShort();
        else if ([61, 200].includes(op)) b.offset += 2;
        else if (op === 78) b.offset += 4;
        else if (op === 93) b.offset += 6;
        else if (![23, 74, 90].includes(op)) {
            throw new Error(`Unknown location opcode ${op} for ${this.id}`);
        }
    }

    post() {
        this.supportItems ??= this.clipType !== 0;
        if (this.isInteractive === -1) this.isInteractive = Number(this.isTargetable());
    }

    isTargetable() {
        return this.isInteractive === 1 || (this.isInteractive < 0 && this.firstModelType === 10) ||
            !!this.actions?.some(Boolean);
    }

    squareType() {
        const nullable = id => id === -1 ? null : id;
        return {name: this.name, actions: this.actions, interactive: this.isTargetable(), width: this.sizeX, length: this.sizeY, resize: this.resize ?? [128, 128, 128],
            offset: this.offset ?? [0, 0, 0], recolor: Object.fromEntries(this.recolor ?? []),
            retexture: Object.fromEntries(this.retexture ?? []), mirror: !!this.isRotated,
            clipType: this.clipType, obstructsGround: !!this.obstructsGround, groundConforming: !!this.contourGroundType,
            decorDisplacement: this.decorDisplacement ?? 16, contourGround: this.contourGroundType === 1,
            contourLimit: this.contourGroundParam ?? 0, ambient: this.ambient ?? 0, contrast: this.contrast ?? 0,
            multiloc: this.transforms ? {varbit: nullable(this.transformVarbit), varp: nullable(this.transformVarp),
                variants: this.transforms.slice(0, -1).map(nullable), fallback: nullable(this.transforms.at(-1))} : null,
            supportItems: this.supportItems, seqId: nullable(this.seqId), seqRandomStart: this.seqRandomStart, mergeNormals: !!this.mergeNormals};
    }

    transform(vars, loader) {
        if (!this.transforms) return;
        let index = -1;
        if (this.transformVarbit !== -1) index = vars.getVarbit(this.transformVarbit);
        else if (this.transformVarp !== -1) index = vars.getVarp(this.transformVarp);
        const last = this.transforms.length - 1;
        const id = index >= 0 && index < last && this.transforms[index] !== -1
            ? this.transforms[index] : this.transforms[last];
        if (id !== -1) return loader.load(id);
    }
}
