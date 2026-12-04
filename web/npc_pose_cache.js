import { samplePose } from "./scene_actor.js";

const MAX_NPC_POSE_BYTES = 48 * 1024 * 1024;
const NPC_POSES_PER_REQUEST = 6;
const NPC_POSE_TRANSITION_GRACE_MS = 150;
const NPC_POSE_UPLOAD_BYTES_PER_FRAME = 256 * 1024;

const MAX_INACTIVE_NPC_ANIMATIONS = 8;
const MAX_INACTIVE_NPC_ANIMATION_BYTES = 16 * 1024 * 1024;

export function trimInactiveNpcAnimations(entries, visibleTypes, forgetActor) {
    let remaining = MAX_INACTIVE_NPC_ANIMATIONS;
    let bytes = MAX_INACTIVE_NPC_ANIMATION_BYTES;
    // The model cache touches visible types in insertion order, most recent at the end.
    for (const [type, entry] of [...entries].reverse()) {
        if (visibleTypes.has(type) || !entry.animationReady) continue;
        if (remaining > 0 && entry.animationBytes <= bytes) {
            remaining--;
            bytes -= entry.animationBytes;
            continue;
        }
        forgetActor(entry.actor);
        entry.animationReady = false;
        entry.animationRequested = false;
    }
}

export function queueNpcPoseFrames(demand, sequence, sample, canBlend) {
    if (!sequence.buffers[sample.index]) demand.urgent.add(sample.index);
    if (!canBlend) return;
    if (!sequence.buffers[sample.next]) demand.upcoming.add(sample.next);
    const remaining = sequence.durations[sample.index] * (1 - sample.blend);
    const following = samplePose(sequence, sample.elapsed + remaining +
        sequence.durations[sample.next] + 0.001).index;
    if (!sequence.buffers[following]) demand.upcoming.add(following);
}

export function selectNpcPoseDemand(jobs) {
    let selected;
    let selectedPriority = -1;
    for (const job of jobs) {
        const priority = job.moving && job.urgent.size ? 3
            : job.urgent.size ? 2 : job.upcoming.size ? 1 : job.warm.size ? 0 : -1;
        if (priority < 0) continue;
        const load = job.workerLoad ?? 0;
        const selectedLoad = selected?.workerLoad ?? 0;
        if (priority > selectedPriority || (priority === selectedPriority &&
                (load < selectedLoad || (load === selectedLoad &&
                    (job.track.lastRequest ?? 0) < (selected.track.lastRequest ?? 0))))) {
            selected = job;
            selectedPriority = priority;
        }
    }
    return selected;
}

export function npcPoseFallback(current, track, shown, now, base) {
    if (current) return current;
    if (shown && (shown.track === track || now - shown.at <= NPC_POSE_TRANSITION_GRACE_MS)) {
        return shown.buffer;
    }
    return base;
}

