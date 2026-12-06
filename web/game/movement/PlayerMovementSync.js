import {
    advancePlayerMovement, forcedMovementPosition, playerHeading, playerMovementPosition,
    queuePlayerSteps, startForcedMovement,
} from "../ecs/PlayerEcs.js";
import { findRouteSize1 } from "./OsrsRouteFinder32.js";

function buildRunTargetPath(from, dest) {
    const flags = dest.runCollision;
    if (flags?.length !== 25) return [];
    // The bridge supplies a radius-two collision window centered on the
    // confirmed endpoint. Coordinates are world tiles even inside instances.
    const getCollisionFlagAt = (plane, x, z) => {
        const column = x - dest.x + 2, row = z - dest.z + 2;
        if (plane !== dest.level || column < 0 || column >= 5 || row < 0 || row >= 5) return -1;
        return flags[row * 5 + column];
    };
    // TSPS appends the authoritative destination even on a partial route.
    return findRouteSize1(from, dest, dest.level, getCollisionFlagAt).slice(0, -1);
}

function updateStationaryPlayer(previous, next, pendingFaceDir) {
    const { equipment, design, npcTransformationId, anim, action, faceNpc, faceDirStamp,
        combatTargetPlayerIndex } = next;
    if (previous.equipment === equipment && previous.design === design &&
        previous.npcTransformationId === npcTransformationId && previous.action?.stamp === action?.stamp &&
        previous.faceNpc === faceNpc && previous.faceDirStamp === faceDirStamp &&
        previous.combatTargetPlayerIndex === combatTargetPlayerIndex &&
        (previous.anim === anim || (anim && previous.anim?.length === anim.length &&
            anim.every((sequence, index) => sequence === previous.anim[index])))) return previous;
    return { ...previous, equipment, design, npcTransformationId, anim, action,
        pendingFaceDir, faceNpc, faceDirStamp, combatTargetPlayerIndex };
}

export function movePlayer(previous, next, now) {
    if (previous) advancePlayerMovement(previous, now);
    const samePlane = previous?.level === next.level;
    const heading = samePlane ? playerHeading(previous, now) : -(next.orientation ?? 0) * Math.PI / 1024;
    const reset = { ...next, heading, gait: "idle", ends: now };
    const pendingFaceDir = next.faceDirStamp !== previous?.faceDirStamp ? next.faceDir : previous?.pendingFaceDir;

    if (next.forcedMovement) {
        if (samePlane && previous.forcedMove?.id === next.forcedMovement.id) {
            return updateStationaryPlayer(previous, next, pendingFaceDir);
        }
        let approach;
        if (samePlane) {
            if (previous.forcedMove) approach = forcedMovementPosition(previous.forcedMove, now);
            else if (previous.playerPath) approach = playerMovementPosition(previous, now);
            else approach = previous;
        }
        const forcedMove = startForcedMovement(approach, next, now);
        if (forcedMove) return { ...reset, forcedMove, heading: forcedMove.heading, ends: forcedMove.end };
    }

    const distance = samePlane ? Math.max(Math.abs(next.x - previous.x), Math.abs(next.z - previous.z)) : 0;
    if (!samePlane || distance > 2 || next.traversal === 127 || next.gait === "teleport") {
        return { ...reset, pendingFaceDir };
    }
    if (!distance) {
        if (previous.forcedMove) return { ...reset, pendingFaceDir };
        return updateStationaryPlayer(previous, next, pendingFaceDir);
    }

    const traversal = next.traversal ?? (distance === 2 ? 2 : 1);
    if (traversal === 0) return { ...reset, pendingFaceDir };
    const path = traversal === 2 ? buildRunTargetPath(previous, next) : [];
    const steps = [...path, { x: next.x, z: next.z }].map(tile => ({ ...tile, traversal }));
    const origin = previous.forcedMove ? { x: previous.x, z: previous.z } : previous;
    const actor = { ...reset, pendingFaceDir, started: now, gait: previous.gait,
        moveHeading: previous.moveHeading, movementYaw: previous.movementYaw,
        heading: previous.heading, turn: previous.turn, turnFrom: previous.turnFrom,
        turnStarted: previous.turnStarted, turnEnds: previous.turnEnds };
    queuePlayerSteps(actor, origin, steps, now);
    return actor;
}
