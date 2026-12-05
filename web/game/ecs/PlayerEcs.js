// Forced-movement offsets are relative to the synced tile and timed in 20 ms cycles.
const CLIENT_CYCLE_MS = 20;

export function startForcedMovement(previousPosition, snapshot, now) {
    const move = snapshot.forcedMovement;
    const decodedAt = move.receivedAt ?? now;
    const start = decodedAt + move.startCycle * CLIENT_CYCLE_MS;
    const end = decodedAt + move.endCycle * CLIENT_CYCLE_MS;
    if (now > end) return undefined;
    const from = { x: snapshot.x + move.startDeltaX, z: snapshot.z + move.startDeltaZ };
    return {
        id: move.id, start, end, from,
        approachFrom: previousPosition ?? from, decodedAt: now,
        target: { x: snapshot.x + move.endDeltaX, z: snapshot.z + move.endDeltaZ },
        heading: -(move.direction & 2047) * Math.PI / 1024,
    };
}

export function isForcedMovementActive(actor, now) {
    return actor.forcedMove !== undefined && now <= actor.forcedMove.end;
}

export function forcedMovementPosition(move, now) {
    const approaching = now < move.start;
    const from = approaching ? move.approachFrom : move.from;
    const to = approaching ? move.from : move.target;
    const start = approaching ? move.decodedAt : move.start;
    const end = approaching ? move.start : move.end;
    if (now >= end) return to;
    const t = Math.max(0, (now - start) / (end - start));
    return { x: from.x + (to.x - from.x) * t, z: from.z + (to.z - from.z) * t };
}
