// Adapted from the TSPS 50f1ef12f MIDI worklet. See web/LICENSE-cache-model-reader.
const OUTPUT_SAMPLE_RATE = 22050;

// B5: Pre-computed sine lookup table (512 entries, matching OSRS)
// OSRS uses a 512-entry table with values scaled to integer range
const SIN_TABLE = new Int32Array(512);
for (let i = 0; i < 512; i++) {
    // OSRS stores as fixed-point: sin(i * 2π / 512) * 32768
    SIN_TABLE[i] = Math.round(Math.sin(i * Math.PI / 256) * 32768);
}

// B5: Pre-computed 2^x lookup table for envelope rate scaling
// OSRS uses: Math.pow(2, x * 4.921259842519685E-4) for portamento
// and Math.pow(2, x * 5.086263020833333E-6) for pitch scaling
// We'll compute these on-demand but with integer approximations

class MusicWorkletProcessor extends AudioWorkletProcessor {
    constructor() {
        super();
        this.samples = new Map();
        this.activeNotes = [];
        this.channels = [];
        this.masterVolume = 256;
        this.nextNoteId = 0;
        this.noteMap = new Map();
        this.noteOnCount = 0;
        this.noteAddedCount = 0;
        this.eventQueue = [];
        this.eventQueueReadIndex = 0;
        // Reused every sample to avoid GC on the audio thread
        this._sampleOut = { value: 0 };

        // FIX: Calculate 50Hz tick based on ACTUAL sample rate (e.g. 48000 / 50 = 960)
        // 'sampleRate' is a global variable in AudioWorkletGlobalScope
        this.samplesPerTick = Math.floor(sampleRate / 50);

        // Cheap substitute for Math.pow(2, pitch/3072) on the hot path
        this.LN2_OVER_3072 = Math.LN2 / 3072;

        // B6: Global tick counter for synchronized envelope updates
        this.globalTickCounter = 0;
        this.globalSampleCounter = 0;

        // B1: Track current frame for sample-accurate event timing
        this.currentFrameInBlock = 0;

        for (let i = 0; i < 16; i++) {
            this.channels.push(this.createDefaultChannelState());
        }

        this.port.onmessage = (event) => {
            this.handleMessage(event.data);
        };
    }

    createDefaultChannelState() {
        return {
            volume: 12800,
            pan: 8192,
            expression: 16383,
            pitchBend: 8192,
            pitchBendRange: 256,  // FIX B4: Default 2 semitones = 2 << 7 = 256
            modulation: 0,
            sustain: false,
            portamento: false,
            portamentoRate: 8192,  // CC 5/37 - controls pitch slide speed
            portamentoControl: false,  // CC 81 - additional portamento behavior flag
            program: 0,
            sostenuto: false,
            rpnMsb: 127,
            rpnLsb: 127,
            dataEntryMsb: 0,
            dataEntryLsb: 0,
            sampleOffset: 0,
            sostenutoNotes: new Set(),
        };
    }

    handleMessage(msg) {
        if (typeof msg.time === 'number') {
            // Scheduled event
            this.insertIntoQueue(msg);
        } else {
            // Immediate event
            this.dispatchMessage(msg);
        }
    }

    insertIntoQueue(msg) {
        // Simple insertion sort to keep queue ordered by time
        if (!this.eventQueue) this.eventQueue = [];
        if (this.eventQueueReadIndex == null) this.eventQueueReadIndex = 0;

        // Drop already-consumed prefix so inserts stay correct
        if (this.eventQueueReadIndex > 0) {
            this.eventQueue.splice(0, this.eventQueueReadIndex);
            this.eventQueueReadIndex = 0;
        }

        // Optimization: check if it goes at the end (common case for sequential midi)
        if (this.eventQueue.length === 0 || msg.time >= this.eventQueue[this.eventQueue.length - 1].time) {
            this.eventQueue.push(msg);
            return;
        }

        let i = this.eventQueue.length - 1;
        while (i >= 0 && this.eventQueue[i].time > msg.time) {
            i--;
        }
        this.eventQueue.splice(i + 1, 0, msg);
    }

