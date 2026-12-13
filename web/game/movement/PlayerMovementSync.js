import {
    clearServerQueue, createPlayerPath, isForcedMovementActive, movementOrientation,
    setServerPos, startForcedMovement, trimQueuedStepsAfter,
} from "../ecs/PlayerEcs.js";
import {CollisionFlag} from "../../common/CollisionFlag.js";
import {OsrsRouteFinder32} from "./OsrsRouteFinder32.js";
import {clampPlane} from "../utils/PlaneUtil.js";
import {actorPosition} from "../../scene_actor.js";

const sameTile = (a, b) => a.x === b.x && a.z === b.z;
const fine = tile => ({x: tile.x * 128 + 64, z: tile.z * 128 + 64});

const routeFinder = new OsrsRouteFinder32();

export function receiveUpdate(previous, snapshot, now, renderState, getCollisionFlagAt) {
    const distance = previous ? Math.max(Math.abs(snapshot.x - previous.x), Math.abs(snapshot.z - previous.z)) : 0;
    const reset = !previous || previous.level !== snapshot.level || snapshot.gait === "teleport" || distance > 2;
    const samePlane = previous && previous.level === snapshot.level;
    const rotation = samePlane ? previous.path.rotation : snapshot.orientation ?? 0;
    const path = reset ? createPlayerPath(snapshot, rotation, now) : previous.path;
    const actor = {...snapshot, path, renderState, started: previous?.started};
    if (snapshot.action) {
        // The sequence block captures the path length before deferred steps are applied.
        actor.actionPath = snapshot.action.stamp === previous?.action?.stamp ? previous?.actionPath :
            {path, completedSteps: path.completedSteps, steps: path.queue.length + Number(path.active)};
    }
    if (samePlane && snapshot.faceDirStamp !== previous.faceDirStamp) {
        actor.pendingFaceDir = snapshot.faceDir;
    } else if (!reset) {
        actor.pendingFaceDir = previous.pendingFaceDir;
    }

    const move = snapshot.forcedMovement;
    const previousMove = previous?.forcedMove;
    if (move && previousMove?.id !== move.id) {
        const forced = startForcedMovement(undefined, snapshot, now);
        if (forced) {
            actor.forcedMove = forced;
            const old = samePlane ? previous.path : fine(forced.from);
            path.x = old.x;
            path.z = old.z;
            path.fromX = old.fromX ?? old.x;
            path.fromZ = old.fromZ ?? old.z;
            clearServerQueue(path);
            path.target = fine(forced.target);
            return actor;
        }
    }
    if (previousMove && samePlane &&
        (previousMove.id === move?.id || (!reset && isForcedMovementActive(previous, now)))) {
        actor.forcedMove = previousMove;
        if (reset) {
            actor.path = previous.path;
            return actor;
        }
    }
    if (reset) return actor;
    if (distance) {
        const corner = snapshot.runCorner;
        const hasCorner = corner?.[0] === previous.x && corner[1] === previous.z;
        const traversal = snapshot.traversal ?? (hasCorner || distance === 2 ? 2 : 1);
        const runPath = traversal === 2 && getCollisionFlagAt
            ? buildRunTargetPath(previous, snapshot, clampPlane(snapshot.level), getCollisionFlagAt) : undefined;
        const steps = runPath ?? (hasCorner && traversal === 2 ? [{x: corner[2], z: corner[3]}, snapshot] : [snapshot]);
        actor.started = now;
        applyPath(path, previous, steps, traversal, now);
    }
    return actor;
}

function buildRunTargetPath(from, destination, plane, getCollisionFlagAt) {
    const flags = (level, x, y) => destination.onWorldEntity ?
        0 : getCollisionFlagAt(level, x, y);
    // A pending collision generation cannot explain an adjacent confirmed step.
    for (let x = Math.min(from.x, destination.x); x <= Math.max(from.x, destination.x); x++) {
        for (let z = Math.min(from.z, destination.z); z <= Math.max(from.z, destination.z); z++) {
            if (flags(plane, x, z) === undefined) return;
        }
    }
    const count = routeFinder.findRouteSize1(from.x, from.z, destination.x, destination.z, plane,
        (level, x, y) => flags(level, x, y) ?? CollisionFlag.OBJECT_ROUTE_BLOCKER, true);
    const steps = [];
    for (let step = 0; step < count - 1; step++) {
        steps.push({x: routeFinder.outX[step], z: routeFinder.outY[step]});
    }
    if (!steps.length || !sameTile(steps.at(-1), destination)) steps.push(destination);
    return steps;
}

function applyPath(path, origin, steps, traversal, now) {
    const from = fine(origin);
    if (!trimQueuedStepsAfter(path, from)) {
        const visualTile = {x: path.x >> 7, z: path.z >> 7};
        if (sameTile(visualTile, origin)) clearServerQueue(path);
        else Object.assign(path, createPlayerPath(origin, path.rotation, now));
    }
    for (const tile of steps) {
        if (setServerPos(path, fine(tile), traversal)) continue;
        const destination = steps.at(-1);
        Object.assign(path, createPlayerPath(destination, path.rotation, now));
        path.targetRot = movementOrientation(origin.x, origin.z, destination.x, destination.z, path.targetRot);
        break;
    }
}

export function updateInteractionRotations(player, npcs, now) {
    const path = player.path;
    path.interactionOrientation = undefined;
    if (isForcedMovementActive(player, now)) return;
    const target = npcs.get(player.faceNpc);
    if (!target || target.level !== player.level) return;
    const to = actorPosition(target, now);
    const center = (target.size ?? 1) * 64;
    const dx = path.x - Math.trunc(to.x * 128 + center);
    const dz = path.z - Math.trunc(to.z * 128 + center);
    if (dx || dz) path.interactionOrientation = Math.trunc(Math.atan2(dx, dz) * 1024 / Math.PI) & 2047;
}
