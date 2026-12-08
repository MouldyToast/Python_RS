// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Type } from "../Type.js";

export class EnumType extends Type {
    inputType;
    outputType;
    defaultString;
    defaultInt;
    outputCount;
    keys;
    intValues;
    stringValues;
    constructor(id){
        super(id);
        this.defaultString = "null";
        this.outputCount = 0;
    }
    decodeOpcode(opcode, buffer) {
        if (opcode === 1) {
            this.inputType = String.fromCharCode(buffer.readUnsignedByte());
        } else if (opcode === 2) {
            this.outputType = String.fromCharCode(buffer.readUnsignedByte());
        } else if (opcode === 3) {
            this.defaultString = buffer.readString();
        } else if (opcode === 4) {
            this.defaultInt = buffer.readInt();
        } else if (opcode === 5) {
            this.outputCount = buffer.readUnsignedShort();
            this.keys = new Array(this.outputCount);
            this.stringValues = new Array(this.outputCount);
            for(let i = 0; i < this.outputCount; i++){
                this.keys[i] = buffer.readInt();
                this.stringValues[i] = buffer.readString();
            }
        } else if (opcode === 6) {
            this.outputCount = buffer.readUnsignedShort();
            this.keys = new Array(this.outputCount);
            this.intValues = new Array(this.outputCount);
            for(let i = 0; i < this.outputCount; i++){
                this.keys[i] = buffer.readInt();
                this.intValues[i] = buffer.readInt();
            }
        }
    }
}