    dispatchMessage(msg) {
        switch (msg.type) {
            case "loadSample":
                this.samples.set(msg.index, {
                    samples: msg.samples,
                    sampleRate: msg.sampleRate,
                    looped: msg.looped,
                    loopStart: msg.loopStart,
                    loopEnd: msg.loopEnd,
                });
                break;

            case "noteOn":
                this.handleNoteOn(msg);
                break;

            case "noteOff":
                this.handleNoteOff(msg.channel, msg.key);
                break;

            case "controlChange":
                this.handleControlChange(msg.channel, msg.controller, msg.value);
                break;

            case "pitchBend":
                this.channels[msg.channel].pitchBend = msg.value;
                this.refreshChannelNoteCaches(msg.channel);
                break;

            case "programChange":
                this.channels[msg.channel].program = msg.program;
                break;

            case "setVolume":
                this.masterVolume = msg.volume;
                for (const note of this.activeNotes) {
                    if (note.active) this.refreshNoteAudioCache(note);
                }
                break;

            case "stopAll":
                this.activeNotes = [];
                this.noteMap.clear();
                this.eventQueue = []; // Clear scheduled events too
                this.eventQueueReadIndex = 0;
                for (let i = 0; i < 16; i++) {
                    this.channels[i] = this.createDefaultChannelState();
                }
                // Reset stats
                this.noteOnCount = 0;
                this.noteAddedCount = 0;
                this.channelAdds = {};
                // B6: Reset global tick counters
                this.globalTickCounter = 0;
                this.globalSampleCounter = 0;
                break;
        }
    }

    handleNoteOn(msg) {
        this.noteOnCount++;
        const ch = this.channels[msg.channel];
        const noteKey = msg.channel + ":" + msg.key;

        // Verify sample exists
        const sample = this.samples.get(msg.sampleIndex);
        if (!sample) {
            console.warn('[Worklet] noteOn: sample ' + msg.sampleIndex + ' not found! Available samples: ' + this.samples.size);
            return;
        }

        // Handle exclusive class - stop notes of same class
        if (msg.exclusiveClass >= 0) {
            for (const note of this.activeNotes) {
                if (note.channel === msg.channel && note.exclusiveClass === msg.exclusiveClass && note.releaseProgress < 0) {
                    note.releaseProgress = 0;
                }
            }
        }

        // Handle portamento - slide existing note's pitch to new note
        // When portamento is set, find any active note
        // on this channel and slide its pitch to the new key instead of creating a new note
        if (ch.portamento) {
            // Find any active note on this channel (not just this key)
            for (const existingNote of this.activeNotes) {
                if (existingNote.channel === msg.channel && existingNote.releaseProgress < 0) {
                    // Remove old key mapping
                    const oldKey = msg.channel + ":" + existingNote.key;
                    if (this.noteMap.get(oldKey) === existingNote) {
                        this.noteMap.delete(oldKey);
                    }

                    // Java formula from

                    // Calculate current interpolated pitch
                    const currentPitch = ((existingNote.pitchSlideProgress * existingNote.pitchSlideTarget) >> 12) + existingNote.basePitch;

                    // Update basePitch: add the key difference in pitch units (256 per semitone)
                    existingNote.basePitch += (msg.key - existingNote.key) << 8;

                    // Set slide target to current pitch minus new base pitch
                    // This makes the note start at currentPitch and slide toward the new basePitch
                    existingNote.pitchSlideTarget = currentPitch - existingNote.basePitch;
                    existingNote.pitchSlideProgress = 4096;
                    existingNote.key = msg.key;

                    // Update key mapping
                    this.noteMap.set(noteKey, existingNote);
                    this.refreshNoteAudioCache(existingNote);
                    return; // Don't create new note
                }
            }
        }

        // Release existing note on this key
        const existing = this.noteMap.get(noteKey);
        if (existing && existing.releaseProgress < 0) {
            existing.releaseProgress = 0;
        }

        // Apply sample offset if set
        let initialSamplePosition = 0;
        if (ch.sampleOffset > 0 && sample) {
            // FIX B7: Sample offset is a 14-bit fraction (CC16 MSB + CC48 LSB)
            // Use >> 14 to scale to sample position (0 to sample length)
            const offsetSamples = Math.floor((sample.samples.length * ch.sampleOffset) >> 14);
            if (msg.looped && sample.loopEnd > sample.loopStart) {
                // For looped samples, wrap around within loop
                const loopLen = sample.loopEnd - sample.loopStart;
                if (offsetSamples < sample.loopEnd) {
                    initialSamplePosition = offsetSamples;
                } else {
                    initialSamplePosition = sample.loopStart + ((offsetSamples - sample.loopStart) % loopLen);
                }
            } else {
                initialSamplePosition = Math.min(offsetSamples, sample.samples.length - 1);
            }
        }

        const note = {
            noteId: this.nextNoteId++,
            channel: msg.channel,
            key: msg.key,
            velocity: msg.velocity,
            sampleIndex: msg.sampleIndex,
            basePitch: msg.basePitch,
            patchVolume: msg.patchVolume,
            pan: msg.pan,
            exclusiveClass: msg.exclusiveClass,
            looped: msg.looped,
            loopStart: msg.loopStart,
            loopEnd: msg.loopEnd,
            sampleRate: msg.sampleRate,
            samplePosition: initialSamplePosition,
            pitchSlideTarget: 0,
            pitchSlideProgress: 4096,
            releaseProgress: -1,
            volumeEnvPosition: 0,
            volumeEnvIndex: 0,
            releaseEnvPosition: 0,
            releaseEnvIndex: 0,
            vibratoPhase: 0,
            vibratoTicks: 0,
            decayPosition: 0,
            ticksElapsed: 0,
            active: true,
            noteOffReceived: false,
            volumeEnvelope: msg.volumeEnvelope,
            releaseEnvelope: msg.releaseEnvelope,
            decayRate: msg.decayRate,
            volumeEnvRate: msg.volumeEnvRate,
            releaseEnvRate: msg.releaseEnvRate,
            decayModifier: msg.decayModifier,
            vibratoDepth: msg.vibratoDepth,
            vibratoRate: msg.vibratoRate,
            vibratoDelay: msg.vibratoDelay,
            // Cached at 50Hz tick / control changes — never Math.pow per sample
            cachedRate: 1,
            cachedVolume: 0,
            cachedPan: 8192,
            cachedLeft: 0,
            cachedRight: 0,
        };

        this.refreshNoteAudioCache(note);
        this.activeNotes.push(note);
        this.noteMap.set(noteKey, note);
        this.noteAddedCount++;

        // Track per-channel adds
        this.channelAdds = this.channelAdds || {};
        this.channelAdds[msg.channel] = (this.channelAdds[msg.channel] || 0) + 1;
    }

