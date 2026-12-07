import { EntityOps } from "../EntityOps.js";
import { ObjStackability } from "./ObjStackability.js";

const SPELL_WIDGET_PARAM = 596;
const SPELL_QUEST_REQUIREMENT_PARAM = 1189;
const THRALL_SPELL_IDS = new Set([
    25506,
    25507,
    25508,
    25509,
    25510,
    25511,
    25512,
    25513,
    25514
]);
const BOOK_OF_THE_DEAD = 25818;
export class ObjType {
    category = -1;
    constructor(id) {
        this.id = id;
        this.name = "null";
        this.zoom2d = 2000;
        this.xan2d = 0;
        this.yan2d = 0;
        this.zan2d = 0;
        this.offsetX2d = 0;
        this.offsetY2d = 0;
        this.stackability = ObjStackability.SOMETIMES;
        this.price = 1;
        this.wearPos = -1;
        this.wearPos2 = -1;
        this.isMembers = false;
        this.groundActions = [
            null,
            null,
            "Take",
            null,
            null
        ];
        this.entityOps = new EntityOps();
        this.inventoryActions = [
            null,
            null,
            null,
            null,
            "Drop"
        ];
        this.subops = null;
        this.shiftClickIndex = -2;
        this.maleModel = -1;
        this.maleModel1 = -1;
        this.maleOffset = 0;
        this.femaleModel = -1;
        this.femaleModel1 = -1;
        this.femaleOffset = 0;
        this.maleModel2 = -1;
        this.femaleModel2 = -1;
        this.maleHeadModel = -1;
        this.maleHeadModel2 = -1;
        this.femaleHeadModel = -1;
        this.femaleHeadModel2 = -1;
        this.wearPos3 = -1;
        this.note = -1;
        this.noteTemplate = -1;
        this.resizeX = 128;
        this.resizeY = 128;
        this.resizeZ = 128;
        this.ambient = 0;
        this.contrast = 0;
        this.team = 0;
        this.isTradable = false;
        this.isUnlockable = false;
        this.weight = 0;
        this.unnotedId = -1;
        this.notedId = -1;
        this.placeholder = -1;
        this.placeholderTemplate = -1;
        this.model = 0;
        this.manwearXOff = 0;
        this.manwearYOff = 0;
        this.manwearZOff = 0;
        this.womanwearXOff = 0;
        this.womanwearYOff = 0;
        this.womanwearZOff = 0;
    }
    decodeOpcode(opcode, buffer) {
        if (opcode === 1) {
            this.model = buffer.readUnsignedShort();
        } else if (opcode === 2) {
            this.name = buffer.readString();
        } else if (opcode === 3) {
            this.examine = buffer.readString();
        } else if (opcode === 4) {
            this.zoom2d = buffer.readUnsignedShort();
        } else if (opcode === 5) {
            this.xan2d = buffer.readUnsignedShort();
        } else if (opcode === 6) {
            this.yan2d = buffer.readUnsignedShort();
        } else if (opcode === 7) {
            this.offsetX2d = buffer.readUnsignedShort();
            if (this.offsetX2d > 32767) {
                this.offsetX2d -= 65536;
            }
        } else if (opcode === 8) {
            this.offsetY2d = buffer.readUnsignedShort();
            if (this.offsetY2d > 32767) {
                this.offsetY2d -= 65536;
            }
        } else if (opcode === 9) {
            this.op9 = buffer.readString();
        } else if (opcode === 10) {
            buffer.readUnsignedShort();
        } else if (opcode === 11) {
            this.stackability = ObjStackability.ALWAYS;
        } else if (opcode === 12) {
            this.price = buffer.readInt();
        } else if (opcode === 13) {
            this.wearPos = buffer.readUnsignedByte();
        } else if (opcode === 14) {
            this.wearPos2 = buffer.readUnsignedByte();
        } else if (opcode === 15) {
            this.isTradable = false;
        } else if (opcode === 16) {
            this.isMembers = true;
        } else if (opcode === 23) {
            this.maleModel = buffer.readUnsignedShort();
            this.maleOffset = buffer.readUnsignedByte();
        } else if (opcode === 24) {
            this.maleModel1 = buffer.readUnsignedShort();
        } else if (opcode === 25) {
            this.femaleModel = buffer.readUnsignedShort();
            this.femaleOffset = buffer.readUnsignedByte();
        } else if (opcode === 26) {
            this.femaleModel1 = buffer.readUnsignedShort();
        } else if (opcode === 27) {
            this.wearPos3 = buffer.readUnsignedByte();
        } else if (opcode >= 30 && opcode < 35) {
            this.groundActions[opcode - 30] = buffer.readString();
            if (this.groundActions[opcode - 30]?.toLowerCase() === "hidden") {
                this.groundActions[opcode - 30] = null;
            }
        } else if (opcode >= 35 && opcode < 40) {
            const index = opcode - 35;
            const action = buffer.readString();
            if (index === 4 && action.toLowerCase() === "revert" && this.inventoryActions[4]?.toLowerCase() === "drop") {
                const spare = this.inventoryActions.slice(0, 4).lastIndexOf(null);
                if (spare >= 0) {
                    this.inventoryActions[spare] = action;
                } else {
                    this.inventoryActions[index] = action;
                }
            } else {
                this.inventoryActions[index] = action;
            }
        } else if (opcode === 40) {
            const count = buffer.readUnsignedByte();
            this.recolorFrom = new Array(count);
            this.recolorTo = new Array(count);
            for(let i = 0; i < count; i++){
                this.recolorFrom[i] = buffer.readUnsignedShort();
                this.recolorTo[i] = buffer.readUnsignedShort();
            }
        } else if (opcode === 41) {
            const count = buffer.readUnsignedByte();
            this.retextureFrom = new Array(count);
            this.retextureTo = new Array(count);
            for(let i = 0; i < count; i++){
                this.retextureFrom[i] = buffer.readUnsignedShort();
                this.retextureTo[i] = buffer.readUnsignedShort();
            }
        } else if (opcode === 42) {
            this.shiftClickIndex = buffer.readByte();
        } else if (opcode === 43) {
            const opId = buffer.readUnsignedByte();
            if (!this.subops) {
                this.subops = new Array(5).fill(null);
            }
            const validOp = opId >= 0 && opId < 5;
            if (validOp && !this.subops[opId]) {
                this.subops[opId] = new Array(20).fill(null);
            }
            while(true){
                const subopId = buffer.readUnsignedByte() - 1;
                if (subopId === -1) {
                    break;
                }
                const text = buffer.readString();
                if (validOp && subopId >= 0 && subopId < 20) {
                    this.subops[opId][subopId] = text;
                }
            }
        } else if (opcode === 44) {
            this.model = buffer.readInt();
        } else if (opcode === 45) {
            this.maleModel = buffer.readInt();
            this.maleOffset = buffer.readUnsignedByte();
        } else if (opcode === 46) {
            this.maleModel1 = buffer.readInt();
        } else if (opcode === 47) {
            this.maleModel2 = buffer.readInt();
        } else if (opcode === 48) {
            this.femaleModel = buffer.readInt();
            this.femaleOffset = buffer.readUnsignedByte();
        } else if (opcode === 49) {
            this.femaleModel1 = buffer.readInt();
        } else if (opcode === 50) {
            this.femaleModel2 = buffer.readInt();
        } else if (opcode === 51) {
            this.maleHeadModel = buffer.readInt();
        } else if (opcode === 52) {
            this.maleHeadModel2 = buffer.readInt();
        } else if (opcode === 53) {
            this.femaleHeadModel = buffer.readInt();
        } else if (opcode === 54) {
            this.femaleHeadModel2 = buffer.readInt();
        } else if (opcode === 65) {
            this.isTradable = true;
        } else if (opcode === 160) {
            this.stackability = ObjStackability.NEVER;
        } else if (opcode === 161) {
            const count = buffer.readUnsignedShort();
            for(let i = 0; i < count; i++)buffer.readUnsignedShort();
        } else if (opcode === 251) {
            this.isUnlockable = true;
        } else if (opcode === 69) {
            buffer.readUnsignedByte();
        } else if (opcode === 68) {
            buffer.readUnsignedShort();
        } else if (opcode === 66) {
            buffer.readUnsignedShort();
        } else if (opcode === 72) {
            buffer.readUnsignedShort();
        } else if (opcode === 80) {
            buffer.readUnsignedShort();
        } else if (opcode === 81) {
            buffer.readUnsignedShort();
        } else if (opcode === 82) {
            buffer.readUnsignedShort();
        } else if (opcode === 83) {
            buffer.readUnsignedShort();
        } else if (opcode === 84) {
            buffer.readUnsignedShort();
        } else if (opcode === 85) {
            buffer.readUnsignedShort();
        } else if (opcode === 86) {
            buffer.readUnsignedShort();
        } else if (opcode === 87) {
            buffer.readUnsignedShort();
        } else if (opcode === 70) {
            buffer.readUnsignedShort();
        } else if (opcode === 71) {
            buffer.readUnsignedShort();
        } else if (opcode === 76) {
            buffer.readUnsignedShort();
        } else if (opcode === 77) {
            buffer.readUnsignedShort();
        } else if (opcode === 67) {
            buffer.readUnsignedShort();
        } else if (opcode === 116) {
            buffer.readUnsignedShort();
        } else if (opcode === 117) {
            buffer.readUnsignedShort();
        } else if (opcode === 118) {
            buffer.readUnsignedShort();
        } else if (opcode === 119) {
            buffer.readUnsignedShort();
        } else if (opcode === 88) {
            buffer.readUnsignedByte();
        } else if (opcode === 74) {
            buffer.readUnsignedByte();
        } else if (opcode === 99) {
            buffer.readUnsignedShort();
        } else if (opcode === 75) {
            this.weight = buffer.readShort();
        } else if (opcode === 78) {
            this.maleModel2 = buffer.readUnsignedShort();
        } else if (opcode === 79) {
            this.femaleModel2 = buffer.readUnsignedShort();
        } else if (opcode === 90) {
            this.maleHeadModel = buffer.readUnsignedShort();
        } else if (opcode === 91) {
            this.femaleHeadModel = buffer.readUnsignedShort();
        } else if (opcode === 92) {
            this.maleHeadModel2 = buffer.readUnsignedShort();
        } else if (opcode === 93) {
            this.femaleHeadModel2 = buffer.readUnsignedShort();
        } else if (opcode === 94) {
            this.category = buffer.readUnsignedShort();
        } else if (opcode === 95) {
            this.zan2d = buffer.readUnsignedShort();
        } else if (opcode === 96) {
            const dummy = buffer.readUnsignedByte();
        } else if (opcode === 97) {
            this.note = buffer.readUnsignedShort();
        } else if (opcode === 98) {
            this.noteTemplate = buffer.readUnsignedShort();
        } else if (opcode >= 100 && opcode < 110) {
            if (!this.countObj) {
                this.countObj = new Array(10);
                this.countCo = new Array(10);
            }
            this.countObj[opcode - 100] = buffer.readUnsignedShort();
            this.countCo[opcode - 100] = buffer.readUnsignedShort();
        } else if (opcode === 110) {
            const raw = buffer.readUnsignedShort();
            this.resizeX = this.normalizeResize(raw);
        } else if (opcode === 111) {
            const raw = buffer.readUnsignedShort();
            this.resizeY = this.normalizeResize(raw);
        } else if (opcode === 112) {
            const raw = buffer.readUnsignedShort();
            this.resizeZ = this.normalizeResize(raw);
        } else if (opcode === 113) {
            this.ambient = buffer.readByte();
        } else if (opcode === 114) {
            this.contrast = buffer.readByte() * 5;
        } else if (opcode === 115) {
            this.team = buffer.readUnsignedByte();
        } else if (opcode === 121) {
            const lentId = buffer.readUnsignedShort();
        } else if (opcode === 122) {
            const lentTemplate = buffer.readUnsignedShort();
        } else if (opcode === 125) {
            this.manwearXOff = buffer.readByte();
            this.manwearYOff = buffer.readByte();
            this.manwearZOff = buffer.readByte();
        } else if (opcode === 126) {
            this.womanwearXOff = buffer.readByte();
            this.womanwearYOff = buffer.readByte();
            this.womanwearZOff = buffer.readByte();
        } else if (opcode === 127) {
            const cursor1op = buffer.readUnsignedByte();
            const cursor1 = buffer.readUnsignedShort();
        } else if (opcode === 128) {
            const cursor2op = buffer.readUnsignedByte();
            const cursor2 = buffer.readUnsignedShort();
        } else if (opcode === 129) {
            const cursor1iop = buffer.readUnsignedByte();
            const icursor1 = buffer.readUnsignedShort();
        } else if (opcode === 130) {
            const cursor2iop = buffer.readUnsignedByte();
            const icursor2 = buffer.readUnsignedShort();
        } else if (opcode === 132) {
            const count = buffer.readUnsignedByte();
            for(let i = 0; i < count; i++){
                buffer.readUnsignedShort();
            }
        } else if (opcode === 139) {
            this.unnotedId = buffer.readUnsignedShort();
        } else if (opcode === 140) {
            this.notedId = buffer.readUnsignedShort();
        } else if (opcode >= 142 && opcode < 147) {
            buffer.readUnsignedShort();
        } else if (opcode === 148) {
            this.placeholder = buffer.readUnsignedShort();
        } else if (opcode === 149) {
            this.placeholderTemplate = buffer.readUnsignedShort();
        } else if (opcode >= 150 && opcode < 155) {
            buffer.readUnsignedShort();
        } else if (opcode === 200) {
            const index = buffer.readUnsignedByte();
            const subId = buffer.readUnsignedByte();
            this.entityOps.addSubOp(index, subId, buffer.readString());
        } else if (opcode === 201) {
            const index = buffer.readUnsignedByte();
            const varpId = buffer.readUnsignedShort();
            const varbitId = buffer.readUnsignedShort();
            const min = buffer.readInt();
            const max = buffer.readInt();
            this.entityOps.addConditionalOp(index, {
                varpId,
                varbitId,
                min,
                max,
                name: buffer.readString()
            });
        } else if (opcode === 202) {
            const index = buffer.readUnsignedByte();
            const subId = buffer.readUnsignedShort();
            const varpId = buffer.readUnsignedShort();
            const varbitId = buffer.readUnsignedShort();
            const min = buffer.readInt();
            const max = buffer.readInt();
            this.entityOps.addConditionalSubOp(index, subId, {
                varpId,
                varbitId,
                min,
                max,
                name: buffer.readString()
            });
        } else if (opcode === 249) {
            this.params ??= new Map();
            for(let i = buffer.readUnsignedByte(); i > 0; i--){
                const string = buffer.readUnsignedByte() === 1;
                const key = buffer.readMedium();
                this.params.set(key, string ? buffer.readString() : buffer.readInt());
            }
        } else {
            throw new Error("ObjType: Opcode " + opcode + " not implemented.");
        }
    }
    normalizeResize(raw) {
        if (raw <= 0 || raw > 1024) {
            return 128;
        }
        return raw;
    }
    post() {
        if (this.params?.has(SPELL_WIDGET_PARAM)) {
            this.params.delete(SPELL_QUEST_REQUIREMENT_PARAM);
        }
        if (this.params && THRALL_SPELL_IDS.has(this.id)) {
            const thirdRune = this.params.get(369);
            const thirdRuneAmount = this.params.get(370);
            if (typeof thirdRune === "number" && typeof thirdRuneAmount === "number") {
                this.params.set(606, thirdRune);
                this.params.set(607, thirdRuneAmount);
                this.params.set(369, this.params.get(367));
                this.params.set(370, this.params.get(368));
                this.params.set(367, this.params.get(365));
                this.params.set(368, this.params.get(366));
                this.params.set(365, BOOK_OF_THE_DEAD);
                this.params.set(366, 1);
            }
        }
    }
    genCert(template, original) {
        this.model = template.model;
        this.zoom2d = template.zoom2d;
        this.xan2d = template.xan2d;
        this.yan2d = template.yan2d;
        this.zan2d = template.zan2d;
        this.offsetX2d = template.offsetX2d;
        this.offsetY2d = template.offsetY2d;
        this.recolorFrom = template.recolorFrom;
        this.recolorTo = template.recolorTo;
        this.retextureFrom = template.retextureFrom;
        this.retextureTo = template.retextureTo;
        this.name = original.name;
        this.isMembers = original.isMembers;
        this.price = original.price;
        this.isTradable = original.isTradable;
        this.stackability = ObjStackability.ALWAYS;
    }
    genBought(template, original) {
        this.model = template.model;
        this.zoom2d = template.zoom2d;
        this.xan2d = template.xan2d;
        this.yan2d = template.yan2d;
        this.zan2d = template.zan2d;
        this.offsetX2d = template.offsetX2d;
        this.offsetY2d = template.offsetY2d;
        this.recolorFrom = original.recolorFrom;
        this.recolorTo = original.recolorTo;
        this.retextureFrom = original.retextureFrom;
        this.retextureTo = original.retextureTo;
        this.name = original.name;
        this.isMembers = original.isMembers;
        this.stackability = original.stackability;
        this.maleModel = original.maleModel;
        this.maleModel1 = original.maleModel1;
        this.maleModel2 = original.maleModel2;
        this.femaleModel = original.femaleModel;
        this.femaleModel1 = original.femaleModel1;
        this.femaleModel2 = original.femaleModel2;
        this.maleHeadModel = original.maleHeadModel;
        this.maleHeadModel2 = original.maleHeadModel2;
        this.femaleHeadModel = original.femaleHeadModel;
        this.femaleHeadModel2 = original.femaleHeadModel2;
        this.team = original.team;
        this.groundActions = original.groundActions;
        this.entityOps = original.entityOps;
        this.weight = original.weight;
        this.inventoryActions = new Array(5);
        if (original.inventoryActions) {
            for(let i = 0; i < 4; i++){
                this.inventoryActions[i] = original.inventoryActions[i];
            }
        }
        this.inventoryActions[4] = "Discard";
        if (original.subops) {
            this.subops = new Array(5).fill(null);
            for(let i = 0; i < 4; i++){
                this.subops[i] = original.subops[i];
            }
        } else {
            this.subops = null;
        }
        this.price = 0;
    }
    genPlaceholder(template, original) {
        this.model = template.model;
        this.zoom2d = template.zoom2d;
        this.xan2d = template.xan2d;
        this.yan2d = template.yan2d;
        this.zan2d = template.zan2d;
        this.offsetX2d = template.offsetX2d;
        this.offsetY2d = template.offsetY2d;
        this.recolorFrom = template.recolorFrom;
        this.recolorTo = template.recolorTo;
        this.retextureFrom = template.retextureFrom;
        this.retextureTo = template.retextureTo;
        this.stackability = template.stackability;
        this.name = original.name;
        this.price = 0;
        this.isMembers = false;
        this.isTradable = false;
    }
    getCountObj(loader, count) {
        if (this.countObj && count > 1) {
            let newId = -1;
            for(let i = 0; i < 10; i++){
                if (count >= this.countCo[i] && this.countCo[i] !== 0) {
                    newId = this.countObj[i];
                }
            }
            if (newId !== -1) {
                return loader.load(newId);
            }
        }
        return this;
    }
    getShiftClickIndex() {
        if (this.shiftClickIndex !== -1 && this.inventoryActions) {
            if (this.shiftClickIndex >= 0) {
                return this.inventoryActions[this.shiftClickIndex] ? this.shiftClickIndex : -1;
            } else {
                return this.inventoryActions[4] && this.inventoryActions[4].toLowerCase() === "drop" ? 4 : -1;
            }
        } else {
            return -1;
        }
    }
    hasRecolor() {
        return !!this.recolorTo;
    }
    hasRetexture() {
        return !!this.retextureTo;
    }
}
