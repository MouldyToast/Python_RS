import { samplePose } from "../../scene_actor.js";

export class LocAnimated {
    static playPrepared(tracks, tile, locId, level, shape, rotation, sequence, now) {
        const track = tracks?.find(track => {
            const origin = track.preparedOrigin;
            const loc = track.locsAnimated?.[0];
            return origin && origin.tileX === (tile.x & 63) && origin.tileY === (tile.y & 63) &&
                origin.shape === shape && origin.rotation === rotation &&
                origin.locId === locId && loc?.level === level && loc?.seqId === sequence;
        });
        if (!track) return;
        track.started = now;
        track.frame = 0;
        for (const loc of track.locsAnimated) loc.frame = 0;
        return track;
    }

    static update(track, now) {
        const elapsed = now - track.started;
        const pose = track.started !== undefined && (track.looping || elapsed < track.timeline.duration)
            ? samplePose(track.timeline, elapsed) : null;
        track.frame = pose?.index ?? -1;
        if (!pose && track.preparedOrigin) track.started = undefined;
        const sourceFrame = track.sourceFrames?.[track.frame] ?? track.frame;
        for (const loc of track.locsAnimated ?? []) loc.frame = sourceFrame;
        return pose ? now + pose.remaining : Infinity;
    }
}