    handleNoteOff(channel, key) {
        const ch = this.channels[channel];
        const noteKey = channel + ":" + key;
        const note = this.noteMap.get(noteKey);

        if (!note || note.releaseProgress >= 0) return;

        // Channel 10 (index 9) is usually percussion: its one-shot drum samples ignore Note-Off and
        // ring out. Tracks also put melodic instruments there (Getting Down to Business: a flute),
        // whose looped samples would then sound forever, so those are released as usual.
        if (channel === 9 && !note.looped) return;

        // Mark that note-off was received (for pedal release logic)
        note.noteOffReceived = true;

        // Check sustain pedal - hold note until pedal is released
        if (ch.sustain) return;

        // Check sostenuto pedal - only holds notes that were pressed when pedal was pressed
        if (ch.sostenuto && ch.sostenutoNotes.has(note.noteId)) return;

        note.releaseProgress = 0;
    }

    handleControlChange(channel, controller, value) {
        const ch = this.channels[channel];

        switch (controller) {
            // Volume MSB/LSB
            case 7: ch.volume = (value << 7) + (ch.volume & 0x7F); this.refreshChannelNoteCaches(channel); break;
            case 39: ch.volume = (ch.volume & 0x3F80) + value; this.refreshChannelNoteCaches(channel); break;
            // Pan MSB/LSB
            case 10: ch.pan = (value << 7) + (ch.pan & 0x7F); this.refreshChannelNoteCaches(channel); break;
            case 42: ch.pan = (ch.pan & 0x3F80) + value; this.refreshChannelNoteCaches(channel); break;
            // Expression MSB/LSB
            case 11: ch.expression = (value << 7) + (ch.expression & 0x7F); this.refreshChannelNoteCaches(channel); break;
            case 43: ch.expression = (ch.expression & 0x3F80) + value; this.refreshChannelNoteCaches(channel); break;
            // Modulation MSB/LSB
            case 1: ch.modulation = (value << 7) + (ch.modulation & 0x7F); break;
            case 33: ch.modulation = (ch.modulation & 0x3F80) + value; break;
            // Portamento Time MSB/LSB (CC 5/37)
            case 5: ch.portamentoRate = (value << 7) + (ch.portamentoRate & 0x7F); break;
            case 37: ch.portamentoRate = (ch.portamentoRate & 0x3F80) + value; break;
            // Data Entry MSB/LSB (for RPN/NRPN)
            case 6:
                ch.dataEntryMsb = value;
                this.applyDataEntry(channel);
                break;
            case 38:
                ch.dataEntryLsb = value;
                this.applyDataEntry(channel);
                break;
            // Sample offset MSB/LSB (GP Slider 1)
            case 16: ch.sampleOffset = (value << 7) + (ch.sampleOffset & 0x7F); break;
            case 48: ch.sampleOffset = (ch.sampleOffset & 0x3F80) + value; break;
            // Sustain pedal (CC 64)
            case 64:
                if (value >= 64) {
                    ch.sustain = true;
                } else {
                    ch.sustain = false;
                    // Release all notes that had note-off while sustain was held
                    for (const note of this.activeNotes) {
                        if (note.channel === channel && note.releaseProgress < 0 && note.noteOffReceived) {
                            note.releaseProgress = 0;
                        }
                    }
                }
                break;
            // Portamento (CC 65) - controls pitch slide behavior
            // Portamento flag
            case 65:
                if (value >= 64) {
                    ch.portamento = true;
                } else {
                    // When portamento is turned OFF, release any "orphan" notes
                    // that were pitch-slid away from their original key
                    // Java  if note's key is not in noteMap but note is still active, release it
                    if (ch.portamento) {
                        for (const note of this.activeNotes) {
                            if (note.channel === channel && note.releaseProgress < 0) {
                                const noteKey = channel + ":" + note.key;
                                if (this.noteMap.get(noteKey) !== note) {
                                    // This note was slid to a different key and is orphaned
                                    note.releaseProgress = 0;
                                }
                            }
                        }
                    }
                    ch.portamento = false;
                }
                break;
            // Sostenuto pedal (CC 66)
            case 66:
                if (value >= 64) {
                    ch.sostenuto = true;
                    // Mark currently held notes for sostenuto
                    ch.sostenutoNotes = new Set();
                    for (const note of this.activeNotes) {
                        if (note.channel === channel && note.releaseProgress < 0) {
                            ch.sostenutoNotes.add(note.noteId);
                        }
                    }
                } else {
                    ch.sostenuto = false;
                    // Release sostenuto notes that had note-off while pedal was held
                    for (const note of this.activeNotes) {
                        if (note.channel === channel && note.releaseProgress < 0 &&
                            ch.sostenutoNotes.has(note.noteId) && note.noteOffReceived) {
                            note.releaseProgress = 0;
                        }
                    }
                    ch.sostenutoNotes = new Set();
                }
                break;
            // Portamento Control (CC 81) - additional portamento behavior
            case 81:
                if (value >= 64) {
                    ch.portamentoControl = true;
                } else {
                    ch.portamentoControl = false;
                }
                break;
            // RPN LSB (CC 100)
            case 100: ch.rpnLsb = value; break;
            // RPN MSB (CC 101)
            case 101: ch.rpnMsb = value; break;
            // All Sound Off (CC 120)
            case 120:
                // FIX A6: Also clean noteMap entries for this channel
                for (const note of this.activeNotes) {
                    if (note.channel === channel) {
                        const noteKey = channel + ":" + note.key;
                        if (this.noteMap.get(noteKey) === note) {
                            this.noteMap.delete(noteKey);
                        }
                    }
                }
                this.activeNotes = this.activeNotes.filter(n => n.channel !== channel);
                break;
            // Reset All Controllers (CC 121)
            case 121:
                ch.volume = 12800;
                ch.pan = 8192;
                ch.expression = 16383;
                ch.pitchBend = 8192;
                ch.pitchBendRange = 256;
                ch.modulation = 0;
                ch.sustain = false;
                ch.portamento = false;
                ch.portamentoRate = 8192;
                ch.portamentoControl = false;
                ch.sostenuto = false;
                ch.sostenutoNotes = new Set();
                ch.rpnMsb = 127;
                ch.rpnLsb = 127;
                ch.sampleOffset = 0;
                break;
            // All Notes Off (CC 123)
            case 123:
                for (const note of this.activeNotes) {
                    if (note.channel === channel && note.releaseProgress < 0) {
                        note.releaseProgress = 0;
                    }
                }
                break;
        }
    }