export function createNpcPoseCache({
    worker, nextUpload, isActive, isVisible, getEntry, uploadPose, releaseBuffer, releaseLayout, onDraw, retryMs,
}) {
    let npcPoseBytes = 0;
    const loadingNpcPoses = new Set();
    let npcPoseRequestOrder = 0;
    const residentNpcPoses = new Map();
    const npcPoseDemand = new Map();

    function releaseNpcPose(buffer, pose) {
        const { track, index, bytes } = pose;
        const affected = [index];
        if (index > 0) affected.push(index - 1);
        if (index === track.loopStart) affected.push(track.durations.length - 1);
        if (index === 0 || index === track.durations.length - 1) affected.push(track.durations.length);
        for (const frame of affected) {
            if (track.layouts[frame]) releaseLayout(track.layouts[frame]);
            delete track.layouts[frame];
        }
        delete track.buffers[index];
        residentNpcPoses.delete(buffer);
        npcPoseBytes -= bytes;
        releaseBuffer(buffer);
    }

    function touchNpcPose(buffer) {
        const pose = residentNpcPoses.get(buffer);
        if (!pose) return;
        residentNpcPoses.delete(buffer);
        residentNpcPoses.set(buffer, pose);
    }

    function reserveNpcPoseSpace(bytes) {
        if (bytes > MAX_NPC_POSE_BYTES) return false;
        // Prefer evicting offscreen poses; if needed, replace the oldest visible pose.
        for (const keepVisible of [true, false]) {
            for (const [buffer, pose] of residentNpcPoses) {
                if (npcPoseBytes + bytes <= MAX_NPC_POSE_BYTES) return true;
                if (keepVisible && isVisible(pose.type)) continue;
                releaseNpcPose(buffer, pose);
            }
        }
        return true;
    }

    function npcDemand(actor, mesh, name, track, now) {
        if (!mesh.animationReady || track.retryAt > now ||
            mesh.count * Float32Array.BYTES_PER_ELEMENT > MAX_NPC_POSE_BYTES) return undefined;
        let demand = npcPoseDemand.get(track);
        if (!demand) {
            demand = { type: actor.type, entry: mesh, name, track,
                urgent: new Set(), upcoming: new Set(), warm: new Set(), moving: false };
            npcPoseDemand.set(track, demand);
        }
        return demand;
    }

    async function loadNpcPose() {
        if (loadingNpcPoses.size >= worker.poseConcurrency || !isActive()) return;
        const eligible = [];
        for (const job of npcPoseDemand.values()) {
            const workerLoad = worker.poseWorkerLoad(job.entry.actor);
            if (workerLoad !== undefined && !loadingNpcPoses.has(job.track)) eligible.push({ ...job, workerLoad });
        }
        const demand = selectNpcPoseDemand(eligible);
        if (!demand) return;
        const { type, entry, name, urgent, upcoming, warm, track } = demand;
        track.lastRequest = ++npcPoseRequestOrder;
        const current = () => isActive() && isVisible(type) &&
            getEntry(type) === entry && entry.animationReady;
        loadingNpcPoses.add(track);
        try {
            const indices = [...new Set([...urgent, ...upcoming, ...warm])]
                .filter(frame => !track.buffers[frame]).slice(0, NPC_POSES_PER_REQUEST);
            if (!indices.length) return;
            const geometries = await worker.request("npc-poses", { actor: entry.actor, name, indices });
            let uploadedBytes = NPC_POSE_UPLOAD_BYTES_PER_FRAME;
            for (const [frame, geometry] of geometries) {
                if (uploadedBytes + geometry.byteLength > NPC_POSE_UPLOAD_BYTES_PER_FRAME) {
                    const needed = urgent.has(frame) || npcPoseDemand.get(track)?.urgent.has(frame);
                    await nextUpload(needed);
                    uploadedBytes = 0;
                }
                if (!current()) return;
                const bytes = geometry.byteLength;
                if (!reserveNpcPoseSpace(bytes)) continue;
                const buffer = uploadPose(geometry);
                track.buffers[frame] = buffer;
                if (frame === 0) track.firstPosePrepared = true;
                residentNpcPoses.set(buffer, { type, track, index: frame, bytes });
                npcPoseBytes += bytes;
                uploadedBytes += bytes;
                if (urgent.has(frame) || npcPoseDemand.get(track)?.urgent.has(frame)) onDraw();
            }
        } catch (error) {
            if (current()) {
                track.retryAt = performance.now() + retryMs;
                console.warn(`Could not prepare NPC pose ${type}/${name}`, error);
            }
        } finally {
            loadingNpcPoses.delete(track);
            if (current()) onDraw();
        }
    }

    return {
        beginFrame() {
            npcPoseDemand.clear();
        },
        queue(actor, mesh, name, track, sample, moving, now) {
            const demand = npcDemand(actor, mesh, name, track, now);
            if (!demand) return;
            demand.moving ||= moving;
            const canBlend = mesh.count * Float32Array.BYTES_PER_ELEMENT * 2 <= MAX_NPC_POSE_BYTES;
            queueNpcPoseFrames(demand, track, sample, canBlend);
        },
        warmWalk(actor, mesh, track, now) {
            npcDemand(actor, mesh, "walk", track, now)?.warm.add(0);
        },
        prepare() {
            for (let slot = 0; slot < worker.poseConcurrency; slot++) void loadNpcPose();
        },
        isResident(buffer) { return residentNpcPoses.has(buffer); },
        touch: touchNpcPose,
        releaseEntry(entry) {
            for (const track of new Set(entry.animations.values())) {
                for (const buffer of track.buffers) {
                    if (buffer) releaseNpcPose(buffer, residentNpcPoses.get(buffer));
                }
            }
        },
    };
}
