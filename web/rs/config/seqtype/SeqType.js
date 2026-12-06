export class SeqType {
    constructor(id) {
        this.id = id;
        this.frameStep = -1;
        this.maxLoops = null; // PlayerAnimController uses null until opcode 8.
        this.looping = false;
        this.forcedPriority = 5;
        this.replyMode = 2;
        this.priority = this.precedenceAnimating = -1;
        this.skeletalStart = this.skeletalEnd = 0;
    }

    post() {
        if (this.skeletalId >= 0) this.skeletalDuration = this.skeletalEnd - this.skeletalStart;
        if (this.precedenceAnimating === -1) {
            if (this.masks == null && this.skeletalMasks == null) {
                this.precedenceAnimating = 0;
            } else {
                this.precedenceAnimating = 2;
            }
        }
        if (this.priority === -1) {
            if (this.masks == null && this.skeletalMasks == null) {
                this.priority = 0;
            } else {
                this.priority = 2;
            }
        }
    }
    decodeOpcode(opcode, buffer) {
        if (opcode === 1) {
            const count = buffer.readUnsignedShort();
            this.frameLengths = new Array(count);
            this.frameIds = new Array(count);
            for (let i = 0; i < count; i++) {
                this.frameLengths[i] = buffer.readUnsignedShort();
            }
            for (let i = 0; i < count; i++) {
                this.frameIds[i] = buffer.readUnsignedShort();
            }
            for (let i = 0; i < count; i++) {
                this.frameIds[i] += buffer.readUnsignedShort() << 16;
            }
        } else if (opcode === 2) {
            this.frameStep = buffer.readUnsignedShort();
        } else if (opcode === 3) {
            const count = buffer.readUnsignedByte();
            this.masks = new Array(count + 1);
            for (let i = 0; i < count; i++) {
                this.masks[i] = buffer.readUnsignedByte();
            }
            this.masks[count] = 9999999;
        } else if (opcode === 4) {
            this.stretches = true;
        } else if (opcode === 5) {
            this.forcedPriority = buffer.readUnsignedByte();
        } else if (opcode === 6) {
            this.leftHandItem = buffer.readUnsignedShort();
        } else if (opcode === 7) {
            this.rightHandItem = buffer.readUnsignedShort();
        } else if (opcode === 8) {
            this.maxLoops = buffer.readUnsignedByte();
            this.looping = true;
        } else if (opcode === 9) {
            this.precedenceAnimating = buffer.readUnsignedByte();
        } else if (opcode === 10) {
            this.priority = buffer.readUnsignedByte();
        } else if (opcode === 11) {
            this.replyMode = buffer.readUnsignedByte();
        } else if (opcode === 12) {
            const count = buffer.readUnsignedByte();
            this.chatFrameIds = new Array(count);
            for (let i = 0; i < count; i++) {
                this.chatFrameIds[i] = buffer.readUnsignedShort();
            }
            for (let i = 0; i < count; i++) {
                this.chatFrameIds[i] += buffer.readUnsignedShort() << 16;
            }
        } else if (opcode === 13) {
            this.cachedModelId = buffer.readInt();
            this.skeletalId = this.cachedModelId;
            this.op14 = true;
        } else if (opcode === 14) {
            const entries = buffer.readUnsignedShort();
            this.frameSounds = new Map();
            for (let i = 0; i < entries; i++) {
                const frame = buffer.readUnsignedShort();
                const id = buffer.readUnsignedShort();
                const weight = buffer.readUnsignedByte();
                const loops = buffer.readUnsignedByte();
                const location = buffer.readUnsignedByte();
                const attenuation = buffer.readUnsignedByte();
                const sounds = this.frameSounds.get(frame) ?? [];
                sounds.push({
                    id,
                    loops,
                    location,
                    weight,
                    attenuation
                });
                this.frameSounds.set(frame, sounds);
            }
        } else if (opcode === 15) {
            this.skeletalStart = buffer.readUnsignedShort();
            this.skeletalEnd = buffer.readUnsignedShort();
        } else if (opcode === 16) {
            this.verticalOffset = buffer.readByte();
        } else if (opcode === 17) {
            const count = buffer.readUnsignedByte();
            this.skeletalMasks = new Array(count);
            for (let i = 0; i < count; i++) {
                this.skeletalMasks[i] = buffer.readUnsignedByte();
            }
        } else if (opcode === 18) {
            buffer.readString();
        } else if (opcode === 19) {
            this.crossWorldSound = true;
        } else if (opcode === 100) {
            const count = buffer.readUnsignedByte();
            const table = [];
            for (let i = 0; i < count; i++) {
                const frame = buffer.readUnsignedShort();
                const interval = buffer.readUnsignedShort();
                table.push({
                    frame,
                    interval
                });
            }
            this.blendTable = table;
            console.warn(`SeqType: opcode 100 encountered (id=${this.id}, count=${count}) - behavior unverified`);
        } else {
            throw new Error("Unsupported sequence opcode " + opcode);
        }
    }
}