    applyDataEntry(channel) {
        const ch = this.channels[channel];
        const rpn = (ch.rpnMsb << 7) | ch.rpnLsb;
        const dataValue = (ch.dataEntryMsb << 7) | ch.dataEntryLsb;

        switch (rpn) {
            case 0: // Pitch bend range
                // MSB is semitones, LSB is cents (we ignore cents for simplicity)
                // FIX B4: Store as 128 units per semitone for correct scaling with >> 12
                // Math: (8191 * (semitones << 7)) >> 12 gives ~semitones * 256 pitch units
                // (256 pitch units = 1 semitone in our system)
                ch.pitchBendRange = ch.dataEntryMsb << 7;
                break;
            case 1: // Fine tuning (cents)
                // Not commonly used in OSRS, but could implement
                break;
            case 2: // Coarse tuning (semitones)
                // Not commonly used in OSRS, but could implement
                break;
            // RPN 16383 (0x7F7F) = RPN null, used to deselect RPN
        }
    }

    calculatePlaybackRate(note) {
        const ch = this.channels[note.channel];
        let pitch = ((note.pitchSlideProgress * note.pitchSlideTarget) >> 12) + note.basePitch;
        pitch += ((ch.pitchBend - 8192) * ch.pitchBendRange) >> 12;

        if (note.vibratoRate > 0 && (note.vibratoDepth > 0 || ch.modulation > 0)) {
            let depth = note.vibratoDepth << 2;
            const delayTicks = note.vibratoDelay << 1;
            if (note.vibratoTicks < delayTicks) {
                // B5: Use integer division instead of float
                depth = ((depth * note.vibratoTicks) / delayTicks) | 0;
            }
            depth += ch.modulation >> 7;
            // B5: Use lookup table instead of Math.sin
            // SIN_TABLE contains sin * 32768, so we need to scale back
            const lfoIndex = note.vibratoPhase & 511;
            const lfo = SIN_TABLE[lfoIndex];
            // depth * lfo / 32768, using integer math
            pitch += (depth * lfo) >> 15;
        }

        // Use the actual sample's rate, not the note's stored rate
        const sample = this.samples.get(note.sampleIndex);
        const actualSampleRate = sample ? sample.sampleRate : note.sampleRate;

        // Formula: sampleRate * 2^(pitch/3072) / outputRate
        // 3072 = 256 * 12 (256 units per semitone, 12 semitones per octave)
        // Use exp instead of pow — still only called from refreshNoteAudioCache (tick rate)
        const rate = (actualSampleRate * Math.exp(pitch * this.LN2_OVER_3072)) / sampleRate;
        return Math.max(0.001, rate);
    }

