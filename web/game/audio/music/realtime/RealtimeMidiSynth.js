// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../../../../rs/io/ByteBuffer.js";
import { ensureSharedMusicWorklet, getMusicWorkletUnsupportedReason, resumeAudioContextIfNeeded } from "../../audioContext.js";
import { MusicPatch } from "../patch/MusicPatch.js";
import { MusicTrack } from "../patch/MusicTrack.js";
import { SoundCache } from "../patch/SoundCache.js";
export class RealtimeMidiSynth {
    static warnedUnsupported = false;
    cache;
    soundCache;
    context = null;
    workletNode = null;
    gainNode = null;
    outputGain = 1.0;
    workletReady = false;
    patchCache = new Map();
    MAX_PATCH_CACHE_SIZE = 50;
    visibilityListener = null;
    loadedSamples = new Set();
    events = [];
    eventIndex = 0;
    division = 480;
    currentTempo = 500000;
    startTime = 0;
    pauseTime = 0;
    pausedTick = 0;
    isPlaying = false;
    isPaused = false;
    looping = true;
    trackDurationTicks = 0;
    tempoMap = [];
    trackDurationMs = 0;
    channelPatches = new Array(16).fill(null);
    channelPrograms = new Array(16).fill(0);
    channelBanks = new Int32Array(16).fill(0);
    schedulerTimer = null;
    lastScheduledTick = 0;
    LOOKAHEAD = 3.0;
    SCHEDULER_INTERVAL = 100;
    constructor(cache){
        this.cache = cache;
        this.soundCache = new SoundCache(cache);
        this.channelBanks[9] = 128;
    }
    async initialize() {
        if (this.workletReady) return true;
        const unsupported = getMusicWorkletUnsupportedReason();
        if (unsupported) {
            if (!RealtimeMidiSynth.warnedUnsupported) {
                RealtimeMidiSynth.warnedUnsupported = true;
                console.warn(`[RealtimeMidiSynth] Music disabled: ${unsupported}`);
            }
            return false;
        }
        try {
            const ctx = await ensureSharedMusicWorklet(new URL("./MusicWorkletProcessor.js", import.meta.url));
            this.context = ctx;
            if (!this.visibilityListener) {
                this.visibilityListener = ()=>{
                    if (document.visibilityState === "visible" && this.isPlaying && !this.isPaused) {
                        if (this.schedulerTimer !== null) {
                            clearTimeout(this.schedulerTimer);
                            this.schedulerTimer = null;
                        }
                        this.scheduleEvents();
                    }
                };
                document.addEventListener("visibilitychange", this.visibilityListener);
            }
            this.workletNode = new AudioWorkletNode(this.context, "music-worklet-processor", {
                numberOfInputs: 0,
                numberOfOutputs: 1,
                outputChannelCount: [
                    2
                ]
            });
            this.gainNode = this.context.createGain();
            this.gainNode.gain.value = 1.0;
            this.workletNode.connect(this.gainNode);
            this.gainNode.connect(this.context.destination);
            this.workletReady = true;
            return true;
        } catch (e) {
            console.error("[RealtimeMidiSynth] Failed to initialize:", e);
            return false;
        }
    }
    async loadTrack(trackId) {
        if (!this.workletReady) {
            const ok = await this.initialize();
            if (!ok) return false;
        }
        this.stop();
        const trackIndex = this.cache.tracks;
        if (!trackIndex) {
            console.error("[RealtimeMidiSynth] Music tracks index not available");
            return false;
        }
        const file = await trackIndex.getFileSmart(trackId);
        if (!file) {
            console.error(`[RealtimeMidiSynth] Track ${trackId} not found`);
            return false;
        }
        const midiBytes = MusicTrack.toMidi(file);
        if (!midiBytes) {
            console.error(`[RealtimeMidiSynth] Failed to convert track ${trackId} to MIDI`);
            return false;
        }
        this.events = [];
        this.parseMidi(midiBytes);
        if (this.events.length === 0) {
            console.error(`[RealtimeMidiSynth] No events in track ${trackId}`);
            return false;
        }
        this.events.sort((a, b)=>a.tick - b.tick || (a._seq ?? 0) - (b._seq ?? 0));
        this.trackDurationTicks = this.events.reduce((max, e)=>Math.max(max, e.tick), 0);
        this.buildTempoMap();
        const programsUsed = new Set();
        const scanBanks = new Int32Array(16).fill(0);
        scanBanks[9] = 128;
        const scanFullPrograms = new Int32Array(16).fill(0);
        scanFullPrograms[9] = 128;
        for (const event of this.events){
            if (event.type === "controlChange") {
                const cc = event;
                if (cc.controller === 0) {
                    scanBanks[cc.channel] = (cc.value << 14) + (scanBanks[cc.channel] & -2080769);
                } else if (cc.controller === 32) {
                    scanBanks[cc.channel] = (scanBanks[cc.channel] & -16257) + (cc.value << 7);
                }
            } else if (event.type === "programChange") {
                const prog = event;
                const fullId = prog.program + scanBanks[prog.channel];
                scanFullPrograms[prog.channel] = fullId;
                programsUsed.add(fullId);
            } else if (event.type === "noteOn") {
                const note = event;
                programsUsed.add(scanFullPrograms[note.channel]);
            }
        }
        const patchMap = new Map();
        for (const program of programsUsed){
            const patch = await this.loadPatch(program);
            patchMap.set(program, patch);
        }
        for(let i = 0; i < 16; i++){
            const defaultBank = i === 9 ? 128 : 0;
            const defaultProgram = 0 + defaultBank;
            this.channelPatches[i] = patchMap.get(defaultProgram) || null;
            this.channelPrograms[i] = defaultProgram;
        }
        for (const [program, patch] of patchMap){
            if (!patch) continue;
            await this.preloadSamplesForPatch(patch, program);
        }
        return true;
    }
    parseMidi(data) {
        const buf = new ByteBuffer(data);
        buf.offset = 0;
        const headerChunk = buf.readInt();
        if (headerChunk !== 0x4d546864) {
            console.error("[RealtimeMidiSynth] Invalid MIDI header");
            return;
        }
        const headerLength = buf.readInt();
        buf.readUnsignedShort();
        const trackCount = buf.readUnsignedShort();
        this.division = buf.readUnsignedShort();
        buf.offset = 8 + headerLength;
        let seq = 0;
        for(let t = 0; t < trackCount; t++){
            if (buf.offset >= data.length) {
                console.warn(`[RealtimeMidiSynth] Track ${t}: offset ${buf.offset} >= length ${data.length}`);
                break;
            }
            const trackChunk = buf.readInt();
            if (trackChunk !== 0x4d54726b) {
                console.warn(`[RealtimeMidiSynth] Track ${t}: unexpected chunk 0x${trackChunk.toString(16)} at offset ${buf.offset - 4}`);
                const len = buf.readInt();
                buf.offset += len;
                t--;
                continue;
            }
            const trackLength = buf.readInt();
            const trackEnd = buf.offset + trackLength;
            let tick = 0;
            let runningStatus = 0;
            while(buf.offset < trackEnd){
                let delta = 0;
                let b;
                do {
                    b = buf.readUnsignedByte();
                    delta = delta << 7 | b & 0x7f;
                }while (b & 0x80)
                tick += delta;
                let status = data[buf.offset] & 0xff;
                if (status < 0x80) {
                    status = runningStatus;
                } else {
                    buf.offset++;
                    if (status < 0xf0) {
                        runningStatus = status;
                    }
                }
                const eventType = status & 0xf0;
                const channel = status & 0x0f;
                switch(eventType){
                    case 0x80:
                        {
                            const key = buf.readUnsignedByte();
                            const velocity = buf.readUnsignedByte();
                            this.events.push({
                                type: "noteOff",
                                tick,
                                channel,
                                key,
                                velocity,
                                _seq: seq++
                            });
                            break;
                        }
                    case 0x90:
                        {
                            const key = buf.readUnsignedByte();
                            const velocity = buf.readUnsignedByte();
                            if (velocity === 0) {
                                this.events.push({
                                    type: "noteOff",
                                    tick,
                                    channel,
                                    key,
                                    velocity,
                                    _seq: seq++
                                });
                            } else {
                                this.events.push({
                                    type: "noteOn",
                                    tick,
                                    channel,
                                    key,
                                    velocity,
                                    _seq: seq++
                                });
                            }
                            break;
                        }
                    case 0xa0:
                        {
                            buf.offset += 2;
                            break;
                        }
                    case 0xb0:
                        {
                            const controller = buf.readUnsignedByte();
                            const value = buf.readUnsignedByte();
                            this.events.push({
                                type: "controlChange",
                                tick,
                                channel,
                                controller,
                                value,
                                _seq: seq++
                            });
                            break;
                        }
                    case 0xc0:
                        {
                            const program = buf.readUnsignedByte();
                            this.events.push({
                                type: "programChange",
                                tick,
                                channel,
                                program,
                                _seq: seq++
                            });
                            break;
                        }
                    case 0xd0:
                        {
                            buf.offset += 1;
                            break;
                        }
                    case 0xe0:
                        {
                            const lsb = buf.readUnsignedByte();
                            const msb = buf.readUnsignedByte();
                            const value = msb << 7 | lsb;
                            this.events.push({
                                type: "pitchBend",
                                tick,
                                channel,
                                value,
                                _seq: seq++
                            });
                            break;
                        }
                    case 0xf0:
                        {
                            if (status === 0xff) {
                                const metaType = buf.readUnsignedByte();
                                let len = 0;
                                let lenByte;
                                do {
                                    lenByte = buf.readUnsignedByte();
                                    len = len << 7 | lenByte & 0x7f;
                                }while (lenByte & 0x80)
                                if (metaType === 0x51 && len === 3) {
                                    const microsPerQuarter = buf.readUnsignedByte() << 16 | buf.readUnsignedByte() << 8 | buf.readUnsignedByte();
                                    this.events.push({
                                        type: "tempo",
                                        tick,
                                        microsPerQuarter,
                                        _seq: seq++
                                    });
                                } else if (metaType === 0x2f) {
                                    this.events.push({
                                        type: "endOfTrack",
                                        tick,
                                        _seq: seq++
                                    });
                                    buf.offset += len;
                                } else {
                                    buf.offset += len;
                                }
                            } else if (status === 0xf0 || status === 0xf7) {
                                let len = 0;
                                let lenByte;
                                do {
                                    lenByte = buf.readUnsignedByte();
                                    len = len << 7 | lenByte & 0x7f;
                                }while (lenByte & 0x80)
                                buf.offset += len;
                            }
                            break;
                        }
                }
            }
        }
    }
    async loadPatch(patchId) {
        const cachedPatch = this.patchCache.get(patchId);
        if (cachedPatch !== undefined) {
            return cachedPatch;
        }
        const patch = await MusicPatch.tryLoad(this.cache.patches, patchId);
        if (patch) {
            this.patchCache.set(patchId, patch);
            if (this.patchCache.size > this.MAX_PATCH_CACHE_SIZE) {
                const keysToDelete = Array.from(this.patchCache.keys()).slice(0, this.patchCache.size - this.MAX_PATCH_CACHE_SIZE);
                for (const key of keysToDelete){
                    this.patchCache.delete(key);
                }
            }
        }
        return patch;
    }
    async loadPatchForChannel(channel, program) {
        const patch = await this.loadPatch(program);
        if (patch) {
            this.channelPatches[channel] = patch;
            await this.preloadSamplesForPatch(patch, program);
        }
    }
    async preloadSamplesForPatch(patch, patchId) {
        if (!this.workletNode) return;
        for(let key = 0; key < 128; key++){
            const sampleId = patch.sampleIds[key];
            if (sampleId === 0) continue;
            const decremented = sampleId - 1;
            const sid = decremented >> 2;
            if (this.loadedSamples.has(sid)) {
                continue;
            }
            const isMusicSample = (decremented & 1) === 1;
            const raw = isMusicSample ? await this.soundCache.method883(sid) : await this.soundCache.method881(sid);
            if (!raw) {
                continue;
            }
            const floatSamples = new Float32Array(raw.samples.length);
            for(let i = 0; i < raw.samples.length; i++){
                floatSamples[i] = raw.samples[i] / 128.0;
            }
            this.workletNode.port.postMessage({
                type: "loadSample",
                index: sid,
                samples: floatSamples,
                sampleRate: raw.sampleRate,
                looped: raw.looped,
                loopStart: raw.start,
                loopEnd: raw.end
            }, [
                floatSamples.buffer
            ]);
            this.loadedSamples.add(sid);
        }
    }
    async preloadSamplesForTrack(patch) {
        if (!patch || !this.workletNode) return;
        const sampleInfo = new Map();
        for(let key = 0; key < 128; key++){
            const sampleId = patch.sampleIds[key];
            if (sampleId !== 0) {
                const decremented = sampleId - 1;
                const sid = decremented >> 2;
                const isMusicSample = (decremented & 1) === 1;
                if (!sampleInfo.has(sid)) {
                    sampleInfo.set(sid, {
                        sid,
                        isMusicSample
                    });
                }
            }
        }
        for (const [sid, info] of sampleInfo){
            if (this.loadedSamples.has(sid)) {
                continue;
            }
            const raw = info.isMusicSample ? await this.soundCache.method883(sid) : await this.soundCache.method881(sid);
            if (!raw && info.isMusicSample) {
                console.warn(`[RealtimeMidiSynth] Music sample ${sid} failed to load - vorbis decode issue?`);
            }
            if (raw) {
                const floatSamples = new Float32Array(raw.samples.length);
                for(let i = 0; i < raw.samples.length; i++){
                    floatSamples[i] = raw.samples[i] / 128.0;
                }
                this.workletNode.port.postMessage({
                    type: "loadSample",
                    index: sid,
                    samples: floatSamples,
                    sampleRate: raw.sampleRate,
                    looped: raw.looped,
                    loopStart: raw.start,
                    loopEnd: raw.end
                }, [
                    floatSamples.buffer
                ]);
                this.loadedSamples.add(sid);
            } else {
                console.warn(`[RealtimeMidiSynth] Failed to load sample ${sid} (music=${info.isMusicSample})`);
            }
        }
    }
    unlock() {
        // A resume queued before autoplay permission may still be pending.
        if (["suspended", "interrupted"].includes(this.context?.state)) {
            void this.context.resume().catch(() => {});
        }
    }
    play() {
        if (!this.workletReady || !this.context || this.events.length === 0) return;
        resumeAudioContextIfNeeded(this.context);
        if (this.isPaused) {
            const now = this.context.currentTime;
            const elapsedSeconds = this.tickToMs(this.pausedTick) / 1000;
            this.startTime = now - elapsedSeconds;
            this.isPaused = false;
        } else {
            this.eventIndex = 0;
            this.currentTempo = 500000;
            this.startTime = this.context.currentTime + 0.1;
            this.lastScheduledTick = 0;
            this.noteStats = {
                played: 0,
                noPatch: 0,
                noSampleId: 0,
                notLoaded: 0
            };
            this.channelNoteStats.clear();
            this.noteOnCallsByChannel = {};
            this.processedNoteOnChannels.clear();
            this.channelBanks.fill(0);
            this.channelBanks[9] = 128;
            this.workletNode?.port.postMessage({
                type: "stopAll"
            });
        }
        this.isPlaying = true;
        this.scheduleEvents();
    }
    pause() {
        if (!this.isPlaying || this.isPaused) return;
        this.pausedTick = this.getCurrentTick();
        this.isPaused = true;
        this.pauseTime = performance.now();
        if (this.schedulerTimer !== null) {
            clearTimeout(this.schedulerTimer);
            this.schedulerTimer = null;
        }
        this.workletNode?.port.postMessage({
            type: "stopAll"
        });
    }
    stop() {
        this.isPlaying = false;
        this.isPaused = false;
        this.eventIndex = 0;
        if (this.schedulerTimer !== null) {
            clearTimeout(this.schedulerTimer);
            this.schedulerTimer = null;
        }
        this.workletNode?.port.postMessage({
            type: "stopAll"
        });
    }
    setVolume(volume) {
        const clamped = Math.max(0, Math.min(1, volume));
        this.workletNode?.port.postMessage({
            type: "setVolume",
            volume: Math.max(0, Math.min(256, Math.round(clamped * 256)))
        });
    }
    setLooping(loop) {
        this.looping = loop;
    }
    fadeOut(durationSec) {
        if (!this.gainNode || !this.context) return;
        const now = this.context.currentTime;
        this.gainNode.gain.cancelScheduledValues(now);
        this.gainNode.gain.setValueAtTime(this.gainNode.gain.value, now);
        this.gainNode.gain.linearRampToValueAtTime(0, now + durationSec);
        this.outputGain = 0;
    }
    fadeIn(durationSec) {
        if (!this.gainNode || !this.context) return;
        const now = this.context.currentTime;
        this.gainNode.gain.cancelScheduledValues(now);
        this.gainNode.gain.setValueAtTime(0, now);
        this.gainNode.gain.linearRampToValueAtTime(1.0, now + durationSec);
        this.outputGain = 1.0;
    }
    setOutputGain(gain) {
        if (!this.gainNode || !this.context) return;
        const clamped = Math.max(0, Math.min(1, gain));
        const now = this.context.currentTime;
        this.gainNode.gain.cancelScheduledValues(now);
        this.gainNode.gain.setValueAtTime(clamped, now);
        this.outputGain = clamped;
    }
    getOutputGain() {
        return this.outputGain;
    }
    isReady() {
        if (!this.workletReady) return false;
        if (!this.context || !this.workletNode) return false;
        return this.context.state !== "closed";
    }
    buildTempoMap() {
        this.tempoMap = [];
        let currentTempo = 500000;
        let currentTimeMs = 0;
        let lastTick = 0;
        this.tempoMap.push({
            tick: 0,
            tempo: currentTempo,
            timeMs: 0
        });
        for (const event of this.events){
            if (event.type === "tempo") {
                const deltaTicks = event.tick - lastTick;
                currentTimeMs += deltaTicks * currentTempo / (this.division * 1000);
                currentTempo = event.microsPerQuarter;
                lastTick = event.tick;
                this.tempoMap.push({
                    tick: event.tick,
                    tempo: currentTempo,
                    timeMs: currentTimeMs
                });
            }
        }
        const finalDeltaTicks = this.trackDurationTicks - lastTick;
        this.trackDurationMs = currentTimeMs + finalDeltaTicks * currentTempo / (this.division * 1000);
    }
    tickToMs(tick) {
        if (this.tempoMap.length === 0) {
            return tick * this.currentTempo / (this.division * 1000);
        }
        let entry = this.tempoMap[0];
        for(let i = 1; i < this.tempoMap.length; i++){
            if (this.tempoMap[i].tick > tick) break;
            entry = this.tempoMap[i];
        }
        const deltaTicks = tick - entry.tick;
        return entry.timeMs + deltaTicks * entry.tempo / (this.division * 1000);
    }
    msToTick(timeMs) {
        if (this.tempoMap.length === 0) {
            return Math.floor(timeMs * this.division * 1000 / this.currentTempo);
        }
        let entry = this.tempoMap[0];
        for(let i = 1; i < this.tempoMap.length; i++){
            if (this.tempoMap[i].timeMs > timeMs) break;
            entry = this.tempoMap[i];
        }
        const deltaMs = timeMs - entry.timeMs;
        return entry.tick + Math.floor(deltaMs * this.division * 1000 / entry.tempo);
    }
    getCurrentTick() {
        if (!this.isPlaying || this.isPaused || !this.context) return 0;
        const elapsedMs = (this.context.currentTime - this.startTime) * 1000;
        return Math.max(0, this.msToTick(elapsedMs));
    }
    scheduleEvents() {
        if (!this.isPlaying || this.isPaused || !this.context) return;
        try {
            const now = this.context.currentTime;
            const scheduleUntilTime = now + this.LOOKAHEAD;
            const scheduleUntilMs = (scheduleUntilTime - this.startTime) * 1000;
            const scheduleUntilTick = this.msToTick(scheduleUntilMs);
            while(this.eventIndex < this.events.length){
                const event = this.events[this.eventIndex];
                if (event.tick > scheduleUntilTick) {
                    break;
                }
                const eventTimeMs = this.tickToMs(event.tick);
                const absoluteTime = this.startTime + eventTimeMs / 1000;
                this.processEvent(event, absoluteTime);
                this.eventIndex++;
            }
            if (this.eventIndex >= this.events.length) {
                const durationMs = this.trackDurationMs;
                const durationSeconds = durationMs / 1000;
                if (now >= this.startTime + durationSeconds) {
                    if (this.looping) {
                        this.eventIndex = 0;
                        this.startTime = this.startTime + durationSeconds;
                        this.channelBanks.fill(0);
                        this.channelBanks[9] = 128;
                        this.channelPrograms.fill(0);
                        for(let i = 0; i < 16; i++){
                            const defaultBank = i === 9 ? 128 : 0;
                            const defaultProgram = 0 + defaultBank;
                            this.channelPatches[i] = this.patchCache.get(defaultProgram) || null;
                            this.channelPrograms[i] = defaultProgram;
                        }
                        this.noteStats = {
                            played: 0,
                            noPatch: 0,
                            noSampleId: 0,
                            notLoaded: 0
                        };
                        this.channelNoteStats.clear();
                        this.workletNode?.port.postMessage({
                            type: "stopAll"
                        });
                    } else {
                        this.stop();
                        return;
                    }
                }
            }
        } catch (e) {
            console.error("[RealtimeMidiSynth] Error in scheduleEvents:", e);
        }
        if (this.isPlaying && !this.isPaused) {
            this.schedulerTimer = setTimeout(()=>this.scheduleEvents(), this.SCHEDULER_INTERVAL);
        }
    }
    processEvent(event, absoluteTime) {
        if (!this.workletNode) return;
        switch(event.type){
            case "noteOn":
                this.handleNoteOn(event, absoluteTime);
                break;
            case "noteOff":
                this.workletNode.port.postMessage({
                    type: "noteOff",
                    channel: event.channel,
                    key: event.key,
                    time: absoluteTime
                });
                break;
            case "controlChange":
                if (event.controller === 0) {
                    this.channelBanks[event.channel] = (event.value << 14) + (this.channelBanks[event.channel] & -2080769);
                } else if (event.controller === 32) {
                    this.channelBanks[event.channel] = (this.channelBanks[event.channel] & -16257) + (event.value << 7);
                }
                this.workletNode.port.postMessage({
                    type: "controlChange",
                    channel: event.channel,
                    controller: event.controller,
                    value: event.value,
                    time: absoluteTime
                });
                break;
            case "programChange":
                const fullId = event.program + this.channelBanks[event.channel];
                this.channelPrograms[event.channel] = fullId;
                const cachedPatch = this.patchCache.get(fullId);
                if (cachedPatch) {
                    this.channelPatches[event.channel] = cachedPatch;
                }
                this.loadPatchForChannel(event.channel, fullId);
                this.workletNode.port.postMessage({
                    type: "programChange",
                    channel: event.channel,
                    program: fullId,
                    time: absoluteTime
                });
                break;
            case "pitchBend":
                this.workletNode.port.postMessage({
                    type: "pitchBend",
                    channel: event.channel,
                    value: event.value,
                    time: absoluteTime
                });
                break;
            case "tempo":
                this.currentTempo = event.microsPerQuarter;
                break;
            case "endOfTrack":
                break;
        }
    }
    noteStats = {
        played: 0,
        noPatch: 0,
        noSampleId: 0,
        notLoaded: 0
    };
    channelNoteStats = new Map();
    noteOnCallsByChannel = {};
    processedNoteOnChannels = new Set();
    handleNoteOn(event, absoluteTime) {
        if (!this.workletNode) return;
        let chStats = this.channelNoteStats.get(event.channel);
        if (!chStats) {
            chStats = {
                played: 0,
                noPatch: 0,
                noSampleId: 0,
                notLoaded: 0
            };
            this.channelNoteStats.set(event.channel, chStats);
        }
        const patch = this.channelPatches[event.channel];
        if (!patch) {
            this.noteStats.noPatch++;
            chStats.noPatch++;
            return;
        }
        const sampleId = patch.sampleIds[event.key];
        if (sampleId === 0) {
            this.noteStats.noSampleId++;
            chStats.noSampleId++;
            return;
        }
        const decremented = sampleId - 1;
        const sid = decremented >> 2;
        if (!this.loadedSamples.has(sid)) {
            this.noteStats.notLoaded++;
            chStats.notLoaded++;
            return;
        }
        this.noteStats.played++;
        chStats.played++;
        const pitchOffset = patch.pitchOffsets[event.key];
        const volume = patch.volumes[event.key];
        const pan = patch.pans[event.key];
        const exclusiveClass = patch.exclusiveClasses[event.key];
        const globalVolume = patch.globalVolume;
        const looped = pitchOffset < 0;
        const basePitch = (event.key << 8) - (pitchOffset & 32767);
        const patchVolume = event.velocity * event.velocity * volume * globalVolume + 1024 >> 11;
        const node2 = patch.envelopes[event.key];
        let volumeEnvelope = null;
        let releaseEnvelope = null;
        let decayRate = 0;
        let volumeEnvRate = 0;
        let releaseEnvRate = 0;
        let decayModifier = 0;
        let vibratoDepth = 0;
        let vibratoRate = 0;
        let vibratoDelay = 0;
        if (node2) {
            volumeEnvelope = node2.volumeEnvelope ? Array.from(node2.volumeEnvelope) : null;
            releaseEnvelope = node2.releaseEnvelope ? Array.from(node2.releaseEnvelope) : null;
            decayRate = node2.decayRate;
            volumeEnvRate = node2.volumeEnvelopeRate;
            releaseEnvRate = node2.releaseEnvelopeRate;
            decayModifier = node2.decayModifier;
            vibratoDepth = node2.vibratoDepth;
            vibratoRate = node2.vibratoRate;
            vibratoDelay = node2.vibratoDelay;
        }
        this.workletNode.port.postMessage({
            type: "noteOn",
            noteId: 0,
            channel: event.channel,
            key: event.key,
            velocity: event.velocity,
            sampleIndex: sid,
            basePitch,
            patchVolume,
            pan: pan & 255,
            exclusiveClass,
            looped,
            loopStart: 0,
            loopEnd: 0,
            sampleRate: 22050,
            volumeEnvelope,
            releaseEnvelope,
            decayRate,
            volumeEnvRate,
            releaseEnvRate,
            decayModifier,
            vibratoDepth,
            vibratoRate,
            vibratoDelay,
            time: absoluteTime
        });
    }
    get playing() {
        return this.isPlaying && !this.isPaused;
    }
    get paused() {
        return this.isPaused;
    }
    get currentTime() {
        return this.tickToMs(this.getCurrentTick()) / 1000;
    }
    get duration() {
        return this.trackDurationMs / 1000;
    }
    dispose() {
        this.stop();
        if (this.visibilityListener) {
            document.removeEventListener("visibilitychange", this.visibilityListener);
            this.visibilityListener = null;
        }
        if (this.workletNode) {
            this.workletNode.disconnect();
            this.workletNode = null;
        }
        if (this.gainNode) {
            this.gainNode.disconnect();
            this.gainNode = null;
        }
        this.context = null;
        this.workletReady = false;
        this.loadedSamples.clear();
        this.patchCache.clear();
    }
}
