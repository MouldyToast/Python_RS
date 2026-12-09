import { resumeAudioContextIfNeeded } from "./audioContext.js";

const SAMPLE_SCALE = 127 / 32768;

export class SoundEffectSystem {
    constructor(loader) {
        this.loader = loader;
        this.sources = new Set();
        this.generation = 0;
        this.volume = 1;
    }

    unlock() {
        const Audio = globalThis.AudioContext ?? globalThis.webkitAudioContext;
        if (!Audio) return;
        if (!this.context) {
            this.context = new Audio();
            this.output = this.context.createGain();
            this.output.gain.value = this.volume;
            this.output.connect(this.context.destination);
        }
        resumeAudioContextIfNeeded(this.context);
    }

    setVolume(volume) {
        this.volume = volume;
        if (this.output) this.output.gain.value = volume;
    }

    async playSoundEffect(soundId, { loops, delay }, receivedAt) {
        if (loops <= 0) return;
        try {
            this.unlock();
            const context = this.context;
            if (!context) return;
            const generation = this.generation;
            const raw = await this.loader.load(soundId);
            if (!raw || generation !== this.generation) return;
            const { samples, sampleRate, delayCycles } = raw;
            const start = Math.max(0, Math.min(samples.length, Math.floor(raw.start)));
            const end = Math.max(0, Math.min(samples.length, Math.floor(raw.end)));
            const loopLength = Math.max(0, end - start);
            const repeats = loopLength ? loops - 1 : 0;
            const buffer = context.createBuffer(1, samples.length + loopLength * repeats, sampleRate);
            const channel = buffer.getChannelData(0);
            const pcm = Float32Array.from(samples, sample => sample * SAMPLE_SCALE);
            if (repeats) {
                channel.set(pcm.subarray(0, end));
                for (let i = 0; i < repeats; i++) channel.set(pcm.subarray(start, end), end + i * loopLength);
                channel.set(pcm.subarray(end), end + repeats * loopLength);
            } else channel.set(pcm);
            const source = context.createBufferSource();
            source.buffer = buffer;
            source.connect(this.output);
            source.onended = () => {
                source.disconnect();
                this.sources.delete(source);
            };
            const remaining = Math.max(0, receivedAt + (delay + delayCycles) * 20 - performance.now());
            source.start(context.currentTime + remaining / 1000);
            this.sources.add(source);
        } catch (error) {
            console.warn("Could not play synthesized sound", soundId, error);
        }
    }

    clear() {
        this.generation++;
        for (const source of this.sources) {
            source.disconnect();
            source.stop();
        }
        this.sources.clear();
    }
}