    calculateVolume(note) {
        const ch = this.channels[note.channel];

        // Reference formula from MidiPcmStream.
        // var3 = volume * expression + 4096 >> 13
        // var3 = var3 * var3 + 16384 >> 15  (square for curve)
        // var3 = var3 * noteVolume + 16384 >> 15
        // var3 = var3 * masterVolume + 128 >> 8

        // Step 1: Combine channel volume and expression
        let vol = ((ch.volume * ch.expression + 4096) >> 13);

        // Step 2: Square for volume curve (makes volume more perceptually linear)
        vol = ((vol * vol + 16384) >> 15);

        // Step 3: Apply note/patch volume
        // note.patchVolume is pre-calculated as: (vel^2 * patchVol * globalVol + 1024) >> 11
        vol = ((vol * note.patchVolume + 16384) >> 15);

        // Step 4: Apply master volume (0-256 range, 256 = full volume)
        // masterVolume is already in 0-256 range from setVolume message
        vol = ((vol * this.masterVolume + 128) >> 8);

        // Apply decay
        // B5: Keep Math.pow here as OSRS also uses floating point for this specific calc
        if (note.decayRate > 0) {
            vol = ((vol * Math.pow(0.5, note.decayPosition * 1.953125e-5 * note.decayRate) + 0.5) | 0);
        }

        // Apply volume envelope amplitude modulation (0-64 range)
        if (note.volumeEnvelope && note.volumeEnvelope.length >= 2) {
            const envIdx = note.volumeEnvIndex;
            let envAmp = note.volumeEnvelope[envIdx * 2 + 1] || 0;

            // B5: Interpolate using integer math
            // OSRS uses: envAmp + (nextAmp - envAmp) * (pos - currentTime) / (nextTime - currentTime)
            if (envIdx * 2 + 2 < note.volumeEnvelope.length) {
                const currentTime = (note.volumeEnvelope[envIdx * 2] & 255) << 8;
                const nextTime = (note.volumeEnvelope[envIdx * 2 + 2] & 255) << 8;
                const nextAmp = note.volumeEnvelope[envIdx * 2 + 3] || 0;

                if (nextTime > currentTime) {
                    // Integer interpolation: envAmp + (nextAmp - envAmp) * numerator / denominator
                    const numerator = note.volumeEnvPosition - currentTime;
                    const denominator = nextTime - currentTime;
                    envAmp = envAmp + (((nextAmp - envAmp) * numerator) / denominator) | 0;
                }
            }

            // Apply envelope amplitude: vol = vol * envAmp + 32 >> 6
            vol = ((vol * envAmp + 32) >> 6);
        }

        // Apply release envelope or linear fade
        // Note: Java uses > 0 (not >= 0) - release envelope isn't applied on first tick of release
        if (note.releaseProgress > 0) {
            // Only apply release envelope if sustain pedal is off and not in sostenuto
            // (OSRS behavior: sustain blocks envelope advancement, not note-off)
            const shouldRelease = !ch.sustain && !(ch.sostenuto && ch.sostenutoNotes.has(note.noteId));

            if (shouldRelease) {
                if (note.releaseEnvelope && note.releaseEnvelope.length >= 2) {
                    const relIdx = note.releaseEnvIndex;
                    // Release envelope uses * 2 indexing (2-byte pairs: time, amplitude)
                    let relAmp = note.releaseEnvelope[relIdx * 2 + 1] || 0;

                    // B5: Integer interpolation for release envelope
                    if (relIdx * 2 + 2 < note.releaseEnvelope.length) {
                        const currentTime = (note.releaseEnvelope[relIdx * 2] & 255) << 8;
                        const nextTime = (note.releaseEnvelope[relIdx * 2 + 2] & 255) << 8;
                        const nextAmp = note.releaseEnvelope[relIdx * 2 + 3] || 0;

                        if (nextTime > currentTime) {
                            const numerator = note.releaseProgress - currentTime;
                            const denominator = nextTime - currentTime;
                            relAmp = relAmp + (((nextAmp - relAmp) * numerator) / denominator) | 0;
                        }
                    }
                    // Apply release envelope: vol = relAmp * vol + 32 >> 6
                    vol = ((relAmp * vol + 32) >> 6);
                } else {
                    // Linear fade over 8192 ticks using integer math
                    // vol = vol * (8192 - releaseProgress) / 8192
                    const fadeNum = Math.max(0, 8192 - note.releaseProgress);
                    vol = ((vol * fadeNum) >> 13);
                }
            }
        }

        // B2: Return raw integer volume (will be used with integer mixing)
        // Keep in 0-16384 range for the mixer
        return Math.max(0, vol);
    }

