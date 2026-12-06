// An active step plus nine queued destinations, as in NpcEcs.enqueueStep.
const MAX_PENDING_PATH = 9;
const dx = [-1, 0, 1, -1, 1, -1, 0, 1];
const dz = [-1, -1, -1, 0, 0, 1, 1, 1];
const orientation = [256, 0, 1792, 512, 1536, 768, 1024, 1280];

export function applyNpcUpdate(actor, directions, traversals) {
    for (const [i, direction] of directions.entries()) {
        actor.x += dx[direction];
        actor.z += dz[direction];
        actor.rotation = orientation[direction];
        actor.steps.push({ id: ++actor.stepId, x: actor.x, z: actor.z, traversal: traversals?.[i] ?? 1 });
        if (actor.steps.length > MAX_PENDING_PATH + 1) actor.steps.shift();
    }
}

export function applyNpcReadd(actor, spawn) {
    const dx = spawn.tileX - actor.x, dz = spawn.tileY - actor.z;
    const snap = spawn.teleport || spawn.level !== actor.level || Math.max(Math.abs(dx), Math.abs(dz)) > 8;
    actor.x = spawn.tileX;
    actor.z = spawn.tileY;
    actor.level = spawn.level;
    actor.readd = {};
    if (snap) {
        actor.steps = [];
        actor.pathReset = { x: actor.x, z: actor.z, stepId: actor.stepId };
    } else if (dx || dz) {
        actor.steps.push({ id: ++actor.stepId, x: actor.x, z: actor.z, traversal: 1 });
        if (actor.steps.length > MAX_PENDING_PATH + 1) actor.steps.shift();
    }
}

export function applyPath(previous, next) {
    const center = (next.size ?? 1) * 64;
    if (!previous || previous.spawn !== next.spawn || previous.level !== next.level || previous.size !== next.size) {
        const x = next.x * 128 + center, z = next.z * 128 + center;
        return { x, z, fromX: x, fromZ: z, queue: [] };
    }
    const path = previous.path;
    const reset = next.pathReset !== previous.pathReset ? next.pathReset : undefined;
    if (reset) {
        path.x = path.fromX = reset.x * 128 + center;
        path.z = path.fromZ = reset.z * 128 + center;
        path.queue.length = 0;
    }
    for (const step of next.steps) {
        if (step.id <= (reset?.stepId ?? previous.stepId)) continue;
        if (path.queue.length > MAX_PENDING_PATH) path.queue.splice(1, 1);
        path.queue.push({ x: step.x * 128 + center, z: step.z * 128 + center, traversal: step.traversal });
    }
    return path;
}

function computeStepOrientation(dx, dz) {
    if (!dx && !dz) return undefined;
    return Math.round(Math.atan2(-Math.sign(dx), -Math.sign(dz)) * 1024 / Math.PI) & 2047;
}

export function npcStepSpeed(actor, step) {
    let speed = 4;
    const length = actor.path.queue.length;
    if (actor.isClipped !== false) {
        if (step.rotation !== actor.rotation && !(actor.interactionIndex >= 0) && actor.turnSpeed) speed = 2;
        if (length > 2) speed = 6;
        if (length > 3) speed = 8;
    } else {
        if (length > 1) speed = 6;
        if (length > 2) speed = 8;
    }
    if (length > 1 && actor.movementDelayCounter > 0) speed = 8;
    if (step.traversal === 2) speed *= 2;
    if (step.traversal === 0) speed >>= 1;
    return speed;
}

export function stepNpcMovement(actor, time) {
    const path = actor.path;
    path.fromX = path.x;
    path.fromZ = path.z;
    const step = path.queue[0];
    if (!step) {
        actor.movementDelayCounter = 0;
        return;
    }
    const track = actor.sequenceTrack;
    if (track?.type && !track.delay && (track.pathLength > 0 ? track.type.precedenceAnimating : track.type.priority) === 0) {
        actor.movementDelayCounter = Math.min(255, (actor.movementDelayCounter ?? 0) + 1);
        actor.ends = time;
        return;
    }
    const x = step.x - path.x, z = step.z - path.z;
    step.rotation ??= computeStepOrientation(x, z);
    const speed = npcStepSpeed(actor, step);
    if (path.queue.length > 1 && actor.movementDelayCounter > 0) actor.movementDelayCounter--;
    if (Math.max(Math.abs(x), Math.abs(z)) > 288) {
        path.x = step.x;
        path.z = step.z;
    } else {
        path.x += Math.sign(x) * Math.min(speed, Math.abs(x));
        path.z += Math.sign(z) * Math.min(speed, Math.abs(z));
    }
    if (path.x === step.x && path.z === step.z) {
        path.queue.shift();
        if (track?.pathLength > 0) track.pathLength--;
    }
    const active = path.queue[0];
    if (active) {
        active.rotation ??= computeStepOrientation(active.x - path.x, active.z - path.z);
        if (active.rotation !== undefined) actor.moveHeading = -active.rotation * Math.PI / 1024;
        actor.gait = active.traversal === 2 ? "run" : "walk";
    }
    actor.ends = time + (active ? 20 : 0);
}
