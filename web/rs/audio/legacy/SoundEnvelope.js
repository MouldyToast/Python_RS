// Ported from TSPS client/rs/audio/legacy. See web/LICENSE-cache-model-reader.
/**
 * Legacy SoundEnvelope implementation for synthesized sound effects (pre-Vorbis).
 * Used to shape volume/pitch envelopes.
 */
export class SoundEnvelope {
    segments = 2;
    durations = [0, 65535];
    phases = [0, 65535];

    start = 0;
    end = 0;
    form = 0;

    ticks = 0;
    phaseIndex = 0;
    step = 0;
    amplitude = 0;
    max = 0;

    decode(buffer) {
        this.form = buffer.readUnsignedByte();
        this.start = buffer.readInt();
        this.end = buffer.readInt();
        this.decodeSegments(buffer);
    }

    decodeSegments(buffer) {
        this.segments = buffer.readUnsignedByte();
        if (this.segments < 1) {
            this.segments = 1;
        }
        this.durations = new Array(this.segments);
        this.phases = new Array(this.segments);
        for (let i = 0; i < this.segments; i++) {
            this.durations[i] = buffer.readUnsignedShort();
            this.phases[i] = buffer.readUnsignedShort();
        }
    }

    reset() {
        this.ticks = 0;
        this.phaseIndex = 0;
        this.step = 0;
        this.amplitude = 0;
        this.max = 0;
    }

    /**
     * Advances the envelope by one sample for a buffer with {@link length} samples.
     */
    doStep(length) {
        if (this.max >= this.ticks) {
            this.amplitude = this.phases[this.phaseIndex++] << 15;
            if (this.phaseIndex >= this.segments) {
                this.phaseIndex = this.segments - 1;
            }
            this.ticks = ((this.durations[this.phaseIndex] / 65536.0) * length) | 0;
            if (this.ticks > this.max) {
                this.step =
                    (((this.phases[this.phaseIndex] << 15) - this.amplitude) /
                        (this.ticks - this.max)) |
                    0;
            }
        }
        this.amplitude += this.step;
        this.max++;
        return (this.amplitude - this.step) >> 15;
    }
}