    calculatePan(note) {
        // B3: Return raw pan value in 0-16384 range (center = 8192)
        // This matches OSRS integer stereo handling
        const ch = this.channels[note.channel];
        const chPan = ch.pan;
        let pan;
        if (chPan < 8192) {
            pan = (chPan * note.pan + 32) >> 6;
        } else {
            pan = 16384 - (((128 - note.pan) * (16384 - chPan) + 32) >> 6);
        }
        return pan;
    }

    updateNoteState(note) {
        const ch = this.channels[note.channel];

        // Pitch slide decay - rate affected by portamento time (CC 5/37)
        // Reference formula: var5 -= (int)(16.0D * Math.pow(2.0D, 4.921259842519685E-4D * rate) + 0.5D)
        if (note.pitchSlideProgress > 0) {
            const decayAmount = Math.floor(16 * Math.pow(2, 4.921259842519685e-4 * ch.portamentoRate) + 0.5);
            note.pitchSlideProgress -= decayAmount;
            if (note.pitchSlideProgress < 0) note.pitchSlideProgress = 0;
        }

        note.vibratoTicks++;
        note.vibratoPhase += note.vibratoRate;

        // Pitch-based time scaling factor
        // Reference: ((key - 60) << 8) + (pitchSlideTarget * pitchSlideProgress >> 12)) * 5.086263020833333E-6
        // The pitch slide component affects envelope rate based on current pitch offset
        const currentPitchOffset = ((note.pitchSlideTarget * note.pitchSlideProgress) >> 12);
        const pitchScaleFactor = (((note.key - 60) << 8) + currentPitchOffset) * 5.086263020833333e-6;

        if (note.decayRate > 0) {
            note.decayPosition += note.decayModifier > 0
                ? Math.floor(128 * Math.pow(2, pitchScaleFactor * note.decayModifier) + 0.5)
                : 128;
        }

        if (note.volumeEnvelope && note.volumeEnvelope.length >= 2) {
            note.volumeEnvPosition += note.volumeEnvRate > 0
                ? Math.floor(128 * Math.pow(2, pitchScaleFactor * note.volumeEnvRate) + 0.5)
                : 128;

            while (note.volumeEnvIndex * 2 + 2 < note.volumeEnvelope.length &&
                   note.volumeEnvPosition > ((note.volumeEnvelope[note.volumeEnvIndex * 2 + 2] & 0xFF) << 8)) {
                note.volumeEnvIndex++;
            }

            // Terminate if we've reached the end of the envelope AND the final amplitude is 0
            if (note.volumeEnvIndex * 2 === note.volumeEnvelope.length - 2 &&
                (note.volumeEnvelope[note.volumeEnvIndex * 2 + 1] || 0) === 0) {
                note.active = false;
                this.envTermCount = (this.envTermCount || 0) + 1;
                this.envTermChans = this.envTermChans || {};
                this.envTermChans[note.channel] = (this.envTermChans[note.channel] || 0) + 1;
            }
        }

        // Release envelope advancement - OSRS only advances when sustain is OFF
        // Check drum channel and release envelope conditions
        const sustainHeld = ch.sustain || (ch.sostenuto && ch.sostenutoNotes.has(note.noteId));
        if (note.releaseProgress >= 0 && !sustainHeld) {
            if (note.releaseEnvelope && note.releaseEnvelope.length >= 2) {
                note.releaseProgress += note.releaseEnvRate > 0
                    ? Math.floor(128 * Math.pow(2, pitchScaleFactor * note.releaseEnvRate) + 0.5)
                    : 128;

                // Release envelope uses * 2 indexing (time, amplitude pairs)
                // FIX: Was incorrectly using * 4, which skipped points and terminated prematurely
                while (note.releaseEnvIndex * 2 < note.releaseEnvelope.length - 2 &&
                       note.releaseProgress > ((note.releaseEnvelope[note.releaseEnvIndex * 2 + 2] & 0xFF) << 8)) {
                    note.releaseEnvIndex++;
                }

                // Terminate when release envelope completes
                if (note.releaseEnvIndex * 2 >= note.releaseEnvelope.length - 2) {
                    note.active = false;
                    this.relTermCount = (this.relTermCount || 0) + 1;
                    this.relTermChans = this.relTermChans || {};
                    this.relTermChans[note.channel] = (this.relTermChans[note.channel] || 0) + 1;
                }
            } else {
                note.releaseProgress += 128;
                if (note.releaseProgress > 8192) {
                    note.active = false;
                    this.fadeTermCount = (this.fadeTermCount || 0) + 1;
                    this.fadeTermChans = this.fadeTermChans || {};
                    this.fadeTermChans[note.channel] = (this.fadeTermChans[note.channel] || 0) + 1;
                }
            }
        }

        note.ticksElapsed++;
        this.refreshNoteAudioCache(note);
    }

