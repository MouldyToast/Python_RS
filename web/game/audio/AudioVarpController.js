// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import {
    VARP_MASTER_VOLUME, VARP_MUSIC_VOLUME, VARP_SOUND_EFFECTS_VOLUME,
} from "../../common/vars.js";

const volumeRanges = new Map([
    [VARP_MUSIC_VOLUME, 255],
    [VARP_SOUND_EFFECTS_VOLUME, 127],
    [127],
    [VARP_MASTER_VOLUME, 100],
]);

export class AudioVarpController {
    constructor(music, soundEffects) {
        this.music = music;
        this.soundEffects = soundEffects;
        this.volumes = new Map();
    }

    applyMasterVolume() {
        const master = this.volumes.get(VARP_MASTER_VOLUME) ?? 1;
        this.music?.setVolume(master * (this.volumes.get(VARP_MUSIC_VOLUME) ?? 1));
        this.soundEffects?.setVolume(master * (this.volumes.get(VARP_SOUND_EFFECTS_VOLUME) ?? 1));
    }

    applyAudioVarpChange(id, value) {
        const range = volumeRanges.get(id);
        if (!range) return;
        const percent = Math.max(0, Math.min(100, value | 0));
        const curved = Math.round(percent * percent / 100);
        this.volumes.set(id, Math.round(curved * range / 100) / range);
        this.applyMasterVolume();
    }
}
