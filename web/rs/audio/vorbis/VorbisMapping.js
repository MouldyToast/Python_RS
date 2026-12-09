// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { VorbisBitReader, sharedBitReader } from "./VorbisBitReader.js";
export class VorbisMapping {
    submaps;
    channelMux;
    floors;
    residues;
    constructor(reader = sharedBitReader){
        reader.readBits(16);
        this.submaps = reader.readFlag() ? reader.readBits(4) + 1 : 1;
        if (reader.readFlag()) {
            reader.readBits(8);
        }
        reader.readBits(2);
        if (this.submaps > 1) {
            this.channelMux = reader.readBits(4);
        } else {
            this.channelMux = 0;
        }
        this.floors = new Int32Array(this.submaps);
        this.residues = new Int32Array(this.submaps);
        for(let i = 0; i < this.submaps; i++){
            reader.readBits(8);
            this.floors[i] = reader.readBits(8);
            this.residues[i] = reader.readBits(8);
        }
    }
}