    refreshNoteAudioCache(note) {
        note.cachedRate = this.calculatePlaybackRate(note);
        note.cachedVolume = this.calculateVolume(note);
        note.cachedPan = this.calculatePan(note);
        // OSRS's stereo volumes (RawPcmStream): volume * sqrt((16384 - pan) / 8192) on the left,
        // volume * sqrt(pan / 8192) on the right, so a centred note plays at full volume in both.
        note.cachedLeft = (note.cachedVolume * Math.sqrt((16384 - note.cachedPan) / 8192) + 0.5) | 0;
        note.cachedRight = (note.cachedVolume * Math.sqrt(note.cachedPan / 8192) + 0.5) | 0;
    }

    refreshChannelNoteCaches(channel) {
        for (const note of this.activeNotes) {
            if (note.active && note.channel === channel) {
                this.refreshNoteAudioCache(note);
            }
        }
    }

    generateSample(note) {
        const sample = this.samples.get(note.sampleIndex);
        if (!sample || sample.samples.length === 0) {
            this._sampleOut.value = 0;
            return this._sampleOut;
        }

        // Rate (and the channel volumes the mix uses) are refreshed at 50Hz ticks and on control
        // changes — not per sample.
        const playbackRate = note.cachedRate;

        // FIX: The patch (note.looped) is the authority on whether this specific note should loop.
        // Sample.looped is just a hint about the sample's default behavior, but patch overrides it.
        const shouldLoop = note.looped;
        const hasLoopPoints = sample.loopEnd > sample.loopStart;

        const pos = note.samplePosition;
        const idx0 = Math.floor(pos);
        let idx1 = idx0 + 1;
        const frac = pos - idx0;

        // Handle interpolation index wrapping for looped samples
        if (shouldLoop && hasLoopPoints && idx1 >= sample.loopEnd) {
            idx1 = sample.loopStart + (idx1 - sample.loopEnd);
        } else if (shouldLoop && !hasLoopPoints && idx1 >= sample.samples.length) {
            idx1 = idx1 % sample.samples.length;
        }

        let s0 = idx0 >= 0 && idx0 < sample.samples.length ? sample.samples[idx0] : 0;
        let s1 = idx1 >= 0 && idx1 < sample.samples.length ? sample.samples[idx1] : 0;

        // B5: Sample interpolation - samples are in -1 to 1 float range
        // We'll convert to integer for mixing: multiply by 32768 to get 16-bit range
        let sampleValue = s0 + (s1 - s0) * frac;
        // Convert to integer: -32768 to 32767 range
        let intSample = (sampleValue * 32768) | 0;

        note.samplePosition += playbackRate;

        // Loop handling - note.looped (from patch) is authoritative
        if (shouldLoop && hasLoopPoints) {
            // Wrap position using modulo to handle high playback rates
            if (note.samplePosition >= sample.loopEnd) {
                const loopLen = sample.loopEnd - sample.loopStart;
                note.samplePosition = sample.loopStart + ((note.samplePosition - sample.loopStart) % loopLen);
            }
        } else if (shouldLoop && sample.samples.length > 0) {
            // If marked as looping but no loop points, loop the entire sample
            if (note.samplePosition >= sample.samples.length) {
                note.samplePosition = note.samplePosition % sample.samples.length;
            }
        } else if (note.samplePosition >= sample.samples.length) {
            note.active = false;
            this.sampleEndCount = (this.sampleEndCount || 0) + 1;
            this.sampleEndChans = this.sampleEndChans || {};
            this.sampleEndChans[note.channel] = (this.sampleEndChans[note.channel] || 0) + 1;
        }

        this._sampleOut.value = intSample;
        return this._sampleOut;
    }

