import { poseIndex } from "../../scene_actor.js";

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

// Store geometry keys so fallback never keeps an evicted GPU buffer alive.
export class NpcPoseHistory {
    constructor() {
        this.actors = new WeakMap();
    }

    release(owner) {
        this.actors.delete(owner);
    }

    rememberShown(owner, appearance, family, key, now) {
        let actor = this.actors.get(owner);
        if (!actor || actor.appearance !== appearance) {
            actor = { appearance, previous: new Map() };
            this.actors.set(owner, actor);
        }
        actor.previous.delete(family);
        actor.previous.set(family, key);
        if (actor.previous.size > 512) actor.previous.delete(actor.previous.keys().next().value);
        actor.shown = key;
        actor.at = now;
    }

    getFallback(owner, appearance, family, now, getResident) {
        const actor = this.actors.get(owner);
        if (!actor || actor.appearance !== appearance) return;
        return getResident(actor.previous.get(family)) ??
            (now - actor.at <= NPC_POSE_TRANSITION_GRACE_MS ? getResident(actor.shown) : undefined);
    }
}

export function createNpcPoseCache({
    worker, isActive, isVisible, getEntry, uploadPose, releaseBuffer, onDraw, onPoseReady,
}) {
    let npcPoseBytes = 0;
    let npcPoseRequestOrder = 0;
    const residentNpcPoses = new Map();
    const queued = new Set();
    const actorRequests = new WeakMap();
    const active = new Set();
    const retryAt = new WeakMap();

    function releaseNpcPose(buffer, pose) {
        const { track, index, bytes } = pose;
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

    function remove(job) {
        queued.delete(job);
        job.track.jobs.delete(job.index);
    }

    function waitingSince(job) {
        let oldest = Infinity;
        for (const actor of job.owners.values()) {
            oldest = Math.min(oldest, actorRequests.get(actor.spawn ?? actor).since);
        }
        return job.owners.size ? oldest : job.created;
    }

    function enqueue(entry, track, name, index, actor, owner, now) {
        if (track.buffers[index] || (retryAt.get(track)?.get(index) ?? 0) > now) return;
        track.jobs ??= new Map();
        let job = track.jobs.get(index);
        if (!job) {
            job = { entry, type: actor.type, track, name, index, owners: new Map(),
                created: now, touched: now, priority: 1, order: ++npcPoseRequestOrder };
            track.jobs.set(index, job);
            queued.add(job);
        }
        job.touched = now;
        if (owner) {
            job.priority = 0;
            job.owners.set(owner, actor);
        }
        if (queued.size > 24) {
            const newest = [...queued].reverse().sort((a, b) => b.priority - a.priority || b.created - a.created)[0];
            remove(newest);
        }
    }

    async function loadNpcPose() {
        if (active.size >= worker.npcPoseConcurrency || !isActive()) return;
        const now = performance.now();
        let selected;
        for (const job of queued) {
            if (now - job.touched > 500 || !isVisible(job.type) || getEntry(job.type) !== job.entry) {
                remove(job);
                continue;
            }
            if (!selected || job.priority < selected.priority || (job.priority === selected.priority &&
                waitingSince(job) < waitingSince(selected))) selected = job;
        }
        if (!selected) return;
        const { type, entry, name, track, index, order } = selected;
        queued.delete(selected);
        active.add(selected);
        const current = () => isActive() && isVisible(type) && getEntry(type) === entry && entry.animationReady;
        function defer(delay) {
            if (!retryAt.has(track)) retryAt.set(track, new Map());
            retryAt.get(track).set(index, performance.now() + delay);
        }
        try {
            const indices = [index];
            const seq = track.sequence;
            const frameIds = [seq.skeletalDuration ? index : seq.frameIds[index]];
            const geometries = await worker.loadNpcPose({ actor: entry.actor, type, layers: entry.layers, indices, frameIds,
                requireUntextured: !entry.materialsReady,
                skeletalId: seq.skeletalDuration ? seq.skeletalId : undefined });
            if (geometries?.needsMaterials) {
                entry.needsMaterials = true;
                return;
            }
            if (!geometries || geometries.busy) {
                defer(geometries?.busy ? 8 : 250);
                return;
            }
            for (const [frame, geometry, opaqueEnd] of geometries) {
                if (!current()) return;
                const bytes = geometry.byteLength;
                if (!reserveNpcPoseSpace(bytes)) continue;
                const buffer = uploadPose(geometry, opaqueEnd, type);
                track.buffers[frame] = buffer;
                residentNpcPoses.set(buffer, { type, track, index: frame, bytes });
                npcPoseBytes += bytes;
                for (const [key, owner] of selected.owners) {
                    const request = actorRequests.get(key);
                    if (request.track !== track) continue;
                    const exact = request.index === frame;
                    if (!exact && order <= request.lastPublishedOrder) continue;
                    request.lastPublishedOrder = exact ? ++npcPoseRequestOrder : order;
                    request.since = performance.now();
                    onPoseReady?.(owner, track, buffer, request.lastPublishedOrder);
                }
            }
        } catch (error) {
            if (current()) {
                defer(250);
                console.warn(`Could not prepare NPC pose ${type}/${name}`, error);
            }
        } finally {
            active.delete(selected);
            track.jobs.delete(index);
            if (current()) {
                onDraw();
                schedule();
            }
        }
    }

    // AsyncNpcPoseCache.schedule: the next available worker can drain outstanding
    // requests between rendered frames. Coalesce wakeups from concurrent jobs.
    let scheduled = false;
    function schedule() {
        if (scheduled || !queued.size || active.size >= worker.npcPoseConcurrency || !isActive()) return;
        scheduled = true;
        setTimeout(() => {
            scheduled = false;
            for (let slot = 0; slot < worker.npcPoseConcurrency; slot++) void loadNpcPose();
        }, 0);
    }

    return {
        queue(actor, mesh, name, track, sample, now) {
            if (!mesh.animationReady || (mesh.needsMaterials && !mesh.materialsReady) ||
                mesh.count * Float32Array.BYTES_PER_ELEMENT > MAX_NPC_POSE_BYTES) return;
            const owner = actor.spawn ?? actor;
            const index = poseIndex(track, sample.index);
            const previous = actorRequests.get(owner);
            if (previous?.track !== track || previous.index !== index) {
                const oldJob = previous?.track.jobs?.get(previous.index);
                if (queued.has(oldJob) && oldJob.owners.delete(owner) && !oldJob.owners.size) remove(oldJob);
                actorRequests.set(owner, { track, index, since: previous?.since ?? now,
                    lastPublishedOrder: previous?.lastPublishedOrder ?? 0 });
            }
            if (track.buffers[index]) actorRequests.get(owner).since = now;
            else enqueue(mesh, track, name, index, actor, owner, performance.now());
            if (sample.index + 1 < track.durations.length) {
                enqueue(mesh, track, name, poseIndex(track, sample.index + 1), actor, undefined, performance.now());
            }
            schedule();
        },
        forgetActor(owner) {
            actorRequests.delete(owner);
            for (const job of active) job.owners.delete(owner);
            for (const job of queued) {
                if (job.owners.delete(owner) && !job.owners.size && job.priority <= 0) remove(job);
            }
        },
        markDisplayed(owner) {
            const order = ++npcPoseRequestOrder;
            const request = actorRequests.get(owner);
            if (request) request.lastPublishedOrder = order;
            return order;
        },
        isResident(buffer) { return residentNpcPoses.has(buffer); },
        getResident(buffer) {
            const pose = residentNpcPoses.get(buffer);
            if (pose) return { buffer, track: pose.track, count: pose.bytes / Float32Array.BYTES_PER_ELEMENT };
        },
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
