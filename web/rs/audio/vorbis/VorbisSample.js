// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../../io/ByteBuffer.js";
import { finishBuild } from "../../../common/utils/BuildSteps.js";
import { VorbisBitReader, sharedBitReader } from "./VorbisBitReader.js";
import { VorbisCodebook } from "./VorbisCodebook.js";
import { VorbisFloor } from "./VorbisFloor.js";
import { VorbisMapping } from "./VorbisMapping.js";
import { VorbisResidue } from "./VorbisResidue.js";
import { bitReverse, iLog } from "./VorbisUtils.js";
let setupInitialized = false;
let blocksize0 = 0;
let blocksize1 = 0;
let codebooks = [];
let floors = [];
let residues = [];
let mappings = [];
let modeBlockFlags = [];
let modeMapping = [];
let twiddle0;
let twiddle1;
let window0;
let window1;
let window2_0;
let window2_1;
let bitrev0;
let bitrev1;
export function initVorbisSetup(setupData) {
    if (setupInitialized) return;
    const reader = sharedBitReader;
    reader.init(setupData, 0);
    blocksize0 = 1 << reader.readBits(4);
    blocksize1 = 1 << reader.readBits(4);
    initMdctTables(0, blocksize0);
    initMdctTables(1, blocksize1);
    const codebookCount = reader.readBits(8) + 1;
    codebooks = new Array(codebookCount);
    for(let i = 0; i < codebookCount; i++){
        codebooks[i] = new VorbisCodebook(reader);
    }
    const timeCount = reader.readBits(6) + 1;
    for(let i = 0; i < timeCount; i++){
        reader.readBits(16);
    }
    const floorCount = reader.readBits(6) + 1;
    floors = new Array(floorCount);
    for(let i = 0; i < floorCount; i++){
        floors[i] = new VorbisFloor(reader, codebooks);
    }
    const residueCount = reader.readBits(6) + 1;
    residues = new Array(residueCount);
    for(let i = 0; i < residueCount; i++){
        residues[i] = new VorbisResidue(reader, codebooks);
    }
    const mappingCount = reader.readBits(6) + 1;
    mappings = new Array(mappingCount);
    for(let i = 0; i < mappingCount; i++){
        mappings[i] = new VorbisMapping(reader);
    }
    const modeCount = reader.readBits(6) + 1;
    modeBlockFlags = new Array(modeCount);
    modeMapping = new Array(modeCount);
    for(let i = 0; i < modeCount; i++){
        modeBlockFlags[i] = reader.readFlag();
        reader.readBits(16);
        reader.readBits(16);
        modeMapping[i] = reader.readBits(8);
    }
    setupInitialized = true;
}
function initMdctTables(idx, n) {
    const n2 = n >> 1;
    const n4 = n >> 2;
    const n8 = n >> 3;
    const twiddle = new Float32Array(n2);
    for(let i = 0; i < n4; i++){
        twiddle[i * 2] = Math.cos(i * 4 * Math.PI / n);
        twiddle[i * 2 + 1] = -Math.sin(i * 4 * Math.PI / n);
    }
    const window = new Float32Array(n2);
    for(let i = 0; i < n4; i++){
        window[i * 2] = Math.cos((i * 2 + 1) * Math.PI / (n * 2));
        window[i * 2 + 1] = Math.sin((i * 2 + 1) * Math.PI / (n * 2));
    }
    const window2 = new Float32Array(n4);
    for(let i = 0; i < n8; i++){
        window2[i * 2] = Math.cos((i * 4 + 2) * Math.PI / n);
        window2[i * 2 + 1] = -Math.sin((i * 4 + 2) * Math.PI / n);
    }
    const bitrev = new Int32Array(n8);
    const bits = iLog(n8 - 1);
    for(let i = 0; i < n8; i++){
        bitrev[i] = bitReverse(i, bits);
    }
    if (idx === 0) {
        twiddle0 = twiddle;
        window0 = window;
        window2_0 = window2;
        bitrev0 = bitrev;
    } else {
        twiddle1 = twiddle;
        window1 = window;
        window2_1 = window2;
        bitrev1 = bitrev;
    }
}
export class VorbisSample {
    sampleRate;
    sampleCount;
    start;
    end;
    looped;
    packets;
    pcmBuffer;
    prevPcmBuffer;
    prevBlockSize = 0;
    prevRightLen = 0;
    prevNoFloor = false;
    outputSamples = null;
    outputPos = 0;
    packetIndex = 0;
    setup = captureSetup();
    constructor(data){
        const buf = new ByteBuffer(data);
        this.sampleRate = buf.readInt();
        this.sampleCount = buf.readInt();
        this.start = buf.readInt();
        this.end = buf.readInt();
        this.looped = this.end < 0;
        if (this.looped) {
            this.end = ~this.end;
        }
        const packetCount = buf.readInt();
        this.packets = new Array(packetCount);
        for(let i = 0; i < packetCount; i++){
            let size = 0;
            let b;
            do {
                b = buf.readUnsignedByte();
                size += b;
            }while (b === 255)
            const packet = new Uint8Array(size);
            for(let j = 0; j < size; j++){
                packet[j] = buf.readUnsignedByte();
            }
            this.packets[i] = packet;
        }
        this.pcmBuffer = new Float32Array(blocksize1);
        this.prevPcmBuffer = new Float32Array(blocksize1);
    }
    decodePacket(packetIdx) {
        const reader = new VorbisBitReader();
        reader.init(this.packets[packetIdx], 0);
        reader.readBit();
        const modeNumber = reader.readBits(iLog(modeBlockFlags.length - 1));
        const longBlock = modeBlockFlags[modeNumber];
        const n = longBlock ? blocksize1 : blocksize0;
        let prevWindowFlag = false;
        let nextWindowFlag = false;
        if (longBlock) {
            prevWindowFlag = reader.readFlag();
            nextWindowFlag = reader.readFlag();
        }
        const n2 = n >> 1;
        const n4 = n >> 2;
        const n8 = n >> 3;
        let leftStart, leftEnd, leftN;
        let rightStart, rightEnd, rightN;
        if (longBlock && !prevWindowFlag) {
            leftStart = n4 - (blocksize0 >> 2);
            leftEnd = (blocksize0 >> 2) + n4;
            leftN = blocksize0 >> 1;
        } else {
            leftStart = 0;
            leftEnd = n2;
            leftN = n2;
        }
        if (longBlock && !nextWindowFlag) {
            rightStart = n2 + n4 - (blocksize0 >> 2);
            rightEnd = (blocksize0 >> 2) + n2 + n4;
            rightN = blocksize0 >> 1;
        } else {
            rightStart = n2;
            rightEnd = n;
            rightN = n2;
        }
        const mapping = mappings[modeMapping[modeNumber]];
        const submapIdx = mapping.submaps > 1 ? mapping.channelMux : 0;
        const floorIdx = mapping.floors[submapIdx];
        const floorState = floors[floorIdx].decodeFloor(reader);
        const noFloor = !floorState.active;
        for(let j = 0; j < mapping.submaps; j++){
            const residue = residues[mapping.residues[j]];
            const tempBuf = this.pcmBuffer;
            residue.decode(tempBuf, n2, noFloor, reader);
        }
        if (floorState.active) {
            floors[floorIdx].synthesize(floorState, this.pcmBuffer, n2);
        }
        if (!floorState.active) {
            for(let i = n2; i < n; i++){
                this.pcmBuffer[i] = 0;
            }
        } else {
            this.inverseMdct(this.pcmBuffer, n, longBlock);
            for(let i = leftStart; i < leftEnd; i++){
                const t = Math.sin((i - leftStart + 0.5) / leftN * 0.5 * Math.PI);
                this.pcmBuffer[i] *= Math.sin(Math.PI / 2 * t * t);
            }
            for(let i = rightStart; i < rightEnd; i++){
                const t = Math.sin((i - rightStart + 0.5) / rightN * 0.5 * Math.PI + Math.PI / 2);
                this.pcmBuffer[i] *= Math.sin(Math.PI / 2 * t * t);
            }
        }
        let result = null;
        if (this.prevBlockSize > 0) {
            const outputLen = n + this.prevBlockSize >> 2;
            result = new Float32Array(outputLen);
            if (!this.prevNoFloor) {
                for(let i = 0; i < this.prevRightLen; i++){
                    const srcIdx = i + (this.prevBlockSize >> 1);
                    result[i] += this.prevPcmBuffer[srcIdx];
                }
            }
            if (floorState.active) {
                for(let i = leftStart; i < n2; i++){
                    const dstIdx = result.length - n2 + i;
                    result[dstIdx] += this.pcmBuffer[i];
                }
            }
        }
        const temp = this.prevPcmBuffer;
        this.prevPcmBuffer = this.pcmBuffer;
        this.pcmBuffer = temp;
        this.prevBlockSize = n;
        this.prevRightLen = rightEnd - n2;
        this.prevNoFloor = !floorState.active;
        return result;
    }
    inverseMdct(data, n, longBlock) {
        const n2 = n >> 1;
        const n4 = n >> 2;
        const n8 = n >> 3;
        const twiddle = longBlock ? twiddle1 : twiddle0;
        const window = longBlock ? window1 : window0;
        const window2 = longBlock ? window2_1 : window2_0;
        const bitrev = longBlock ? bitrev1 : bitrev0;
        for(let i = 0; i < n2; i++){
            data[i] *= 0.5;
        }
        for(let i = n2; i < n; i++){
            data[i] = -data[n - i - 1];
        }
        for(let i = 0; i < n4; i++){
            const a = data[i * 4] - data[n - i * 4 - 1];
            const b = data[i * 4 + 2] - data[n - i * 4 - 3];
            const c = twiddle[i * 2];
            const d = twiddle[i * 2 + 1];
            data[n - i * 4 - 1] = a * c - b * d;
            data[n - i * 4 - 3] = a * d + b * c;
        }
        for(let i = 0; i < n8; i++){
            const a = data[n2 + i * 4 + 3];
            const b = data[n2 + i * 4 + 1];
            const c = data[i * 4 + 3];
            const d = data[i * 4 + 1];
            data[n2 + i * 4 + 3] = a + c;
            data[n2 + i * 4 + 1] = b + d;
            const e = twiddle[n2 - 4 - i * 4];
            const f = twiddle[n2 - 3 - i * 4];
            data[i * 4 + 3] = (a - c) * e - (b - d) * f;
            data[i * 4 + 1] = (b - d) * e + (a - c) * f;
        }
        const log2n = iLog(n - 1);
        for(let stage = 0; stage < log2n - 3; stage++){
            const blockCount = n >> stage + 2;
            const twiddleStep = 8 << stage;
            for(let block = 0; block < 2 << stage; block++){
                const offset1 = n - blockCount * block * 2;
                const offset2 = n - blockCount * (block * 2 + 1);
                for(let i = 0; i < n >> stage + 4; i++){
                    const idx = i * 4;
                    const a = data[offset1 - 1 - idx];
                    const b = data[offset1 - 3 - idx];
                    const c = data[offset2 - 1 - idx];
                    const d = data[offset2 - 3 - idx];
                    data[offset1 - 1 - idx] = a + c;
                    data[offset1 - 3 - idx] = b + d;
                    const e = twiddle[i * twiddleStep];
                    const f = twiddle[i * twiddleStep + 1];
                    data[offset2 - 1 - idx] = (a - c) * e - (b - d) * f;
                    data[offset2 - 3 - idx] = (b - d) * e + (a - c) * f;
                }
            }
        }
        for(let i = 1; i < n8 - 1; i++){
            const j = bitrev[i];
            if (i < j) {
                const ioff = i * 8;
                const joff = j * 8;
                let tmp = data[ioff + 1];
                data[ioff + 1] = data[joff + 1];
                data[joff + 1] = tmp;
                tmp = data[ioff + 3];
                data[ioff + 3] = data[joff + 3];
                data[joff + 3] = tmp;
                tmp = data[ioff + 5];
                data[ioff + 5] = data[joff + 5];
                data[joff + 5] = tmp;
                tmp = data[ioff + 7];
                data[ioff + 7] = data[joff + 7];
                data[joff + 7] = tmp;
            }
        }
        for(let i = 0; i < n2; i++){
            data[i] = data[i * 2 + 1];
        }
        for(let i = 0; i < n8; i++){
            data[n - 1 - i * 2] = data[i * 4];
            data[n - 2 - i * 2] = data[i * 4 + 1];
            data[n - n4 - 1 - i * 2] = data[i * 4 + 2];
            data[n - n4 - 2 - i * 2] = data[i * 4 + 3];
        }
        for(let i = 0; i < n8; i++){
            const w0 = window2[i * 2];
            const w1 = window2[i * 2 + 1];
            const d = data[n2 + i * 2];
            const e = data[n2 + i * 2 + 1];
            const f = data[n - 2 - i * 2];
            const g = data[n - 1 - i * 2];
            const h = w1 * (d - f) + w0 * (e + g);
            data[n2 + i * 2] = (d + f + h) * 0.5;
            data[n - 2 - i * 2] = (d + f - h) * 0.5;
            const j = w1 * (e + g) - w0 * (d - f);
            data[n2 + i * 2 + 1] = (e - g + j) * 0.5;
            data[n - 1 - i * 2] = (-e + g + j) * 0.5;
        }
        for(let i = 0; i < n4; i++){
            data[i] = data[n2 + i * 2] * window[i * 2] + data[n2 + i * 2 + 1] * window[i * 2 + 1];
            data[n2 - 1 - i] = data[n2 + i * 2] * window[i * 2 + 1] - data[n2 + i * 2 + 1] * window[i * 2];
        }
        for(let i = 0; i < n4; i++){
            data[i + n - n4] = -data[i];
        }
        for(let i = 0; i < n4; i++){
            data[i] = data[n4 + i];
        }
        for(let i = 0; i < n4; i++){
            data[n4 + i] = -data[n4 - i - 1];
        }
        for(let i = 0; i < n4; i++){
            data[n2 + i] = data[n - i - 1];
        }
    }
    toRawSound() {
        return finishBuild(this.toRawSoundSteps());
    }
    *toRawSoundSteps() {
        if (this.outputSamples === null) {
            this.prevBlockSize = 0;
            this.prevPcmBuffer = new Float32Array(this.setup.blocksize1);
            this.outputSamples = new Int8Array(this.sampleCount);
            this.outputPos = 0;
            this.packetIndex = 0;
        }
        while(this.packetIndex < this.packets.length){
            const previous = captureSetup();
            let decoded;
            try {
                applySetup(this.setup);
                decoded = this.decodePacket(this.packetIndex);
            } finally{
                applySetup(previous);
            }
            this.packetIndex++;
            if (decoded !== null) {
                let copyLen = decoded.length;
                if (copyLen > this.sampleCount - this.outputPos) {
                    copyLen = this.sampleCount - this.outputPos;
                }
                for(let i = 0; i < copyLen; i++){
                    let v = Math.floor(128.0 + decoded[i] * 128.0);
                    if ((v & ~0xff) !== 0) {
                        v = ~v >> 31;
                    }
                    this.outputSamples[this.outputPos++] = v - 128;
                }
            }
            yield;
        }
        this.prevPcmBuffer = new Float32Array(0);
        const samples = this.outputSamples;
        this.outputSamples = null;
        return {
            sampleRate: this.sampleRate,
            samples: samples,
            start: this.start,
            end: this.end,
            looped: this.looped
        };
    }
}
export function isSetupInitialized() {
    return setupInitialized;
}
export function resetSetup() {
    setupInitialized = false;
    codebooks = [];
    floors = [];
    residues = [];
    mappings = [];
    modeBlockFlags = [];
    modeMapping = [];
}
function captureSetup() {
    return {
        setupInitialized,
        blocksize0,
        blocksize1,
        codebooks,
        floors,
        residues,
        mappings,
        modeBlockFlags,
        modeMapping,
        twiddle0,
        twiddle1,
        window0,
        window1,
        window2_0,
        window2_1,
        bitrev0,
        bitrev1
    };
}
function applySetup(state) {
    ({ setupInitialized, blocksize0, blocksize1, codebooks, floors, residues, mappings, modeBlockFlags, modeMapping, twiddle0, twiddle1, window0, window1, window2_0, window2_1, bitrev0, bitrev1 } = state);
}
const ownSetups = new Map();
function setupKey(data) {
    let hash = 2166136261;
    for(let i = 0; i < data.length; i++)hash = Math.imul(hash ^ data[i], 16777619);
    return `${data.length}:${hash >>> 0}`;
}
export function decodeWithOwnSetup(setupData, sampleData) {
    const shared = captureSetup();
    try {
        const key = setupKey(setupData);
        let own = ownSetups.get(key);
        if (!own) {
            resetSetup();
            initVorbisSetup(setupData);
            own = captureSetup();
            ownSetups.set(key, own);
        } else {
            applySetup(own);
        }
        return new VorbisSample(sampleData).toRawSound();
    } finally{
        applySetup(shared);
    }
}
