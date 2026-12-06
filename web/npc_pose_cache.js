import { poseIndex } from "./scene_actor.js";

const MAX_NPC_POSE_BYTES = 48 * 1024 * 1024;
const NPC_POSE_TRANSITION_GRACE_MS = 150;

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
    const current = poseIndex(sequence, sample.index);
    if (!sequence.buffers[current]) demand.urgent.add(current);
    if (!canBlend) return;
    const next = poseIndex(sequence, sample.next);
    if (!sequence.buffers[next]) demand.upcoming.add(next);
    const upcoming = poseIndex(sequence, sample.following);
    if (!sequence.buffers[upcoming]) demand.upcoming.add(upcoming);
}

export function selectNpcPoseDemand(jobs) {
    let selected;
    let selectedPriority = -1;
    for (const job of jobs) {
        const priority = job.urgent.size ? 2 : job.upcoming.size ? 1 : job.warm.size ? 0 : -1;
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
        const last = track.durations.length - 1;
        for (let layout = 0; layout < track.layouts.length; layout++) {
            if (!track.layouts[layout]) continue;
            const frame = Math.min(layout, last);
            const next = layout > last ? 0 : frame === last ? track.loopStart : frame + 1;
            if (poseIndex(track, frame) !== index && poseIndex(track, next) !== index) continue;
            releaseLayout(track.layouts[layout]);
            delete track.layouts[layout];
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
                urgent: new Set(), upcoming: new Set(), warm: new Set() };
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
            const indices = [...urgent, ...upcoming, ...warm]
                .filter(frame => !track.buffers[frame]).slice(0, 1);
            if (!indices.length) return;
            const seq = track.sequence;
            const frameIds = indices.map(index => seq.skeletalDuration ? index : seq.frameIds[index]);
            const geometries = await worker.request("npc-poses", { actor: entry.actor, indices, frameIds,
                skeletalId: seq.skeletalDuration ? seq.skeletalId : undefined });
            for (const [frame, geometry] of geometries) {
                await nextUpload(urgent.has(frame) || npcPoseDemand.get(track)?.urgent.has(frame));
                if (!current()) return;
                const bytes = geometry.byteLength;
                if (!reserveNpcPoseSpace(bytes)) continue;
                const buffer = uploadPose(geometry);
                track.buffers[frame] = buffer;
                if (frame === poseIndex(track, 0)) track.firstPosePrepared = true;
                residentNpcPoses.set(buffer, { type, track, index: frame, bytes });
                npcPoseBytes += bytes;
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
        queue(actor, mesh, name, track, sample, now) {
            const demand = npcDemand(actor, mesh, name, track, now);
            if (!demand) return;
            const canBlend = mesh.count * Float32Array.BYTES_PER_ELEMENT * 2 <= MAX_NPC_POSE_BYTES;
            queueNpcPoseFrames(demand, track, sample, canBlend);
        },
        warmWalk(actor, mesh, track, now) {
            npcDemand(actor, mesh, "walk", track, now)?.warm.add(poseIndex(track, 0));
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
