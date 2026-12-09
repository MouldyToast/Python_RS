// Title playback follows TSPS 50f1ef12f MusicSystem.playLoginMusic().
import { RealtimeMidiSynth } from "./music/realtime/RealtimeMidiSynth.js";

const LOGIN_MUSIC_NAME = "scape main";

export class MusicSystem {
    constructor(cache) {
        this.tracks = cache.tracks;
        this.synth = new RealtimeMidiSynth(cache);
        this.volume = 1;
    }

    setVolume(volume) {
        this.volume = volume;
        this.synth.setVolume(volume);
    }

    async playLoginMusic() {
        this.wantsLoginMusic = true;
        const id = this.tracks.getArchiveId(LOGIN_MUSIC_NAME);
        if (id < 0) return false;
        this.loginTrack ??= this.synth.loadTrack(id).catch(error => {
            this.loginTrack = undefined;
            throw error;
        });
        if (!await this.loginTrack) {
            this.loginTrack = undefined;
            return false;
        }
        if (!this.wantsLoginMusic) return false;
        this.synth.setLooping(true);
        this.synth.setVolume(this.volume);
        this.synth.play();
        return true;
    }

    stop() {
        this.wantsLoginMusic = false;
        this.synth.stop();
    }

    unlock() {
        this.synth.unlock();
    }
}