    process(inputs, outputs, parameters) {
        const output = outputs[0];
        if (!output || output.length === 0) return true;

        const left = output[0];
        const right = output.length > 1 ? output[1] : left;
        const blockSize = left.length;

        // B1: Calculate frame times for sample-accurate event dispatch
        // currentTime is the time at the START of this block
        const blockStartTime = currentTime;
        const secondsPerSample = 1 / sampleRate;
        // Must be 'let': stopAll replaces this.eventQueue with a new array.
        let queue = this.eventQueue;
        let readIndex = this.eventQueueReadIndex;

        for (let i = 0; i < blockSize; i++) {
            // B1: Sample-accurate event timing - index walk avoids Array.shift() GC/cost
            const sampleTime = blockStartTime + (i * secondsPerSample);
            while (readIndex < queue.length && queue[readIndex].time <= sampleTime) {
                this.dispatchMessage(queue[readIndex++]);
                // stopAll clears + replaces this.eventQueue. If we kept walking the
                // old local array, later noteOns in the same block would restart notes.
                if (this.eventQueue !== queue) {
                    queue = this.eventQueue;
                    readIndex = this.eventQueueReadIndex;
                    break;
                }
            }

            // B6: Global tick boundary - update all notes on the same tick
            this.globalSampleCounter++;
            const shouldUpdateEnvelopes = this.globalSampleCounter >= this.samplesPerTick;
            if (shouldUpdateEnvelopes) {
                this.globalSampleCounter = 0;
                this.globalTickCounter++;
                // Update + compact inactive notes once per tick (not every sample)
                let write = 0;
                for (let r = 0; r < this.activeNotes.length; r++) {
                    const note = this.activeNotes[r];
                    if (!note.active) {
                        const noteKey = note.channel + ":" + note.key;
                        if (this.noteMap.get(noteKey) === note) {
                            this.noteMap.delete(noteKey);
                        }
                        continue;
                    }
                    this.updateNoteState(note);
                    this.activeNotes[write++] = note;
                }
                this.activeNotes.length = write;
            }

            // B2/B3: Integer mixing buffers (32-bit signed)
            // OSRS mixes into integer buffers before final output
            let mixL = 0;
            let mixR = 0;

            for (let j = 0; j < this.activeNotes.length; j++) {
                const note = this.activeNotes[j];
                if (!note.active) continue;

                const sampleVal = this.generateSample(note).value; // -32768 to 32767

                // OSRS mixes each note as sample * channelVolume >> 6 into a 24-bit buffer and
                // writes its top 16 bits; here the same is sample * channelVolume >> 14 in 16
                // bits, with the channel volumes from refreshNoteAudioCache.
                mixL += (sampleVal * note.cachedLeft) >> 14;
                mixR += (sampleVal * note.cachedRight) >> 14;
            }

            // B2: OSRS-style integer saturation (hard clamp) instead of tanh soft clip
            // OSRS clamps to 16-bit range: -32768 to 32767
            if (mixL > 32767) mixL = 32767;
            else if (mixL < -32768) mixL = -32768;
            if (mixR > 32767) mixR = 32767;
            else if (mixR < -32768) mixR = -32768;

            // Convert back to float for Web Audio output (-1 to 1)
            left[i] = mixL / 32768;
            right[i] = mixR / 32768;
        }

        // Compact consumed event queue entries once per block (live queue only).
        // If stopAll replaced the queue, keep the reset from dispatchMessage.
        if (this.eventQueue === queue) {
            if (readIndex > 0) {
                if (readIndex >= queue.length) {
                    queue.length = 0;
                    readIndex = 0;
                } else if (readIndex > 32) {
                    queue.splice(0, readIndex);
                    readIndex = 0;
                }
            }
            this.eventQueueReadIndex = readIndex;
        }

        return true;
    }
}

registerProcessor("music-worklet-processor", MusicWorkletProcessor);
